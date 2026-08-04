"""
聊天风格蒸馏分析模块 - 基于女娲 Skill 造人术的方法论
分析店主聊天历史，提取沟通模式、语言风格、回复策略
"""
import json
import re
import os
from typing import Dict, Any, List, Optional, Tuple
from collections import Counter, defaultdict
from datetime import datetime
from dataclasses import dataclass, field
from utils.logger_loguru import get_logger


@dataclass
class ChatStyleAnalysis:
    total_messages: int = 0
    owner_messages: int = 0
    customer_messages: int = 0
    system_messages: int = 0
    avg_response_time_seconds: float = 0.0
    avg_message_length: float = 0.0
    greeting_patterns: List[str] = field(default_factory=list)
    closing_patterns: List[str] = field(default_factory=list)
    common_phrases: List[str] = field(default_factory=list)
    emoji_usage: Dict[str, int] = field(default_factory=dict)
    tone: str = ""
    formality_level: str = ""
    avg_sentence_length: float = 0.0
    uses_humor: bool = False
    uses_empathy: bool = False
    common_strategies: List[str] = field(default_factory=list)
    conflict_resolution_style: str = ""
    persuasion_techniques: List[str] = field(default_factory=list)
    mental_models: List[Dict[str, Any]] = field(default_factory=list)
    decision_heuristics: List[str] = field(default_factory=list)
    expression_dna: Dict[str, Any] = field(default_factory=dict)
    values: List[str] = field(default_factory=list)
    anti_patterns: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    source_examples: List[Dict[str, Any]] = field(default_factory=list)
    distillation_metrics: Dict[str, Any] = field(default_factory=dict)


class ChatStyleDistiller:
    def __init__(self):
        self.logger = get_logger("ChatStyleDistiller")
        self.tone_words = {
            "热情": ["亲", "哦", "呢", "哈", "啦", "呀", "~", "亲亲"],
            "专业": ["您好", "请", "感谢", "理解", "支持"],
            "简洁": ["嗯", "好", "行", "可以", "好的"],
            "幽默": ["哈哈", "嘿嘿", "笑哭", "doge"],
        }
        self.greetings = ["亲", "您好", "你好", "哈喽", "嗨", "在的", "在呢", "亲亲"]
        self.closings = ["感谢", "再见", "拜拜", "欢迎再来", "有问题随时联系", "祝您生活愉快", "谢谢亲"]
        self.emoji_pattern = re.compile(
            "["
            "\U0001F600-\U0001F64F"
            "\U0001F300-\U0001F5FF"
            "\U0001F680-\U0001F6FF"
            "\U0001F1E0-\U0001F1FF"
            "\u2600-\u26FF"
            "\u2700-\u27BF"
            "]+",
            flags=re.UNICODE
        )
        self.owner_prefix_pattern = re.compile(r'^主账号\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2}')
        self.system_prefix_pattern = re.compile(r'^系统消息\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2}')
        self.customer_prefix_pattern = re.compile(r'^.{1,10}\*\*\*\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2}')
        self.timestamp_pattern = re.compile(r'^(?:主账号|系统消息|.{1,10}\*\*\*)(\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2})')

    def _classify_message(self, msg: Dict) -> str:
        content = msg.get("content", "")
        if msg.get("is_owner") or msg.get("from_role") == "mall_cs":
            return "owner"
        if self.system_prefix_pattern.match(content):
            return "system"
        if self.owner_prefix_pattern.match(content):
            return "owner"
        if self.customer_prefix_pattern.match(content):
            return "customer"
        if self.system_prefix_pattern.match(content):
            return "system"
        return "unknown"

    def _clean_content(self, content: str) -> str:
        cleaned = re.sub(r'^主账号\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2}', '', content)
        cleaned = re.sub(r'^系统消息\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2}', '', cleaned)
        cleaned = re.sub(r'^.{1,10}\*\*\*\d{4}-\d{2}-\d{2}\s\d{2}:\d{2}:\d{2}', '', cleaned)
        return cleaned.strip()

    def analyze(self, chat_data: Dict[str, Any]) -> ChatStyleAnalysis:
        analysis = ChatStyleAnalysis()
        conversations = chat_data.get("conversations", [])
        all_owner_messages = []
        all_customer_messages = []
        all_system_messages = []
        all_conversations_for_context = []

        for conv in conversations:
            messages = conv.get("messages", [])
            conv_pairs = []
            for msg in messages:
                msg_type = self._classify_message(msg)
                cleaned_content = self._clean_content(msg.get("content", ""))
                msg["cleaned_content"] = cleaned_content
                msg["msg_type"] = msg_type
                if msg_type == "owner":
                    all_owner_messages.append(msg)
                elif msg_type == "customer":
                    all_customer_messages.append(msg)
                elif msg_type == "system":
                    all_system_messages.append(msg)
                conv_pairs.append(msg)
            all_conversations_for_context.append(conv_pairs)

        analysis.total_messages = len(all_owner_messages) + len(all_customer_messages) + len(all_system_messages)
        analysis.owner_messages = len(all_owner_messages)
        analysis.customer_messages = len(all_customer_messages)
        analysis.system_messages = len(all_system_messages)

        if not all_owner_messages:
            self.logger.warning("没有找到店主发送的消息，尝试使用所有非系统消息")
            non_system = [m for m in messages if m.get("msg_type") != "system"]
            if non_system:
                for msg in non_system:
                    cleaned = self._clean_content(msg.get("content", ""))
                    if any(g in cleaned for g in ["亲", "您好", "抱歉", "理解", "建议", "可以", "帮您"]):
                        msg["cleaned_content"] = cleaned
                        msg["msg_type"] = "owner"
                        all_owner_messages.append(msg)
            if not all_owner_messages:
                analysis.limitations.append("数据不足：没有足够的店主聊天样本")
                return analysis

        self._analyze_basic_stats(all_owner_messages, analysis)
        self._extract_language_patterns(all_owner_messages, analysis)
        self._analyze_response_style(all_owner_messages, analysis)
        self._identify_communication_strategies(all_owner_messages, analysis)
        self._extract_mental_models(all_owner_messages, analysis)
        self._analyze_expression_dna(all_owner_messages, analysis)
        self._extract_values_and_anti_patterns(all_owner_messages, analysis)
        self._generate_source_examples(all_owner_messages, all_customer_messages, analysis)
        self._calculate_distillation_metrics(chat_data, analysis)

        self.logger.info(f"聊天风格分析完成，共分析 {analysis.owner_messages} 条店主消息（总 {analysis.total_messages} 条）")
        return analysis

    def _analyze_basic_stats(self, messages: List[Dict], analysis: ChatStyleAnalysis):
        total_length = sum(len(msg.get("cleaned_content", "")) for msg in messages)
        analysis.avg_message_length = total_length / len(messages) if messages else 0
        response_times = []
        for i in range(1, len(messages)):
            curr_time_str = messages[i].get("time_str") or messages[i].get("time")
            prev_time_str = messages[i-1].get("time_str") or messages[i-1].get("time")
            if curr_time_str and prev_time_str:
                try:
                    if isinstance(curr_time_str, str):
                        curr_time = datetime.strptime(curr_time_str.split('.')[0], "%Y/%m/%d %H:%M:%S")
                    else:
                        continue
                    if isinstance(prev_time_str, str):
                        prev_time = datetime.strptime(prev_time_str.split('.')[0], "%Y/%m/%d %H:%M:%S")
                    else:
                        continue
                    diff = (curr_time - prev_time).total_seconds()
                    if 0 < diff < 3600:
                        response_times.append(diff)
                except (ValueError, TypeError):
                    continue
        if response_times:
            analysis.avg_response_time_seconds = sum(response_times) / len(response_times)

    def _extract_language_patterns(self, messages: List[Dict], analysis: ChatStyleAnalysis):
        all_content = " ".join([msg.get("cleaned_content", "") for msg in messages])
        words = re.findall(r'[\u4e00-\u9fa5]{2,}', all_content)
        word_counts = Counter(words)
        analysis.common_phrases = [word for word, count in word_counts.most_common(20)]
        greeting_counts = Counter()
        for msg in messages:
            content = msg.get("cleaned_content", "")
            for greeting in self.greetings:
                if content.startswith(greeting):
                    greeting_counts[greeting] += 1
        analysis.greeting_patterns = [g for g, c in greeting_counts.most_common(5)]
        closing_counts = Counter()
        for msg in messages:
            content = msg.get("cleaned_content", "")
            for closing in self.closings:
                if closing in content[-20:]:
                    closing_counts[closing] += 1
        analysis.closing_patterns = [c for c, count in closing_counts.most_common(5)]
        emojis = self.emoji_pattern.findall(all_content)
        bracket_emojis = re.findall(r'\[([^\]]+)\]', all_content)
        emoji_combined = dict(Counter(emojis).most_common(10))
        for e in bracket_emojis[:10]:
            emoji_combined[f'[{e}]'] = emoji_combined.get(f'[{e}]', 0) + 1
        analysis.emoji_usage = emoji_combined

    def _analyze_response_style(self, messages: List[Dict], analysis: ChatStyleAnalysis):
        all_content = " ".join([msg.get("cleaned_content", "") for msg in messages])
        tone_scores = defaultdict(int)
        for tone, words in self.tone_words.items():
            for word in words:
                if word in all_content:
                    tone_scores[tone] += all_content.count(word)
        if tone_scores:
            analysis.tone = max(tone_scores, key=tone_scores.get)
        else:
            analysis.tone = "中性"
        formal_words = ["您", "请", "感谢", "抱歉", "理解"]
        casual_words = ["你", "咱", "哈", "啦", "嘛", "亲亲"]
        formal_count = sum(all_content.count(w) for w in formal_words)
        casual_count = sum(all_content.count(w) for w in casual_words)
        if formal_count > casual_count * 1.5:
            analysis.formality_level = "正式"
        elif casual_count > formal_count * 1.5:
            analysis.formality_level = "随意"
        else:
            analysis.formality_level = "中等"
        sentences = re.split(r'[.!?。！？~]', all_content)
        sentences = [s.strip() for s in sentences if s.strip()]
        if sentences:
            analysis.avg_sentence_length = sum(len(s) for s in sentences) / len(sentences)
        humor_indicators = ["哈哈", "嘿嘿", "笑哭", "doge", "233", "666"]
        analysis.uses_humor = any(indicator in all_content for indicator in humor_indicators)
        empathy_indicators = ["理解", "明白", "感同身受", "确实", "不容易", "辛苦了", "抱歉"]
        analysis.uses_empathy = any(indicator in all_content for indicator in empathy_indicators)

    def _identify_communication_strategies(self, messages: List[Dict], analysis: ChatStyleAnalysis):
        strategies = []
        strategy_patterns = {
            "先认同后解释": ["理解您的心情", "确实", "不过", "理解亲"],
            "提供多种选择": ["您可以", "或者", "也可以", "亲可以"],
            "强调服务保障": ["我们支持", "保证", "放心", "尽快"],
            "引导好评": ["满意的话", "好评", "支持", "五星"],
            "转移负面情绪": ["抱歉", "理解", "马上为您", "不好意思"],
            "主动提供帮助": ["有什么可以帮您", "请问", "需要", "帮您"],
            "补偿安抚": ["补偿", "优惠", "赠送", "红包"],
        }
        all_content = " ".join([msg.get("cleaned_content", "") for msg in messages])
        for strategy, indicators in strategy_patterns.items():
            if any(indicator in all_content for indicator in indicators):
                strategies.append(strategy)
        analysis.common_strategies = strategies
        conflict_words = ["抱歉", "不好意思", "理解", "马上处理", "给您带来不便"]
        conflict_count = sum(all_content.count(w) for w in conflict_words)
        if conflict_count > 10:
            analysis.conflict_resolution_style = "主动道歉型"
        elif "解释" in all_content or "说明" in all_content:
            analysis.conflict_resolution_style = "耐心解释型"
        else:
            analysis.conflict_resolution_style = "快速解决型"
        persuasion_patterns = {
            "社会认同": ["大家都", "很多客户", "销量"],
            "权威背书": ["官方", "正品", "保证"],
            "稀缺性": ["限时", "限量", "最后"],
            "互惠原则": ["赠送", "优惠", "包邮", "补偿"],
        }
        for technique, indicators in persuasion_patterns.items():
            if any(indicator in all_content for indicator in indicators):
                analysis.persuasion_techniques.append(technique)

    def _extract_mental_models(self, messages: List[Dict], analysis: ChatStyleAnalysis):
        mental_models = []
        all_content = " ".join([msg.get("cleaned_content", "") for msg in messages])
        decision_patterns = [msg.get("cleaned_content", "") for msg in messages
                           if any(w in msg.get("cleaned_content", "") for w in ["建议", "推荐", "可以", "最好", "帮您"])]
        if decision_patterns:
            mental_models.append({
                "name": "客户需求优先",
                "description": "先理解客户具体需求，再提供针对性建议",
                "evidence": decision_patterns[:3],
                "application": "客户咨询时",
                "limitation": "可能需要更多时间了解需求"
            })
        problem_solving = [msg.get("cleaned_content", "") for msg in messages
                         if any(w in msg.get("cleaned_content", "") for w in ["处理", "解决", "马上", "尽快", "拦截"])]
        if problem_solving:
            mental_models.append({
                "name": "快速响应原则",
                "description": "遇到问题立即行动，给客户确定性",
                "evidence": problem_solving[:3],
                "application": "客户投诉或遇到问题时",
                "limitation": "有时可能无法立即解决"
            })
        compensation_patterns = [msg.get("cleaned_content", "") for msg in messages
                               if any(w in msg.get("cleaned_content", "") for w in ["补偿", "退款", "赔偿", "入账"])]
        if compensation_patterns:
            mental_models.append({
                "name": "补偿优先策略",
                "description": "遇到纠纷时优先提供补偿方案，快速化解矛盾",
                "evidence": compensation_patterns[:3],
                "application": "客户投诉或要求赔偿时",
                "limitation": "可能增加运营成本"
            })
        analysis.mental_models = mental_models
        heuristics = []
        if any("亲" in msg.get("cleaned_content", "") for msg in messages):
            heuristics.append("如果客户称呼为'亲'，则使用热情友好的语气")
        if any("抱歉" in msg.get("cleaned_content", "") for msg in messages):
            heuristics.append("如果客户表达不满，先道歉再解释")
        if any("感谢" in msg.get("cleaned_content", "") for msg in messages):
            heuristics.append("每次对话结束都要感谢客户")
        if any("拦截" in msg.get("cleaned_content", "") for msg in messages):
            heuristics.append("售后问题先尝试拦截快递，再安排退款")
        if any("补偿" in msg.get("cleaned_content", "") for msg in messages):
            heuristics.append("客户不满时主动提供小额补偿")
        analysis.decision_heuristics = heuristics

    def _analyze_expression_dna(self, messages: List[Dict], analysis: ChatStyleAnalysis):
        all_content = " ".join([msg.get("cleaned_content", "") for msg in messages])
        question_count = all_content.count("?") + all_content.count("？")
        statement_count = all_content.count(".") + all_content.count("。")
        if question_count > statement_count * 0.5:
            sentence_preference = "多用疑问句，引导客户表达"
        else:
            sentence_preference = "多用陈述句，直接给出答案"
        word_freq = Counter(re.findall(r'[\u4e00-\u9fa5]{2,}', all_content))
        top_words = word_freq.most_common(10)
        avg_msg_length = analysis.avg_message_length
        if avg_msg_length < 20:
            rhythm = "短句为主，简洁明了"
        elif avg_msg_length < 50:
            rhythm = "中等长度，平衡信息量和可读性"
        else:
            rhythm = "长句为主，详细说明"
        certainty_words = ["一定", "肯定", "绝对", "保证", "放心"]
        uncertainty_words = ["可能", "也许", "大概", "应该"]
        certainty_count = sum(all_content.count(w) for w in certainty_words)
        uncertainty_count = sum(all_content.count(w) for w in uncertainty_words)
        if certainty_count > uncertainty_count:
            certainty_style = "确定性表达，给人信心"
        else:
            certainty_style = "谨慎表达，留有余地"
        analysis.expression_dna = {
            "句式偏好": sentence_preference,
            "高频词汇": [word for word, count in top_words],
            "节奏感": rhythm,
            "确定性表达": certainty_style,
            "称呼习惯": "常用'亲'或'亲亲'" if "亲" in all_content else ("常用'您'" if "您" in all_content else "普通称呼"),
            "语气词偏好": self._extract_modal_particles(all_content),
        }

    def _extract_modal_particles(self, content: str) -> List[str]:
        particles = ["哦", "呢", "哈", "啦", "呀", "嘛", "呗", "哇", "哎", "嗯"]
        found = []
        for p in particles:
            count = content.count(p)
            if count > 0:
                found.append(f"{p}({count}次)")
        return sorted(found, key=lambda x: int(x.split('(')[1].replace('次)', '')), reverse=True)[:5]

    def _extract_values_and_anti_patterns(self, messages: List[Dict], analysis: ChatStyleAnalysis):
        all_content = " ".join([msg.get("cleaned_content", "") for msg in messages])
        values = []
        if any(word in all_content for word in ["诚信", "真诚", "实话"]):
            values.append("诚信为本")
        if any(word in all_content for word in ["服务", "满意", "体验", "理解"]):
            values.append("客户至上")
        if any(word in all_content for word in ["质量", "品质", "保证"]):
            values.append("品质优先")
        if any(word in all_content for word in ["效率", "快速", "及时", "尽快", "马上"]):
            values.append("高效响应")
        if any(word in all_content for word in ["补偿", "退款", "入账"]):
            values.append("主动补偿")
        analysis.values = values if values else ["专业服务"]
        anti_patterns = []
        if any(word in all_content for word in ["不会", "不能", "不要", "避免"]):
            anti_patterns.append("避免使用绝对否定表达")
        anti_patterns.append("绝不与客户争吵")
        anti_patterns.append("不推诿责任，主动承担")
        anti_patterns.append("不使用冷冰冰的官方话术")
        analysis.anti_patterns = anti_patterns

    def _generate_source_examples(self, owner_messages: List[Dict], customer_messages: List[Dict], analysis: ChatStyleAnalysis):
        examples = []
        for msg in owner_messages[:15]:
            content = msg.get("cleaned_content", "")
            if len(content) > 5:
                style_feature = "体现回复风格"
                if any(w in content for w in ["抱歉", "不好意思"]):
                    style_feature = "道歉安抚风格"
                elif any(w in content for w in ["亲", "亲亲", "~"]):
                    style_feature = "热情友好风格"
                elif any(w in content for w in ["补偿", "退款", "入账"]):
                    style_feature = "补偿处理风格"
                elif any(w in content for w in ["拦截", "处理", "解决"]):
                    style_feature = "问题解决风格"
                examples.append({
                    "content": content,
                    "context": "客户咨询场景",
                    "style_feature": style_feature
                })
        analysis.source_examples = examples

    def _calculate_distillation_metrics(self, chat_data: Dict, analysis: ChatStyleAnalysis):
        original_size = len(json.dumps(chat_data, ensure_ascii=False))
        distilled_features = {
            "greeting_patterns": analysis.greeting_patterns,
            "closing_patterns": analysis.closing_patterns,
            "common_phrases": analysis.common_phrases,
            "tone": analysis.tone,
            "formality_level": analysis.formality_level,
            "expression_dna": analysis.expression_dna,
            "mental_models": analysis.mental_models,
            "decision_heuristics": analysis.decision_heuristics,
            "common_strategies": analysis.common_strategies,
            "values": analysis.values,
            "anti_patterns": analysis.anti_patterns,
        }
        distilled_size = len(json.dumps(distilled_features, ensure_ascii=False))
        compression_ratio = original_size / distilled_size if distilled_size > 0 else 0
        feature_coverage = 0
        total_features = 8
        if analysis.greeting_patterns: feature_coverage += 1
        if analysis.closing_patterns: feature_coverage += 1
        if analysis.common_phrases: feature_coverage += 1
        if analysis.tone: feature_coverage += 1
        if analysis.mental_models: feature_coverage += 1
        if analysis.expression_dna: feature_coverage += 1
        if analysis.common_strategies: feature_coverage += 1
        if analysis.values: feature_coverage += 1
        analysis.distillation_metrics = {
            "original_data_size_bytes": original_size,
            "distilled_data_size_bytes": distilled_size,
            "compression_ratio": round(compression_ratio, 2),
            "feature_coverage_percent": round(feature_coverage / total_features * 100, 1),
            "owner_message_count": analysis.owner_messages,
            "customer_message_count": analysis.customer_messages,
            "system_message_count": analysis.system_messages,
            "total_message_count": analysis.total_messages,
            "avg_owner_message_length": round(analysis.avg_message_length, 1),
        }

    def generate_skill_markdown(self, analysis: ChatStyleAnalysis, shop_name: str) -> str:
        md = f"""# {shop_name} 店主聊天风格 Skill

> 本 Skill 基于真实聊天历史蒸馏而成，用于指导客服回复风格

## 身份卡

你是{shop_name}的客服代表，秉承店主的沟通风格和服务理念。

## 数据概览

- **总消息数**: {analysis.total_messages}
- **店主消息**: {analysis.owner_messages}
- **客户消息**: {analysis.customer_messages}
- **系统消息**: {analysis.system_messages}
- **蒸馏压缩比**: {analysis.distillation_metrics.get('compression_ratio', 'N/A')}x
- **特征覆盖率**: {analysis.distillation_metrics.get('feature_coverage_percent', 'N/A')}%

## 聊天风格概览

- **语气**: {analysis.tone}
- **正式程度**: {analysis.formality_level}
- **平均回复长度**: {analysis.avg_message_length:.1f} 字
- **平均回复时间**: {analysis.avg_response_time_seconds:.1f} 秒
- **是否使用幽默**: {"是" if analysis.uses_humor else "否"}
- **是否使用共情**: {"是" if analysis.uses_empathy else "否"}

## 心智模型

"""
        for i, model in enumerate(analysis.mental_models, 1):
            md += f"""
### {i}. {model.get('name', '心智模型')}

**描述**: {model.get('description', '')}

**应用场景**: {model.get('application', '')}

**局限性**: {model.get('limitation', '')}

**语料证据**:
"""
            for evidence in model.get('evidence', [])[:2]:
                md += f"> {evidence}\n"
            md += "\n"

        md += """
## 决策启发式

"""
        for i, heuristic in enumerate(analysis.decision_heuristics, 1):
            md += f"{i}. {heuristic}\n"

        md += """
## 表达 DNA

"""
        for key, value in analysis.expression_dna.items():
            if isinstance(value, list):
                md += f"- **{key}**: {', '.join(str(v) for v in value)}\n"
            else:
                md += f"- **{key}**: {value}\n"

        md += """
## 常用话术

### 问候语
"""
        for greeting in analysis.greeting_patterns:
            md += f"- {greeting}\n"

        md += """
### 结束语
"""
        for closing in analysis.closing_patterns:
            md += f"- {closing}\n"

        md += f"""
### 高频短语
"""
        for phrase in analysis.common_phrases[:10]:
            md += f"- {phrase}\n"

        md += """
## 沟通策略

"""
        for strategy in analysis.common_strategies:
            md += f"- {strategy}\n"

        md += f"""
### 冲突解决风格
{analysis.conflict_resolution_style}

### 说服技巧
"""
        for technique in analysis.persuasion_techniques:
            md += f"- {technique}\n"

        md += """
## 价值观

"""
        for value in analysis.values:
            md += f"- {value}\n"

        md += """
## 反模式（避免做的事）

"""
        for anti_pattern in analysis.anti_patterns:
            md += f"- {anti_pattern}\n"

        md += """
## 诚实边界

本 Skill 的局限性：

"""
        for limitation in analysis.limitations:
            md += f"- {limitation}\n"

        if not analysis.limitations:
            md += "- 基于有限样本蒸馏，可能无法覆盖所有场景\n"

        md += """
## 示例对话

"""
        for i, example in enumerate(analysis.source_examples[:8], 1):
            md += f"""
### 示例 {i}

**客服回复**: {example.get('content', '')}

**风格特点**: {example.get('style_feature', '')}

"""

        md += f"""
## 蒸馏效果评估

| 指标 | 值 |
|------|------|
| 原始数据大小 | {analysis.distillation_metrics.get('original_data_size_bytes', 0):,} 字节 |
| 蒸馏后数据大小 | {analysis.distillation_metrics.get('distilled_data_size_bytes', 0):,} 字节 |
| 压缩比 | {analysis.distillation_metrics.get('compression_ratio', 0)}x |
| 特征覆盖率 | {analysis.distillation_metrics.get('feature_coverage_percent', 0)}% |
| 店主消息数 | {analysis.owner_messages} |
| 平均消息长度 | {analysis.distillation_metrics.get('avg_owner_message_length', 0)} 字 |

---

**数据来源**: 基于{shop_name}真实聊天历史蒸馏

**分析时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

**样本数量**: {analysis.owner_messages} 条店主消息（共 {analysis.total_messages} 条消息）
"""
        return md

    def evaluate_distillation(self, chat_data: Dict, analysis: ChatStyleAnalysis) -> Dict[str, Any]:
        evaluation = {
            "feature_retention": {},
            "style_distinctiveness": {},
            "compression_efficiency": {},
            "overall_score": 0,
        }
        conversations = chat_data.get("conversations", [])
        owner_contents = []
        customer_contents = []
        for conv in conversations:
            for msg in conv.get("messages", []):
                content = self._clean_content(msg.get("content", ""))
                msg_type = self._classify_message(msg)
                if msg_type == "owner":
                    owner_contents.append(content)
                elif msg_type == "customer":
                    customer_contents.append(content)
        owner_all = " ".join(owner_contents)
        customer_all = " ".join(customer_contents)
        retention = {}
        for greeting in analysis.greeting_patterns:
            retention[f"问候语_{greeting}"] = greeting in owner_all
        for closing in analysis.closing_patterns:
            retention[f"结束语_{closing}"] = closing in owner_all
        for phrase in analysis.common_phrases[:5]:
            retention[f"高频词_{phrase}"] = phrase in owner_all
        retention["语气判断"] = analysis.tone in owner_all
        feature_retention_rate = sum(1 for v in retention.values() if v) / len(retention) * 100 if retention else 0
        evaluation["feature_retention"] = {
            "details": retention,
            "retention_rate": round(feature_retention_rate, 1),
        }
        owner_words = set(re.findall(r'[\u4e00-\u9fa5]{2,}', owner_all))
        customer_words = set(re.findall(r'[\u4e00-\u9fa5]{2,}', customer_all))
        overlap = owner_words & customer_words
        distinctiveness = (1 - len(overlap) / max(len(owner_words | customer_words), 1)) * 100
        evaluation["style_distinctiveness"] = {
            "owner_unique_words": len(owner_words - customer_words),
            "customer_unique_words": len(customer_words - owner_words),
            "overlap_words": len(overlap),
            "distinctiveness_score": round(distinctiveness, 1),
        }
        metrics = analysis.distillation_metrics
        evaluation["compression_efficiency"] = {
            "original_size": metrics.get("original_data_size_bytes", 0),
            "distilled_size": metrics.get("distilled_data_size_bytes", 0),
            "compression_ratio": metrics.get("compression_ratio", 0),
            "information_retention": metrics.get("feature_coverage_percent", 0),
        }
        overall = (feature_retention_rate * 0.4 + distinctiveness * 0.3 + min(metrics.get("compression_ratio", 0) * 10, 100) * 0.3)
        evaluation["overall_score"] = round(overall, 1)
        return evaluation


def distill_chat_style(chat_history_file: str, shop_name: str, output_file: str = None) -> Tuple[str, ChatStyleAnalysis]:
    distiller = ChatStyleDistiller()
    
    if not os.path.exists(chat_history_file):
        raise ValueError(f"聊天历史文件不存在：{chat_history_file}")
    
    with open(chat_history_file, 'r', encoding='utf-8') as f:
        chat_data = json.load(f)
    
    if not chat_data:
        raise ValueError(f"无法加载聊天历史文件：{chat_history_file}")
    
    analysis = distiller.analyze(chat_data)
    skill_md = distiller.generate_skill_markdown(analysis, shop_name)
    
    evaluation = distiller.evaluate_distillation(chat_data, analysis)
    evaluation_md = "\n\n## 蒸馏效果评估报告\n\n"
    evaluation_md += f"### 特征保留度: {evaluation['feature_retention']['retention_rate']}%\n\n"
    evaluation_md += f"### 风格辨识度: {evaluation['style_distinctiveness']['distinctiveness_score']}%\n\n"
    evaluation_md += f"### 压缩效率: {evaluation['compression_efficiency']['compression_ratio']}x\n\n"
    evaluation_md += f"### 综合评分: {evaluation['overall_score']}/100\n\n"
    
    if output_file:
        os.makedirs(os.path.dirname(output_file) if os.path.dirname(output_file) else '.', exist_ok=True)
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(skill_md)
        print(f"Skill 文档已保存到：{output_file}")
    
    return skill_md, analysis
