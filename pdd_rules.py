# 拼多多客服规则配置

from typing import List, Dict, Set
from dataclasses import dataclass


@dataclass
class PenaltyRule:
    """处罚规则"""
    name: str  # 规则名称
    description: str  # 规则描述
    penalty: str  # 处罚说明
    severity: str  # 严重程度: critical/high/medium/low


# 拼多多客服红线规则
PDD_SERVICE_RULES: List[PenaltyRule] = [
    PenaltyRule(
        name="禁止第三方平台导流",
        description="严禁说淘宝、天猫、京东等其他购物平台的字眼，严禁发送其他平台的链接",
        penalty="罚款10万元",
        severity="critical"
    ),
    PenaltyRule(
        name="禁止引导其他交易方式",
        description="严禁和买家提供具体地址上门提货，只能网上下单。严禁添加买家手机号、座机号、微信号等",
        penalty="罚款10万元",
        severity="critical"
    ),
    PenaltyRule(
        name="禁止辱骂消费者",
        description="禁止辱骂、冷漠对待消费者，需保持礼貌和尊重",
        penalty="罚款100元（直接赔付给消费者）",
        severity="high"
    ),
    PenaltyRule(
        name="有效回复率要求",
        description="8:00到23:00时间段咨询的顾客，需在60分钟内回复。若当天咨询人数超过100，且有效回复率低于50%，就会罚款",
        penalty="罚款1000元",
        severity="high"
    ),
    PenaltyRule(
        name="禁止使用敏感词汇",
        description="不能说最好、第一、顶级、绝对、极致等敏感词",
        penalty="平台警告或罚款",
        severity="medium"
    ),
    PenaltyRule(
        name="必须提供发票",
        description="不能拒绝客户的开票需求，可以引导开收据但不能完全拒绝",
        penalty="平台处罚",
        severity="medium"
    ),
    PenaltyRule(
        name="禁止泄露买家信息",
        description="不能将买家完整的电话号码发出去",
        penalty="平台警告",
        severity="high"
    ),
]


# 敏感词分类及替代建议
SENSITIVE_WORD_CATEGORIES: Dict[str, Dict] = {
    "第三方平台": {
        "words": ["淘宝", "天猫", "京东", "蘑菇街", "微信", "QQ", "支付宝"],
        "replacement": "平台",
        "rule": "用'平台'代替，或者说'我们平台'"
    },
    "最系列": {
        "words": ["最好", "最棒", "最佳", "最好用", "最适合"],
        "replacement": "很不错",
        "rule": "用'很不错'、'很受欢迎'代替"
    },
    "绝对系": {
        "words": ["绝对", "绝对好", "绝对没问题", "绝对不会"],
        "replacement": "非常",
        "rule": "用'非常'、'很'代替"
    },
    "第一系": {
        "words": ["第一", "行业第一", "排名第一", "第一名"],
        "replacement": "领先",
        "rule": "用'领先'、'很受欢迎'代替"
    },
    "唯一系": {
        "words": ["唯一", "唯一选择", "唯一推荐"],
        "replacement": "特别",
        "rule": "用'特别'、'非常值得'代替"
    },
    "价格系": {
        "words": ["最低价", "最便宜", "全网最低价"],
        "replacement": "很实惠",
        "rule": "用'很实惠'、'性价比高'代替"
    },
    "宝贝称呼": {
        "words": ["宝贝"],
        "replacement": "商品/产品",
        "rule": "用'商品'或'产品'代替"
    },
    "其他交易方式": {
        "words": ["转账", "线下", "刷单", "电话", "加微信", "加QQ", "上门提货"],
        "replacement": "平台交易",
        "rule": "引导用户在平台完成交易"
    }
}


# 敏感词 → 替换词 的精确映射（单一数据源）
# ponytail: 之前 ai_handler._get_replacement 内联了一份并与之漂移，现统一至此
SENSITIVE_WORD_REPLACEMENTS: Dict[str, str] = {
    # 第三方平台
    "淘宝": "平台", "天猫": "平台", "京东": "平台", "蘑菇街": "平台",
    "唯品会": "平台", "苏宁": "平台", "当当": "平台", "小红书": "平台",
    "闲鱼": "平台", "转转": "平台", "考拉": "平台", "网易严选": "平台",
    "某宝": "平台", "某东": "平台", "某猫": "平台",
    "天猫同款": "同款", "京东同款": "同款",
    # 社交/支付平台
    "微信": "平台", "QQ": "平台", "支付宝": "平台",
    "财付通": "平台", "云闪付": "平台",
    # 最系列
    "最好": "很不错", "最棒": "很不错", "最佳": "很不错",
    "最好用": "很好用", "最适合": "很适合", "最便宜": "很实惠",
    "最低价": "很实惠", "最优惠": "很划算", "最新": "新款",
    "最全": "很全", "最大": "很大", "最小": "很小",
    "最强": "很强", "最安全": "很安全",
    # 绝对系列
    "绝对": "非常", "绝对好": "非常不错", "绝对没问题": "基本没问题",
    "绝对不会": "基本不会", "绝对安全": "很安全", "绝对正品": "正品保障",
    "绝对有效": "很有效", "绝对可靠": "很可靠", "绝对放心": "放心",
    # 第一系列
    "第一": "领先", "行业第一": "行业领先", "排名第一": "排名靠前",
    "第一名": "名列前茅", "全国第一": "全国领先", "全球第一": "全球领先",
    "销量第一": "销量领先", "口碑第一": "口碑很好", "第一品牌": "知名品牌",
    # 全网系列
    "全网最低": "价格很实惠", "全网最便宜": "价格很实惠",
    "全网独家": "特色商品", "全网首发": "新品上市",
    "全网销量第一": "销量领先", "全网第一": "领先",
    # 终极系列
    "顶级": "很不错", "极致": "很好", "终极": "很好",
    "巅峰": "很高", "极品": "很不错", "顶级品质": "高品质",
    # 唯一系列
    "唯一": "特别", "唯一选择": "很好的选择", "唯一推荐": "特别推荐",
    "独家": "特色", "独家秘方": "特色配方",
    # 价格系列
    "史上最低": "价格很实惠", "史上最便宜": "价格很实惠",
    "史无前例": "很难得", "空前绝后": "很难得",
    "零风险": "风险很低", "包赚": "收益不错", "稳赚": "收益稳定", "暴利": "收益好",
    # 引导其他交易方式
    "加微信": "在平台联系", "加QQ": "在平台联系", "加我": "在平台联系",
    "加好友": "在平台联系", "加V": "在平台联系",
    "微信支付": "平台付款", "QQ钱包": "平台付款",
    "线下交易": "线上下单", "上门提货": "线上下单",
    "转账": "平台付款", "汇款": "平台付款", "打款": "平台付款",
    "私聊": "平台内联系", "私信": "平台内联系",
    # 宝贝称呼
    "宝贝": "商品",
    # 刷单相关
    "刷单": "正常下单", "刷好评": "正常评价", "刷销量": "正常销售",
    # 辱骂用语 - 替换为空
    "傻逼": "", "滚": "", "去死": "", "白痴": "",
    "脑残": "", "废物": "", "神经病": "", "变态": "",
    # 诱导性词汇
    "限时免费": "优惠活动", "免费送": "活动赠送",
    "零元购": "优惠活动", "白拿": "优惠活动",
    "马上抢": "欢迎选购", "不买后悔": "值得考虑",
    "错过再等一年": "机会难得",
}


# AI回复红线 - 绝对不能违反的规则
AI_REPLY_RED_LINES: List[str] = [
    "绝对不能提及第三方平台名称（淘宝、天猫、京东、微信、QQ等）",
    "绝对不能引导用户到其他平台交易",
    "绝对不能添加用户手机号、微信号等联系方式",
    "绝对不能使用'最好'、'第一'、'绝对'等敏感词汇",
    "绝对不能辱骂或冷漠对待用户",
    "绝对不能泄露其他用户的完整信息",
    "不能拒绝用户的发票需求",
    "不能引导用户线下交易或上门提货",
]


# 推荐回复策略
RECOMMENDED_STRATEGIES: Dict[str, str] = {
    "遇到生气用户": "先让顾客冷静，表达尊重理解，商量解决方案，提供解决方案，及时行动",
    "遇到无理取闹用户": "不要威胁要举报拉黑，直接拉黑或举报该顾客",
    "产品比较好": "使用'很不错'、'很受欢迎'、'性价比高'等表述",
    "询问发票": "告知可以开发票，如额度紧张引导开收据但不完全拒绝",
    "询问运费": "告知平台支持多种支付方式，但不要在消息中出现支付宝、微信等字眼",
    "核对地址": "核对地址时不要发送用户完整电话号码",
    "售后问题": "【重要】当客户反映产品问题时，必须先表达歉意和安抚客户情绪，例如'非常抱歉给您带来不便'、'我理解您的心情'等，然后再询问具体情况并提供解决方案。不要直接说退款，要先了解问题并尝试解决，最后才考虑退款选项。",
    "产品质量问题": "【重要】必须先道歉和安抚，表达对客户体验的重视，然后询问具体问题详情，主动提出解决方案（如换货、补发等），最后才提及退款选项。禁止直接说'给您退款'。",
    "客户投诉": "先认真倾听客户诉求，表达歉意和理解，然后提供合理的解决方案，确保客户满意后再结束对话。",
}


def get_pdd_rules() -> List[Dict[str, str]]:
    """获取所有拼多多客服规则"""
    return [
        {
            "name": rule.name,
            "description": rule.description,
            "penalty": rule.penalty,
            "severity": rule.severity
        }
        for rule in PDD_SERVICE_RULES
    ]


def get_sensitive_words() -> Dict[str, List[str]]:
    """获取所有敏感词分类"""
    return {
        category: data["words"]
        for category, data in SENSITIVE_WORD_CATEGORIES.items()
    }


def get_replacement_suggestion(word: str) -> Dict[str, str]:
    """获取敏感词替换建议"""
    for category, data in SENSITIVE_WORD_CATEGORIES.items():
        if word in data["words"]:
            return {
                "replacement": data["replacement"],
                "rule": data["rule"]
            }
    return {}


def check_red_lines(text: str) -> List[str]:
    """检查文本是否违反红线规则"""
    violations = []
    for red_line in AI_REPLY_RED_LINES:
        # 检查是否包含第三方平台名称
        if any(platform in text for platform in ["淘宝", "天猫", "京东", "微信", "QQ", "支付宝"]):
            violations.append("禁止提及第三方平台名称")
        # 检查敏感词
        if any(word in text for word in ["最好", "第一", "绝对", "顶级", "极致"]):
            violations.append("禁止使用敏感词汇")
        break  # 简化检查，实际应该逐条检查
    return violations


if __name__ == "__main__":
    # ponytail self-check: 敏感词替换映射非空且关键映射正确
    assert SENSITIVE_WORD_REPLACEMENTS, "替换映射不应为空"
    assert SENSITIVE_WORD_REPLACEMENTS["淘宝"] == "平台"
    assert SENSITIVE_WORD_REPLACEMENTS["最好"] == "很不错"
    assert SENSITIVE_WORD_REPLACEMENTS["绝对"] == "非常"
    assert SENSITIVE_WORD_REPLACEMENTS["宝贝"] == "商品"
    # check_and_filter 会替换这些词，验证替换结果非空（除辱骂类映射为空串）
    assert SENSITIVE_WORD_REPLACEMENTS["刷单"] == "正常下单"
    print(f"pdd_rules self-check OK: {len(SENSITIVE_WORD_REPLACEMENTS)} 条替换映射")
