"""
关键词检测处理器 - 检测关键词并回复特定语句
"""
from typing import Dict, Any, Optional
from bridge.context import Context, ContextType
from .base import BaseHandler
from database.db_manager import db_manager
from utils.logger_loguru import get_logger
from config import get_config, set_config, save_config
from core.tracing import trace


class KeywordDetectionHandler(BaseHandler):
    """关键词检测处理器 - 检测关键词并回复特定语句"""

    # 需要触发人工挂起的关键词（匹配后创建人工回复会话）
    SUSPEND_KEYWORDS = {
        "转人工", "人工", "人工客服", "客服", "真人",
        "转售后", "转售后客服", "投诉", "纠纷", "工单",
        "退款", "退货", "过敏", "取消订单", "改地址",
        "返现", "没有效果", "骗人", "开发票", "开票",
        "破了", "破洞", "质量太差了",
    }

    def __init__(self):
        super().__init__("KeywordDetectionHandler")
        self.logger = get_logger("KeywordDetectionHandler")
        self.keywords = self._load_keywords()
        self.logger.info(f"关键词检测处理器初始化完成，加载了 {len(self.keywords)} 个关键词")

    def _load_keywords(self):
        try:
            keywords_data = db_manager.get_all_keywords()
            keywords = {item['keyword'].lower(): item for item in keywords_data if item.get('keyword')}
            self.logger.debug(f"从数据库加载关键词: {list(keywords.keys())}")
            return keywords
        except Exception as e:
            self.logger.error(f"加载关键词失败: {e}")
            return {}

    def can_handle(self, context: Context) -> bool:
        features = get_config("features", {})
        if not isinstance(features, dict):
            features = {}
        if not features.get("keyword_detection", True):
            return False
        
        if context.type != ContextType.TEXT:
            return False
        if not context.content or not isinstance(context.content, str):
            return False
        
        content_lower = context.content.lower()
        for keyword in self.keywords:
            if keyword in content_lower:
                self.logger.debug(f"检测到关键词: '{keyword}' 在消息: '{context.content}'")
                return True
        return False

    @trace("KeywordHandler", "handle", extract_params=["context"])
    async def handle(self, context: Context, metadata: Dict[str, Any]) -> bool:
        try:
            content_lower = context.content.lower()
            matched_keyword = None
            for keyword in self.keywords:
                if keyword in content_lower:
                    matched_keyword = keyword
                    break
            
            if not matched_keyword:
                return False
            
            shop_id = str(context.kwargs.shop_id) if context.kwargs.shop_id else None
            user_id = str(context.kwargs.user_id) if context.kwargs.user_id else None
            from_uid = str(context.kwargs.from_uid) if context.kwargs.from_uid else None
            
            if not all([shop_id, user_id, from_uid]):
                self.logger.warning(f"关键词匹配但缺少必要参数: shop_id={shop_id}, user_id={user_id}, from_uid={from_uid}")
                return False
            
            reply_text = self._get_keyword_reply(matched_keyword, shop_id)
            
            if reply_text:
                from Channel.pinduoduo.utils.API.send_message import SendMessage
                
                sender = SendMessage(shop_id, user_id)
                send_success = sender.send_text(from_uid, reply_text)
                
                if send_success:
                    await self.log_message(context, "关键词回复", f"关键词: {matched_keyword}, 回复: {reply_text}")
                    self.logger.info(f"关键词 '{matched_keyword}' 触发回复成功: {reply_text}")
                else:
                    # 发送失败（如"请勿重复发送相同消息"），仍视为已匹配处理
                    # 阻止AI处理器接管，避免发送冲突回复
                    self.logger.warning(
                        f"关键词 '{matched_keyword}' 回复发送失败（可能重复）: {reply_text}"
                    )
                    await self.log_message(context, "关键词回复(发送失败)", f"关键词: {matched_keyword}, 回复: {reply_text}")
                
                # 挂起类关键词：无论发送成功与否，都创建人工回复会话
                if matched_keyword in self.SUSPEND_KEYWORDS:
                    await self._create_suspend_session(
                        shop_id, user_id, from_uid, matched_keyword, context
                    )
                
                return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"关键词回复处理失败: {e}")
            return False

    def _get_keyword_reply(self, keyword: str, shop_id: Optional[str] = None) -> str:
        """获取关键词对应的回复语句"""
        try:
            keyword_replies = get_config("keyword_replies", {})
            if not isinstance(keyword_replies, dict):
                keyword_replies = {}
            
            if shop_id:
                shop_replies = keyword_replies.get(shop_id, {})
                if keyword in shop_replies:
                    return shop_replies[keyword]
            
            global_replies = keyword_replies.get("global", {})
            if keyword in global_replies:
                return global_replies[keyword]
            
            keyword_data = self.keywords.get(keyword, {})
            custom_reply = keyword_data.get("reply", "")
            if custom_reply:
                return custom_reply
            
            return "亲亲请稍等，正在为您转接人工客服~"
            
        except Exception as e:
            self.logger.error(f"获取关键词回复失败: {e}")
            return "亲亲请稍等，正在为您转接人工客服~"

    def reload_keywords(self) -> None:
        old_count = len(self.keywords)
        self.keywords = self._load_keywords()
        new_count = len(self.keywords)
        self.logger.info(f"关键词重新加载完成: {old_count} -> {new_count}")

    def get_keyword_count(self) -> int:
        return len(self.keywords)

    def get_keywords(self) -> dict:
        return self.keywords.copy()

    async def _create_suspend_session(
        self, shop_id: str, user_id: str, from_uid: str,
        matched_keyword: str, context: Context
    ) -> bool:
        """创建人工回复挂起会话"""
        try:
            from database.db_manager import db_manager

            shop_name = ""
            try:
                shop_info = db_manager.get_shop("pinduoduo", shop_id)
                if shop_info:
                    shop_name = shop_info.get("shop_name", "")
            except Exception:
                pass

            if not shop_name:
                shop_name = f"店铺ID:{shop_id}"

            content = context.content if context.content else ""
            trigger_reason = f"店铺【{shop_name}】消费者触发关键词'{matched_keyword}'请求人工服务"
            trigger_content = f"消费者消息: {content[:200]}, 触发关键词: {matched_keyword}"

            db_manager.create_manual_reply_session(
                shop_id=shop_id,
                user_id=user_id,
                from_uid=from_uid,
                shop_name=shop_name,
                trigger_reason=trigger_reason,
                trigger_content=trigger_content
            )
            self.logger.info(
                f"[关键词-人工挂起] 已创建人工回复会话, "
                f"店铺={shop_name}({shop_id}), "
                f"关键词={matched_keyword}, 状态=挂起"
            )
            return True
        except Exception as e:
            self.logger.error(f"[关键词-人工挂起失败] error={e}")
            return False
