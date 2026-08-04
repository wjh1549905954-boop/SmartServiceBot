#自动回复界面

import asyncio
from PySide6.QtCore import Qt, Signal, QThread, QTimer
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QVBoxLayout, QWidget, QSizePolicy, QLabel,
                            QInputDialog, QMessageBox, QComboBox, QDialog, QFormLayout)
from PySide6.QtGui import QFont, QIcon, QPixmap, QPainter, QPainterPath, QColor, QPalette
from qfluentwidgets import (CardWidget, SubtitleLabel, CaptionLabel, BodyLabel,
                           PrimaryPushButton, PushButton, StrongBodyLabel,
                           InfoBadge, ScrollArea, FluentIcon as FIF,
                           TransparentPushButton)
from database.db_manager import db_manager
from utils.logger_loguru import get_logger
from Channel.pinduoduo.utils.API.Set_up_online import AccountMonitor
from ui.design_system import DesignIcons, DesignColors, DesignFonts
import threading
from typing import Dict, Optional
import requests


class LogoLoaderThread(QThread):
    """异步加载Logo的线程"""
    logo_loaded = Signal(QPixmap)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            response = requests.get(self.url, timeout=10)
            response.raise_for_status()
            
            pixmap = QPixmap()
            pixmap.loadFromData(response.content)

            if pixmap.isNull():
                raise ValueError("Loaded data is not a valid image.")

            size = 60
            circular_pixmap = QPixmap(size, size)
            circular_pixmap.fill(Qt.GlobalColor.transparent)

            painter = QPainter(circular_pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            path = QPainterPath()
            path.addEllipse(0, 0, size, size)
            
            painter.setClipPath(path)
            
            scaled_pixmap = pixmap.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap(0, 0, scaled_pixmap)
            painter.end()

            self.logo_loaded.emit(circular_pixmap)
        except Exception as e:
            get_logger().error(f"Failed to load logo from {self.url}: {e}")
            self.logo_loaded.emit(QPixmap())


class AutoReplyManager:
    """自动回复管理器 - 管理所有账号的自动回复连接"""
    
    def __init__(self):
        self.running_accounts: Dict[str, 'AutoReplyThread'] = {}
        self.logger = get_logger()
    
    def start_auto_reply(self, account_data: dict) -> bool:
        """启动账号自动回复"""
        try:
            account_key = f"{account_data['channel_name']}_{account_data['shop_id']}_{account_data['username']}"
            
            if account_key in self.running_accounts:
                self.logger.warning(f"账号 {account_data['username']} 自动回复已在运行")
                return False
            
            thread = AutoReplyThread(account_data)
            self.running_accounts[account_key] = thread
            
            thread.connection_success.connect(lambda: self._on_connection_success(account_key))
            thread.connection_failed.connect(lambda error: self._on_connection_failed(account_key, error))
            thread.finished.connect(lambda: self._on_thread_finished(account_key))
            
            thread.start()
            return True
            
        except Exception as e:
            self.logger.error(f"启动自动回复失败: {str(e)}")
            return False
    
    def stop_auto_reply(self, account_data: dict) -> bool:
        """停止账号自动回复"""
        try:
            account_key = f"{account_data['channel_name']}_{account_data['shop_id']}_{account_data['username']}"
            
            if account_key not in self.running_accounts:
                self.logger.warning(f"账号 {account_data['username']} 自动回复未在运行")
                return False
            
            thread = self.running_accounts[account_key]
            thread.stop()
            
            if thread.isRunning():
                thread.wait(10000)
            
            if account_key in self.running_accounts:
                del self.running_accounts[account_key]
            return True
            
        except Exception as e:
            self.logger.error(f"停止自动回复失败: {str(e)}")
            return False
    
    def is_running(self, account_data: dict) -> bool:
        """检查账号是否正在自动回复"""
        try:
            account_key = f"{account_data['channel_name']}_{account_data['shop_id']}_{account_data['username']}"

            if account_key not in self.running_accounts:
                return False

            thread = self.running_accounts[account_key]

            if not thread or not hasattr(thread, 'isRunning'):
                self._cleanup_stale_thread(account_key)
                return False

            is_thread_running = thread.isRunning()

            if not is_thread_running:
                self._cleanup_stale_thread(account_key)
                return False

            return True

        except Exception as e:
            self.logger.error(f"检查账号运行状态失败: {str(e)}")
            return False

    def _cleanup_stale_thread(self, account_key: str):
        """清理已停止的线程引用"""
        try:
            if account_key in self.running_accounts:
                thread = self.running_accounts[account_key]
                if hasattr(thread, 'isRunning') and not thread.isRunning():
                    del self.running_accounts[account_key]
                    self.logger.debug(f"清理已停止的线程引用: {account_key}")
        except Exception as e:
            self.logger.error(f"清理线程引用失败: {account_key}, {e}")
    
    def _on_connection_success(self, account_key: str):
        """连接成功回调"""
        self.logger.debug(f"账号 {account_key} 自动回复连接成功")
    
    def _on_connection_failed(self, account_key: str, error: str):
        """连接失败回调"""
        self.logger.error(f"账号 {account_key} 自动回复连接失败: {error}")
        if account_key in self.running_accounts:
            del self.running_accounts[account_key]
    
    def _on_thread_finished(self, account_key: str):
        """线程结束回调"""
        self.logger.debug(f"账号 {account_key} 自动回复线程已结束")
        if account_key in self.running_accounts:
            del self.running_accounts[account_key]
    
    def get_running_count(self) -> int:
        """获取正在运行的账号数量"""
        return len(self.running_accounts)
    
    def stop_all(self):
        """停止所有自动回复"""
        try:
            for account_key, thread in self.running_accounts.items():
                if thread.is_running():
                    thread.stop()
            
            for thread in self.running_accounts.values():
                thread.wait(10000)
            
            self.running_accounts.clear()
            self.logger.info("所有自动回复任务已停止")
            
        except Exception as e:
            self.logger.error(f"停止所有自动回复失败: {e}")


class AutoReplyThread(QThread):
    """自动回复线程 - 每个账号独立的WebSocket连接线程"""
    
    connection_success = Signal()
    connection_failed = Signal(str)
    
    def __init__(self, account_data: dict):
        super().__init__()
        self.account_data = account_data
        self.channel = None
        self.logger = get_logger("AutoReplyThread")
        
    def run(self):
        """启动后端 Channel 引擎（拼多多）"""
        try:
            self.loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self.loop)

            # ponytail: 已移除淘宝分支（Channel.taobao 模块从未存在）
            from Channel.pinduoduo.pdd_chnnel import PDDChannel
            self.channel = PDDChannel()
            
            def on_success():
                self.connection_success.emit()

            def on_failure(error_msg):
                self.connection_failed.emit(error_msg)

            self.loop.create_task(
                self.channel.start_account(
                    shop_id=self.account_data['shop_id'],
                    user_id=self.account_data['user_id'],
                    on_success=on_success,
                    on_failure=on_failure
                )
            )
            
            self.loop.create_task(self._process_unread_messages_with_http())
            
            self.loop.run_forever()

        except Exception as e:
            self.logger.error(f"自动回复线程启动失败: {e}")
            self.connection_failed.emit(str(e))
        finally:
            if self.loop.is_running():
                self.loop.stop()
            self.loop.close()

    async def _process_unread_messages_with_http(self):
        """启动时通过HTTP API检测未读消息（WebSocket连接前的补充检测）
        
        WebSocket重连后会自动推送未读消息，由消费者/处理器链处理。
        此HTTP方法作为WebSocket消息的补充，如果API不可用则跳过。
        """
        shop_id = str(self.account_data.get("shop_id", ""))
        user_id = str(self.account_data.get("user_id", ""))
        username = self.account_data.get("username", "")
        account_cookies = self.account_data.get("cookies", {})
        
        if not all([shop_id, user_id]):
            return
        
        shop_name = ""
        try:
            shop_info = db_manager.get_shop("pinduoduo", shop_id)
            shop_name = shop_info.get("shop_name", "") if shop_info else ""
        except Exception:
            pass
        
        if not account_cookies:
            self.logger.info(f"[HTTP检测] 店铺 {shop_name or shop_id} 无cookies，跳过HTTP检测，依赖WebSocket推送")
            return
        
        try:
            from Channel.pinduoduo.utils.API.chat_history import ChatHistoryFetcher
            fetcher = ChatHistoryFetcher(shop_id, user_id, cookies=account_cookies, skip_relogin=True)
            conversations = fetcher.get_conversation_list(page=1, size=50)

            if not conversations:
                self.logger.info(f"[HTTP检测] 店铺 {shop_name or shop_id} 无未读会话（API可能不可用，依赖WebSocket）")
                return

            self.logger.info(f"[HTTP检测] 获取到 {len(conversations)} 个会话，处理中...")
            await self._process_unread_conversations(conversations, shop_id, user_id, username, shop_name, account_cookies)

        except Exception as e:
            self.logger.warning(f"[HTTP检测] HTTP API不可用: {e}，将依赖WebSocket处理未读消息")

    async def _process_unread_conversations(self, conversations, shop_id, user_id, username, shop_name, account_cookies=None):
        """处理未读会话列表（HTTP检测获取的数据）"""
        from Message import handler_chain as create_handler_chain
        
        use_ai = True
        bot = None
        try:
            from Agent.CustomerAgent.agent import CustomerAgent
            bot = CustomerAgent(shop_id=shop_id, user_id=user_id)
        except Exception:
            use_ai = False
        
        handlers = create_handler_chain(use_ai=use_ai, bot=bot)
        
        for conv in conversations:
            uid = str(conv.get("uid", "") or conv.get("userId", "") or conv.get("user_id", ""))
            if not uid:
                continue
            
            nickname = conv.get("nickname", "") or conv.get("userNickname", "") or conv.get("userName", "")
            
            last_msg = (conv.get("lastMsg") or conv.get("lastMessage") or 
                       conv.get("last_msg") or conv.get("latestMsg") or {})
            
            unread_msg = last_msg.get("content", "") or last_msg.get("text", "") or last_msg.get("msg", "")
            from_role = last_msg.get("from", {}).get("role", "") or last_msg.get("fromRole", "")
            
            unread_count = conv.get("unreadCount") or conv.get("unread_count") or conv.get("unreadMsgCount") or 0
            
            if from_role != "user" or not unread_msg:
                try:
                    from Channel.pinduoduo.utils.API.chat_history import ChatHistoryFetcher
                    fetcher = ChatHistoryFetcher(shop_id, user_id, cookies=account_cookies, skip_relogin=True)
                    messages = fetcher.get_messages_for_user(uid, page=1, size=10)
                    if messages:
                        for msg in reversed(messages):
                            msg_from_role = msg.get("from", {}).get("role", "") or msg.get("fromRole", "")
                            if msg_from_role == "user":
                                unread_msg = msg.get("content", "") or msg.get("text", "")
                                break
                except Exception as msg_fetch_err:
                    self.logger.debug(f"[HTTP检测] 获取用户 {uid} 消息失败: {msg_fetch_err}")
            
            if not unread_msg or not isinstance(unread_msg, str) or len(unread_msg.strip()) == 0:
                if unread_count and unread_count > 0:
                    self.logger.info(
                        f"[HTTP检测] 用户 {uid} ({nickname}) 有 {unread_count} 条未读但无法提取内容，"
                        f"会话数据键: {list(conv.keys())[:10]}"
                    )
                continue
            
            self.logger.info(
                f"[HTTP检测] 处理未读消息: uid={uid}, "
                f"nickname={nickname}, content='{unread_msg[:60]}...'"
            )
            
            try:
                from bridge.context import Context, ChannelType
                context = Context.create_pinduoduo_context(
                    content=unread_msg,
                    shop_id=shop_id,
                    user_id=user_id,
                    from_uid=uid,
                    username=username,
                    channel_type=ChannelType.PINDUODUO,
                )
                
                handled = False
                for handler in handlers:
                    if hasattr(handler, 'can_handle') and handler.can_handle(context):
                        try:
                            metadata = {
                                "shop_id": shop_id, "user_id": user_id,
                                "from_uid": uid, "username": username,
                                "source": "http_unread",
                            }
                            h = handler.handle(context, metadata)
                            if asyncio.iscoroutine(h):
                                h = await h
                            if h:
                                handled = True
                                self.logger.info(
                                    f"[HTTP检测] 消息已由 {type(handler).__name__} 处理: uid={uid}"
                                )
                                break
                        except Exception as handler_err:
                            self.logger.error(
                                f"[HTTP检测] 处理器 {type(handler).__name__} 异常: {handler_err}"
                            )
                
                if not handled:
                    self.logger.info(
                        f"[HTTP检测] 消息未被自动处理，触发人工回复: uid={uid}"
                    )
                    await self._trigger_manual_for_unread(
                        shop_id, user_id, uid, nickname, shop_name or f"店铺{shop_id}", unread_msg
                    )
            except Exception as msg_err:
                self.logger.error(f"[HTTP检测] 处理uid={uid}消息异常: {msg_err}")

    async def _trigger_manual_for_unread(self, shop_id: str, user_id: str, from_uid: str,
                                           nickname: str, shop_name: str, content: str):
        """为未处理未读消息触发人工回复"""
        try:
            from Channel.pinduoduo.utils.API.send_message import SendMessage
            import random
            variations = [
                "亲亲，请稍等~",
                "亲亲，请稍等哦~",
                "亲亲，正在查询中~",
            ]
            sender = SendMessage(shop_id, user_id)
            sender.send_text(from_uid, random.choice(variations))
        except Exception:
            pass

        try:
            trigger_reason = f"店铺【{shop_name}】启动检测-系统无法自动回复"
            trigger_content = (
                f"启动时未读消息: {content[:200]}, "
                f"消费者: {nickname}({from_uid})"
            )
            db_manager.create_manual_reply_session(
                shop_id=shop_id,
                user_id=user_id,
                from_uid=from_uid,
                shop_name=shop_name,
                trigger_reason=trigger_reason,
                trigger_content=trigger_content,
            )
            self.logger.info(f"[启动检测] 已创建人工回复会话: shop={shop_name}, uid={from_uid}")
        except Exception as db_err:
            self.logger.error(f"[启动检测] 创建人工回复会话失败: {db_err}")

    def stop(self):
        """停止后端引擎"""
        try:
            if self.channel:
                self.channel.request_stop()

            if hasattr(self, 'loop') and self.loop:
                if self.loop.is_running():
                    for task in asyncio.all_tasks(self.loop):
                        if not task.done():
                            task.cancel()
                    self.loop.call_soon_threadsafe(self.loop.stop)
                    import time
                    deadline = time.time() + 3.0
                    while self.loop.is_running() and time.time() < deadline:
                        time.sleep(0.1)

            if hasattr(self, 'loop') and self.loop and not self.loop.is_closed():
                try:
                    self.loop.close()
                except Exception:
                    pass

        except Exception as e:
            self.logger.error(f"停止自动回复线程失败: {e}")
        
    def is_running(self) -> bool:
        """检查线程是否在运行"""
        return self.isRunning()


auto_reply_manager = AutoReplyManager()


class SetStatusThread(QThread):
    """设置账号状态的线程"""
    
    status_set_success = Signal(dict, int)
    status_set_failed = Signal(dict, str)
    
    def __init__(self, account_data: dict, target_status: int):
        super().__init__()
        self.account_data = account_data
        self.target_status = target_status
        self.logger = get_logger()
        
    def run(self):
        """在后台线程中执行状态更新"""
        try:
            cookies = self.account_data.get("cookies")
            if not cookies:
                self.logger.warning(f"账号 {self.account_data.get('username')} 缺少cookies，仅更新数据库状态")
                db_success = db_manager.update_account_status(
                    channel_name=self.account_data["channel_name"],
                    shop_id=self.account_data["shop_id"],
                    user_id=self.account_data["user_id"],
                    status=self.target_status
                )
                if db_success:
                    self.status_set_success.emit(self.account_data, self.target_status)
                else:
                    self.status_set_failed.emit(self.account_data, "数据库状态更新失败")
                return

            try:
                # ponytail: 已移除淘宝分支（Channel.taobao 模块从未存在）
                account_monitor = AccountMonitor(cookies)
                api_success = account_monitor.set_csstatus(self.target_status)
            except Exception as api_error:
                self.logger.warning(f"平台状态设置失败: {api_error}，仅更新数据库")
                api_success = False

            if not api_success:
                db_success = db_manager.update_account_status(
                    channel_name=self.account_data["channel_name"],
                    shop_id=self.account_data["shop_id"],
                    user_id=self.account_data["user_id"],
                    status=self.target_status
                )
                if db_success:
                    self.status_set_success.emit(self.account_data, self.target_status)
                else:
                    self.status_set_failed.emit(self.account_data, "数据库状态更新失败")
                return

            db_success = db_manager.update_account_status(
                channel_name=self.account_data["channel_name"],
                shop_id=self.account_data["shop_id"],
                user_id=self.account_data["user_id"],
                status=self.target_status
            )
            
            if db_success:
                self.status_set_success.emit(self.account_data, self.target_status)
            else:
                self.status_set_failed.emit(self.account_data, "数据库状态更新失败")
                
        except KeyError as e:
            self.logger.error(f"账号数据不完整: {e}")
            self.status_set_failed.emit(self.account_data, f"账号数据不完整: {str(e)}")
        except Exception as e:
            self.logger.error(f"设置状态失败: {e}")
            self.status_set_failed.emit(self.account_data, str(e))


class AutoReplyCard(CardWidget):
    """自动回复卡片组件"""
    
    online_clicked = Signal(dict)
    offline_clicked = Signal(dict)
    auto_reply_clicked = Signal(dict)
    
    def __init__(self, account_data: dict, parent=None):
        super().__init__(parent)
        self.account_data = account_data
        self.shop_id = account_data.get("shop_id", "")
        self.shop_name = account_data.get("shop_name", "")
        self.shop_logo = account_data.get("shop_logo")
        self.account_name = account_data.get("username", "")
        self.platform = account_data.get("channel_name", "")
        self.status = self.getStatusText(account_data.get("status", 0))
        self.auto_reply_status = False
        self.manual_reply_count = 0
        self.manual_reply_badge = None
        self.setupUI()
        self.connectSignals()
        self.loadLogo()
        
    def getStatusText(self, status_code: int) -> str:
        """将状态码转换为文本"""
        status_map = {
            0: "休息",
            1: "在线", 
            3: "离线",
            None: "未验证"
        }
        return status_map.get(status_code, "未知")
        
    def setupUI(self):
        """设置卡片UI"""
        self.setFixedHeight(120)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 15, 20, 15)
        layout.setSpacing(20)
        
        logo_widget = self.createLogoWidget()
        info_widget = self.createInfoWidget()
        self.action_widget = self.createActionWidget()
        
        layout.addWidget(logo_widget)
        layout.addWidget(info_widget, 1)
        layout.addWidget(self.action_widget, 0)
    
    def createLogoWidget(self):
        """创建Logo显示区域"""
        self.logo_label = QLabel()
        self.logo_label.setFixedSize(65, 65)
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_label.setStyleSheet(f"border-radius: 30px; border: 1px solid {DesignColors.CARD_BORDER}; background-color: {DesignColors.CARD_BG};")
        self.logo_label.setText("加载中...")
        return self.logo_label
        
    def createInfoWidget(self):
        """创建信息显示区域"""
        info_widget = QWidget()
        info_layout = QVBoxLayout(info_widget)
        info_layout.setSpacing(8)
        info_layout.setContentsMargins(0, 0, 0, 0)

        first_row = QWidget()
        first_row_layout = QHBoxLayout(first_row)
        first_row_layout.setContentsMargins(0, 0, 0, 0)
        first_row_layout.setSpacing(10)
        
        shop_name_label = StrongBodyLabel(self.shop_name)
        shop_name_label.setFont(DesignFonts.subtitle())
        shop_name_label.setStyleSheet(f"color: {DesignColors.TEXT_PRIMARY};")
        
        platform_badge = InfoBadge.info(self.platform, self)
        platform_badge.setFont(QFont("Microsoft YaHei", 9))

        self.manual_reply_badge = InfoBadge.error("", self)
        self.manual_reply_badge.setFont(QFont("Microsoft YaHei", 9))
        self.manual_reply_badge.setVisible(False)
        
        self.clear_manual_btn = TransparentPushButton("✕")
        self.clear_manual_btn.setFixedSize(24, 24)
        self.clear_manual_btn.setToolTip("清除该店铺的人工回复标记")
        self.clear_manual_btn.setStyleSheet(f"""
            TransparentPushButton {{
                color: {DesignColors.ERROR};
                font-size: 12px;
                font-weight: bold;
                border: none;
                background: transparent;
            }}
            TransparentPushButton:hover {{
                color: {DesignColors.TEXT_PRIMARY};
                background: {DesignColors.ERROR};
                border-radius: 12px;
            }}
        """)
        self.clear_manual_btn.setVisible(False)

        first_row_layout.addWidget(shop_name_label)
        first_row_layout.addWidget(platform_badge)
        first_row_layout.addStretch()
        first_row_layout.addWidget(self.manual_reply_badge)
        first_row_layout.addWidget(self.clear_manual_btn)
        
        second_row = self.createInfoRow("店铺ID:", self.shop_id)
        third_row = self.createInfoRow("账号:", self.account_name)
        
        info_layout.addWidget(first_row)
        info_layout.addWidget(second_row)
        info_layout.addWidget(third_row)
        info_layout.addStretch()
        
        return info_widget
    
    def createInfoRow(self, label_text: str, value_text: str):
        """创建信息行"""
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(8)
        
        label = CaptionLabel(label_text)
        label.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; font-weight: 500;")
        label.setFixedWidth(60)
        
        value = BodyLabel(value_text)
        value.setStyleSheet(f"color: {DesignColors.TEXT_PRIMARY};")
        
        row_layout.addWidget(label)
        row_layout.addWidget(value)
        row_layout.addStretch()
        
        return row_widget
    
    def createActionWidget(self):
        """创建操作区域"""
        action_widget = QWidget()
        action_layout = QVBoxLayout(action_widget)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(10)
        action_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        status_badge = self.createStatusBadge()
        
        buttons_widget = QWidget()
        buttons_layout = QHBoxLayout(buttons_widget)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        buttons_layout.setSpacing(8)
        
        self.online_btn = PushButton("上线")
        self.online_btn.setIcon(DesignIcons.PLAY)
        self.online_btn.setFixedSize(100, 32)
        
        self.offline_btn = PushButton("离线")
        self.offline_btn.setIcon(DesignIcons.PAUSE)
        self.offline_btn.setFixedSize(100, 32)
       
        self.auto_reply_btn = PrimaryPushButton("开始回复")
        self.auto_reply_btn.setIcon(DesignIcons.SKILL)
        self.auto_reply_btn.setFixedSize(110, 32)

        buttons_layout.addWidget(self.online_btn)
        buttons_layout.addWidget(self.offline_btn)
        buttons_layout.addWidget(self.auto_reply_btn)
        
        action_layout.addWidget(status_badge, 0, Qt.AlignmentFlag.AlignRight)
        action_layout.addWidget(buttons_widget)
        action_layout.addStretch()
        
        return action_widget
    
    def createStatusBadge(self):
        """创建状态标签"""
        if self.status == "在线":
            status_badge = InfoBadge.success("● 在线", self)
        elif self.status == "离线":
            status_badge = InfoBadge.error("● 离线", self)
        elif self.status == "未验证":
            status_badge = InfoBadge.warning("● 未验证", self)
        elif self.status == "休息":
            status_badge = InfoBadge.info("● 休息", self)
        else:
            status_badge = InfoBadge.info(f"● {self.status}", self)
        
        status_badge.setFont(QFont("Microsoft YaHei", 9, QFont.Weight.Bold))
        return status_badge
    
    def connectSignals(self):
        """连接信号"""
        self.online_btn.clicked.connect(lambda: self.online_clicked.emit(self.account_data))
        self.offline_btn.clicked.connect(lambda: self.offline_clicked.emit(self.account_data))
        self.auto_reply_btn.clicked.connect(lambda: self.auto_reply_clicked.emit(self.account_data))
        self.clear_manual_btn.clicked.connect(self.onClearManualReply)
    
    def setButtonsEnabled(self, enabled: bool):
        """设置按钮是否可用"""
        self.online_btn.setEnabled(enabled)
        self.offline_btn.setEnabled(enabled)
        
    def setButtonLoading(self, button_type: str, loading: bool):
        """设置按钮加载状态"""
        if button_type == "online":
            if loading:
                self.online_btn.setText("设置中...")
                self.online_btn.setEnabled(False)
            else:
                self.online_btn.setText("上线")
                self.online_btn.setEnabled(True)
        elif button_type == "offline":
            if loading:
                self.offline_btn.setText("设置中...")
                self.offline_btn.setEnabled(False)
            else:
                self.offline_btn.setText("离线")
                self.offline_btn.setEnabled(True)
    
    def setAutoReplyStatus(self, is_running: bool):
        """设置自动回复状态"""
        self.auto_reply_status = is_running
        if is_running:
            self.auto_reply_btn.setText("停止回复")
            self.auto_reply_btn.setIcon(DesignIcons.CLOSE)
        else:
            self.auto_reply_btn.setText("开始回复")
            self.auto_reply_btn.setIcon(DesignIcons.SKILL)
    
    def updateStatus(self, new_status: int):
        """更新账号状态"""
        self.account_data["status"] = new_status
        self.status = self.getStatusText(new_status)
        
        old_badge = self.action_widget.layout().itemAt(0).widget()
        if old_badge:
            old_badge.deleteLater()
            
        new_badge = self.createStatusBadge()
        self.action_widget.layout().insertWidget(0, new_badge, 0, Qt.AlignmentFlag.AlignRight)

    def loadLogo(self):
        """异步加载Logo"""
        if self.shop_logo:
            def _start():
                self.logo_loader_thread = LogoLoaderThread(self.shop_logo)
                self.logo_loader_thread.logo_loaded.connect(self.setLogo)
                self.logo_loader_thread.start()
            QTimer.singleShot(200, _start)
        else:
            self.logo_label.setText("无Logo")

    def setLogo(self, pixmap: QPixmap):
        """设置Logo"""
        if not pixmap.isNull():
            self.logo_label.setPixmap(pixmap)
        else:
            self.logo_label.setText("加载失败")

    def updateManualReplyCount(self, count: int):
        """更新人工回复待处理数量"""
        self.manual_reply_count = count
        if hasattr(self, 'manual_reply_badge') and self.manual_reply_badge:
            if count > 0:
                self.manual_reply_badge.setText(f"⚠️ 人工待处理:{count}")
                self.manual_reply_badge.setVisible(True)
                if hasattr(self, 'clear_manual_btn') and self.clear_manual_btn:
                    self.clear_manual_btn.setVisible(True)
            else:
                self.manual_reply_badge.setVisible(False)
                if hasattr(self, 'clear_manual_btn') and self.clear_manual_btn:
                    self.clear_manual_btn.setVisible(False)

    def onClearManualReply(self):
        """清除该店铺的人工回复标记"""
        try:
            from database.db_manager import db_manager
            db_manager.complete_manual_reply_sessions(shop_id=self.shop_id, status=2)
            self.updateManualReplyCount(0)
            from utils.logger_loguru import get_logger
            get_logger("AutoReplyCard").info(f"已清除店铺 {self.shop_name}({self.shop_id}) 的人工回复标记")
        except Exception as e:
            from utils.logger_loguru import get_logger
            get_logger("AutoReplyCard").error(f"清除人工回复标记失败: {e}")


class AutoReplyUI(QFrame):
    """自动回复主界面"""
    
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.logger = get_logger()
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.accounts_data = []
        self._loaded_once = False
        self.setupUI()
        QTimer.singleShot(300, self._maybeLoadOnShow)

        self.stats_timer = QTimer()
        self.stats_timer.timeout.connect(self.updateStats)
        self.stats_timer.start(5000)

        self.sync_timer = QTimer()
        self.sync_timer.timeout.connect(self._sync_auto_reply_status)
        self.sync_timer.start(10000)

    def closeEvent(self, event):
        """窗口关闭时清理定时器"""
        try:
            if hasattr(self, 'stats_timer'):
                self.stats_timer.stop()
            if hasattr(self, 'sync_timer'):
                self.sync_timer.stop()
            event.accept()
        except Exception as e:
            self.logger.error(f"清理定时器失败: {e}")
            event.accept()
    
    def showEvent(self, event):
        super().showEvent(event)
        self._maybeLoadOnShow()
    
    def _maybeLoadOnShow(self):
        if not self._loaded_once and self.isVisible():
            self._loaded_once = True
            self.loadAccountsFromDB()

    def setupUI(self):
        """设置主界面UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(25)
        
        header_widget = self.createHeaderWidget()
        content_widget = self.createContentWidget()
        
        self.refresh_btn.clicked.connect(self.reloadAccounts)
        self.start_all_btn.clicked.connect(self.onStartAllAutoReply)
        self.stop_all_btn.clicked.connect(self.stopAllAutoReply)
        
        main_layout.addWidget(header_widget)
        main_layout.addWidget(content_widget, 1)
        
        self.setObjectName("自动回复")
    
    def createHeaderWidget(self):
        """创建头部区域"""
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(20)
        
        title_label = SubtitleLabel("自动回复管理")
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")
        self.stats_label = CaptionLabel("共 0 个账号")
        self.running_stats_label = CaptionLabel("运行中: 0 个")
        self.running_stats_label.setStyleSheet(f"color: {DesignColors.SUCCESS}; font-weight: bold;")
        
        self.manual_reply_hint_label = CaptionLabel("人工回复待处理: 0 个")
        self.manual_reply_hint_label.setStyleSheet(f"color: {DesignColors.ERROR}; font-weight: bold;")
        self.manual_reply_hint_label.setVisible(False)
        
        self.clear_manual_btn = PushButton("清除标记")
        self.clear_manual_btn.setIcon(DesignIcons.DELETE)
        self.clear_manual_btn.setFixedHeight(32)
        self.clear_manual_btn.setMinimumWidth(110)
        self.clear_manual_btn.clicked.connect(self.clear_all_manual_reply_sessions)
        self.clear_manual_btn.setVisible(False)
        
        title_area = QWidget()
        title_layout = QVBoxLayout(title_area)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(5)
        title_layout.addWidget(title_label)
        title_layout.addWidget(self.stats_label)
        title_layout.addWidget(self.running_stats_label)
        
        # 设置标题区域背景为透明
        title_area.setStyleSheet(f"background: transparent;")
        
        self.manual_row = QWidget()
        manual_row_layout = QHBoxLayout(self.manual_row)
        manual_row_layout.setContentsMargins(0, 0, 0, 0)
        manual_row_layout.setSpacing(10)
        manual_row_layout.addWidget(self.manual_reply_hint_label)
        manual_row_layout.addWidget(self.clear_manual_btn)
        manual_row_layout.addStretch()
        title_layout.addWidget(self.manual_row)
        
        self.refresh_btn = PushButton("刷新")
        self.refresh_btn.setIcon(DesignIcons.REFRESH)
        self.refresh_btn.setFixedSize(80, 40)

        self.start_all_btn = PrimaryPushButton("开始所有")
        self.start_all_btn.setIcon(DesignIcons.PLAY)
        self.start_all_btn.setFixedSize(120, 40)
        
        self.stop_all_btn = PushButton("停止所有")
        self.stop_all_btn.setIcon(DesignIcons.STOP)
        self.stop_all_btn.setFixedSize(120, 40)
        
        buttons_widget = QWidget()
        buttons_layout = QHBoxLayout(buttons_widget)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        buttons_layout.setSpacing(10)
        buttons_layout.addWidget(self.refresh_btn)
        buttons_layout.addWidget(self.start_all_btn)
        buttons_layout.addWidget(self.stop_all_btn)
        
        header_layout.addWidget(title_area)
        header_layout.addStretch()
        header_layout.addWidget(buttons_widget)
        
        return header_widget
    
    def createContentWidget(self):
        """创建内容区域"""
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.scroll_area = ScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setStyleSheet("""
            ScrollArea {
                border: none;
                background-color: transparent;
            }
        """)
        
        self.accounts_container = QWidget()
        self.accounts_layout = QVBoxLayout(self.accounts_container)
        self.accounts_layout.setSpacing(15)
        self.accounts_layout.setContentsMargins(20, 20, 20, 20)
        self.accounts_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self.accounts_container.setStyleSheet("""
            QWidget {
                background-color: transparent;
                border: none;
            }
        """)
        
        self.scroll_area.setWidget(self.accounts_container)
        content_layout.addWidget(self.scroll_area)
        
        return content_widget
    
    def loadAccountsFromDB(self):
        """从数据库加载账号数据"""
        try:
            self.accounts_data.clear()
            
            channels = db_manager.get_all_channels()
            
            for channel in channels:
                channel_name = channel["channel_name"]
                
                shops = db_manager.get_shops_by_channel(channel_name)
                
                for shop in shops:
                    shop_id = shop["shop_id"]
                    
                    accounts = db_manager.get_accounts_by_shop(channel_name, shop_id)
                    
                    for account in accounts:
                        account_data = {
                            "channel_name": channel_name,
                            "shop_id": shop_id,
                            "shop_name": shop["shop_name"],
                            "shop_logo": shop.get("shop_logo"),
                            "username": account["username"],
                            "password": account["password"],
                            "status": account["status"],
                            "user_id": account["user_id"],
                            "cookies": account["cookies"]
                        }
                        self.accounts_data.append(account_data)
                        
            self.refreshAccountList()
            
        except Exception as e:
            self.logger.error(f"加载账号数据失败: {e}")
    
    def refreshAccountList(self):
        """刷新账号列表"""
        self.clearAccountList()

        for account_data in self.accounts_data:
            account_card = AutoReplyCard(account_data)

            account_card.online_clicked.connect(self.onAccountOnline)
            account_card.offline_clicked.connect(self.onAccountOffline)
            account_card.auto_reply_clicked.connect(self.onAutoReplyToggle)

            account_key = f"{account_data['channel_name']}_{account_data['shop_id']}_{account_data['username']}"
            is_running = auto_reply_manager.is_running(account_data)

            self.logger.debug(f"账号 {account_data['username']} 状态检查: key={account_key}, running={is_running}")

            account_card.setAutoReplyStatus(is_running)

            self.accounts_layout.addWidget(account_card)

        self.accounts_layout.addStretch()

        self.updateStats()

        QTimer.singleShot(2000, self._sync_auto_reply_status)
    
    def clearAccountList(self):
        """清空账号列表"""
        while self.accounts_layout.count():
            child = self.accounts_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
    
    def updateStats(self):
        """更新统计信息"""
        count = len(self.accounts_data)
        running_count = auto_reply_manager.get_running_count()
        self.stats_label.setText(f"共 {count} 个账号")
        self.running_stats_label.setText(f"运行中: {running_count} 个")
        
        try:
            pending_manual_count = len(db_manager.get_pending_manual_reply_sessions())
            if pending_manual_count > 0:
                self.manual_reply_hint_label.setText(f"⚠️ 人工回复待处理: {pending_manual_count} 个")
                self.manual_reply_hint_label.setVisible(True)
                self.clear_manual_btn.setVisible(True)
                if hasattr(self, 'manual_row'):
                    self.manual_row.setVisible(True)
            else:
                if hasattr(self, 'manual_row'):
                    self.manual_row.setVisible(False)
        except Exception as e:
            self.logger.error(f"获取人工回复待处理数量失败: {e}")
        
        self.updateCardManualReplyCounts()
    
    def updateCardManualReplyCounts(self):
        """更新每个店铺卡片的人工回复待处理数量"""
        try:
            for i in range(self.accounts_layout.count()):
                item = self.accounts_layout.itemAt(i)
                if item and item.widget():
                    card = item.widget()
                    if hasattr(card, 'shop_id') and hasattr(card, 'updateManualReplyCount'):
                        pending_count = len(db_manager.get_pending_manual_reply_sessions(shop_id=card.shop_id))
                        card.updateManualReplyCount(pending_count)
        except Exception as e:
            self.logger.error(f"更新卡片人工回复数量失败: {e}")
    
    def clear_all_manual_reply_sessions(self):
        """清除所有人工回复标记"""
        try:
            sessions = db_manager.get_pending_manual_reply_sessions()
            cleared_count = 0
            for session in sessions:
                success = db_manager.complete_manual_reply(session.get('id'))
                if success:
                    cleared_count += 1
            
            self.updateStats()
            QMessageBox.information(self, "成功", f"已清除 {cleared_count} 个人工回复标记，自动回复已恢复")
            self.logger.info(f"手动清除人工回复标记: {cleared_count} 个")
        except Exception as e:
            self.logger.error(f"清除人工回复标记失败: {e}")
            QMessageBox.critical(self, "错误", f"清除失败: {str(e)}")

    def _sync_auto_reply_status(self):
        """同步自动回复状态"""
        try:
            updated_count = 0

            for i in range(self.accounts_layout.count() - 1):
                widget = self.accounts_layout.itemAt(i).widget()
                if isinstance(widget, AutoReplyCard):
                    is_running = auto_reply_manager.is_running(widget.account_data)
                    current_status = widget.auto_reply_status

                    if is_running != current_status:
                        if current_status and not is_running:
                            account_key = f"{widget.account_data['channel_name']}_{widget.account_data['shop_id']}_{widget.account_data['username']}"
                            if account_key in auto_reply_manager.running_accounts:
                                thread = auto_reply_manager.running_accounts[account_key]
                                if hasattr(thread, 'isRunning') and thread.isRunning():
                                    continue

                        self.logger.info(f"同步状态: {widget.account_data['username']} 从 {current_status} 更新为 {is_running}")
                        widget.setAutoReplyStatus(is_running)
                        updated_count += 1

            if updated_count > 0:
                self.logger.info(f"状态同步完成，更新了 {updated_count} 个账号的状态")
                self.updateStats()

        except Exception as e:
            self.logger.error(f"同步自动回复状态失败: {str(e)}")
    
    def reloadAccounts(self):
        """重新加载账号"""
        self.loadAccountsFromDB()
    
    def start_all_auto_reply_silent(self):
        """静默启动所有符合条件的账号的自动回复（无弹窗，用于启动时自动开启）"""
        try:
            eligible_accounts = [
                acc_data for acc_data in self.accounts_data
                if acc_data.get("status") == 1 and not auto_reply_manager.is_running(acc_data)
            ]

            if not eligible_accounts:
                self.logger.info("静默启动: 没有符合条件的账号可以启动自动回复")
                return 0

            started_count = 0
            for account_data in eligible_accounts:
                success = auto_reply_manager.start_auto_reply(account_data)
                if success:
                    started_count += 1
                    self._connect_auto_reply_signals(account_data)

            self._update_all_cards_auto_reply_status()
            self.updateStats()
            self.logger.info(f"静默启动完成: 成功启动 {started_count}/{len(eligible_accounts)} 个账号")
            return started_count

        except Exception as e:
            self.logger.error(f"静默启动自动回复失败: {str(e)}")
            return 0

    def onStartAllAutoReply(self):
        """开始所有符合条件的账号的自动回复"""
        try:
            eligible_accounts = [
                acc_data for acc_data in self.accounts_data
                if acc_data.get("status") == 1 and not auto_reply_manager.is_running(acc_data)
            ]

            if not eligible_accounts:
                QMessageBox.information(self, "提示", "没有符合条件的账号可以启动自动回复。\n\n(需要账号状态为'在线'且当前未在回复中)")
                return

            reply = QMessageBox.question(
                self,
                "确认开始",
                f"找到 {len(eligible_accounts)} 个可启动的账号。确定要全部开始自动回复吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )

            if reply == QMessageBox.StandardButton.No:
                return

            started_count = 0
            for account_data in eligible_accounts:
                success = auto_reply_manager.start_auto_reply(account_data)
                if success:
                    started_count += 1
                    self._connect_auto_reply_signals(account_data)

            self._update_all_cards_auto_reply_status()
            self.updateStats()

            QMessageBox.information(self, "操作完成", f"已成功为 {started_count} / {len(eligible_accounts)} 个账号启动自动回复。")

        except Exception as e:
            self.logger.error(f"开始所有自动回复失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"开始所有自动回复失败：{str(e)}")

    def stopAllAutoReply(self):
        """停止所有自动回复"""
        try:
            running_count = auto_reply_manager.get_running_count()
            
            if running_count == 0:
                QMessageBox.information(self, "提示", "当前没有正在运行的自动回复")
                return
            
            reply = QMessageBox.question(
                self, 
                "确认停止", 
                f"确定要停止所有 {running_count} 个正在运行的自动回复吗？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                auto_reply_manager.stop_all()
                
                self._update_all_cards_auto_reply_status()
                
                self.updateStats()
                
                QMessageBox.information(self, "成功", "已停止所有自动回复")
                
        except Exception as e:
            self.logger.error(f"停止所有自动回复失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"停止所有自动回复失败：{str(e)}")
    
    def _update_all_cards_auto_reply_status(self):
        """更新所有卡片的自动回复状态"""
        try:
            for i in range(self.accounts_layout.count() - 1):
                widget = self.accounts_layout.itemAt(i).widget()
                if isinstance(widget, AutoReplyCard):
                    is_running = auto_reply_manager.is_running(widget.account_data)
                    widget.setAutoReplyStatus(is_running)
                    
        except Exception as e:
            self.logger.error(f"更新卡片状态失败: {str(e)}")
    
    def onAccountOnline(self, account_data: dict):
        """账号上线回调"""
        try:
            account_card = self.findAccountCard(account_data)
            if account_card:
                account_card.setButtonLoading("online", True)
            
            self.status_thread = SetStatusThread(account_data, 1)
            
            self.status_thread.status_set_success.connect(self.onStatusSetSuccess)
            self.status_thread.status_set_failed.connect(self.onStatusSetFailed)
            
            self.status_thread.start()
            
        except Exception as e:
            self.logger.error(f"启动上线操作失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"启动上线操作失败：{str(e)}")
    
    def onAccountOffline(self, account_data: dict):
        """账号离线回调"""
        try:
            account_card = self.findAccountCard(account_data)
            if account_card:
                account_card.setButtonLoading("offline", True)
            
            self.status_thread = SetStatusThread(account_data, 3)
            
            self.status_thread.status_set_success.connect(self.onStatusSetSuccess)
            self.status_thread.status_set_failed.connect(self.onStatusSetFailed)
            
            self.status_thread.start()
            
        except Exception as e:
            self.logger.error(f"启动离线操作失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"启动离线操作失败：{str(e)}")
    
    def findAccountCard(self, account_data: dict):
        """查找对应的账号卡片"""
        for i in range(self.accounts_layout.count() - 1):
            widget = self.accounts_layout.itemAt(i).widget()
            if isinstance(widget, AutoReplyCard) and widget.account_data == account_data:
                return widget
        return None
    
    def onStatusSetSuccess(self, account_data: dict, new_status: int):
        """状态设置成功回调"""
        try:
            account_card = self.findAccountCard(account_data)
            if account_card:
                account_card.setButtonLoading("online", False)
                account_card.setButtonLoading("offline", False)
            
            self.updateCardStatus(account_data, new_status)
            
            status_text = "在线" if new_status == 1 else "离线"
            self.logger.info(f"账号 '{account_data['username']}' 已成功设置为{status_text}状态")
            
        except Exception as e:
            self.logger.error(f"处理状态设置成功回调失败: {str(e)}")
    
    def onStatusSetFailed(self, account_data: dict, error_message: str):
        """状态设置失败回调"""
        try:
            account_card = self.findAccountCard(account_data)
            if account_card:
                account_card.setButtonLoading("online", False)
                account_card.setButtonLoading("offline", False)
            
            self.logger.error(f"设置账号 '{account_data['username']}' 状态失败：{error_message}")
            QMessageBox.warning(self, "失败", f"设置账号 '{account_data['username']}' 状态失败：{error_message}")
            
        except Exception as e:
            self.logger.error(f"处理状态设置失败回调失败: {str(e)}")
    
    def onAutoReplyToggle(self, account_data: dict):
        """自动回复开关回调"""
        try:
            account_card = self.findAccountCard(account_data)
            if not account_card:
                self.logger.error("找不到对应的账号卡片")
                return
            
            current_status = auto_reply_manager.is_running(account_data)
            
            if current_status:
                self._stop_auto_reply(account_data, account_card)
            else:
                self._start_auto_reply(account_data, account_card)
                
        except Exception as e:
            self.logger.error(f"自动回复开关操作失败: {str(e)}")
            QMessageBox.critical(self, "错误", f"自动回复操作失败：{str(e)}")
    
    def _start_auto_reply(self, account_data: dict, account_card):
        """启动自动回复"""
        try:
            if account_data.get("status") != 1:
                QMessageBox.warning(self, "提示", "账号必须先上线才能开始自动回复！")
                return
            
            account_card.auto_reply_btn.setText("启动中...")
            account_card.auto_reply_btn.setEnabled(False)
            
            success = auto_reply_manager.start_auto_reply(account_data)
            
            if success:
                account_card.setAutoReplyStatus(True)
                self.logger.info(f"账号 '{account_data['username']}' 自动回复启动成功")
                
                self._connect_auto_reply_signals(account_data)
                
            else:
                account_card.auto_reply_btn.setText("开始回复")
                account_card.auto_reply_btn.setEnabled(True)
                QMessageBox.warning(self, "失败", f"启动账号 '{account_data['username']}' 自动回复失败！")
                
        except Exception as e:
            self.logger.error(f"启动自动回复失败: {str(e)}")
            account_card.auto_reply_btn.setText("开始回复")
            account_card.auto_reply_btn.setEnabled(True)
            QMessageBox.critical(self, "错误", f"启动自动回复失败：{str(e)}")
    
    def _stop_auto_reply(self, account_data: dict, account_card):
        """停止自动回复"""
        try:
            account_card.auto_reply_btn.setText("停止中...")
            account_card.auto_reply_btn.setEnabled(False)
            
            success = auto_reply_manager.stop_auto_reply(account_data)
            
            account_card.setAutoReplyStatus(False)
            
            if success:
                self.logger.info(f"账号 '{account_data['username']}' 自动回复停止成功")
            else:
                self.logger.warning(f"账号 '{account_data['username']}' 自动回复停止可能未完全成功，但已从管理器中移除")
            
            self.updateStats()
                
        except Exception as e:
            self.logger.error(f"停止自动回复失败: {str(e)}")
            account_card.setAutoReplyStatus(False)
            QMessageBox.critical(self, "错误", f"停止自动回复失败：{str(e)}")
            self.updateStats()
    
    def _connect_auto_reply_signals(self, account_data: dict):
        """连接自动回复相关信号"""
        try:
            account_key = f"{account_data['channel_name']}_{account_data['shop_id']}_{account_data['username']}"
            
            if account_key in auto_reply_manager.running_accounts:
                thread = auto_reply_manager.running_accounts[account_key]
                
                thread.connection_success.connect(
                    lambda: self._on_auto_reply_success(account_data)
                )
                thread.connection_failed.connect(
                    lambda error: self._on_auto_reply_failed(account_data, error)
                )
                
        except Exception as e:
            self.logger.error(f"连接自动回复信号失败: {str(e)}")
    
    def _on_auto_reply_success(self, account_data: dict):
        """自动回复连接成功回调"""
        try:
            account_card = self.findAccountCard(account_data)
            if account_card:
                account_card.auto_reply_btn.setText("停止回复")
                account_card.auto_reply_btn.setEnabled(True)
                
            self.logger.info(f"账号 '{account_data['username']}' 自动回复连接成功")
            
            self.updateStats()
            
        except Exception as e:
            self.logger.error(f"处理自动回复成功回调失败: {str(e)}")
    
    def _on_auto_reply_failed(self, account_data: dict, error: str):
        """自动回复连接失败回调"""
        try:
            account_card = self.findAccountCard(account_data)
            if account_card:
                account_card.setAutoReplyStatus(False)
                account_card.auto_reply_btn.setText("开始回复")
                account_card.auto_reply_btn.setEnabled(True)
            
            self.logger.error(f"账号 '{account_data['username']}' 自动回复连接失败: {error}")
            QMessageBox.warning(self, "连接失败", f"账号 '{account_data['username']}' 自动回复连接失败：{error}")
            
            self.updateStats()
            
        except Exception as e:
            self.logger.error(f"处理自动回复失败回调失败: {str(e)}")
    
    def updateCardStatus(self, account_data: dict, new_status: int):
        """更新卡片状态"""
        for i in range(self.accounts_layout.count() - 1):
            widget = self.accounts_layout.itemAt(i).widget()
            if isinstance(widget, AutoReplyCard) and widget.account_data == account_data:
                widget.updateStatus(new_status)
                break