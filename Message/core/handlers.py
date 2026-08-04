"""
简化的消息处理器基类
提取核心接口，移除复杂的实现
"""

from abc import ABC, abstractmethod
from typing import Dict, Any
from bridge.context import Context
from utils.logger_loguru import get_logger


class MessageHandler(ABC):
    """消息处理器基类"""

    def __init__(self):
        self.logger = get_logger(self.__class__.__name__)

    @abstractmethod
    def can_handle(self, context: Context) -> bool:
        """
        判断是否能处理该消息

        Args:
            context: Context格式的消息

        Returns:
            bool: 是否能处理
        """
        pass

    @abstractmethod
    async def handle(self, context: Context, metadata: Dict[str, Any]) -> bool:
        """
        处理消息

        Args:
            context: Context格式的消息
            metadata: 消息元数据

        Returns:
            bool: 是否处理成功
        """
        pass

    async def on_error(self, context: Context, error: Exception) -> None:
        """
        错误处理回调（可选重写）

        Args:
            context: 消息上下文
            error: 错误对象
        """
        self.logger.error(f"Handler {self.__class__.__name__} error: {error}")


class CatchAllHandler(MessageHandler):
    """兜底处理器 - 处理所有未被其他处理器处理的消息，触发人工回复"""

    MANUAL_TRIGGER_KEYWORDS = [
        "人工", "转人工", "人工客服", "客服", "人工服务",
        "转客服", "找客服", "叫客服", "联系客服", "接人工",
        "人工回复", "真人", "真人客服", "在线客服",
    ]

    def __init__(self):
        super().__init__()

    def can_handle(self, context: Context) -> bool:
        if context.type == ContextType.SYSTEM_HINT:
            return False
        return True

    async def handle(self, context: Context, metadata: Dict[str, Any]) -> bool:
        """处理未被其他处理器处理的消息，触发人工回复"""
        shop_id = str(context.kwargs.shop_id) if hasattr(context.kwargs, 'shop_id') and context.kwargs.shop_id else None
        user_id = str(context.kwargs.user_id) if hasattr(context.kwargs, 'user_id') and context.kwargs.user_id else None
        from_uid = str(context.kwargs.from_uid) if hasattr(context.kwargs, 'from_uid') and context.kwargs.from_uid else None
        content = context.content if context.content else ""

        self.logger.info(
            f"[兜底处理] 消息未被其他处理器处理: "
            f"shop_id={shop_id}, user_id={user_id}, from_uid={from_uid}, "
            f"content='{content[:50]}...'"
        )

        if not all([shop_id, user_id, from_uid]):
            self.logger.warning(f"[兜底处理] 缺少必要参数，无法触发人工回复")
            return True

        shop_name = ""
        try:
            from database.db_manager import db_manager
            shop_info = db_manager.get_shop("pinduoduo", shop_id)
            if shop_info:
                shop_name = shop_info.get("shop_name", "")
                self.logger.debug(f"[兜底处理] 获取店铺名称成功: shop_name={shop_name}")
            else:
                self.logger.warning(f"[兜底处理] 未找到店铺信息: shop_id={shop_id}")
        except Exception as e:
            self.logger.warning(f"[兜底处理] 获取店铺名称失败: shop_id={shop_id}, error={e}")

        if not shop_name:
            shop_name = f"店铺ID:{shop_id}"

        is_manual_request = self._is_manual_request(content)

        send_success = False
        try:
            from Message.utils.fallback_sender import send_fallback_reply
            send_success = await send_fallback_reply(shop_id, user_id, from_uid)
            if send_success:
                self.logger.info(f"[兜底处理] 已发送回复")
            else:
                self.logger.error(f"[兜底处理] 所有兜底回复均发送失败")
        except Exception as send_err:
            self.logger.error(f"[兜底处理] 发送消息异常: {send_err}")

        try:
            from database.db_manager import db_manager
            trigger_reason = f"店铺【{shop_name}】消费者请求人工服务" if is_manual_request else f"店铺【{shop_name}】系统无法自动回复"
            trigger_content = f"消费者消息: {content[:200]}, 触发类型: {'主动请求人工' if is_manual_request else '兜底处理'}"
            db_manager.create_manual_reply_session(
                shop_id=shop_id,
                user_id=user_id,
                from_uid=from_uid,
                shop_name=shop_name,
                trigger_reason=trigger_reason,
                trigger_content=trigger_content
            )
            self.logger.info(
                f"[兜底处理-人工标记] 已创建人工回复会话, "
                f"店铺={shop_name}({shop_id}), "
                f"触发原因={trigger_reason}, "
                f"状态=挂起"
            )
        except Exception as db_err:
            self.logger.error(f"[兜底处理-人工标记失败] error={db_err}")

        return True

    def _is_manual_request(self, content: str) -> bool:
        """检查是否是主动请求人工"""
        if not content:
            return False
        content_lower = content.lower().replace(" ", "")
        for keyword in self.MANUAL_TRIGGER_KEYWORDS:
            if keyword in content_lower:
                return True
        return False