"""
拼多多WebSocket客户端
此模块提供与拼多多商家后台的WebSocket通信功能，用于接收和发送客服消息。
支持多店铺管理、消息队列处理和自动重连机制。
"""
from utils.logger_loguru import get_logger
from bridge.context import Context, ContextType, ChannelType
from Channel.pinduoduo.pdd_message import PDDChatMessage
from Channel.channel import Channel
from Channel.pinduoduo.utils.API.get_token import GetToken
from database import db_manager
from utils.resource_manager import WebSocketResourceManager
from core.connection_status import ConnectionStatusManager, ConnectionState, ConnectionStatus
import websockets
import json
from websockets import exceptions as ws_exceptions
import asyncio
import time
from typing import Optional, Dict, List, Set, Any
from dataclasses import dataclass

# ============================================================================
# WebSocket优化组件 - 自动重连配置
# ============================================================================

@dataclass
class ReconnectConfig:
    """重连配置"""
    max_attempts: int = 5          # 最大重试次数
    initial_delay: float = 2.0     # 初始延迟(秒)
    max_delay: float = 60.0        # 最大延迟(秒)
    backoff_factor: float = 2.0    # 退避因子
    enable_auto_reconnect: bool = True  # 是否启用自动重连

@dataclass
class HeartbeatConfig:
    """心跳检查配置"""
    enable_heartbeat: bool = True     # 是否启用心跳检查
    heartbeat_interval: float = 30.0   # 心跳间隔(秒)
    heartbeat_timeout: float = 10.0    # 心跳超时(秒)
    health_check_interval: float = 60.0 # 健康检查间隔(秒)
    max_heartbeat_failures: int = 3    # 最大心跳失败次数

class PDDChannel(Channel):
    """
    拼多多WebSocket客户端 - 支持自动重连和心跳检查

    注意：此类不再强制单例。每个 AutoReplyThread 应创建独立的 PDDChannel 实例
    （各自的事件循环 + WebSocket 连接），但通过 DI 容器共享同一个
    ConnectionStatusManager 来维护全局连接状态。
    """

    # API 版本号
    API_VERSION = "202506091557"

    def __init__(self, max_concurrent_messages: int = 50, status_manager: ConnectionStatusManager = None):
        super().__init__()
        self.channel_name = "pinduoduo"
        self.logger = get_logger("PDDChannel")

        # 从 DI 容器获取 ConnectionStatusManager（所有实例共享同一个）
        if status_manager is None:
            from core.di_container import container
            status_manager = container.get(ConnectionStatusManager)
        self.status_manager = status_manager

        self._stop_event: Optional[asyncio.Event] = None
        self.base_url = "wss://m-ws.pinduoduo.com/"
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        
        # 延迟导入config，避免子线程中导入失败
        try:
            from config import config
            self.businessHours = config.get("businessHours")
        except Exception:
            self.businessHours = None

        # WebSocket优化功能
        self.reconnect_config = ReconnectConfig()
        self.heartbeat_config = HeartbeatConfig()
        self._reconnect_tasks: Dict[str, asyncio.Task] = {}
        self._heartbeat_tasks: Dict[str, asyncio.Task] = {}

        # 性能优化：并发控制和任务管理
        self.max_concurrent_messages = max_concurrent_messages
        self.message_semaphore = asyncio.Semaphore(max_concurrent_messages)
        self.processing_tasks: Set[asyncio.Task[Any]] = set()

        # 消息合并缓冲区：同一用户短时间内发送的商品卡+文本合并处理
        self._message_buffer: Dict[str, dict] = {}
        self._buffer_lock = asyncio.Lock()

        # 资源管理
        self.resource_manager = WebSocketResourceManager()

    async def start_account(self, shop_id: str, user_id: str, on_success: callable, on_failure: callable) -> None:
        """
        启动指定店铺下账号 - 支持自动重连
        :param shop_id: 店铺ID
        :param user_id: 用户ID
        :param on_success: 连接成功回调
        :param on_failure: 连接失败回调
        """
        account_info = db_manager.get_account(self.channel_name, shop_id, user_id)
        if not account_info:
            error_msg = f"账号 {user_id} 在数据库中不存在"
            self.logger.error(error_msg)
            on_failure(error_msg)
            return

        username = account_info.get("username", user_id)
        connection_key = f"{shop_id}_{user_id}"

        # 更新状态为连接中
        self.status_manager.update_status(shop_id, user_id, username, ConnectionState.CONNECTING)

        # 如果已存在重连任务，先取消
        if connection_key in self._reconnect_tasks:
            self._reconnect_tasks[connection_key].cancel()
            del self._reconnect_tasks[connection_key]

        # 创建带重连的连接任务
        if self.reconnect_config.enable_auto_reconnect:
            connect_task = asyncio.create_task(
                self._connect_with_retry(shop_id, user_id, username, on_success, on_failure)
            )
        else:
            connect_task = asyncio.create_task(
                self._connect_single_attempt(shop_id, user_id, username, on_success, on_failure)
            )

        self._reconnect_tasks[connection_key] = connect_task

    async def stop_account(self, shop_id: str, user_id: str) -> None:
        """
        停止指定店铺下账号 - 增强版支持重连任务清理
        :param shop_id: 店铺ID
        :param user_id: 用户ID
        """
        try:
            # 检查账号是否存在
            account_info = db_manager.get_account(self.channel_name, shop_id, user_id)
            if not account_info:
                self.logger.warning(f"账号 {user_id} 不存在，无法停止")
                return

            username = account_info.get("username", user_id)
            connection_key = f"{shop_id}_{user_id}"

            self.logger.info(f"正在停止店铺 {shop_id} 账号 {username}")

            # 设置停止事件，通知所有任务停止
            if self._stop_event:
                self._stop_event.set()

            # 取消并等待重连任务完成
            if connection_key in self._reconnect_tasks:
                task = self._reconnect_tasks[connection_key]
                if not task.done():
                    task.cancel()
                    try:
                        await asyncio.wait_for(task, timeout=5.0)
                    except asyncio.CancelledError:
                        self.logger.debug(f"重连任务已被取消: {connection_key}")
                    except asyncio.TimeoutError:
                        self.logger.warning(f"重连任务取消超时: {connection_key}")
                    except Exception as task_error:
                        self.logger.error(f"等待重连任务完成时出错: {task_error}")
                del self._reconnect_tasks[connection_key]
                self.logger.debug(f"已清理重连任务: {connection_key}")

            # 取消并等待心跳任务完成
            if connection_key in self._heartbeat_tasks:
                task = self._heartbeat_tasks[connection_key]
                if not task.done():
                    task.cancel()
                    try:
                        await asyncio.wait_for(task, timeout=3.0)
                    except asyncio.CancelledError:
                        self.logger.debug(f"心跳任务已被取消: {connection_key}")
                    except asyncio.TimeoutError:
                        self.logger.warning(f"心跳任务取消超时: {connection_key}")
                    except Exception as task_error:
                        self.logger.error(f"等待心跳任务完成时出错: {task_error}")
                del self._heartbeat_tasks[connection_key]
                self.logger.debug(f"已清理心跳任务: {connection_key}")

            # 更新状态为断开
            self.status_manager.update_status(shop_id, user_id, username, ConnectionState.DISCONNECTED)

            # 关闭WebSocket连接
            if self.ws:
                await self._safe_close_websocket(self.ws)
                self.logger.info(f"已关闭店铺 {shop_id} 账号 {username} 的WebSocket连接")
            else:
                self.logger.warning(f"店铺 {shop_id} 账号 {username} 的WebSocket连接已经关闭或不存在")

            # 清理并发处理任务
            await self.cleanup_processing_tasks()

            # 停止消息消费者
            queue_name = f"pdd_{shop_id}"
            await self._cleanup_resources(queue_name)

            self.logger.info(f"成功停止店铺 {shop_id} 账号 {username}")

        except Exception as e:
            self.logger.error(f"停止店铺 {shop_id} 账号 {user_id} 时发生错误: {str(e)}")


    async def init(self, shop_id: str, user_id: str, username: str, on_success: callable, on_failure: callable) -> None:
        """
        初始化WebSocket连接和消息处理系统
        """
        try:
            # 使用实例级停止事件，避免全局停止信号影响新连接
            self._stop_event = asyncio.Event()
            
            # 获取访问令牌
            token = GetToken(shop_id, user_id)
            access_token = token.get_token()
            
            # 设置队列名称
            queue_name = f"pdd_{shop_id}"
            
            # 初始化消息消费者和处理器（只创建一次）
            await self._setup_message_consumer(queue_name)
            
            # 构建WebSocket连接URL
            params = {
                "access_token": access_token,
                "role": "mall_cs",
                "client": "web",
                "version": PDDChannel.API_VERSION
            }
            query = "&".join([f"{k}={v}" for k, v in params.items()])
            full_url = f"{self.base_url}?{query}"
            
            self.logger.debug(f"正在连接到拼多多WebSocket: {shop_id}-{username}")
            
            # 建立WebSocket连接
            async with websockets.connect(
                full_url,
                ping_interval=60,  # 增加到60秒，避免与平台要求冲突
                ping_timeout=30,   # 增加超时时间，提高容错性
                max_size=10**7,    # 10MB消息大小限制
                compression=None,  # 禁用压缩，减少延迟
                close_timeout=10   # 设置关闭超时
            ) as websocket:
                self.ws = websocket
                # 注册WebSocket连接到资源管理器
                self.resource_manager.register_websocket(
                    websocket,
                    f"PDD WebSocket ({shop_id}-{username})"
                )
                self.logger.debug(f"WebSocket连接已建立: {shop_id}-{username}")



                # 检查WebSocket连接状态
                if self.ws and not self._is_ws_closed(self.ws):
                    self.logger.debug(f"WebSocket连接正常: {shop_id}-{username}")
                else:
                    self.logger.error(f"WebSocket连接异常: {shop_id}-{username}")

                # 连接成功，更新状态并调用成功回调
                self.status_manager.update_status(shop_id, user_id, username, ConnectionState.CONNECTED)

                await self._set_online_status(shop_id, user_id, username)
                self.logger.debug(f"在线状态已设置: {shop_id}-{username}")

                on_success()

                # 启动心跳检查任务
                heartbeat_task = None
                if self.heartbeat_config.enable_heartbeat:
                    connection_key = f"{shop_id}_{user_id}"
                    heartbeat_task = asyncio.create_task(
                        self._heartbeat_loop(websocket, shop_id, user_id, username)
                    )
                    self._heartbeat_tasks[connection_key] = heartbeat_task
                    self.logger.debug(f"心跳检查已启动: {shop_id}-{username}")

                # 创建消息接收任务
                message_task = asyncio.create_task(
                    self._message_loop(websocket, shop_id, user_id, username, queue_name)
                )

                # 等待停止事件或消息任务完成
                stop_task = asyncio.create_task(self._stop_event.wait())

                try:
                    # 收集所有需要监控的任务
                    tasks = [message_task, stop_task]
                    if heartbeat_task:
                        tasks.append(heartbeat_task)

                    done, pending = await asyncio.wait(
                        tasks,
                        return_when=asyncio.FIRST_COMPLETED
                    )

                    # 判断是否应该清理资源
                    should_cleanup = False
                    if stop_task in done:
                        self.logger.debug(f"收到停止信号: {shop_id}-{username}")
                        should_cleanup = True
                    else:
                        # 消息循环或心跳异常结束（不是正常停止）
                        self.logger.warning(f"消息循环异常结束，将触发重连: {shop_id}-{username}")
                        should_cleanup = True

                    # 取消未完成的任务
                    for task in pending:
                        task.cancel()
                        try:
                            await asyncio.wait_for(task, timeout=3.0)
                        except (asyncio.CancelledError, asyncio.TimeoutError, asyncio.InvalidStateError):
                            pass
                        except Exception as e:
                            self.logger.debug(f"等待任务取消时出错: {e}")

                    # 只在需要时清理资源
                    if should_cleanup:
                        await self._cleanup_resources(f"pdd_{shop_id}")

                    # 如果不是主动停止，抛出异常触发重连
                    if stop_task not in done:
                        raise ws_exceptions.ConnectionClosed(
                            code=1006,
                            reason="消息循环异常结束，触发自动重连"
                        )

                except asyncio.CancelledError:
                    self.logger.debug(f"WebSocket任务被取消: {shop_id}-{username}")
                    message_task.cancel()
                    if heartbeat_task:
                        heartbeat_task.cancel()
                    try:
                        await asyncio.wait_for(message_task, timeout=3.0)
                    except (asyncio.CancelledError, asyncio.TimeoutError, asyncio.InvalidStateError):
                        pass
                    if heartbeat_task:
                        try:
                            await asyncio.wait_for(heartbeat_task, timeout=3.0)
                        except (asyncio.CancelledError, asyncio.TimeoutError, asyncio.InvalidStateError):
                            pass
                    await self._cleanup_resources(f"pdd_{shop_id}")

        except ws_exceptions.ConnectionClosed as e:
            self.status_manager.update_status(shop_id, user_id, username, ConnectionState.ERROR, str(e))
            self.logger.warning(f"WebSocket连接已关闭: {shop_id}-{username}, 错误: {str(e)}")
            on_failure(f"WebSocket连接已关闭: {e}")
        except Exception as e:
            self.status_manager.update_status(shop_id, user_id, username, ConnectionState.ERROR, str(e))
            self.logger.error(f"WebSocket连接错误: {shop_id}-{username}, 错误: {str(e)}")
            on_failure(f"WebSocket连接错误: {e}")
            # 异常时也需要清理资源
            await self._cleanup_resources(f"pdd_{shop_id}")

    # ============================================================================
    # WebSocket优化功能 - 自动重连和单次连接方法
    # ============================================================================

    async def _connect_with_retry(self, shop_id: str, user_id: str, username: str, on_success: callable, on_failure: callable):
        """
        带重连机制的WebSocket连接
        """
        for attempt in range(self.reconnect_config.max_attempts):
            # 检查是否收到停止信号
            if self._stop_event and self._stop_event.is_set():
                self.logger.info(f"收到停止信号，取消重连: {shop_id}-{username}")
                self.status_manager.update_status(shop_id, user_id, username, ConnectionState.DISCONNECTED)
                return

            try:
                # 每次重试都更新状态
                if attempt > 0:
                    self.status_manager.update_status(shop_id, user_id, username, ConnectionState.RECONNECTING)
                    self.logger.info(f"尝试重连 ({attempt + 1}/{self.reconnect_config.max_attempts}): {shop_id}-{username}")

                # 尝试单次连接
                await self._connect_single_attempt(shop_id, user_id, username, on_success, on_failure)
                return  # 连接成功，退出重试循环

            except Exception as e:
                # 检查是否是因为停止事件导致的异常
                if self._stop_event and self._stop_event.is_set():
                    self.logger.info(f"连接被停止信号中断: {shop_id}-{username}")
                    self.status_manager.update_status(shop_id, user_id, username, ConnectionState.DISCONNECTED)
                    return

                if attempt == self.reconnect_config.max_attempts - 1:
                    # 最后一次重试失败
                    self.status_manager.update_status(shop_id, user_id, username, ConnectionState.ERROR, str(e))
                    self.logger.error(f"连接失败，已达到最大重试次数 ({self.reconnect_config.max_attempts}): {shop_id}-{username}, 错误: {str(e)}")
                    on_failure(f"连接失败，已达到最大重试次数: {e}")
                    return

                # 计算重连延迟（指数退避）
                delay = min(
                    self.reconnect_config.initial_delay * (self.reconnect_config.backoff_factor ** attempt),
                    self.reconnect_config.max_delay
                )

                self.logger.warning(f"连接失败，{delay:.1f}秒后重试 ({attempt + 1}/{self.reconnect_config.max_attempts}): {shop_id}-{username}, 错误: {str(e)}")

                # 可中断的延迟等待
                try:
                    # 检查停止事件，避免事件循环关闭时的异步调用问题
                    for _ in range(int(delay * 10)):  # 每0.1秒检查一次
                        if self._stop_event and self._stop_event.is_set():
                            self.logger.info(f"重连延迟被停止信号中断: {shop_id}-{username}")
                            self.status_manager.update_status(shop_id, user_id, username, ConnectionState.DISCONNECTED)
                            return
                        await asyncio.sleep(0.1)  # 短暂睡眠，可以快速响应
                except (asyncio.CancelledError, RuntimeError):
                    # 处理事件循环关闭的情况
                    self.logger.info(f"重连延迟被中断或事件循环关闭: {shop_id}-{username}")
                    self.status_manager.update_status(shop_id, user_id, username, ConnectionState.DISCONNECTED)
                    return

    async def _connect_single_attempt(self, shop_id: str, user_id: str, username: str, on_success: callable, on_failure: callable):
        """
        单次WebSocket连接尝试
        """
        # 调用原有的init方法进行单次连接
        await self.init(shop_id, user_id, username, on_success, on_failure)

    # ============================================================================
    # WebSocket优化功能 - 公共API接口
    # ============================================================================

    def get_connection_status(self) -> List[ConnectionStatus]:
        """
        获取所有连接状态 - 供外部模块调用
        Returns:
            List[ConnectionStatus]: 所有连接的状态信息列表
        """
        return self.status_manager.get_all_status()

    def get_connected_count(self) -> int:
        """
        获取当前连接数 - 供外部模块调用
        Returns:
            int: 当前活跃连接数
        """
        return self.status_manager.get_connected_count()

    def get_connection_info(self, shop_id: str, user_id: str) -> Optional[ConnectionStatus]:
        """
        获取指定连接的状态信息 - 供外部模块调用
        Args:
            shop_id: 店铺ID
            user_id: 用户ID
        Returns:
            Optional[ConnectionStatus]: 连接状态信息，如果不存在返回None
        """
        return self.status_manager.get_status(shop_id, user_id)

    def configure_reconnect(self, max_attempts: int = None, initial_delay: float = None,
                          max_delay: float = None, backoff_factor: float = None,
                          enable_auto_reconnect: bool = None) -> None:
        """
        配置重连参数 - 供外部模块调用
        Args:
            max_attempts: 最大重试次数
            initial_delay: 初始延迟(秒)
            max_delay: 最大延迟(秒)
            backoff_factor: 退避因子
            enable_auto_reconnect: 是否启用自动重连
        """
        if max_attempts is not None:
            self.reconnect_config.max_attempts = max_attempts
        if initial_delay is not None:
            self.reconnect_config.initial_delay = initial_delay
        if max_delay is not None:
            self.reconnect_config.max_delay = max_delay
        if backoff_factor is not None:
            self.reconnect_config.backoff_factor = backoff_factor
        if enable_auto_reconnect is not None:
            self.reconnect_config.enable_auto_reconnect = enable_auto_reconnect

        self.logger.info(f"重连配置已更新: max_attempts={self.reconnect_config.max_attempts}, "
                        f"initial_delay={self.reconnect_config.initial_delay}, "
                        f"enable_auto_reconnect={self.reconnect_config.enable_auto_reconnect}")

    def configure_heartbeat(self, enable_heartbeat: bool = None, heartbeat_interval: float = None,
                           heartbeat_timeout: float = None, max_heartbeat_failures: int = None) -> None:
        """
        配置心跳参数 - 供外部模块调用
        Args:
            enable_heartbeat: 是否启用心跳检查
            heartbeat_interval: 心跳间隔(秒)
            heartbeat_timeout: 心跳超时(秒)
            max_heartbeat_failures: 最大心跳失败次数
        """
        if enable_heartbeat is not None:
            self.heartbeat_config.enable_heartbeat = enable_heartbeat
        if heartbeat_interval is not None:
            self.heartbeat_config.heartbeat_interval = heartbeat_interval
        if heartbeat_timeout is not None:
            self.heartbeat_config.heartbeat_timeout = heartbeat_timeout
        if max_heartbeat_failures is not None:
            self.heartbeat_config.max_heartbeat_failures = max_heartbeat_failures

        self.logger.info(f"心跳配置已更新: enable_heartbeat={self.heartbeat_config.enable_heartbeat}, "
                        f"heartbeat_interval={self.heartbeat_config.heartbeat_interval}, "
                        f"max_heartbeat_failures={self.heartbeat_config.max_heartbeat_failures}")

    def get_heartbeat_status(self, shop_id: str, user_id: str) -> Dict[str, Optional[any]]:
        """
        获取心跳状态信息 - 供外部模块调用
        Args:
            shop_id: 店铺ID
            user_id: 用户ID
        Returns:
            Dict[str, Optional[any]]: 心跳状态信息
        """
        connection_key = f"{shop_id}_{user_id}"
        has_heartbeat_task = connection_key in self._heartbeat_tasks

        status = self.status_manager.get_status(shop_id, user_id)

        return {
            "connection_key": connection_key,
            "heartbeat_enabled": self.heartbeat_config.enable_heartbeat,
            "heartbeat_running": has_heartbeat_task,
            "heartbeat_interval": self.heartbeat_config.heartbeat_interval,
            "max_failures": self.heartbeat_config.max_heartbeat_failures,
            "connection_state": status.state.value if status else None,
            "last_error": status.last_error if status else None,
            "error_count": status.error_count if status else 0
        }

    # ============================================================================
    # WebSocket心跳检查功能
    # ============================================================================

    async def _heartbeat_loop(self, websocket, shop_id: str, user_id: str, username: str):
        """
        心跳检查循环
        """
        connection_key = f"{shop_id}_{user_id}"
        consecutive_failures = 0

        try:
            while not (self._stop_event and self._stop_event.is_set()):
                try:
                    # 发送ping消息检查连接
                    start_time = time.time()
                    await websocket.ping()
                    response_time = time.time() - start_time

                    # 重置失败计数
                    consecutive_failures = 0

                    self.logger.debug(f"心跳成功: {shop_id}-{username}, 响应时间: {response_time:.3f}s")

                    # 更新连接状态中的心跳信息
                    status = self.status_manager.get_status(shop_id, user_id)
                    if status and status.state == ConnectionState.CONNECTED:
                        # 可以在ConnectionStatus中添加心跳信息字段
                        pass

                    # 等待下一次心跳
                    await asyncio.sleep(self.heartbeat_config.heartbeat_interval)

                except asyncio.TimeoutError:
                    consecutive_failures += 1
                    self.logger.warning(f"心跳超时: {shop_id}-{username}, 连续失败: {consecutive_failures}")
                    await asyncio.sleep(self.heartbeat_config.heartbeat_timeout)

                except Exception as e:
                    consecutive_failures += 1
                    self.logger.warning(f"心跳失败: {shop_id}-{username}, 错误: {str(e)}, 连续失败: {consecutive_failures}")

                    # 检查是否超过最大失败次数
                    if consecutive_failures >= self.heartbeat_config.max_heartbeat_failures:
                        self.logger.error(f"心跳检查失败次数过多，标记连接为错误状态: {shop_id}-{username}")
                        self.status_manager.update_status(
                            shop_id, user_id, username,
                            ConnectionState.ERROR,
                            f"心跳检查失败: 连续{consecutive_failures}次失败"
                        )
                        break

                    # 等待后重试
                    await asyncio.sleep(self.heartbeat_config.heartbeat_timeout)

        except asyncio.CancelledError:
            self.logger.debug(f"心跳循环被取消: {shop_id}-{username}")
        except Exception as e:
            self.logger.error(f"心跳循环异常: {shop_id}-{username}, 错误: {str(e)}")
        finally:
            # 清理心跳任务记录
            if connection_key in self._heartbeat_tasks:
                del self._heartbeat_tasks[connection_key]
            self.logger.debug(f"心跳循环已结束: {shop_id}-{username}")


    async def _message_loop(self, websocket, shop_id: str, user_id: str, username: str, queue_name: str):
        """消息接收循环 - 优化版本支持并发处理"""
        try:
            self.logger.info(f"消息循环开始: {shop_id}-{username}")
            msg_count = 0

            async for message in websocket:
                if self._stop_event and self._stop_event.is_set():
                    self.logger.info(f"停止事件已设置，退出消息循环: {shop_id}-{username}")
                    break
                msg_count += 1
                msg_preview = str(message)[:200] if message else "空消息"
                self.logger.info(f"[WS消息 #{msg_count}] {shop_id}-{username}: {msg_preview}")
                task = asyncio.create_task(
                    self._process_websocket_message_concurrent(
                        message, shop_id, user_id, username, queue_name
                    )
                )

                self.processing_tasks.add(task)
                task.add_done_callback(self.processing_tasks.discard)

        except ws_exceptions.ConnectionClosed as cc:
            self.logger.warning(f"WebSocket连接正常关闭: {shop_id}-{username}, 代码: {cc.code}")
        except ws_exceptions.ConnectionClosedError as cce:
            self.logger.error(f"WebSocket连接异常关闭: {shop_id}-{username}, 错误: {cce}")
        except Exception as e:
            self.logger.error(f"消息循环错误: {shop_id}-{username}, 错误: {str(e)}")

    async def _process_websocket_message_concurrent(
        self, message: str, shop_id: str, user_id: str, username: str, queue_name: str
    ):
        """并发处理WebSocket消息"""
        async with self.message_semaphore:
            try:
                await self._process_websocket_message(message, shop_id, user_id, username, queue_name)
            except Exception as e:
                self.logger.error(f"并发处理消息失败: {e}")

    async def cleanup_processing_tasks(self):
        """清理所有处理任务"""
        if not self.processing_tasks:
            return

        self.logger.info(f"清理 {len(self.processing_tasks)} 个处理任务")
        for task in self.processing_tasks:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    self.logger.error(f"清理任务失败: {e}")

        self.processing_tasks.clear()
    
    def request_stop(self) -> None:
        """请求停止WebSocket连接"""
        if self._stop_event:
            self._stop_event.set()

    async def stop_all_connections(self):
        """停止所有连接并清理所有任务"""
        try:
            self.logger.info("正在停止所有连接...")

            # 设置全局停止事件
            if self._stop_event:
                self._stop_event.set()

            # 停止所有重连任务
            for connection_key, task in list(self._reconnect_tasks.items()):
                if not task.done():
                    task.cancel()
                    try:
                        await asyncio.wait_for(task, timeout=5.0)
                    except (asyncio.CancelledError, asyncio.TimeoutError):
                        self.logger.debug(f"任务已取消或超时: {connection_key}")
                    except Exception as e:
                        self.logger.error(f"停止任务时出错: {connection_key}, {e}")
                del self._reconnect_tasks[connection_key]

            # 停止所有心跳任务
            for connection_key, task in list(self._heartbeat_tasks.items()):
                if not task.done():
                    task.cancel()
                    try:
                        await asyncio.wait_for(task, timeout=3.0)
                    except (asyncio.CancelledError, asyncio.TimeoutError):
                        self.logger.debug(f"心跳任务已取消或超时: {connection_key}")
                    except Exception as e:
                        self.logger.error(f"停止心跳任务时出错: {connection_key}, {e}")
                del self._heartbeat_tasks[connection_key]

            # 关闭WebSocket连接
            if self.ws:
                await self._safe_close_websocket(self.ws)
                self.ws = None

            # 清理所有消息消费者
            try:
                self.logger.debug("消息消费者清理将在应用关闭时由管理器处理")
            except Exception as e:
                self.logger.error(f"清理消息消费者时出错: {e}")

            self.logger.info("所有连接已停止")

        except Exception as e:
            self.logger.error(f"停止所有连接时发生错误: {e}")
    
    async def _setup_message_consumer(self, queue_name: str):
        """
        设置消息消费者和处理器链
        """
        # 延迟导入，避免模块级循环依赖
        from Message import message_consumer_manager, queue_manager, handler_chain
        from Agent.CustomerAgent.agent import CustomerAgent

        try:
            # 检查消费者是否已存在
            existing_consumer = message_consumer_manager.get_consumer(queue_name)
            if existing_consumer:
                self.logger.info(f"消费者 {queue_name} 已存在，先停止并重新创建以绑定当前事件循环")
                try:
                    await message_consumer_manager.stop_consumer(queue_name)
                except Exception as e:
                    self.logger.warning(f"停止旧消费者失败: {queue_name}, {e}")
                # 重新创建队列，避免事件循环绑定错误
                try:
                    queue_manager.recreate_queue(queue_name)
                except Exception as e:
                    self.logger.warning(f"重新创建队列失败: {queue_name}, {e}")

            # 创建新的消费者
            consumer = message_consumer_manager.create_consumer(queue_name, max_concurrent=10)

            # 添加处理器链（注入AI Bot）
            try:
                from core.di_container import container
                bot = container.get(CustomerAgent)
            except Exception:
                bot = CustomerAgent()
            handlers = handler_chain(use_ai=True, businessHours=self.businessHours, bot=bot)
            for handler in handlers:
                consumer.add_handler(handler)

            await message_consumer_manager.start_consumer(queue_name)
            self.logger.debug(f"消息消费者已启动: {queue_name}")

        except Exception as e:
            self.logger.error(f"设置消息消费者失败: {e}")
            raise
    
    async def _process_websocket_message(self, message: str, shop_id: str, user_id: str, username: str, queue_name: str):
        """
        处理WebSocket消息（支持单条和批量消息）
        """
        from Message import put_message

        try:
            if not message or not message.strip():
                self.logger.debug(f"收到空消息，跳过处理: {shop_id}-{username}")
                return

            message_data = json.loads(message)
            
            if isinstance(message_data, list):
                self.logger.info(f"收到批量消息，共 {len(message_data)} 条: {shop_id}-{username}")
                for item in message_data:
                    await self._process_single_message(item, shop_id, user_id, username, queue_name)
                return
            
            await self._process_single_message(message_data, shop_id, user_id, username, queue_name)
                
        except json.JSONDecodeError:
            self.logger.error(f"JSON解析失败: {message[:300]}")
        except Exception as e:
            self.logger.error(f"处理WebSocket消息失败: {e}")
    
    async def _process_single_message(self, message_data: dict, shop_id: str, user_id: str, username: str, queue_name: str):
        """处理单条WebSocket消息"""
        from Message import put_message

        try:
            pdd_message = PDDChatMessage(message_data)
        except Exception as pdd_error:
            self.logger.error(f"创建PDD消息对象失败: {shop_id}-{username}, 错误: {pdd_error}, 数据: {str(message_data)[:300]}")
            return

        try:
            context = self._convert_to_context(pdd_message, shop_id, user_id, username)
            if not context:
                self.logger.debug(f"消息转换失败，跳过处理: {shop_id}-{username}")
                return
        except Exception as ctx_error:
            self.logger.error(f"转换Context失败: {shop_id}-{username}, 错误: {ctx_error}")
            return

        if context:
            from_uid = getattr(context.kwargs, 'from_uid', None) if hasattr(context, 'kwargs') else None
            request_id = str(pdd_message.msg_id) if pdd_message.msg_id else None

            # 使用追踪中间件创建Trace
            from core.tracing.middleware import trace_middleware
            async with trace_middleware(
                channel="pinduoduo",
                shop_id=str(shop_id),
                user_id=str(from_uid) if from_uid else None,
                request_id=request_id,
            ):
                if self._should_process_immediately(context):
                    await self._handle_immediate_message(context, shop_id, user_id)
                    self.logger.debug(f"立即处理消息: {context.type}, ID: {pdd_message.msg_id}")
                elif self._should_queue_message(context):
                    await self._buffer_and_queue(context, queue_name, shop_id, user_id)
                    self.logger.info(f"消息已入队: type={context.type}, from_uid={getattr(context.kwargs, 'from_uid', '?')}, content={str(context.content)[:80]}")
                else:
                    self.logger.debug(f"忽略消息: type={context.type}, ID: {pdd_message.msg_id}")
        else:
            self.logger.warning("消息转换失败，跳过处理")

    async def _buffer_and_queue(self, context: Context, queue_name: str, shop_id: str, user_id: str):
        """消息缓冲与合并处理
        
        当收到商品卡片/商品咨询消息时，缓存5秒等待后续文本消息。
        如果5秒内有文本消息到来，合并为一条消息处理。
        """
        from Message import put_message
        
        from_uid = context.kwargs.from_uid if hasattr(context, 'kwargs') else None
        buffer_key = f"{shop_id}_{from_uid}"
        is_goods_msg = context.type in (ContextType.GOODS_INQUIRY, ContextType.GOODS_CARD, ContextType.GOODS_SPEC, ContextType.ORDER_INFO)
        is_text_msg = context.type in (ContextType.TEXT, ContextType.EMOTION)
        
        async with self._buffer_lock:
            buffered = self._message_buffer.get(buffer_key)
            
            if is_goods_msg and not buffered:
                self._message_buffer[buffer_key] = {
                    "context": context,
                    "queue_name": queue_name,
                    "shop_id": shop_id,
                    "user_id": user_id,
                    "timer": asyncio.get_event_loop().call_later(
                        5.0, 
                        lambda: asyncio.ensure_future(self._flush_buffer(buffer_key))
                    ),
                }
                self.logger.info(f"商品消息已缓冲，等待后续消息: {buffer_key}, type={context.type}")
                return
            
            if is_text_msg and buffered:
                buffered_context = buffered["context"]
                merged = self._merge_contexts(buffered_context, context)
                buffered["timer"].cancel()
                del self._message_buffer[buffer_key]
                msg_id = await put_message(queue_name, merged)
                self.logger.info(f"消息已合并入队: {buffer_key}, type={merged.type}, ID: {msg_id}")
                return
        
        msg_id = await put_message(queue_name, context)
        self.logger.debug(f"消息已入队: {queue_name}, ID: {msg_id}, 类型: {context.type}")

    async def _flush_buffer(self, buffer_key: str):
        """刷新缓冲区，将超时的缓冲消息入队"""
        from Message import put_message
        
        async with self._buffer_lock:
            buffered = self._message_buffer.pop(buffer_key, None)
        
        if buffered:
            context = buffered["context"]
            queue_name = buffered["queue_name"]
            msg_id = await put_message(queue_name, context)
            self.logger.info(f"缓冲消息超时入队: {buffer_key}, type={context.type}, ID: {msg_id}")

    def _merge_contexts(self, goods_context: Context, text_context: Context) -> Context:
        """合并商品消息和文本消息"""
        import json as json_mod
        
        goods_content = goods_context.content
        text_content = text_context.content
        
        try:
            goods_data = json_mod.loads(goods_content) if isinstance(goods_content, str) else goods_content
        except (json_mod.JSONDecodeError, TypeError):
            goods_data = {"raw": goods_content}
        
        if isinstance(goods_data, dict):
            goods_data["user_message"] = text_content
            merged_content = json_mod.dumps(goods_data, ensure_ascii=False)
        else:
            merged_content = f"{goods_content}\n用户补充：{text_content}"
        
        return Context.create_pinduoduo_context(
            content=merged_content,
            msg_id=goods_context.kwargs.msg_id,
            from_user=goods_context.kwargs.from_user,
            from_uid=goods_context.kwargs.from_uid,
            to_user=goods_context.kwargs.to_user,
            to_uid=goods_context.kwargs.to_uid,
            nickname=goods_context.kwargs.nickname,
            timestamp=goods_context.kwargs.timestamp,
            user_msg_type=goods_context.type,
            shop_id=goods_context.kwargs.shop_id,
            user_id=goods_context.kwargs.user_id,
            username=goods_context.kwargs.username,
            shop_name=goods_context.kwargs.shop_name,
            raw_data=goods_context.kwargs.raw_data,
            channel_type=ChannelType.PINDUODUO
        )
    
    def _should_process_immediately(self, context: Context) -> bool:
        """
        判断消息是否需要立即处理（不放入队列）
        
        立即处理的消息类型：
        - 系统状态消息（心跳、连接状态等）
        - 认证消息（登录验证等）
        - 撤回消息（需要及时响应）
        - 系统提示消息
        - 商城客服消息（其他客服发的消息）
        - 转接消息
        """
        immediate_types = {
            ContextType.SYSTEM_STATUS,    # 系统状态
            ContextType.AUTH,             # 认证消息
            ContextType.WITHDRAW,         # 撤回消息
            ContextType.SYSTEM_HINT,      # 系统提示
            ContextType.MALL_CS,          # 商城客服消息
            ContextType.TRANSFER          # 转接消息
        }
        
        return context.type in immediate_types
    
    def _should_queue_message(self, context: Context) -> bool:
        """
        判断消息是否需要放入队列处理
        
        放入队列的消息类型：
        - 用户文本消息（需要AI分析和回复）
        - 图片消息（需要识别和处理）
        - 视频消息（需要分析处理）
        - 表情消息（需要智能回复）
        - 商品咨询（需要详细业务处理）
        - 订单信息（需要查询和处理）
        - 商品卡片（需要业务逻辑处理）
        """
        queue_types = {
            ContextType.TEXT,             # 文本消息
            ContextType.IMAGE,            # 图片消息
            ContextType.VIDEO,            # 视频消息
            ContextType.EMOTION,          # 表情消息
            ContextType.GOODS_INQUIRY,    # 商品咨询
            ContextType.ORDER_INFO,       # 订单信息
            ContextType.GOODS_CARD,       # 商品卡片
            ContextType.GOODS_SPEC,       # 商品规格
        }
        
        return context.type in queue_types
    
    async def _handle_immediate_message(self, context: Context, shop_id: str, user_id: str):
        """
        立即处理消息
        """
        username = context.kwargs.username
        recipient_uid = context.kwargs.from_uid
        try:
            from Channel.pinduoduo.utils.API.send_message import SendMessage
            send_message = SendMessage(shop_id, user_id)
            if context.type == ContextType.AUTH:
                # 认证消息处理
                auth_info = context.content
                if isinstance(auth_info, dict):
                    result = auth_info.get('result')
                    if result == 'ok':
                        self.logger.info(f"{username}认证成功")
                    else:
                        self.logger.warning(f"{username}认证失败")
                        
            elif context.type == ContextType.WITHDRAW:
                # 撤回消息处理
                self.logger.info(f"收到撤回消息: {context.content}")
                send_message.send_text(recipient_uid,"[玫瑰]")

            elif context.type == ContextType.SYSTEM_STATUS:
                # 系统状态消息
                self.logger.debug(f"系统状态消息: {context.content}")
                
            elif context.type == ContextType.SYSTEM_HINT:
                self.logger.warning(f"[系统提示] {context.content}")
                content_lower = str(context.content).lower()
                urgent_keywords = ["不要长时间不理", "超时", "结束服务", "离线"]
                is_urgent = any(kw in content_lower for kw in urgent_keywords)
                if is_urgent:
                    self.logger.warning(f"[系统提示] 检测到紧急提示，尝试通过HTTP API获取未读消息...")
                    asyncio.create_task(self._fetch_and_process_unread(shop_id, user_id, username))
                
            elif context.type == ContextType.MALL_CS:
                # 客服发送消息，自动清除人工回复标记
                self.logger.info(f"客服发送消息: {context.content}")
                self.logger.debug(f"客服消息详情: from_uid={context.kwargs.from_uid}, to_uid={context.kwargs.to_uid}")
                
                to_uid = context.kwargs.to_uid
                if to_uid:
                    from database import db_manager
                    sessions = db_manager.get_pending_manual_reply_sessions(shop_id)
                    self.logger.debug(f"查询人工回复会话: shop_id={shop_id}, sessions_count={len(sessions)}")
                    for session in sessions:
                        session_uid = session.get('from_uid')
                        self.logger.debug(f"匹配会话: session_uid={session_uid}, to_uid={to_uid}")
                        if session_uid == to_uid:
                            db_manager.complete_manual_reply(session.get('id'))
                            self.logger.info(f"客服发送消息后自动清除人工回复标记: shop_id={shop_id}, from_uid={to_uid}")
                else:
                    self.logger.warning(f"客服消息缺少to_uid，无法清除人工回复标记")
                
            elif context.type == ContextType.SYSTEM_BIZ:
                # 系统业务消息
                self.logger.info(f"系统业务消息: {context.content}")
                
            elif context.type == ContextType.MALL_SYSTEM_MSG:
                # 商城系统消息
                self.logger.info(f"商城系统消息: {context.content}")
                
            elif context.type == ContextType.TRANSFER:
                # 转接消息
                self.logger.info(f"转接消息: {context.content}")
                send_message.send_text(recipient_uid,"[玫瑰]")
                
        except Exception as e:
            self.logger.error(f"立即处理消息失败: {e}")
    
    async def _cleanup_reconnect_tasks(self):
        """清理所有重连任务"""
        try:
            for connection_key, task in list(self._reconnect_tasks.items()):
                if not task.done():
                    task.cancel()
                    try:
                        await asyncio.wait_for(task, timeout=5.0)
                    except (asyncio.CancelledError, asyncio.TimeoutError):
                        pass
                    except asyncio.InvalidStateError:
                        # 任务在不同的的事件循环中，直接忽略
                        self.logger.debug(f"重连任务在不同的的事件循环中: {connection_key}")
                    except Exception as e:
                        self.logger.error(f"清理重连任务失败: {connection_key}, {e}")
            self._reconnect_tasks.clear()
        except Exception as e:
            self.logger.error(f"清理重连任务列表失败: {e}")

    async def _cleanup_heartbeat_tasks(self):
        """清理所有心跳任务"""
        try:
            for connection_key, task in list(self._heartbeat_tasks.items()):
                if not task.done():
                    task.cancel()
                    try:
                        await asyncio.wait_for(task, timeout=3.0)
                    except (asyncio.CancelledError, asyncio.TimeoutError):
                        pass
                    except asyncio.InvalidStateError:
                        # 任务在不同的的事件循环中，直接忽略
                        self.logger.debug(f"心跳任务在不同的的事件循环中: {connection_key}")
                    except Exception as e:
                        self.logger.error(f"清理心跳任务失败: {connection_key}, {e}")
            self._heartbeat_tasks.clear()
        except Exception as e:
            self.logger.error(f"清理心跳任务列表失败: {e}")

    async def _cleanup_resources(self, queue_name: str):
        """
        清理资源 - 优化版本支持完整资源管理
        """
        # 延迟导入，避免模块级循环依赖
        from Message import message_consumer_manager

        try:
            # 清理处理任务
            await self.cleanup_processing_tasks()

            # 清理重连任务
            await self._cleanup_reconnect_tasks()

            # 清理心跳任务
            await self._cleanup_heartbeat_tasks()

            # 清理WebSocket资源
            await self.resource_manager.cleanup_all()

            # 停止消息消费者
            try:
                await message_consumer_manager.stop_consumer(queue_name)
                self.logger.debug(f"已停止消息消费者: {queue_name}")
            except asyncio.InvalidStateError:
                self.logger.debug(f"消息消费者已在其他事件循环中停止: {queue_name}")
            except Exception as e:
                self.logger.warning(f"停止消息消费者失败: {queue_name}, {e}")

            # 清理WebSocket连接引用
            self.ws = None

        except Exception as e:
            self.logger.error(f"清理资源失败: {e}")

    async def _fetch_and_process_unread(self, shop_id: str, user_id: str, username: str):
        """紧急系统提示时，通过HTTP API获取未读消息并触发人工客服

        流程：
        1. 通过HTTP API获取会话列表
        2. 对每个有未读消息的会话，创建人工回复会话（阻止AI自动回复）
        3. 运营人员在UI中看到待处理的人工回复请求后手动处理
        """
        try:
            account_info = db_manager.get_account(self.channel_name, shop_id, user_id)
            if not account_info:
                self.logger.warning(f"[未读消息] 无法获取账号信息: {shop_id}-{username}")
                return
            cookies = account_info.get('cookies')
            if not cookies:
                self.logger.warning(f"[未读消息] 账号 {username} 缺少cookies")
                return

            from Channel.pinduoduo.utils.API.chat_history import ChatHistoryFetcher

            fetcher = ChatHistoryFetcher(shop_id, user_id, cookies=cookies, skip_relogin=True)
            conversations = fetcher.get_conversation_list(page=1, size=50)

            if not conversations:
                self.logger.info(f"[未读消息] API未获取到会话列表 (total=0): {shop_id}-{username}")
                return

            self.logger.warning(f"[未读消息] ⚠️ 获取到 {len(conversations)} 个会话，开始检测未读消息: {shop_id}-{username}")

            shop_info = db_manager.get_shop(self.channel_name, shop_id)
            shop_name = shop_info.get("shop_name", "") if shop_info else ""

            unreplied_count = 0

            for conv in conversations:
                uid = str(conv.get("uid", "") or conv.get("userId", "") or conv.get("user_id", ""))
                if not uid:
                    continue

                unread_count = conv.get("unreadCount", conv.get("unread_count", 0))
                if isinstance(unread_count, str):
                    try:
                        unread_count = int(unread_count)
                    except ValueError:
                        unread_count = 0

                last_msg_info = conv.get("lastMsg", {})
                if isinstance(last_msg_info, dict):
                    unread_msg = last_msg_info.get("content", "")
                    from_role = last_msg_info.get("from", {}).get("role", "")
                else:
                    unread_msg = ""
                    from_role = ""

                if from_role != "user" or not unread_msg:
                    try:
                        messages = fetcher.get_messages_for_user(uid, page=1, size=10)
                        if messages:
                            for msg in reversed(messages):
                                msg_from = msg.get("from", {}) if isinstance(msg.get("from"), dict) else {}
                                if msg_from.get("role") == "user":
                                    unread_msg = msg.get("content", "")
                                    break
                    except Exception:
                        pass

                if not unread_msg and unread_count <= 0:
                    continue

                if not unread_msg:
                    unread_msg = "(消息内容无法获取，请查看PDD后台)"

                if isinstance(unread_msg, dict):
                    import json
                    unread_msg = json.dumps(unread_msg, ensure_ascii=False)
                unread_msg = str(unread_msg)
                nickname = str(conv.get("nickname", "") or conv.get("userNickname", "") or conv.get("userName", ""))

                trigger_reason = f"系统提示检测到未读消息 (unread={unread_count})"
                session_created = db_manager.create_manual_reply_session(
                    shop_id=str(shop_id),
                    shop_name=str(shop_name),
                    user_id=str(user_id),
                    from_uid=uid,
                    consumer_name=nickname,
                    trigger_reason=trigger_reason,
                    trigger_content=unread_msg[:200]
                )

                if session_created:
                    unreplied_count += 1
                    self.logger.warning(
                        f"[未读消息→人工客服] 已创建人工回复会话: "
                        f"uid={uid}, 昵称={nickname}, "
                        f"unread={unread_count}, 内容={unread_msg[:80]}"
                    )
                else:
                    self.logger.info(
                        f"[未读消息] 会话已存在，跳过: uid={uid}, 昵称={nickname}"
                    )

            if unreplied_count > 0:
                self.logger.warning(
                    f"[未读消息→人工客服] ⚠️ 共创建 {unreplied_count} 个人工回复会话: "
                    f"{shop_id}-{username}，AI自动回复已暂停"
                )
            else:
                self.logger.info(
                    f"[未读消息] 所有会话均已回复或无新消息: {shop_id}-{username}"
                )

        except Exception as e:
            self.logger.error(f"[未读消息] 处理失败: {e}")

    async def _set_online_status(self, shop_id: str, user_id: str, username: str) -> bool:
        """设置客服在线状态，触发PDD推送未读消息"""
        try:
            from Channel.pinduoduo.utils.API.Set_up_online import AccountMonitor

            account_info = db_manager.get_account(self.channel_name, shop_id, user_id)
            if not account_info:
                self.logger.warning(f"无法获取账号信息设置在线状态: {shop_id}-{username}")
                return False

            cookies = account_info.get('cookies')
            if not cookies:
                self.logger.warning(f"账号 {username} 缺少cookies，无法设置在线状态")
                return False

            monitor = AccountMonitor(cookies)
            success = monitor.set_csstatus(1)
            if success:
                self.logger.info(f"账号 {username} 在线状态设置成功，等待未读消息推送...")
                await asyncio.sleep(3)
                return True
            else:
                self.logger.warning(f"账号 {username} 在线状态设置失败")
                return False

        except Exception as e:
            self.logger.error(f"设置在线状态异常: {username}, {e}")
            return False

    def _convert_to_context(self, pdd_message: PDDChatMessage, shop_id: str, user_id: str, username: str) -> Optional[Context]:
        """
        将拼多多消息转换为Context格式

        Args:
            pdd_message: 拼多多消息对象
            shop_id: 店铺ID
            user_id: 用户ID
            username: 用户名

        Returns:
            Context对象或None
        """
        try:
            # 获取店铺信息
            shop_info = db_manager.get_shop(self.channel_name, shop_id)
            shop_name = shop_info.get("shop_name", "")

            # 直接从pdd_message中获取Context类型
            context_type = pdd_message.user_msg_type

            # 处理content字段，确保它是字符串类型
            content = pdd_message.content
            if isinstance(content, dict):
                # 如果content是字典（如认证消息），转换为JSON字符串
                import json
                content = json.dumps(content, ensure_ascii=False)
            elif content is None:
                content = ""
            else:
                content = str(content)

            # 使用新的优化方式创建Context对象
            context = Context.create_pinduoduo_context(
                content=content,
                msg_id=str(pdd_message.msg_id) if pdd_message.msg_id is not None else "",
                from_user=str(pdd_message.from_user) if pdd_message.from_user is not None else "",
                from_uid=str(pdd_message.from_uid) if pdd_message.from_uid is not None else "",
                to_user=str(pdd_message.to_user) if pdd_message.to_user is not None else "",
                to_uid=str(pdd_message.to_uid) if pdd_message.to_uid is not None else "",
                nickname=str(pdd_message.nickname) if pdd_message.nickname is not None else "",
                timestamp=pdd_message.timestamp,
                user_msg_type=pdd_message.user_msg_type,
                shop_id=str(shop_id),
                user_id=str(user_id),
                username=str(username),
                shop_name=str(shop_name),
                raw_data=pdd_message.raw_data,
                channel_type=ChannelType.PINDUODUO
            )

            return context

        except Exception as e:
            self.logger.error(f"转换消息格式时发生错误: {e}")
            return None

    def _is_ws_closed(self, ws: Any) -> bool:
        try:
            closed = getattr(ws, "closed", None)
            if isinstance(closed, bool):
                return closed
            return False
        except Exception:
            return False

    async def _safe_close_websocket(self, ws: Any):
        try:
            close_fn = getattr(ws, "close", None)
            if close_fn:
                result = close_fn()
                if asyncio.iscoroutine(result):
                    await result
        except Exception as e:
            self.logger.debug(f"关闭WebSocket失败: {e}")

# ============================================================================
# 便捷的全局函数 - 供外部模块直接调用
# ============================================================================

def get_pdd_connection_status() -> List[ConnectionStatus]:
    """获取所有拼多多连接状态 - 全局便捷函数"""
    from core.di_container import container
    sm = container.get(ConnectionStatusManager)
    return sm.get_all_status()

def get_pdd_connected_count() -> int:
    """获取当前拼多多连接数 - 全局便捷函数"""
    from core.di_container import container
    sm = container.get(ConnectionStatusManager)
    return sm.get_connected_count()

def get_pdd_connection_summary() -> Dict[str, int]:
    """获取拼多多连接状态汇总 - 全局便捷函数"""
    from core.di_container import container
    sm = container.get(ConnectionStatusManager)
    all_status = sm.get_all_status()
    summary = {
        "total": len(all_status),
        "connected": 0,
        "connecting": 0,
        "reconnecting": 0,
        "error": 0,
        "disconnected": 0
    }

    for status in all_status:
        summary[status.state.value] += 1

    return summary

def get_pdd_heartbeat_status_all() -> Dict[str, Dict]:
    """
    获取所有拼多多连接的状态信息 - 全局便捷函数

    注意：心跳任务的运行状态需要从具体的 PDDChannel 实例获取，
    此函数通过 ConnectionStatusManager 返回连接级别的基础状态。
    """
    from core.di_container import container
    sm = container.get(ConnectionStatusManager)
    heartbeat_status = {}

    all_status = sm.get_all_status()
    for status in all_status:
        connection_key = f"{status.shop_id}_{status.user_id}"
        heartbeat_status[connection_key] = {
            "connection_key": connection_key,
            "connection_state": status.state.value if status else None,
            "last_error": status.last_error if status else None,
            "error_count": status.error_count if status else 0,
            "reconnect_count": status.reconnect_count if status else 0,
            # 注意：heartbeat_running 等运行时信息需要从具体 PDDChannel 实例获取
            "heartbeat_running": False,
        }

    return heartbeat_status
