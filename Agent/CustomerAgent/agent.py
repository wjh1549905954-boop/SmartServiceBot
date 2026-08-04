import asyncio
import json
import os

from agno import tools
from Agent.bot import Bot
from agno.agent import Agent, RunOutput

from bridge.context import Context, ContextType
from bridge.reply import Reply, ReplyType
from agno.models.openai import OpenAILike
from agno.db.sqlite import SqliteDb
from Agent.CustomerAgent.agent_knowledge import KnowledgeManager
from Agent.CustomerAgent.tools.move_conversation import transfer_conversation
from Agent.CustomerAgent.tools.get_product_list import get_shop_products
from Agent.CustomerAgent.tools.send_goods_link import send_goods_link
from Agent.CustomerAgent.tools.recommend_products import recommend_products
from config import get_config
from typing import Any, Optional
from utils.logger_loguru import get_logger
from pydantic import BaseModel, Field
from typing import Dict
from core.tracing import trace


class CustomerAgent(Bot):
    def __init__(self, knowledge_manager: 'KnowledgeManager' = None):
        super().__init__()
        # 从 DI 容器获取 KnowledgeManager（如果未传入）
        if knowledge_manager is None:
            from core.di_container import container
            try:
                knowledge_manager = container.get(KnowledgeManager)
            except ValueError:
                # 容器中未注册时直接创建
                knowledge_manager = KnowledgeManager()
        self.knowledge_manager = knowledge_manager
        self._agent: Optional[Agent] = None  # 延迟初始化
        self.logger = get_logger("CustomerAgent")
        self._is_initialized = False

    @trace("CustomerAgent", "initialize", extract_result=True)
    async def initialize_async(self) -> bool:
        """初始化CustomerAgent（优化：减少初始化时间）"""
        if self._is_initialized:
            return True

        try:
            self.logger.info("开始初始化CustomerAgent...")
            import time
            start_time = time.perf_counter()
            
            # 获取配置
            db_path = get_config("db_path", "./temp/agent.db")
            model_name = get_config("llm.model_name", "gpt-3.5-turbo")
            api_key = get_config("llm.api_key", "")
            api_base = get_config("llm.api_base", "")
            description = get_config("prompt.description", "")
            instructions = get_config("prompt.instructions", [])
            additional_context = get_config("prompt.additional_context", "")

            # 验证必要配置
            if not api_key:
                raise ValueError("LLM API密钥未配置")

            # 获取拼多多客服规则提示词
            try:
                from Message.handlers.ai_handler import PDDRulesChecker
                pdd_rules = PDDRulesChecker()
                system_prompt = pdd_rules.get_system_prompt()
            except:
                system_prompt = ""

            # 创建Agent实例（优化：减少不必要的参数）
            self._agent = Agent(
                db=SqliteDb(db_file=db_path),
                knowledge=self.knowledge_manager.knowledge,
                model=OpenAILike(
                    id=model_name,
                    api_key=api_key,
                    base_url=api_base,
                    temperature=0.5,
                    max_tokens=300,
                ),
                tools=[transfer_conversation, send_goods_link, get_shop_products, recommend_products],
                search_knowledge=False,
                description=description,
                instructions=[system_prompt] + instructions if system_prompt else instructions,
                additional_context=additional_context,
                add_history_to_context=True,
                add_dependencies_to_context=True,
                add_datetime_to_context=True,
                timezone_identifier="Asia/Shanghai"
            )

            elapsed = time.perf_counter() - start_time
            self.logger.info(f"CustomerAgent初始化成功，耗时: {elapsed:.2f}秒")
            self._is_initialized = True
            return True

        except Exception as e:
            self.logger.error(f"CustomerAgent初始化失败: {e}")
            return False

    async def async_reply(self, query: str, context:Context = None, images: list = None) -> Reply:
        """异步回复接口 - 确保返回Reply对象
        
        Args:
            query: 查询文本
            context: 上下文对象
            images: 可选的图片列表（agno.media.Image 对象列表），用于视觉识别
        """
        if not self._agent:
            if not await self.initialize_async():
                return Reply(ReplyType.TEXT, "AI客服初始化失败")

        try:
            if images:
                return await self._vision_reply(query, context, images)
            
            session_id = f"{context.channel_type}{context.kwargs.user_id}"
            dependencies = {
                "shop_name": str(context.kwargs.shop_name),
                "channel_type": str(context.channel_type.value),
                "shop_id": str(context.kwargs.shop_id),
                "user_id": str(context.kwargs.user_id),
                "from_uid": str(context.kwargs.from_uid),
            }
            
            shop_id = str(context.kwargs.shop_id) if context.kwargs.shop_id else None
            style_prompt = self._get_dynamic_style_prompt(shop_id)
            skill_prompt = self._get_dynamic_skill_prompt(shop_id)
            
            if style_prompt or skill_prompt:
                existing = list(self._agent.instructions) if self._agent.instructions else []
                filtered = [inst for inst in existing if "店主风格要求" not in inst and "技能专业要求" not in inst]
                new_instructions = []
                if style_prompt:
                    new_instructions.append(style_prompt)
                if skill_prompt:
                    new_instructions.append(skill_prompt)
                new_instructions.extend(filtered)
                self._agent.instructions = new_instructions
                self.logger.info(f"已应用提示词 (店铺: {shop_id or '全局'}, 风格: {bool(style_prompt)}, 技能: {bool(skill_prompt)})")
            else:
                self.logger.warning("未获取到风格提示词，使用默认配置")
            
            response: RunOutput = await self._agent.arun(
                user_id=context.kwargs.user_id,
                session_id=session_id,
                input=query,
                dependencies=dependencies,
            )
            if response.status and str(response.status) == "error":
                self.logger.warning(f"Agent返回错误状态，内容: {response.content}")
                return Reply(ReplyType.TEXT, None)
            return Reply(ReplyType.TEXT, response.content)
        except Exception as e:
            import traceback
            self.logger.error(f"CustomerAgent异步回复失败: {e}\n{traceback.format_exc()}")
            return Reply(ReplyType.TEXT, None)

    @trace("CustomerAgent", "vision_reply", extract_params=["query"])
    async def _vision_reply(self, query: str, context: Context, images: list) -> Reply:
        """视觉识别回复 - 绕过Agent直接调用模型，避免tools/function_call与图片冲突"""
        from agno.models.message import Message
        import base64
        
        content_parts = [{"type": "text", "text": query}]
        
        for img in images:
            b64_data = base64.b64encode(img.content).decode('utf-8')
            mime = img.mime_type or 'image/jpeg'
            content_parts.append({
                "type": "image_url",
                "image_url": {"url": f"data:{mime};base64,{b64_data}"}
            })
        
        system_prompt = self._build_vision_system_prompt(context)
        messages = []
        if system_prompt:
            messages.append(Message(role="system", content=system_prompt))
        
        # 获取最近的对话历史，保持上下文连贯性
        session_id = f"{context.channel_type}{context.kwargs.user_id}"
        try:
            history = self._agent.get_chat_history(session_id=session_id, last_n_runs=3)
            if history:
                # 过滤掉系统消息，只保留用户和助手的对话
                history = [m for m in history if m.role in ("user", "assistant")]
                messages.extend(history)
                self.logger.debug(f"视觉识别已加载 {len(history)} 条历史对话")
        except Exception as e:
            self.logger.debug(f"加载对话历史失败（非致命）: {e}")
        
        messages.append(Message(role="user", content=content_parts))
        
        self.logger.info(f"视觉识别请求: {len(images)}张图片, prompt长度: {len(query)}, 历史消息: {len(messages)-1}条")
        
        try:
            from agno.models.openai.chat import OpenAIChat
            from agno.models.message import Message as AgnoMessage
            model: OpenAIChat = self._agent.model
            
            assistant_message = AgnoMessage(role="assistant")
            response = await model.ainvoke(messages=messages, assistant_message=assistant_message)
            content = response.content if response else None
            if content:
                self.logger.info(f"视觉识别成功，回复长度: {len(content)}")
                return Reply(ReplyType.TEXT, content)
            return Reply(ReplyType.TEXT, None)
        except Exception as e:
            import traceback
            self.logger.error(f"视觉识别调用失败: {e}\n{traceback.format_exc()}")
            return Reply(ReplyType.TEXT, None)

    def _build_vision_system_prompt(self, context: Context) -> str:
        """构建视觉识别的系统提示词"""
        shop_name = str(context.kwargs.shop_name) if context.kwargs.shop_name else "小店"
        
        shop_id = str(context.kwargs.shop_id) if context.kwargs.shop_id else None
        style_prompt = self._get_dynamic_style_prompt(shop_id) if shop_id else ""
        skill_prompt = self._get_dynamic_skill_prompt(shop_id) if shop_id else ""
        
        system = f"""你是{shop_name}的拼多多客服专员。

【核心职责】
- 用中文回复客户问题
- 态度热情、专业、耐心
- 回复简洁，30-50字

【平台规则】
- 不能承诺具体时效
- 不能引导客户去其他平台
- 不能索要敏感个人信息
- 不可提及政治、宗教等敏感话题
- 不可出现任何其他平台的链接"""
        
        if style_prompt:
            system += f"\n\n风格要求:\n{style_prompt}"
        if skill_prompt:
            system += f"\n\n技能要求:\n{skill_prompt}"
        
        return system

    def _get_dynamic_style_prompt(self, shop_id: str = None) -> str:
        """动态获取店主风格提示词，支持店铺级别配置"""
        try:
            from config import get_config
            style_config = get_config("shop_owner_style", {})
            
            if not style_config:
                self.logger.debug("未找到风格配置")
                return ""
            
            shop_styles = style_config.get("shop_styles", {})
            
            if shop_id and shop_styles:
                self.logger.debug(f"查找店铺风格: shop_id={shop_id}, 可用店铺={list(shop_styles.keys())}")
                for shop_key, shop_style in shop_styles.items():
                    if shop_id in shop_key or shop_key.endswith(f"_{shop_id}"):
                        self.logger.info(f"使用店铺专属风格: {shop_key}")
                        return self._build_style_prompt_from_config(shop_style)
            
            self.logger.info("使用全局风格配置")
            return self._build_style_prompt_from_config(style_config)
            
        except Exception as e:
            self.logger.error(f"获取动态风格提示词失败: {e}")
            return ""

    def _get_dynamic_skill_prompt(self, shop_id: str = None) -> str:
        """动态获取技能提示词，支持店铺级别配置"""
        try:
            from config import get_config
            
            skill_name = None
            if shop_id:
                shop_skills = get_config("shop_skills", {})
                if isinstance(shop_skills, dict):
                    for shop_key, sn in shop_skills.items():
                        if shop_id in shop_key or shop_key.endswith(f"_{shop_id}"):
                            skill_name = sn
                            self.logger.info(f"找到店铺技能配置: shop_key={shop_key}, skill_name={skill_name}")
                            break
            
            if not skill_name or skill_name == "默认技能":
                self.logger.debug("未配置店铺技能或使用默认技能")
                return ""
            
            skill_data = None
            
            custom_skills = get_config("custom_skills", {})
            if isinstance(custom_skills, dict):
                for sid, sk in custom_skills.items():
                    if isinstance(sk, dict) and sk.get("name") == skill_name:
                        skill_data = sk
                        self.logger.info(f"在自定义技能中找到: {skill_name}")
                        break
            
            if not skill_data:
                project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
                defaults_dir = os.path.join(project_root, 'skills', 'defaults')
                self.logger.debug(f"查找默认技能目录: {defaults_dir}")
                
                if os.path.exists(defaults_dir):
                    for filename in os.listdir(defaults_dir):
                        if filename.endswith('.json'):
                            filepath = os.path.join(defaults_dir, filename)
                            try:
                                with open(filepath, 'r', encoding='utf-8') as f:
                                    default_skill = json.load(f)
                                    default_name = default_skill.get("name", "")
                                    self.logger.debug(f"检查默认技能文件: {filename}, name={default_name}")
                                    if default_name == skill_name:
                                        skill_data = default_skill
                                        self.logger.info(f"在默认技能文件中找到: {skill_name}")
                                        break
                            except Exception as e:
                                self.logger.error(f"读取默认技能文件失败: {filename}, {e}")
                                continue
            
            if not skill_data:
                self.logger.warning(f"未找到技能: {skill_name}")
                return ""
            
            return self._build_skill_prompt(skill_data)
            
        except Exception as e:
            self.logger.error(f"获取技能提示词失败: {e}")
            return ""

    def _build_skill_prompt(self, skill: dict) -> str:
        """从技能数据构建技能提示词"""
        lines = ["【技能专业要求 - 必须遵守】"]
        lines.append(f"当前使用技能: {skill.get('name', '未命名')}")
        lines.append(f"适用品类: {skill.get('category', '通用')}")
        
        product_knowledge = skill.get("product_knowledge", "")
        if product_knowledge:
            lines.append("")
            lines.append("=== 商品专业知识 ===")
            lines.append(product_knowledge)
        
        after_sales = skill.get("after_sales_process", "")
        if after_sales:
            lines.append("")
            lines.append("=== 售后处理流程 ===")
            lines.append(after_sales)
        
        faq = skill.get("faq", "")
        if faq:
            lines.append("")
            lines.append("=== 常见FAQ ===")
            for line in faq.split("\n"):
                line = line.strip()
                if "|" in line:
                    parts = line.split("|", 1)
                    lines.append(f"问: {parts[0].strip()} → 答: {parts[1].strip()}")
                elif line:
                    lines.append(line)
        
        forbidden = skill.get("forbidden_actions", "")
        if forbidden:
            lines.append("")
            lines.append("=== 禁止行为 ===")
            lines.append(forbidden)
        
        lines.append("")
        lines.append("【重要】以上专业知识必须体现在回复中，当客户询问相关问题时参考这些知识回答")
        
        return "\n".join(lines)
    
    def _build_style_prompt_from_config(self, cfg: dict) -> str:
        """从配置字典构建风格提示词"""
        tone = cfg.get("tone", "亲切友好")
        length = cfg.get("length", "适中")
        emoji = cfg.get("emoji", "偶尔使用")
        address = cfg.get("address", "亲")
        desc = cfg.get("description", "")
        
        tone_instructions = {
            "专业正式": [
                "使用正式、专业的语气，避免口语化表达",
                "使用'您好'、'感谢'、'抱歉'等正式用语",
                "回复要规范、严谨，体现专业性",
            ],
            "亲切友好": [
                "使用亲切、温暖的语气，让客户感到被重视",
                "可以适当使用'亲'、'哈'等亲切表达",
                "回复要热情但不夸张",
            ],
            "简洁高效": [
                "回复要简洁明了，直接回答问题",
                "不要啰嗦，避免冗余表达",
                "用最少的字说清楚事情",
            ],
            "热情活泼": [
                "使用热情、活泼的语气，让客户感到愉快",
                "可以适当使用语气词如'哈'、'呀'、'呢'",
                "回复要积极向上，传递正能量",
            ],
            "稳重可靠": [
                "使用稳重、可靠的语气，让客户感到信任",
                "回复要沉稳、有分寸",
                "避免过于活泼或夸张的表达",
            ],
        }
        
        length_instructions = {
            "简短": [
                "【强制要求】回复必须控制在20字以内",
                "直接给出答案，不要展开说明",
                "例如：'好的亲，马上处理' 而不是 '好的亲，我这边马上帮您处理一下，请稍等'",
            ],
            "适中": [
                "回复控制在30-50字左右",
                "简洁但不失礼貌，适当说明",
                "例如：'好的亲，我这边马上帮您处理，请稍等片刻'",
            ],
            "详细": [
                "回复可以详细一些，50-80字左右",
                "适当展开说明，让客户充分了解",
                "例如：'好的亲，我这边马上帮您处理这个问题。请您放心，我们会尽快给您一个满意的答复，如果有任何问题随时联系我'",
            ],
        }
        
        emoji_instructions = {
            "不使用": [
                "【强制要求】绝对不能使用任何表情符号",
                "不能使用😊、👍、🌹等任何emoji",
                "纯文字回复",
            ],
            "偶尔使用": [
                "可以偶尔使用1-2个表情符号",
                "例如在结尾加一个😊或🌹",
                "不要过度使用",
            ],
            "经常使用": [
                "可以经常使用表情符号",
                "例如😊、👍、🌹、💕等",
                "让回复更生动活泼",
            ],
        }
        
        address_instructions = {
            "亲": [
                "【强制要求】必须称呼客户为'亲'",
                "例如：'好的亲'、'亲您好'、'没问题亲'",
                "这是必须遵守的称呼规则",
            ],
            "您": [
                "称呼客户为'您'，保持尊重",
                "例如：'好的，您放心'、'您好'",
            ],
            "你": [
                "可以使用'你'称呼客户",
                "例如：'好的，你放心'",
            ],
            "老板": [
                "称呼客户为'老板'",
                "例如：'好的老板'、'老板您好'",
            ],
            "不使用称呼": [
                "不需要使用特定称呼",
                "直接回复内容即可",
            ],
        }
        
        lines = [
            "【店主风格要求 - 最高优先级，必须严格遵守】",
            "",
            "=== 语气风格 ===",
        ]
        lines.extend(tone_instructions.get(tone, tone_instructions["亲切友好"]))
        
        lines.append("")
        lines.append("=== 回复长度 ===")
        lines.extend(length_instructions.get(length, length_instructions["适中"]))
        
        lines.append("")
        lines.append("=== 表情使用 ===")
        lines.extend(emoji_instructions.get(emoji, emoji_instructions["偶尔使用"]))
        
        lines.append("")
        lines.append("=== 称呼方式 ===")
        lines.extend(address_instructions.get(address, address_instructions["亲"]))
        
        if desc:
            lines.append("")
            lines.append("=== 额外风格描述 ===")
            lines.append(desc)
        
        lines.append("")
        lines.append("【重要提醒】以上风格要求必须体现在每一句回复中，不要忽略任何一条！")
        
        return "\n".join(lines)