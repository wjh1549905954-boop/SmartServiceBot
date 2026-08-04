from ..base_request import BaseRequest
from typing import Dict, Any
from core.tracing import trace


class SendMessage(BaseRequest):
    def __init__(self, shop_id: str, user_id: str, channel_name: str = "pinduoduo"):
        super().__init__(shop_id, user_id, channel_name)
        
        # 检查账户信息是否正确加载
        if not hasattr(self, 'account_name'):
            self.logger.error(f"无法在数据库中找到账户: shop_id={shop_id}, user_id={user_id}")
            raise ValueError("找不到指定的账户信息")

    def send_text(self, recipient_uid, message_content, is_manual=False):
        """
        发送文本消息
        
        Args:
            recipient_uid: 接收者UID
            message_content: 消息内容
            is_manual: 是否为人工回复（默认False，自动回复）
        """
        url = "https://mms.pinduoduo.com/plateau/chat/send_message"
        data = {
            "data": {
                "cmd": "send_message",
                "request_id": self.generate_request_id(),
                "message": {
                    "to": {
                        "role": "user",
                        "uid": recipient_uid
                    },
                    "from": {
                        "role": "mall_cs"
                    },
                    "content": message_content,
                    "msg_id": None,
                    "type": 0,
                    "is_aut": 0,
                    "manual_reply": 1 if is_manual else 0,
                },
            },
            "client": "WEB"
        }

        result = self.post(url, json_data=data)
        if result:
            top_success = result.get("success")
            inner_result = result.get("result", {})

            if top_success:
                error_code = inner_result.get("error_code")
                error_msg = inner_result.get("error", inner_result.get("error_msg", ""))

                if error_code is not None and error_code != 0:
                    self.logger.error(
                        f"发送文本消息失败: error_code={error_code}, "
                        f"error_msg={error_msg}, "
                        f"content={message_content[:30]}..."
                    )
                    return False

                self.logger.info(
                    f"发送文本消息成功: content={message_content[:30]}..., "
                    f"recipient={recipient_uid}, is_manual={is_manual}"
                )
                return True

            inner_error_code = inner_result.get("error_code")
            inner_error_msg = inner_result.get("error", inner_result.get("error_msg", str(inner_result)))
            self.logger.error(
                f"发送文本消息失败: top_success=False, "
                f"error_code={inner_error_code}, "
                f"error_msg={inner_error_msg}, "
                f"content={message_content[:30]}..."
            )
            return False

        self.logger.error(f"发送文本消息失败: API请求未返回有效响应")
        return False

 
        
    @trace("SendMessage", "send_image", extract_params=["recipient_uid", "image_url"])
    def send_image(self, recipient_uid, image_url):
        """
        发送图片消息
        """
        url = "https://mms.pinduoduo.com/plateau/chat/send_message"
        data = {
            "data": {
                "cmd": "send_message",
                "request_id": self.generate_request_id(),
                "message": {
                    "to": {
                        "role": "user",
                        "uid": recipient_uid
                    },
                    "from": {
                        "role": "mall_cs"
                    },
                    "content": image_url,
                    "msg_id": None,
                    "chat_type": "cs",
                    "type": 1,
                    "is_aut": 0,
                    "manual_reply": 1,
                }
            },
            "client": "WEB"
        }

        result = self.post(url, json_data=data)
        if result:
            self.logger.debug(f"发送图片消息成功: {result}")
            return result


    @trace("SendMessage", "send_goods_card", extract_params=["recipient_uid", "goods_id"])
    def send_mallGoodsCard(self, recipient_uid, goods_id, biz_type: int = 2):
        """
        发送商城商品卡片消息

        Args:
            recipient_uid: 接收消息的用户UID
            goods_id: 商品ID
            biz_type: 业务类型，默认2（客服推荐商品）
            
        Returns:
            dict: 发送结果
        """
        anti_content = self.cookies.get('anti_content') or self.cookies.get('anti-content', '')
        
        # 如果有anti_content，使用商品卡片API
        if anti_content:
            url = "https://mms.pinduoduo.com/plateau/message/send/mallGoodsCard"
            data = {
                "uid": recipient_uid,
                "goods_id": goods_id,
                "biz_type": biz_type
            }

            headers = {
                "accept": "application/json, text/plain, */*",
                "accept-language": "zh-CN,zh;q=0.9,en;q=0.8",
                "anti-content": anti_content,
                "content-type": "application/json;charset=UTF-8",
                "origin": "https://mms.pinduoduo.com",
                "priority": "u=1, i",
                "referer": "https://mms.pinduoduo.com/chat-merchant/index.html",
                "sec-ch-ua": '"Chromium";v="146", "Not-A.Brand";v="24", "Google Chrome";v="146"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-origin",
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36",
            }

            result = self.post(url, json_data=data, headers=headers)
            if result:
                if result.get("success"):
                    self.logger.info(f"商品卡片发送成功: goods_id={goods_id}, to={recipient_uid}, biz_type={biz_type}")
                    return result
                else:
                    error_msg = result.get('error_msg', result.get('result', {}).get('error', '未知错误'))
                    self.logger.error(f"商品卡片发送失败: {error_msg}, goods_id={goods_id}")
                    # 卡片发送失败，尝试用文本链接
                    return self._send_goods_link_as_text(recipient_uid, goods_id)
            else:
                self.logger.error(f"商品卡片发送请求失败: goods_id={goods_id}, to={recipient_uid}")
                return self._send_goods_link_as_text(recipient_uid, goods_id)
        
        else:
            # 没有anti_content，使用文本消息发送商品链接
            self.logger.warning(f"anti_content为空，使用文本链接方式发送商品: goods_id={goods_id}")
            return self._send_goods_link_as_text(recipient_uid, goods_id)
    
    def _send_goods_link_as_text(self, recipient_uid, goods_id):
        """
        使用文本消息发送商品链接（备选方案）
        
        Args:
            recipient_uid: 接收消息的用户UID
            goods_id: 商品ID
            
        Returns:
            dict: 发送结果
        """
        # 构建商品链接
        goods_link = f"https://mobile.yangkeduo.com/goods.html?goods_id={goods_id}"
        
        # 发送文本消息
        url = "https://mms.pinduoduo.com/plateau/chat/send_message"
        data = {
            "data": {
                "cmd": "send_message",
                "request_id": self.generate_request_id(),
                "message": {
                    "to": {
                        "role": "user",
                        "uid": recipient_uid
                    },
                    "from": {
                        "role": "mall_cs"
                    },
                    "content": goods_link,
                    "msg_id": None,
                    "type": 0,
                    "is_aut": 0,
                    "manual_reply": 1,
                },
            },
            "client": "WEB"
        }

        result = self.post(url, json_data=data)
        if result and result.get("success"):
            self.logger.info(f"商品链接文本发送成功: goods_id={goods_id}, to={recipient_uid}")
            return {"success": True, "method": "text_link", "goods_id": goods_id}
        else:
            error_msg = result.get('result', {}).get('error', '发送失败') if result else "请求失败"
            self.logger.error(f"商品链接文本发送失败: {error_msg}, goods_id={goods_id}")
            return {"success": False, "error": error_msg, "goods_id": goods_id}


    def getAssignCsList(self):
        """
        获取分配的客服列表
        """
        url = "https://mms.pinduoduo.com/latitude/assign/getAssignCsList"
        data = {"wechatCheck": True}
        
        result = self.post(url, json_data=data)
        if result and result.get('success'):
            return result['result']['csList']
        else:
            error_msg = result.get('result', {}).get('error') if result else "请求失败"
            self.logger.error(f"获取分配的客服列表失败: {error_msg}")
            return None


    def move_conversation(self, recipient_uid, cs_uid):
        """
        转移会话
        """
        url = "https://mms.pinduoduo.com/plateau/chat/move_conversation"
        data = {
            "data": {
                "cmd": "move_conversation",
                "request_id": self.generate_request_id(),
                "conversation": {
                    "csid": cs_uid,
                    "uid": recipient_uid,
                    "need_wx": False,
                    "remark": "无原因直接转移"
                }
            },
            "client": "WEB"
        }
        
        result = self.post(url, json_data=data)
        if result:
            self.logger.debug(f"转移会话成功: {result}")
            return result
