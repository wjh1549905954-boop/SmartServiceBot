"""
聊天历史演示数据生成器 - 用于测试店主风格蒸馏功能
实际生产环境需要对接拼多多官方 API
"""
import json
import random
from datetime import datetime, timedelta
from typing import Dict, List
from utils.logger_loguru import get_logger


class DemoChatHistoryGenerator:
    """演示聊天历史生成器"""
    
    def __init__(self, shop_name: str = "测试店铺"):
        self.shop_name = shop_name
        self.logger = get_logger("DemoChatHistory")
        
        # 常用客服回复模板
        self.greetings = ["亲，您好！", "在的，亲~", "您好，有什么可以帮您？", "亲，欢迎光临~"]
        self.closings = ["感谢光临！", "有问题随时联系哦~", "祝您生活愉快！", "欢迎下次光临~"]
        self.empathy = ["理解您的心情", "确实很抱歉", "给您带来不便了", "马上为您处理"]
        self.solutions = ["马上为您处理", "马上安排发货", "立即为您处理", "尽快为您解决"]
        
    def generate_demo_conversations(self, shop_id: str, days: int = 30, num_conversations: int = 20) -> List[Dict]:
        """生成演示对话数据
        
        Args:
            shop_id: 店铺 ID
            days: 天数
            num_conversations: 对话数量
            
        Returns:
            对话列表
        """
        conversations = []
        
        for i in range(num_conversations):
            uid = f"user_{random.randint(1000, 9999)}"
            nickname = f"用户{random.randint(1000, 9999)}"
            
            # 生成对话时间（最近 days 天内）
            base_time = datetime.now() - timedelta(days=random.randint(0, days))
            
            messages = []
            
            # 客户先发消息
            customer_msg = self._generate_customer_message()
            messages.append({
                "msg_id": f"msg_{i}_1",
                "time": int(base_time.timestamp() * 1000),
                "from_role": "user",
                "from_uid": uid,
                "to_role": "mall_cs",
                "to_uid": shop_id,
                "type": "text",
                "content": customer_msg,
                "is_owner": False
            })
            
            # 客服回复
            reply_time = base_time + timedelta(seconds=random.randint(10, 300))
            owner_msg = self._generate_owner_reply(customer_msg)
            messages.append({
                "msg_id": f"msg_{i}_2",
                "time": int(reply_time.timestamp() * 1000),
                "from_role": "mall_cs",
                "from_uid": shop_id,
                "to_role": "user",
                "to_uid": uid,
                "type": "text",
                "content": owner_msg,
                "is_owner": True
            })
            
            # 可能有更多对话
            if random.random() > 0.5:
                for j in range(random.randint(1, 3)):
                    msg_time = reply_time + timedelta(seconds=random.randint(30, 600))
                    if j % 2 == 0:
                        # 客户消息
                        messages.append({
                            "msg_id": f"msg_{i}_{j+3}",
                            "time": int(msg_time.timestamp() * 1000),
                            "from_role": "user",
                            "from_uid": uid,
                            "to_role": "mall_cs",
                            "to_uid": shop_id,
                            "type": "text",
                            "content": self._generate_customer_message(),
                            "is_owner": False
                        })
                    else:
                        # 客服消息
                        messages.append({
                            "msg_id": f"msg_{i}_{j+3}",
                            "time": int(msg_time.timestamp() * 1000),
                            "from_role": "mall_cs",
                            "from_uid": shop_id,
                            "to_role": "user",
                            "to_uid": uid,
                            "type": "text",
                            "content": self._generate_owner_reply(""),
                            "is_owner": True
                        })
            
            conversations.append({
                "uid": uid,
                "nickname": nickname,
                "messages": messages
            })
        
        self.logger.info(f"生成了 {len(conversations)} 个演示对话")
        return conversations
    
    def _generate_customer_message(self) -> str:
        """生成客户消息"""
        messages = [
            "这个多少钱？",
            "什么时候发货？",
            "有优惠吗？",
            "质量怎么样？",
            "是正品吗？",
            "可以便宜点吗？",
            "发什么快递？",
            "多久能到？",
            "有现货吗？",
            "怎么购买？"
        ]
        return random.choice(messages)
    
    def _generate_owner_reply(self, customer_msg: str) -> str:
        """生成客服回复"""
        greeting = random.choice(self.greetings)
        empathy = random.choice(self.empathy)
        solution = random.choice(self.solutions)
        closing = random.choice(self.closings)
        
        templates = [
            f"{greeting} {solution}~",
            f"{greeting} {empathy}，{solution}",
            f"{greeting} 我们支持 7 天无理由退换，请放心购买~",
            f"{greeting} 全国包邮，48 小时内发货~",
            f"{empathy}，马上为您处理！{closing}",
            f"{greeting} 商品都是正品保证，支持验货~",
        ]
        
        return random.choice(templates)


def generate_demo_chat_history(shop_id: str, shop_name: str, days: int = 30) -> str:
    """生成演示聊天历史并保存
    
    Args:
        shop_id: 店铺 ID
        shop_name: 店铺名称
        days: 天数
        
    Returns:
        保存的文件路径
    """
    from Channel.pinduoduo.utils.API.chat_history import ChatHistoryStorage
    
    generator = DemoChatHistoryGenerator(shop_name)
    conversations = generator.generate_demo_conversations(shop_id, days, num_conversations=20)
    
    storage = ChatHistoryStorage()
    filepath = storage.save_chat_history(shop_id, conversations)
    
    return filepath