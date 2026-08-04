"""
消息预处理器
提取和优化消息预处理逻辑
"""

import json
from typing import Dict, Any, Union, Optional
from utils.logger_loguru import get_logger
from bridge.context import ContextType


logger = get_logger(__name__)


class MessagePreprocessor:
    """消息预处理器 - 提取通用逻辑"""

    @staticmethod
    def safe_parse_json(data: Any, default_structure: Dict[str, str] = None) -> Dict[str, str]:
        """安全解析JSON，统一处理各种消息格式"""
        if default_structure is None:
            default_structure = {}

        if not data:
            return default_structure

        if isinstance(data, str):
            try:
                parsed = json.loads(data)
                return parsed if isinstance(parsed, dict) else {"raw_content": data, **default_structure}
            except json.JSONDecodeError:
                return {"raw_content": data, **default_structure}
        elif isinstance(data, dict):
            return data
        else:
            return {"raw_content": str(data), **default_structure}

    @staticmethod
    def create_text_message(text: str) -> str:
        """创建标准文本消息格式"""
        return json.dumps([{"type": "text", "text": text}], ensure_ascii=False)

    @staticmethod
    def create_image_message(url: str) -> str:
        """创建标准图片消息格式"""
        return json.dumps([{"type": "image", "url": url}], ensure_ascii=False)

    @staticmethod
    def create_video_message(url: str, cover: str = None) -> str:
        """创建标准视频消息格式"""
        data = {"type": "video", "url": url}
        if cover:
            data["cover"] = cover
        return json.dumps([data], ensure_ascii=False)

    @staticmethod
    def create_goods_message(name: str, price: str = None, thumb_url: str = None, goods_id: str = None, **kwargs) -> str:
        """创建标准商品消息格式"""
        data = {"type": "goods_card", "name": name}
        if price: data["price"] = price
        if thumb_url: data["thumb_url"] = thumb_url
        if goods_id: data["goods_id"] = goods_id
        data.update(kwargs)
        return json.dumps([data], ensure_ascii=False)

    @staticmethod
    def create_order_message(order_sn: str, status: str = None, goods_name: str = None, **kwargs) -> str:
        """创建标准订单消息格式"""
        data = {"type": "order_info", "order_sn": order_sn}
        if status: data["status"] = status
        if goods_name: data["goods_name"] = goods_name
        data.update(kwargs)
        return json.dumps([data], ensure_ascii=False)

    def process(self, content: str, msg_type: Optional[ContextType] = None) -> str:
        """统一的消息预处理"""
        try:
            if msg_type == ContextType.IMAGE:
                return self.create_text_message(f"[客户发送了一张图片] {content}")
            elif msg_type == ContextType.VIDEO:
                return self.create_text_message(f"[客户发送了一个视频] {content}")
            elif msg_type == ContextType.EMOTION:
                return self.create_text_message(f"[客户发送了一个表情] {content}")
            
            parsed = self.safe_parse_json(content)

            if isinstance(parsed, dict):
                processed = self._extract_key_info(parsed, msg_type)
                if processed:
                    return self.create_text_message(processed)

            cleaned = self._clean_text(content)
            return self.create_text_message(cleaned)

        except Exception as e:
            logger.error(f"Message preprocessing failed: {e}")
            return self.create_text_message("消息处理失败")

    def _extract_key_info(self, data: Dict[str, Any], msg_type: Optional[ContextType] = None) -> str:
        """提取关键信息"""
        parts = []
        
        goods_name = data.get('goods_name') or data.get('name')
        goods_id = data.get('goods_id')
        goods_price = data.get('goods_price') or data.get('price')
        goods_spec = data.get('goods_spec') or data.get('spec')
        link_url = data.get('link_url', '')
        user_msg = data.get('user_message', '')
        order_id = data.get('order_id') or data.get('order')
        after_sales_status = data.get('afterSalesStatus')
        
        has_goods_info = bool(goods_name or goods_id)
        has_spec_info = bool(goods_spec)
        
        if msg_type in (ContextType.GOODS_INQUIRY, ContextType.GOODS_CARD):
            if not has_goods_info:
                if link_url:
                    parts.append("【客户发送了商品链接咨询】")
                    parts.append(f"链接：{link_url}")
                    if user_msg:
                        parts.append(f"客户补充：{user_msg}")
                    return "，".join(parts)
                return "【商品卡片无法识别】客户发送了一个商品卡片，但无法获取商品信息"
            
            parts.append("【客户发送了商品卡片咨询】")
            if user_msg:
                parts.append(f"客户补充：{user_msg}")
        
        elif msg_type == ContextType.GOODS_SPEC:
            parts.append("【客户咨询商品规格】")
            if has_spec_info:
                parts.append(f"规格：{goods_spec}")
            if has_goods_info:
                if goods_name:
                    parts.append(f"商品：{goods_name}")
                if goods_id:
                    parts.append(f"商品ID：{goods_id}")
        
        elif msg_type == ContextType.ORDER_INFO:
            parts.append("【客户发送了订单信息】")
        
        if goods_name:
            parts.append(f"商品：{goods_name}")
        if goods_price:
            parts.append(f"价格：{goods_price}")
        if goods_spec:
            parts.append(f"规格：{goods_spec}")
        if goods_id:
            parts.append(f"商品ID：{goods_id}")
        if order_id:
            parts.append(f"订单：{order_id}")
        if after_sales_status:
            parts.append(f"售后状态：{after_sales_status}")
        
        raw_content = data.get('raw_content')
        if raw_content:
            parts.append(f"内容：{raw_content}")

        if not parts and 'raw_content' in data:
            return data['raw_content']

        return "，".join(parts) if parts else ""

    def _clean_text(self, text: str) -> str:
        """清理文本"""
        if not isinstance(text, str):
            return str(text)

        # 移除多余的空白字符
        cleaned = ' '.join(text.split())

        # 限制长度（避免过长的消息）
        if len(cleaned) > 500:
            cleaned = cleaned[:500] + "..."

        return cleaned