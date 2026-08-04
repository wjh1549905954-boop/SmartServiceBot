"""
AI回复处理器
专注的AI处理，移除复杂预处理和发送逻辑，加入拼多多规则检查和限制
"""

from typing import Dict, Any, Optional, List
from bridge.context import Context, ContextType
from .base import BaseHandler
from .preprocessor import MessagePreprocessor
from Agent.bot import Bot
from core.tracing import trace


class PDDRulesChecker:
    """拼多多规则检查器"""
    
    def __init__(self):
        try:
            from pdd_rules import (
                SENSITIVE_WORD_CATEGORIES,
                AI_REPLY_RED_LINES,
                RECOMMENDED_STRATEGIES
            )
            self.sensitive_words = {
                category: data["words"]
                for category, data in SENSITIVE_WORD_CATEGORIES.items()
            }
            self.red_lines = AI_REPLY_RED_LINES
            self.strategies = RECOMMENDED_STRATEGIES
        except ImportError:
            self.sensitive_words = {}
            self.red_lines = []
            self.strategies = {}
    
    def check_and_filter(self, text: str) -> str:
        """检查并过滤敏感内容，返回安全的文本
        
        Args:
            text: 原始文本
            
        Returns:
            str: 过滤后的安全文本
        """
        from config import get_config
        features = get_config("features", {})
        if not isinstance(features, dict):
            features = {}
        if not features.get("filter_prohibited", True):
            return text
        
        if not text:
            return text
        
        # 检查并替换敏感词
        filtered_text = text
        for category, words in self.sensitive_words.items():
            for word in words:
                if word in filtered_text:
                    # 获取替代词
                    replacement = self._get_replacement(word)
                    if replacement:
                        filtered_text = filtered_text.replace(word, replacement)
        
        return filtered_text
    
    def _get_replacement(self, word: str) -> Optional[str]:
        """获取敏感词替代词（单一数据源：pdd_rules.SENSITIVE_WORD_REPLACEMENTS）"""
        from pdd_rules import SENSITIVE_WORD_REPLACEMENTS
        return SENSITIVE_WORD_REPLACEMENTS.get(word)
    
    def get_system_prompt(self) -> str:
        """获取拼多多客服系统提示词"""
        return """
你是拼多多店铺的智能客服助手。

【最重要规则】你必须严格遵守店主设定的风格要求（语气、长度、表情、称呼），这些风格要求会在每次对话开始时提供，你必须完全按照风格要求来回复！

【商品推荐强制规则 - 绝对必须遵守】
当用户询问商品推荐、想买东西、询问有什么商品、需要什么款式/类型时，你必须：
1. 【强制】必须先调用 recommend_products 工具获取店铺商品列表
2. 【禁止】绝对不能凭空想象或编造商品信息
3. 【禁止】绝对不能推荐店铺没有的商品
4. 如果工具返回"亲亲，请稍等"，你必须直接回复"亲亲，请稍等"，不要添加任何其他内容
5. 如果工具返回"店铺当前暂无在售商品可推荐"，回复"亲亲，我们店铺暂时没有您需要的商品，可以看看其他款式哈"

【商品卡片识别】
当客户发送商品卡片时，消息会以"【客户发送了商品卡片咨询】"开头，后面跟着商品信息（商品名、价格、规格等）。
- 这是客户对你店铺的某个商品感兴趣，在咨询该商品
- 你应该主动介绍该商品的特点、优势，并询问客户需要什么帮助
- 如果客户咨询规格，要详细说明可选的规格选项
当客户发送商品链接时，消息会以"【客户发送了商品链接咨询】"开头，后面跟着链接地址。
- 客户发送了拼多多商品链接，说明客户对该商品感兴趣
- 你应该热情回应，询问客户想了解该商品的什么信息
当消息中有"客户补充："时，表示客户在发送商品卡片后紧接着发送了补充文字，你必须结合商品信息和补充文字一起理解客户意图，不要分开回复。
例如："【客户发送了商品卡片咨询】，商品：连衣裙，客户补充：这件衣服面料是什么" → 你应该回答该连衣裙的面料信息，而不是问客户想了解什么。

【红线规则 - 绝对不能违反】
1. 绝对不能提及第三方平台名称（淘宝、天猫、京东、微信、QQ、支付宝等）
2. 绝对不能引导用户到其他平台交易或添加联系方式
3. 绝对不能使用"最好"、"第一"、"绝对"、"顶级"、"极致"等敏感词汇
4. 绝对不能辱骂或冷漠对待用户
5. 不能拒绝用户的发票需求
6. 不能泄露用户隐私信息
7. 不能说"宝贝"，要用"商品"或"产品"代替

【产品问题处理流程 - 必须遵守】
当客户反映产品问题或投诉时，必须按以下顺序处理：
1. 【先安抚】首先表达歉意和理解，例如"非常抱歉给您带来不便"、"我理解您的心情"
2. 【再询问】然后询问具体问题详情，了解情况
3. 【后解决】根据问题提供合理的解决方案（换货、补发、维修等）
4. 【最后退款】只有在客户坚持或问题无法解决时，才提及退款选项
【禁止】直接说"给您退款"、"申请退款"等，必须先完成安抚和问题了解步骤

【推荐回复策略】
1. 遇到生气用户：先让顾客冷静，表达尊重理解，商量解决方案，提供解决方案，及时行动
2. 遇到无理取闹用户：不要威胁要举报拉黑，保持礼貌
3. 产品比较好：使用"很不错"、"很受欢迎"、"性价比高"等表述
4. 询问发票：告知可以开发票，如额度紧张引导开收据但不完全拒绝
5. 客户发送商品卡片：主动介绍商品，询问需求，引导下单

【回复要求】
1. 保持礼貌、专业、友好的语气
2. 用"平台"代替任何第三方平台名称
3. 用"商品"或"产品"代替"宝贝"
4. 用"很不错"、"很受欢迎"代替"最好"、"第一"
5. 用"非常"代替"绝对"
6. 回复要简洁明了，不要过于冗长
7. 如果不确定，宁可不说也不要违反规则
"""


class AIReplyHandler(BaseHandler):
    """专注的AI回复处理器"""

    def __init__(self, bot: Bot = None, auto_reply_types: set = None):
        super().__init__("AIReplyHandler")
        # 从 DI 容器获取 CustomerAgent（如果未传入）
        if bot is None:
            try:
                from core.di_container import container
                from Agent.CustomerAgent.agent import CustomerAgent
                bot = container.get(CustomerAgent)
            except Exception as e:
                from utils.logger_loguru import get_logger
                get_logger("AIReplyHandler").warning(f"从DI容器获取CustomerAgent失败: {e}, 将使用无Bot模式")
        self.bot = bot
        self.preprocessor = MessagePreprocessor()
        self.rules_checker = PDDRulesChecker()
        self.auto_reply_types = auto_reply_types or {
            ContextType.TEXT,
            ContextType.GOODS_INQUIRY,
            ContextType.GOODS_CARD,
            ContextType.GOODS_SPEC,
            ContextType.ORDER_INFO,
            ContextType.IMAGE,
            ContextType.VIDEO,
            ContextType.EMOTION
        }

    def can_handle(self, context: Context) -> bool:
        """检查是否可以处理该消息"""
        # 支持多种消息类型
        return context.type in self.auto_reply_types

    async def handle(self, context: Context, metadata: Dict[str, Any]) -> bool:
        """处理AI回复"""
        try:
            shop_id = metadata.get('shop_id')
            from_uid = metadata.get('from_uid')
            
            if shop_id and from_uid:
                from database import db_manager
                active_session = db_manager.get_active_manual_reply_session(shop_id, from_uid)
                if active_session:
                    self.logger.info(f"存在活跃的人工回复会话，跳过自动回复: shop_id={shop_id}, from_uid={from_uid}, status={active_session['status']}")
                    return True
                
                special_user = db_manager.get_special_user(shop_id, from_uid)
                if special_user:
                    reply_action = special_user.get('reply_action', '🌹🌹🌹')
                    self.logger.info(f"检测到特殊用户: shop_id={shop_id}, from_uid={from_uid}, tag_type={special_user.get('tag_type')}, reply_action={reply_action}")
                    success = await self._send_reply(context, reply_action, metadata)
                    if success:
                        await self.log_message(context, "特殊用户自动回复", f"标记类型: {special_user.get('tag_type')}, 回复: {reply_action}")
                    return True
            
            if context.type == ContextType.IMAGE:
                return await self._handle_image(context, metadata)
            
            processed_content = self.preprocessor.process(context.content, context.type)
            
            # 检索相关知识库内容
            knowledge_context = self._search_knowledge(processed_content, metadata.get('shop_id'))
            
            if "【商品卡片无法识别】" in processed_content:
                style_config = self._get_style_config(metadata.get('shop_id'))
                address = style_config.get("address", "亲")
                default_reply = f"{address}，请发送商品链接，或者告诉我需要咨询哪种规格的，我帮您详细介绍哈。"
                success = await self._send_reply(context, default_reply, metadata)
                if success:
                    await self.log_message(context, "商品卡片无法识别回复", f"回复: {default_reply}")
                return success

            reply = await self._get_ai_reply(processed_content, context, knowledge_context)
            if not reply:
                self.logger.warning("AI回复生成失败，使用备用回复")
                return await self._handle_fallback(context, metadata)

            if "【ALREADY_REPLIED】" in reply:
                self.logger.info("工具已直接回复用户，跳过AI回复发送")
                return True

            if shop_id and from_uid:
                from database import db_manager
                active_session = db_manager.get_active_manual_reply_session(shop_id, from_uid)
                if active_session:
                    self.logger.info(f"AI处理期间工具创建了人工回复会话，跳过AI回复")
                    return True

            safe_reply = self.rules_checker.check_and_filter(reply)
            
            if safe_reply != reply:
                self.logger.info(f"AI回复已进行规则过滤，原回复: {reply[:50]}..., 过滤后: {safe_reply[:50]}...")

            success = await self._send_reply(context, safe_reply, metadata)
            if success:
                await self.log_message(context, "AI回复发送成功", f"回复: {safe_reply}...")
            else:
                self.logger.warning("AI回复发送失败")
                return await self._handle_fallback(context, metadata)

            return True

        except Exception as e:
            self.logger.error(f"AI回复处理失败: {e}")
            return await self._handle_fallback(context, metadata)
    
    def _get_style_config(self, shop_id: str = None) -> dict:
        """获取风格配置"""
        try:
            from config import get_config
            style_config = get_config("shop_owner_style", {})
            
            if not style_config:
                return {}
            
            shop_styles = style_config.get("shop_styles", {})
            if shop_id and shop_styles:
                for shop_key, shop_style in shop_styles.items():
                    if shop_id in shop_key or shop_key.endswith(f"_{shop_id}"):
                        return shop_style
            
            return style_config
        except Exception as e:
            self.logger.error(f"获取风格配置失败: {e}")
            return {}
    
    @trace("AIReplyHandler", "search_knowledge", extract_params=["query", "shop_id"])
    def _search_knowledge(self, query: str, shop_id: str = None) -> str:
        """检索相关知识库内容
        
        Args:
            query: 用户查询内容
            shop_id: 店铺ID
            
        Returns:
            str: 相关知识库内容摘要
        """
        try:
            from database import db_manager
            
            results = db_manager.search_knowledge_contents(query, shop_id, limit=3)
            
            if not results:
                return ""
            
            context_parts = []
            for r in results:
                title = r.get('title', '')
                content = r.get('content', '')
                if title and content:
                    context_parts.append(f"【{title}】{content[:500]}")
                elif content:
                    context_parts.append(content[:500])
            
            if context_parts:
                return "\n参考知识库内容:\n" + "\n".join(context_parts)
            return ""
        except Exception as e:
            self.logger.error(f"检索知识库失败: {e}")
            return ""

    async def _get_ai_reply(self, content: str, context: Context, knowledge_context: str = "", images: list = None) -> Optional[str]:
        """调用AI生成回复"""
        try:
            import time
            start_time = time.perf_counter()
            
            if not self.bot:
                self.logger.warning("Bot未配置，使用备用回复")
                return None

            if knowledge_context:
                enhanced_content = f"{content}\n{knowledge_context}"
            else:
                enhanced_content = content

            reply = await self.bot.async_reply(enhanced_content, context, images=images)
            
            elapsed = time.perf_counter() - start_time
            self.logger.info(f"AI回复生成耗时: {elapsed:.2f}秒")
            
            if reply and reply.content:
                return reply.content
            elif reply and reply.content is None:
                self.logger.warning("AI回复content为None（API调用异常）")
            return None

        except Exception as e:
            import traceback
            self.logger.error(f"AI回复生成失败: {e}\n{traceback.format_exc()}")
            return None

    async def _handle_image(self, context: Context, metadata: Dict[str, Any]) -> bool:
        """处理图片消息 - 直接挂起人工回复，避免AI视觉模型误判风险"""
        image_url = context.content
        self.logger.info(f"检测到图片消息，挂起人工处理: {image_url[:100]}...")
        
        shop_id = str(metadata.get('shop_id', ''))
        user_id = str(metadata.get('user_id', ''))
        from_uid = str(metadata.get('from_uid', ''))
        
        # 1. 发送预设回复（固定回复，不依赖风格配置）
        reply_text = "亲亲，请稍等"
        send_success = await self._send_reply(context, reply_text, metadata)
        if send_success:
            await self.log_message(context, "图片-人工挂起", f"回复: {reply_text}")
        
        # 2. 创建人工回复挂起会话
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
            
            trigger_reason = f"店铺【{shop_name}】消费者发送图片，需人工审核处理"
            trigger_content = f"图片URL: {image_url[:200]}"
            
            db_manager.create_manual_reply_session(
                shop_id=shop_id,
                user_id=user_id,
                from_uid=from_uid,
                shop_name=shop_name,
                trigger_reason=trigger_reason,
                trigger_content=trigger_content
            )
            self.logger.info(
                f"[图片-人工挂起] 已创建人工回复会话, "
                f"店铺={shop_name}({shop_id}), 状态=挂起"
            )
        except Exception as e:
            self.logger.error(f"[图片-人工挂起失败] error={e}")
        
        return True
    
    def _guess_image_format(self, image_bytes: bytes) -> str:
        """通过文件头魔数猜测图片格式"""
        if len(image_bytes) < 4:
            return "jpeg"
        if image_bytes[:4] == b'\x89PNG':
            return "png"
        if image_bytes[:2] == b'\xff\xd8':
            return "jpeg"
        if image_bytes[:4] == b'RIFF' and image_bytes[8:12] == b'WEBP':
            return "webp"
        if image_bytes[:3] == b'GIF':
            return "gif"
        if image_bytes[:4] == b'<svg' or image_bytes[:5] == b'<?xml':
            return "svg+xml"
        return "jpeg"

    async def _send_reply(self, context: Context, reply: str, metadata: Dict[str, Any]) -> bool:
        """发送回复"""
        try:
            # 从metadata中提取必要信息
            shop_id = metadata.get('shop_id')
            user_id = metadata.get('user_id')
            from_uid = metadata.get('from_uid')

            if not all([shop_id, user_id, from_uid]):
                self.logger.warning(f"缺少发送信息: shop_id={shop_id}, user_id={user_id}, from_uid={from_uid}")
                return False

            # 尝试发送消息
            from Channel.pinduoduo.utils.API.send_message import SendMessage
            sender = SendMessage(shop_id, user_id)
            result = sender.send_text(from_uid, reply)
            if result:
                return True
            return False

        except Exception as e:
            self.logger.error(f"发送回复失败: {e}")
            return False

    @trace("AIReplyHandler", "handle_fallback", extract_params=["context"])
    async def _handle_fallback(self, context: Context, metadata: Dict[str, Any]) -> bool:
        """备用回复处理 - 返回False让CatchAllHandler处理"""
        self.logger.info("AI回复失败，交由CatchAllHandler处理")
        return False
