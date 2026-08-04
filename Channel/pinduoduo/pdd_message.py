"""
拼多多消息处理类
"""
import json
from bridge.context import  ContextType
from Message.message import ChatMessage
from utils.logger_loguru import get_logger

logger = get_logger(__name__)

PDD_SYSTEM_KEYWORDS = [
    "不要长时间不理多多",
    "本次服务结束",
    "为您服务是我的荣幸",
    "系统会在60秒后结束服务",
    "茫茫人海，多多就找不到您了",
    "欢迎下次咨询",
    "会话已结束",
    "会话超时",
    "客服已离线",
]

class BaseMessageHandler:
    def __init__(self, msg):
        self.msg = msg
        self.data = msg.get("message",{})
    def get_basic_info(self):
        """获取基础信息"""
        return {
            "msg_id": self.data.get("msg_id"),
            "nickname": self.data.get("nickname"),
            "from_role": self.data.get("from",{}).get("role"),
            "from_uid": self.data.get("from",{}).get("uid"),
            "to_role": self.data.get("to",{}).get("role"),
            "to_uid": self.data.get("to",{}).get("uid"),
            "timestamp": self.data.get("time"),
        }

        
class MessageTypeHandler:
    """消息类型处理类"""
    @staticmethod
    def handle_text(msg_data):
        """处理文本消息"""
        return ContextType.TEXT,msg_data.get("message",{}).get("content")

    @staticmethod
    def handle_image(msg_data):
        """处理图片消息"""
        image_url = msg_data.get("message",{}).get("content")
        return ContextType.IMAGE,image_url

    @staticmethod
    def handle_video(msg_data):
        """处理视频消息"""
        video_url = msg_data.get("message",{}).get("content")
        return ContextType.VIDEO,video_url

    @staticmethod
    def handle_emotion(msg_data):
        """处理表情消息"""
        emotion_data = msg_data.get("info",{}).get("description")
        return ContextType.EMOTION,emotion_data

    @staticmethod
    def handle_withdraw(msg_data):
        """处理撤回消息"""
        withdraw_hint = msg_data.get("info",{}).get("withdraw_hint")
        return ContextType.WITHDRAW,withdraw_hint

    @staticmethod
    def _extract_goods_info(msg_data):
        """通用商品信息提取 - 多路径探索"""
        info = msg_data.get("message",{}).get("info",{})
        
        goods_id = info.get("goodsID") or info.get("goods_id") or info.get("id")
        goods_name = info.get("goodsName") or info.get("goods_name") or info.get("name")
        goods_price = info.get("goodsPrice") or info.get("price")
        goods_thumb_url = info.get("goodsThumbUrl") or info.get("thumb_url") or info.get("imageUrl")
        link_url = info.get("linkUrl") or info.get("url")
        goods_spec = info.get("spec") or info.get("goodsSpec")
        
        if not goods_id and not goods_name:
            data_info = info.get("data", {})
            if isinstance(data_info, dict):
                goods_id = goods_id or data_info.get("goodsID") or data_info.get("goods_id") or data_info.get("id")
                goods_name = goods_name or data_info.get("goodsName") or data_info.get("goods_name") or data_info.get("name")
                goods_price = goods_price or data_info.get("goodsPrice") or data_info.get("price")
                goods_spec = goods_spec or data_info.get("spec")
        
        if not goods_id and not goods_name:
            content = msg_data.get("message",{}).get("content","")
            if isinstance(content, str):
                try:
                    content_data = json.loads(content)
                    if isinstance(content_data, dict):
                        goods_id = goods_id or content_data.get("goodsID") or content_data.get("goods_id")
                        goods_name = goods_name or content_data.get("goodsName") or content_data.get("goods_name")
                        goods_price = goods_price or content_data.get("goodsPrice") or content_data.get("price")
                        goods_spec = goods_spec or content_data.get("spec")
                except (json.JSONDecodeError, TypeError):
                    if "yangkeduo" in content or "pinduoduo" in content:
                        link_url = content
        
        if not goods_id and not goods_name and not link_url:
            logger.debug(f"商品信息提取失败，原始info: {json.dumps(info, ensure_ascii=False)[:300]}")
            logger.debug(f"原始message: {json.dumps(msg_data.get('message',{}), ensure_ascii=False)[:500]}")
        
        goods_info = {
            "goods_id": goods_id,
            "goods_name": goods_name,
            "goods_price": goods_price,
            "goods_thumb_url": goods_thumb_url,
            "link_url": link_url,
        }
        if goods_spec:
            goods_info["goods_spec"] = goods_spec
        return goods_info

    @staticmethod
    def handle_goods_inquiry(msg_data):
        """处理商品咨询消息"""
        goods_info = MessageTypeHandler._extract_goods_info(msg_data)
        return ContextType.GOODS_INQUIRY, goods_info

    @staticmethod
    def handle_goods_card(msg_data):
        """处理商品卡片消息"""
        goods_info = MessageTypeHandler._extract_goods_info(msg_data)
        return ContextType.GOODS_CARD, goods_info

    @staticmethod
    def handle_goods_spec(msg_data):
        """咨询商品规格"""
        info = msg_data.get("message",{}).get("info",{})
        data_info = info.get("data", {})
        if not isinstance(data_info, dict):
            data_info = {}
        goods_info = {
            "goods_id": data_info.get("goodsID") or info.get("goodsID"),
            "goods_name": data_info.get("goodsName") or info.get("goodsName"),
            "goods_price": data_info.get("goodsPrice") or info.get("goodsPrice"),
            "goods_spec": data_info.get("spec") or info.get("spec"),
        }
        return ContextType.GOODS_SPEC,goods_info

    @staticmethod
    def handle_order_info(msg_data):
        """处理订单信息消息"""
        order_info = {
            "order_id": msg_data.get("message",{}).get("info",{}).get("orderSequenceNo"),
            "goods_id": msg_data.get("message",{}).get("info",{}).get("goodsID"),
            "goods_name": msg_data.get("message",{}).get("info",{}).get("goodsName"),
            "afterSalesStatus": msg_data.get("message",{}).get("info",{}).get("afterSalesStatus"),
            "afterSalesType": msg_data.get("message",{}).get("info",{}).get("afterSalesType"),
            "spec": msg_data.get("message",{}).get("info",{}).get("spec"),
        }
        return ContextType.ORDER_INFO,order_info
    
    @staticmethod
    def handle_mall_system_msg(msg_data):
        """处理商城消息"""
        system_msg = {
            "user_id":msg_data.get("message",{}).get("data",{}).get("user_id"),
        }
        return ContextType.MALL_SYSTEM_MSG,system_msg


    @staticmethod
    def handle_auth(msg_data):
        """处理认证消息"""
        auth_info = {
            "uid":msg_data.get("uid"),
            "result":msg_data.get("auth",{}).get("result"),
            "status":msg_data.get("status"),
        }
        return ContextType.AUTH,auth_info

    @staticmethod
    def handle_transfer(msg_data):
        """处理转接消息"""
        transfer_info = {
            "from_uid":msg_data.get("message",{}).get("from",{}).get("uid"),
            "to_uid":msg_data.get("message",{}).get("to",{}).get("uid")
        }
        return ContextType.TRANSFER,transfer_info


def _is_pdd_system_message(msg_data) -> bool:
    """判断是否为拼多多系统消息（非消费者消息）"""
    message = msg_data.get("message", {})
    from_role = message.get("from", {}).get("role", "")
    
    if from_role in ("system", "mall_system", "platform"):
        return True
    
    content = message.get("content", "")
    if isinstance(content, str):
        for kw in PDD_SYSTEM_KEYWORDS:
            if kw in content:
                return True
    
    return False


class PDDChatMessage(ChatMessage):
    """拼多多消息实现类"""
    
    def __init__(self, msg):
        super().__init__(msg)
        self.msg = msg
        self.base_handler = BaseMessageHandler(msg)
        basic_info = self.base_handler.get_basic_info()
        self.msg_id = basic_info.get("msg_id")
        self.nickname = basic_info.get("nickname")
        self.from_user = basic_info.get("from_role")
        self.from_uid = basic_info.get("from_uid")
        self.to_user = basic_info.get("to_role")
        self.to_uid = basic_info.get("to_uid")
        
        if self.from_user == "mall_cs":
            self.user_msg_type = ContextType.MALL_CS
            self.content = self.msg.get("message",{}).get("content")
            return
        
        if _is_pdd_system_message(msg):
            self.user_msg_type = ContextType.SYSTEM_HINT
            self.content = self.msg.get("message",{}).get("content", "")
            logger.debug(f"识别为系统消息，跳过: {str(self.content)[:100]}")
            return
        
        self._process_message()
        
    def _process_message(self):
        """处理消息"""
        self.msg_type=self.msg.get("response")
        if self.msg_type == "push":
            user_msg_type=self.msg.get("message",{}).get("type")
            if user_msg_type == 0:
                sub_type=self.msg.get("message",{}).get("sub_type")
                if sub_type == 1:
                    self.user_msg_type,self.content = MessageTypeHandler.handle_order_info(self.msg)
                elif sub_type == 0:
                    self.user_msg_type,self.content = MessageTypeHandler.handle_goods_inquiry(self.msg)
                else:
                    self.user_msg_type,self.content = MessageTypeHandler.handle_text(self.msg)
            elif user_msg_type == 1:
                self.user_msg_type,self.content = MessageTypeHandler.handle_image(self.msg)
            elif user_msg_type == 14:
                self.user_msg_type,self.content = MessageTypeHandler.handle_video(self.msg)
            elif user_msg_type == 1002:
                self.user_msg_type,self.content = MessageTypeHandler.handle_withdraw(self.msg)
            elif user_msg_type == 5:
                self.user_msg_type,self.content = MessageTypeHandler.handle_emotion(self.msg)
            elif user_msg_type == 64:
                self.user_msg_type,self.content = MessageTypeHandler.handle_goods_spec(self.msg)
            elif user_msg_type == 24:
                self.user_msg_type,self.content = MessageTypeHandler.handle_transfer(self.msg)
            elif user_msg_type in (2, 3, 6, 7, 8, 9, 10, 11, 12, 13):
                self.user_msg_type,self.content = MessageTypeHandler.handle_goods_card(self.msg)
            else:
                info = self.msg.get("message",{}).get("info",{})
                if info and (info.get("goodsID") or info.get("goodsName") or info.get("goods_id") or info.get("goods_name")):
                    self.user_msg_type,self.content = MessageTypeHandler.handle_goods_card(self.msg)
                else:
                    content = self.msg.get("message",{}).get("content","")
                    if isinstance(content, str) and ("yangkeduo" in content or "pinduoduo" in content):
                        self.user_msg_type = ContextType.GOODS_CARD
                        self.content = {"link_url": content}
                    else:
                        self.user_msg_type = ContextType.SYSTEM_STATUS
                        self.content = f"不支持的消息类型: {user_msg_type}"
        elif self.msg_type == "auth":
            self.user_msg_type,self.content = MessageTypeHandler.handle_auth(self.msg)
        elif self.msg_type == "mall_system_msg":
            self.user_msg_type,self.content = MessageTypeHandler.handle_mall_system_msg(self.msg)
        else:
            self.user_msg_type = ContextType.SYSTEM_STATUS
            self.content = f"不支持的消息类型: {self.msg_type}"
