"""
简化的消息消费者实现
移除复杂的用户隔离机制，保持核心功能
"""

import asyncio
from typing import List, Dict, Any
from utils.logger_loguru import get_logger
from bridge.context import Context
from .queue import queue_manager
from .handlers import MessageHandler
from ..models.queue_models import MessageWrapper
from config import get_config


logger = get_logger(__name__)


class MessageConsumer:
    """消息消费者 - 简化版"""

    def __init__(self, queue_name: str, max_concurrent: int = 10):
        self.queue_name = queue_name
        self.max_concurrent = max_concurrent
        self.handlers: List[MessageHandler] = []
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.running = False
        self.consumer_task = None
        self.logger = get_logger(f"Consumer.{queue_name}")

    def add_handler(self, handler: MessageHandler):
        """添加处理器"""
        self.handlers.append(handler)
        self.logger.debug(f"Added handler: {handler.__class__.__name__}")

    def is_running(self) -> bool:
        """检查消费者是否正在运行"""
        return self.running

    async def start(self):
        """启动消费者"""
        if self.running:
            self.logger.warning(f"Consumer {self.queue_name} is already running")
            return

        self.running = True
        self.consumer_task = asyncio.create_task(self._consume_loop())
        self.logger.info(f"Consumer {self.queue_name} started")

    async def _consume_loop(self):
        """消费循环"""
        queue = queue_manager.get_or_create_queue(self.queue_name)

        try:
            while self.running:
                try:
                    wrapper = await queue.get(timeout=1.0)
                    if wrapper:
                        # 使用信号量控制并发数
                        asyncio.create_task(self._process_message(wrapper))
                except Exception as e:
                    self.logger.error(f"Consumer error: {e}")
                    await asyncio.sleep(0.1)
        finally:
            self.logger.info(f"Consumer {self.queue_name} stopped")

    async def stop(self):
        """停止消费者"""
        self.running = False

        # 取消消费任务
        if hasattr(self, 'consumer_task'):
            self.consumer_task.cancel()
            try:
                await self.consumer_task
            except asyncio.CancelledError:
                pass

        # 等待所有正在处理的任务完成
        await self.semaphore.acquire()
        self.semaphore.release()

    async def _process_message(self, wrapper: MessageWrapper):
        """处理单个消息"""
        async with self.semaphore:
            try:
                # 恢复trace上下文
                try:
                    from core.tracing.middleware import restore_trace_from_wrapper
                    restore_trace_from_wrapper(wrapper)
                except Exception:
                    pass

                features = get_config("features", {})
                if not isinstance(features, dict):
                    features = {}
                if not features.get("autoreply", True):
                    self.logger.debug(f"autoreply开关关闭，跳过消息处理: {wrapper.message_id}")
                    return

                # 追踪消息处理
                try:
                    from core.tracing.span import create_span
                    async with create_span("MessageConsumer", "process_message") as span:
                        span.set_params({
                            "message_id": wrapper.message_id,
                            "queue_name": self.queue_name,
                        })
                        processed = await self._handle_message_chain(wrapper)
                        span.set_result({"processed": processed})
                except Exception:
                    processed = await self._handle_message_chain(wrapper)

                if not processed:
                    self.logger.warning(f"Message {wrapper.message_id} not processed by any handler")

            except Exception as e:
                self.logger.error(f"Failed to process message {wrapper.message_id}: {e}")

    async def _handle_message_chain(self, wrapper: MessageWrapper) -> bool:
        """处理消息处理器链（提取为独立方法，便于追踪）"""
        processed = False
        metadata = wrapper.to_metadata()
        # 追加渠道上下文到metadata，供发送使用
        try:
            kwargs = getattr(wrapper.context, 'kwargs', None)
            if kwargs:
                metadata['shop_id'] = getattr(kwargs, 'shop_id', None)
                metadata['user_id'] = getattr(kwargs, 'user_id', None)
                metadata['from_uid'] = getattr(kwargs, 'from_uid', None)
        except Exception:
            pass
        # 保留用于日志的用户键
        metadata['user_key'] = self._extract_user_id(wrapper.context)

        for handler in self.handlers:
            try:
                if handler.can_handle(wrapper.context):
                    success = await handler.handle(wrapper.context, metadata)
                    if success:
                        processed = True
                        self.logger.debug(f"Message {wrapper.message_id} handled by {handler.__class__.__name__}")
                        break
            except Exception as e:
                self.logger.error(f"Handler {handler.__class__.__name__} error: {e}")
                # 尝试下一个处理器
                continue

        return processed

    def _extract_user_id(self, context: Context) -> str:
        """提取用户ID"""
        try:
            from_uid = context.kwargs.from_uid if hasattr(context, 'kwargs') else None
            channel = context.channel_type

            # 处理可能的None值
            if from_uid is None:
                from_uid = "unknown"
            if channel is None:
                channel = "unknown"

            # 处理channel可能是字符串或枚举对象的情况
            if hasattr(channel, 'value'):
                channel_str = str(channel.value)
            else:
                channel_str = str(channel)

            return f"{channel_str}_{from_uid}"
        except Exception as e:
            self.logger.error(f"Failed to extract user ID: {e}")
            return "unknown_unknown"


class MessageConsumerManager:
    """消息消费者管理器"""

    def __init__(self):
        self._consumers: Dict[str, MessageConsumer] = {}
        self.logger = get_logger("ConsumerManager")

    def create_consumer(self, queue_name: str, max_concurrent: int = 10) -> MessageConsumer:
        """创建消费者"""
        if queue_name in self._consumers:
            self.logger.warning(f"Consumer {queue_name} already exists")
            return self._consumers[queue_name]

        consumer = MessageConsumer(queue_name, max_concurrent)
        self._consumers[queue_name] = consumer
        self.logger.info(f"Created consumer: {queue_name}")
        return consumer

    def get_consumer(self, queue_name: str) -> MessageConsumer:
        """获取消费者"""
        return self._consumers.get(queue_name)

    async def start_consumer(self, queue_name: str):
        """启动消费者"""
        consumer = self.get_consumer(queue_name)
        if consumer:
            await consumer.start()
        else:
            self.logger.error(f"Consumer {queue_name} not found")

    async def stop_consumer(self, queue_name: str):
        """停止消费者"""
        consumer = self.get_consumer(queue_name)
        if consumer:
            await consumer.stop()
        else:
            self.logger.error(f"Consumer {queue_name} not found")

    def list_consumers(self) -> List[str]:
        """列出所有消费者"""
        return list(self._consumers.keys())

    async def stop_all(self):
        """停止所有消费者"""
        for consumer in self._consumers.values():
            await consumer.stop()
        self.logger.info("All consumers stopped")


# 全局消费者管理器实例
message_consumer_manager = MessageConsumerManager()
