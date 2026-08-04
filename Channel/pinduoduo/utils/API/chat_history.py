"""
历史聊天记录获取模块 - 从拼多多平台获取店铺的历史聊天记录
用于店主风格蒸馏分析
"""
import json
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from Channel.pinduoduo.utils.base_request import BaseRequest
from utils.logger_loguru import get_logger


class ChatHistoryFetcher(BaseRequest):
    """历史聊天记录获取器"""
    
    def __init__(self, shop_id: str, user_id: str, channel_name: str = "pinduoduo",
                 cookies: dict = None, skip_relogin: bool = True):
        super().__init__(shop_id, user_id, channel_name, 
                        skip_relogin=skip_relogin, cookies=cookies)
        self.logger = get_logger("ChatHistoryFetcher")
        
        if not self.cookies:
            self.logger.debug(f"ChatHistoryFetcher 初始化时未获取到有效cookies (shop_id={shop_id})")
        elif not hasattr(self, 'account_name'):
            self.logger.debug(f"ChatHistoryFetcher 无法在数据库中找到指定账户信息")
    
    def get_conversation_list(self, page: int = 1, size: int = 50) -> Optional[List[Dict]]:
        """获取会话列表
        
        端点优先级：
        1. POST latitude/search/message/getMessagesUsers (pageNum + 毫秒时间戳) ← 已验证可用
        2. POST latitude/search/message/getConvUsers (回退)
        3. HTML页面解析  mms-chat/search (最终回退)
        """
        if not self.cookies:
            self.logger.info(f"[会话列表] 无可用cookies，跳过HTTP API检测")
            return None
        
        headers = self.default_headers.copy()
        headers['Content-Type'] = 'application/json'
        headers['Accept'] = 'application/json, text/plain, */*'
        headers['X-Requested-With'] = 'XMLHttpRequest'
        headers['Referer'] = 'https://mms.pinduoduo.com/mms-chat/search'
        headers['Origin'] = 'https://mms.pinduoduo.com'
        
        now = datetime.now()
        start_time_ms = int((now - timedelta(days=90)).timestamp() * 1000)
        end_time_ms = int((now + timedelta(days=1)).timestamp() * 1000)
        start_time_s = int((now - timedelta(days=30)).timestamp())
        end_time_s = int((now + timedelta(days=1)).timestamp())
        
        lat_search_params_variants = [
            ("pageNum (毫秒) ✅", {
                "pageNum": page, "pageSize": size,
                "startTime": start_time_ms, "endTime": end_time_ms,
            }),
            ("pageNum=0 (毫秒)", {
                "pageNum": 0, "pageSize": size,
                "startTime": start_time_ms, "endTime": end_time_ms,
            }),
            ("page (毫秒)", {
                "page": page, "pageSize": size,
                "startTime": start_time_ms, "endTime": end_time_ms,
            }),
            ("current (毫秒)", {
                "current": page, "pageSize": size,
                "startTime": start_time_ms, "endTime": end_time_ms,
            }),
            ("pageNum (秒)", {
                "pageNum": page, "pageSize": size,
                "startTime": start_time_s, "endTime": end_time_s,
            }),
            ("page (秒)", {
                "page": page, "pageSize": size,
                "startTime": start_time_s, "endTime": end_time_s,
            }),
        ]
        
        latitude_urls = [
            "https://mms.pinduoduo.com/latitude/search/message/getMessagesUsers",
            "https://mms.pinduoduo.com/latitude/search/message/getConvUsers",
        ]
        
        for url in latitude_urls:
            for label, params in lat_search_params_variants:
                try:
                    result = self.post(url, json_data=params, headers=headers, expect_json=True, timeout=10)
                    if result is not None:
                        conv_users = self._extract_conv_users(result, f"latitude {label}")
                        if conv_users is not None:
                            return conv_users
                except Exception as e:
                    self.logger.debug(f"[latitude {label}] 异常: {e}")
        
        try:
            malls_result = self.get("https://mms.pinduoduo.com/chats/getMallUsers",
                                    params={}, headers=headers, expect_json=True, timeout=10)
            if malls_result is not None:
                user_list = malls_result.get("userList")
                if user_list and isinstance(user_list, list):
                    self.logger.info(f"[chats/getMallUsers] 获取到 {len(user_list)} 个用户")
                    return user_list
        except Exception as e:
            self.logger.debug(f"[chats/getMallUsers] 异常: {e}")
        
        try:
            goods_result = self.post(
                "https://mms.pinduoduo.com/latitude/search/message/getMessagesUsersByGoodsId",
                json_data={"startTime": start_time_ms, "endTime": end_time_ms, "goodsId": ""},
                headers=headers, expect_json=True, timeout=10
            )
            if goods_result is not None:
                conv_users = self._extract_conv_users(goods_result, "latitude getMessagesUsersByGoodsId")
                if conv_users is not None:
                    return conv_users
        except Exception as e:
            self.logger.debug(f"[latitude getMessagesUsersByGoodsId] 异常: {e}")
        
        search_urls = [
            ("https://mms.pinduoduo.com/mms-chat/search",
             {"msfrom": "mms_sidenav", "page": page, "size": size}),
        ]
        
        for url, params in search_urls:
            try:
                result = self.get(url, params=params, headers=headers, expect_json=False, timeout=10)
                if result is not None:
                    response_text = result.get("text", "")
                    if response_text and ('<!doctype' in response_text.lower()[:200] or '<html' in response_text[:500].lower()):
                        if self._is_login_page(response_text):
                            self.logger.info(f"[会话列表] mms-chat/search 返回登录页，cookies可能已过期")
                            return None
                        conv_users = self._parse_conversations_from_html(response_text)
                        if conv_users:
                            return conv_users
                        continue
                    try:
                        json_data = json.loads(response_text)
                        conv_users = self._extract_conv_users(json_data, "mms-chat/search GET")
                        if conv_users is not None:
                            return conv_users
                    except (json.JSONDecodeError, TypeError):
                        pass
            except Exception as e:
                self.logger.debug(f"[mms-chat/search GET] 异常: {e}")
        
        self.logger.info(f"[会话列表] 所有API端点均无法获取会话列表，将依赖WebSocket推送处理未读消息")
        return None
    
    def _is_login_page(self, html_text: str) -> bool:
        text_lower = html_text[:2000].lower()
        return ('/login/static/' in text_lower or 
                'login/favicon.ico' in text_lower or
                'id="root"' in text_lower and '/login/' in text_lower)
    
    def _extract_conv_users(self, result: Dict, source: str) -> Optional[List[Dict]]:
        """从API响应中提取会话列表，支持多种响应格式"""
        if not isinstance(result, dict):
            return None
        
        if result.get("success"):
            conv_users = result.get("result", {}).get("convUsers")
            if conv_users and isinstance(conv_users, list):
                self.logger.info(f"[{source}] 获取到 {len(conv_users)} 个会话")
                return conv_users
            conv_users = result.get("result", {}).get("conversations")
            if conv_users and isinstance(conv_users, list):
                self.logger.info(f"[{source}] 获取到 {len(conv_users)} 个会话")
                return conv_users
            conv_users = result.get("result", {}).get("list")
            if conv_users and isinstance(conv_users, list):
                self.logger.info(f"[{source}] 获取到 {len(conv_users)} 个会话")
                return conv_users
            data = result.get("result", {})
            if isinstance(data, list):
                self.logger.info(f"[{source}] 获取到 {len(data)} 个会话 (result=list)")
                return data
        
        if result.get("code") == 0 or result.get("errorCode") == 0:
            for key in ("result", "data", "list", "convUsers", "conversations"):
                data = result.get(key)
                if isinstance(data, list):
                    self.logger.info(f"[{source}] 获取到 {len(data)} 个会话 (key={key})")
                    return data
                if isinstance(data, dict):
                    for sub_key in ("convUsers", "conversations", "list", "items", "records"):
                        sub_data = data.get(sub_key)
                        if isinstance(sub_data, list):
                            self.logger.info(f"[{source}] 获取到 {len(sub_data)} 个会话 (key={key}.{sub_key})")
                            return sub_data
        
        if isinstance(result, list):
            self.logger.info(f"[{source}] 获取到 {len(result)} 个会话 (顶层列表)")
            return result
        
        return None
    
    def _parse_conversations_from_html(self, html_text: str) -> Optional[List[Dict]]:
        """从HTML页面中提取会话列表数据（支持NextJS和微前端架构）
        
        Args:
            html_text: HTML响应文本
            
        Returns:
            会话列表
        """
        import re
        import os
        
        conv_keys = ("convUsers", "conversations", "chatList", "convList", "sessionList")
        
        patterns = [
            (r'<script[^>]*id="__NEXT_DATA__"[^>]*type="application/json"[^>]*>(.*?)</script>',
             lambda d: (d.get("props", {}).get("pageProps", {}), "NEXT_DATA")),
            (r'window\.__APP__\s*=\s*({.*?});\s*</script>',
             lambda d: (d, "__APP__")),
            (r'window\.__INITIAL_STATE__\s*=\s*({.*?});',
             lambda d: (d, "INITIAL_STATE")),
            (r'window\.__PRELOADED_STATE__\s*=\s*({.*?});',
             lambda d: (d, "PRELOADED_STATE")),
            (r'window\.__DATA__\s*=\s*({.*?});',
             lambda d: (d, "DATA")),
            (r'window\.__NUXT__\s*=\s*({.*?});',
             lambda d: (d, "NUXT")),
            (r'__SERVER_DATA__\s*=\s*({.*?});',
             lambda d: (d, "SERVER_DATA")),
            (r'window\.__mms\s*=\s*window\.__mms\s*\|\|\s*\{\};?\s*window\.__mms\.(\w+)\s*=\s*({.*?});',
             lambda d, key=None: (d, f"MMS_{key}" if key else "MMS")),
        ]
        
        for pattern, data_extractor in patterns:
            match = re.search(pattern, html_text, re.DOTALL)
            if match:
                try:
                    groups = match.groups()
                    json_str = groups[0] if len(groups) == 1 else groups[-1]
                    json_data = json.loads(json_str)
                    if callable(data_extractor):
                        if len(groups) > 1:
                            extracted, source = data_extractor(json_data, groups[0])
                        else:
                            extracted, source = data_extractor(json_data)
                    else:
                        extracted, source = json_data, "unknown"
                    
                    if isinstance(extracted, dict):
                        for key in conv_keys:
                            conv_users = extracted.get(key)
                            if conv_users and isinstance(conv_users, list):
                                self.logger.info(f"从HTML [{source}] 中提取到 {len(conv_users)} 个会话 (key={key})")
                                return conv_users
                        if "result" in extracted and isinstance(extracted["result"], dict):
                            for key in conv_keys:
                                conv_users = extracted["result"].get(key)
                                if conv_users and isinstance(conv_users, list):
                                    self.logger.info(f"从HTML [{source}].result 中提取到 {len(conv_users)} 个会话 (key={key})")
                                    return conv_users
                except (json.JSONDecodeError, KeyError, TypeError, IndexError):
                    pass
        
        self._save_html_sample_for_debug(html_text)
        
        self.logger.warning(
            f"HTML页面中未找到会话列表数据，该API端点可能已变更 "
            f"(HTML前200字符: {html_text[:200].replace(chr(10), ' ')})"
        )
        return None
    
    def _save_html_sample_for_debug(self, html_text: str):
        try:
            import os
            debug_dir = os.path.join(os.path.dirname(os.path.dirname(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), "temp", "debug")
            os.makedirs(debug_dir, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filepath = os.path.join(debug_dir, f"pdd_chat_html_{timestamp}.html")
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(html_text)
            self.logger.info(f"HTML样本已保存到: {filepath}")
        except Exception as e:
            self.logger.debug(f"保存HTML样本失败: {e}")
    
    def get_messages_for_user(self, uid: str, page: int = 1, size: int = 50) -> Optional[List[Dict]]:
        """获取与特定用户的聊天记录 - 使用从PDD JS包提取的真实API端点
        
        端点来源：PDD MMS Chat 前端 JavaScript 包
        """
        if not self.cookies:
            self.logger.debug(f"[消息获取] 无可用cookies，跳过用户 {uid}")
            return None
        
        headers = self.default_headers.copy()
        headers['Content-Type'] = 'application/json'
        headers['Accept'] = 'application/json, text/plain, */*'
        headers['Referer'] = 'https://mms.pinduoduo.com/mms-chat/search'
        headers['Origin'] = 'https://mms.pinduoduo.com'
        
        msg_params_variants = [
            ("getMessages v1", {"uid": uid, "page": page, "pageSize": size}),
            ("getMessages v2", {"uid": uid, "current": page, "pageSize": size}),
            ("getMessages v3", {"uid": uid, "page": page, "size": size}),
        ]
        
        message_urls = [
            "https://mms.pinduoduo.com/latitude/search/message/getMessages",
            "https://mms.pinduoduo.com/latitude/message/getHistoryMessage",
        ]
        
        for url in message_urls:
            for label, params in msg_params_variants:
                try:
                    result = self.post(url, json_data=params, headers=headers, expect_json=True, timeout=10)
                    if result is not None:
                        messages = result.get("messageList", [])
                        if messages:
                            self.logger.info(f"获取到 {len(messages)} 条消息 (用户：{uid}, 端点：{url}, {label})")
                            return messages
                        messages = result.get("data", {}).get("messageList", [])
                        if messages:
                            self.logger.info(f"获取到 {len(messages)} 条消息 (用户：{uid}, 端点：{url}, {label})")
                            return messages
                except Exception as e:
                    self.logger.debug(f"[{url.split('/')[-1]} {label}] 异常: {e}")
        
        old_msg_urls = [
            "https://mms.pinduoduo.com/mms-chat/getMessagesUsers",
            "https://mms.pinduoduo.com/chats/getMessagesUsers",
        ]
        old_msg_data = {"uid": uid, "page": page, "size": size}
        
        for url in old_msg_urls:
            try:
                result = self.post(url, json_data=old_msg_data, headers=headers, expect_json=True, timeout=10)
                if result is not None and result.get("success"):
                    messages = result.get("result", {}).get("messages", [])
                    if messages:
                        self.logger.info(f"获取到 {len(messages)} 条消息 (用户：{uid}, 端点：{url})")
                        return messages
            except Exception as e:
                self.logger.debug(f"[old {url}] 异常: {e}")
        
        self.logger.debug(f"[消息获取] 所有端点均无法获取用户 {uid} 的消息")
        return None
    
    def get_all_chat_history_for_user(self, uid: str, max_messages: int = 500) -> List[Dict]:
        """获取与特定用户的完整聊天历史
        
        Args:
            uid: 用户 UID
            max_messages: 最大获取消息数量
            
        Returns:
            所有消息列表
        """
        all_messages = []
        page = 1
        
        while len(all_messages) < max_messages:
            messages = self.get_messages_for_user(uid, page=page, size=50)
            
            if not messages:
                break
            
            all_messages.extend(messages)
            
            if len(messages) < 50:
                break
            
            page += 1
        
        self.logger.info(f"用户 {uid} 共获取 {len(all_messages)} 条历史消息")
        return all_messages[:max_messages]
    
    def get_shop_owner_messages(self, days: int = 30, max_conversations: int = 100) -> List[Dict]:
        """获取店主（客服）发送的所有消息
        
        Args:
            days: 获取最近多少天的消息
            max_conversations: 最大获取会话数量
            
        Returns:
            店主发送的消息列表
        """
        owner_messages = []
        
        conversations = self.get_conversation_list(page=1, size=max_conversations)
        
        if not conversations:
            self.logger.warning("未获取到任何会话")
            return []
        
        cutoff_time = datetime.now() - timedelta(days=days)
        
        for conv in conversations:
            uid = conv.get("uid")
            if not uid:
                continue
            
            messages = self.get_all_chat_history_for_user(uid, max_messages=200)
            
            for msg in messages:
                msg_time = msg.get("time")
                if msg_time:
                    try:
                        msg_datetime = datetime.fromtimestamp(msg_time / 1000)
                        if msg_datetime < cutoff_time:
                            continue
                    except:
                        pass
                
                from_role = msg.get("from", {}).get("role")
                if from_role == "mall_cs":
                    owner_messages.append({
                        "msg_id": msg.get("msg_id"),
                        "content": msg.get("content"),
                        "type": msg.get("type"),
                        "time": msg.get("time"),
                        "to_uid": msg.get("to", {}).get("uid"),
                        "conversation_uid": uid
                    })
        
        self.logger.info(f"共获取店主发送的 {len(owner_messages)} 条消息")
        return owner_messages
    
    def get_full_conversation_data(self, days: int = 30, max_conversations: int = 50) -> List[Dict]:
        """获取完整的对话数据（包含双方消息）
        
        Args:
            days: 获取最近多少天的消息
            max_conversations: 最大获取会话数量
            
        Returns:
            完整对话数据列表
        """
        full_conversations = []
        
        conversations = self.get_conversation_list(page=1, size=max_conversations)
        
        if not conversations:
            return []
        
        cutoff_time = datetime.now() - timedelta(days=days)
        
        for conv in conversations:
            uid = conv.get("uid")
            nickname = conv.get("nickname", "")
            
            if not uid:
                continue
            
            messages = self.get_all_chat_history_for_user(uid, max_messages=300)
            
            conversation_data = {
                "uid": uid,
                "nickname": nickname,
                "messages": []
            }
            
            for msg in messages:
                msg_time = msg.get("time")
                if msg_time:
                    try:
                        msg_datetime = datetime.fromtimestamp(msg_time / 1000)
                        if msg_datetime < cutoff_time:
                            continue
                    except:
                        pass
                
                from_role = msg.get("from", {}).get("role")
                from_uid = msg.get("from", {}).get("uid")
                to_role = msg.get("to", {}).get("role")
                to_uid = msg.get("to", {}).get("uid")
                
                msg_type = msg.get("type")
                content = msg.get("content")
                
                if msg_type == 0:
                    msg_type_str = "text"
                elif msg_type == 1:
                    msg_type_str = "image"
                elif msg_type == 14:
                    msg_type_str = "video"
                elif msg_type == 5:
                    msg_type_str = "emotion"
                else:
                    msg_type_str = "other"
                
                conversation_data["messages"].append({
                    "msg_id": msg.get("msg_id"),
                    "time": msg_time,
                    "time_str": datetime.fromtimestamp(msg_time / 1000).strftime("%Y-%m-%d %H:%M:%S") if msg_time else "",
                    "from_role": from_role,
                    "from_uid": from_uid,
                    "to_role": to_role,
                    "to_uid": to_uid,
                    "type": msg_type_str,
                    "content": content,
                    "is_owner": from_role == "mall_cs"
                })
            
            if conversation_data["messages"]:
                full_conversations.append(conversation_data)
        
        self.logger.info(f"共获取 {len(full_conversations)} 个完整对话")
        return full_conversations


class ChatHistoryStorage:
    """聊天记录存储管理"""
    
    def __init__(self, storage_path: str = "./temp/chat_history"):
        self.storage_path = storage_path
        self.logger = get_logger("ChatHistoryStorage")
        
        import os
        os.makedirs(storage_path, exist_ok=True)
    
    def save_chat_history(self, shop_id: str, conversations: List[Dict]) -> str:
        """保存聊天历史到文件
        
        Args:
            shop_id: 店铺ID
            conversations: 对话数据
            
        Returns:
            保存的文件路径
        """
        import os
        filename = f"chat_history_{shop_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        filepath = os.path.join(self.storage_path, filename)
        
        data = {
            "shop_id": shop_id,
            "fetch_time": datetime.now().isoformat(),
            "conversation_count": len(conversations),
            "total_messages": sum(len(c["messages"]) for c in conversations),
            "conversations": conversations
        }
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"聊天历史已保存到: {filepath}")
        return filepath
    
    def load_chat_history(self, filepath: str) -> Optional[Dict]:
        """加载聊天历史
        
        Args:
            filepath: 文件路径
            
        Returns:
            聊天历史数据
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            self.logger.info(f"已加载聊天历史: {filepath}")
            return data
        except Exception as e:
            self.logger.error(f"加载聊天历史失败: {e}")
            return None
    
    def get_latest_chat_file(self, shop_id: str) -> Optional[str]:
        """获取店铺最新的聊天历史文件
        
        Args:
            shop_id: 店铺ID
            
        Returns:
            文件路径或None
        """
        import os
        import glob
        
        pattern = os.path.join(self.storage_path, f"chat_history_{shop_id}_*.json")
        files = glob.glob(pattern)
        
        if not files:
            return None
        
        files.sort(reverse=True)
        return files[0]