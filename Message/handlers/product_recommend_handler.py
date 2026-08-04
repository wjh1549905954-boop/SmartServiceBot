"""
商品推荐处理器 - 消费者商品推荐请求的快速响应处理
当消费者发送商品推荐请求时（如"帮我推荐一下商品"），此处理器：
1. 仅在消费者当前所在店铺范围内搜索商品
2. 优先推荐销量高、好评多的商品
3. 推荐结果符合当前季节特征
4. 完整记录所有推荐请求和处理过程到系统日志
"""

import asyncio
import time
from datetime import datetime
from typing import Dict, Any, Optional, List

from bridge.context import Context, ContextType
from .base import BaseHandler
from utils.logger_loguru import get_logger
from database.db_manager import db_manager
from config import get_config
from core.tracing import trace


class ProductRecommendHandler(BaseHandler):

    RECOMMEND_KEYWORDS = [
        "帮我推荐", "推荐一下", "推荐商品", "有什么推荐",
        "推荐个", "帮我看看", "帮我找找", "帮我挑",
        "帮我选", "推荐一款", "有推荐的吗", "买什么好",
        "有什么好", "给我推荐", "推荐几款", "介绍几款",
        "有没有推荐", "想买", "推荐什么", "推荐哪种",
        "哪种好", "哪个好", "什么好", "给我介绍",
        "有什么好的", "推荐哪款", "帮我介绍",
        "卖的最好", "卖得最好", "销量最高", "销量最好",
        "热销", "爆款", "最受欢迎", "人气最高",
        "最好卖", "卖得火", "卖得好", "销量排行",
        "卖得最多", "买的人多", "人气商品", "热卖",
        "畅销", "热销款", "爆款推荐", "销量王",
    ]

    SEASON_KEYWORDS = {
        "spring": {
            "primary": ["春季", "春天", "春款", "春季款", "春装"],
            "secondary": ["薄款", "开衫", "卫衣", "风衣", "夹克", "针织"],
        },
        "summer": {
            "primary": ["夏季", "夏天", "夏款", "夏季款", "夏装"],
            "secondary": ["清凉", "透气", "防晒", "薄款", "短袖", "T恤", "裙子", "短裤", "泳装", "凉鞋"],
        },
        "autumn": {
            "primary": ["秋季", "秋天", "秋款", "秋季款", "秋装"],
            "secondary": ["外套", "毛衣", "长袖", "风衣", "卫衣", "针织", "夹克"],
        },
        "winter": {
            "primary": ["冬季", "冬天", "冬款", "冬季款", "冬装"],
            "secondary": ["保暖", "加厚", "羽绒", "棉衣", "棉服", "毛呢", "大衣", "围巾", "手套"],
        },
    }

    def __init__(self):
        super().__init__("ProductRecommendHandler")
        self.logger = get_logger("ProductRecommendHandler")
        self.logger.info("商品推荐处理器初始化完成")

    def _get_current_season(self) -> Optional[str]:
        now = datetime.now()
        month = now.month
        if 3 <= month <= 5:
            return "spring"
        elif 6 <= month <= 8:
            return "summer"
        elif 9 <= month <= 11:
            return "autumn"
        else:
            return "winter"

    def _get_season_name(self, season: str) -> str:
        names = {"spring": "春季", "summer": "夏季", "autumn": "秋季", "winter": "冬季"}
        return names.get(season, "")

    def can_handle(self, context: Context) -> bool:
        features = get_config("features", {})
        if not isinstance(features, dict):
            features = {}
        if not features.get("goods_recommend", False):
            return False
        
        if context.type != ContextType.TEXT:
            return False
        if not context.content or not isinstance(context.content, str):
            return False

        content_lower = context.content.lower().replace(" ", "")
        for keyword in self.RECOMMEND_KEYWORDS:
            if keyword in content_lower:
                self.logger.debug(f"检测到推荐关键词: '{keyword}' 在消息: '{context.content}'")
                return True
        return False

    @trace("ProductRecommendHandler", "handle", extract_params=["context"])
    async def handle(self, context: Context, metadata: Dict[str, Any]) -> bool:
        request_start_time = time.perf_counter()
        shop_id = str(context.kwargs.shop_id) if context.kwargs.shop_id else None
        user_id = str(context.kwargs.user_id) if context.kwargs.user_id else None
        from_uid = str(context.kwargs.from_uid) if context.kwargs.from_uid else None
        username = str(context.kwargs.username) if hasattr(context.kwargs, 'username') and context.kwargs.username else user_id

        shop_name = ""
        try:
            shop_info = db_manager.get_shop("pinduoduo", shop_id)
            shop_name = shop_info.get("shop_name", "") if shop_info else ""
        except Exception:
            pass

        self.logger.info(
            f"[商品推荐请求] 时间={datetime.now().isoformat()}, "
            f"店铺ID={shop_id}, 店铺名={shop_name}, "
            f"用户ID={user_id}, 消费者UID={from_uid}, "
            f"消息内容='{context.content}'"
        )

        if not all([shop_id, user_id, from_uid]):
            self.logger.error(
                f"[商品推荐失败] 缺少必要参数: shop_id={shop_id}, user_id={user_id}, from_uid={from_uid}"
            )
            await self.log_message(context, "商品推荐-参数缺失", f"shop_id={shop_id}, user_id={user_id}, from_uid={from_uid}")
            return False

        try:
            from Channel.pinduoduo.utils.API.product_manager import ProductManager

            self.logger.info(f"[商品推荐-获取商品] 开始获取店铺 {shop_id} 的商品列表...")
            product_manager = ProductManager(shop_id=shop_id, user_id=user_id)

            if not product_manager.cookies:
                self.logger.error(f"[商品推荐-登录过期] 店铺 {shop_id} cookies为空或过期")
                await self._handle_api_failure(context, shop_id, user_id, from_uid, shop_name,
                                               "店铺登录状态已过期，请重新登录")
                return True

            result = product_manager.get_product_list(page=1, size=50, filter_status=1)
            fetch_elapsed = time.perf_counter() - request_start_time
            self.logger.info(f"[商品推荐-API响应] 耗时={fetch_elapsed:.2f}s, success={result.get('success')}, total={result.get('total')}")

            if not result.get("success"):
                error_msg = result.get("error_msg", "未知API错误")
                self.logger.error(f"[商品推荐-API失败] 店铺={shop_id}({shop_name}), 错误={error_msg}")
                await self._handle_api_failure(context, shop_id, user_id, from_uid, shop_name, error_msg)
                return True

            raw_products = result.get("products", [])
            total = result.get("total", 0)
            self.logger.info(f"[商品推荐-商品数据] 店铺={shop_id}, 有效商品数={len(raw_products)}, API返回总数={total}")

            if not raw_products:
                self.logger.warning(f"[商品推荐-无商品] 店铺 {shop_id}({shop_name}) 当前无在售商品")
                reply = "亲亲，我们店铺暂时没有上架的商品哦，请稍后再来看看~"
                await self._send_reply(from_uid, shop_id, user_id, reply, context)
                return True

            season = self._get_current_season()
            season_name = self._get_season_name(season)
            self.logger.info(f"[商品推荐-季节分析] 当前季节={season_name}({season}), 启用季节性匹配")

            ranked_products = self._rank_products(raw_products, context.content, season)
            rank_elapsed = time.perf_counter() - request_start_time
            self.logger.info(
                f"[商品推荐-排序完成] 耗时={rank_elapsed:.2f}s, "
                f"参与排序={len(raw_products)}, 推荐数={len(ranked_products[:5])}"
            )

            top_products = ranked_products[:5]

            reply = self._format_recommendation(top_products, season_name, shop_name)
            self.logger.info(f"[商品推荐-生成回复] 推荐{len(top_products)}个商品:\n{reply[:300]}")

            await self._send_reply(from_uid, shop_id, user_id, reply, context)

            if top_products:
                top_product = top_products[0]
                goods_id = top_product.get("goods_id")
                if goods_id:
                    try:
                        from Channel.pinduoduo.utils.API.send_message import SendMessage
                        sender = SendMessage(shop_id, user_id)
                        card_result = sender.send_mallGoodsCard(from_uid, goods_id, biz_type=2)
                        self.logger.info(
                            f"[商品推荐-发送卡片] goods_id={goods_id}, "
                            f"goods_name={top_product.get('goods_name', '')}, "
                            f"result={card_result}"
                        )
                    except Exception as card_err:
                        self.logger.error(f"[商品推荐-卡片失败] goods_id={goods_id}, error={card_err}")

            total_elapsed = time.perf_counter() - request_start_time
            processing_ms = int(total_elapsed * 1000)
            self.logger.info(
                f"[商品推荐-完成] 总耗时={total_elapsed:.2f}s, "
                f"店铺={shop_id}({shop_name}), "
                f"消费者={from_uid}, "
                f"推荐商品数={len(top_products)}, "
                f"首推商品={top_products[0].get('goods_name', '') if top_products else '无'}"
            )

            season = self._get_current_season()
            top_product = top_products[0] if top_products else None
            db_manager.log_product_recommend(
                shop_id=shop_id,
                user_id=user_id,
                from_uid=from_uid,
                shop_name=shop_name,
                consumer_message=context.content,
                status="success",
                products_count=len(raw_products),
                recommended_count=len(top_products),
                top_product_name=top_product.get("goods_name", "") if top_product else None,
                top_product_id=top_product.get("goods_id", "") if top_product else None,
                current_season=self._get_season_name(season) if season else None,
                manual_reply_triggered=False,
                processing_time_ms=processing_ms,
            )

            await self.log_message(context, "商品推荐-处理成功",
                                   f"店铺={shop_id}({shop_name}), 推荐{len(top_products)}个商品, 耗时{total_elapsed:.2f}s")
            return True

        except Exception as e:
            total_elapsed = time.perf_counter() - request_start_time
            self.logger.error(
                f"[商品推荐-异常] 耗时={total_elapsed:.2f}s, "
                f"店铺={shop_id}({shop_name}), "
                f"消费者={from_uid}, "
                f"异常类型={type(e).__name__}, "
                f"异常详情={str(e)}"
            )
            await self._handle_exception(context, shop_id, user_id, from_uid, shop_name, e)
            return True

    def _rank_products(self, products: List[Dict], user_content: str, season: Optional[str]) -> List[Dict]:
        scored = []
        content_lower = user_content.lower().replace(" ", "")
        season_keywords = self.SEASON_KEYWORDS.get(season, {}) if season else {}

        for product in products:
            goods_name = product.get("goods_name", "").lower()
            tag = product.get("tag", "").lower()
            sold_quantity = product.get("sold_quantity", 0) or 0
            sold_30d = product.get("sold_quantity_30d", 0) or 0
            price_min = product.get("price_min", None)

            name_match_score = 0
            for keyword in self.RECOMMEND_KEYWORDS:
                if keyword in content_lower:
                    continue
            name_match_score = 1.0

            season_score = 0.0
            if season and season_keywords:
                primary = season_keywords.get("primary", [])
                secondary = season_keywords.get("secondary", [])
                for kw in primary:
                    if kw in goods_name or kw in tag:
                        season_score += 3.0
                for kw in secondary:
                    if kw in goods_name or kw in tag:
                        season_score += 1.5

                if season_score == 0:
                    for other_season, kws in self.SEASON_KEYWORDS.items():
                        if other_season == season:
                            continue
                        ops = kws.get("primary", [])
                        for kw in ops:
                            if kw in goods_name or kw in tag:
                                season_score -= 1.0
                                break

            sales_score = 0.0
            if sold_quantity >= 10000:
                sales_score = 10.0
            elif sold_quantity >= 5000:
                sales_score = 8.0
            elif sold_quantity >= 1000:
                sales_score = 6.0
            elif sold_quantity >= 500:
                sales_score = 5.0
            elif sold_quantity >= 100:
                sales_score = 3.0
            elif sold_quantity >= 10:
                sales_score = 1.5
            else:
                sales_score = 0.5

            if sold_30d > 0:
                recency_bonus = min(sold_30d / 500, 3.0)
                sales_score += recency_bonus

            popularity_score = 0.0
            if sold_quantity >= 100:
                popularity_bonus = min(sold_quantity / 2000, 5.0)
                popularity_score += popularity_bonus

            price_score = 0.0
            if price_min is not None and price_min > 0:
                price_yuan = price_min / 100.0
                if 10 <= price_yuan <= 200:
                    price_score = 1.0

            tag_score = 0.0
            popular_tags = ["爆款", "热卖", "新品", "推荐", "精选",  "人气"]
            for pt in popular_tags:
                if pt in goods_name or pt in tag:
                    tag_score += 1.0

            total_score = (
                name_match_score * 0.5 +
                season_score * 2.0 +
                sales_score * 1.5 +
                popularity_score * 0.5 +
                price_score * 0.5 +
                tag_score * 0.8
            )

            scored.append({
                "product": product,
                "total_score": total_score,
                "season_score": season_score,
                "sales_score": sales_score,
            })

        scored.sort(key=lambda x: x["total_score"], reverse=True)

        for i, item in enumerate(scored[:10]):
            p = item["product"]
            self.logger.debug(
                f"[商品推荐-排序详情] 排名={i + 1}, "
                f"商品={p.get('goods_name', '')[:30]}, "
                f"总得分={item['total_score']:.1f}, "
                f"季节得分={item['season_score']:.1f}, "
                f"销量得分={item['sales_score']:.1f}, "
                f"销量={p.get('sold_quantity', 0)}"
            )

        return [item["product"] for item in scored]

    def _format_recommendation(self, products: List[Dict], season_name: str, shop_name: str = "") -> str:
        greeting = "亲亲，"
        if season_name:
            greeting += f"{season_name}换新季来了"

        if shop_name:
            greeting += f"，「{shop_name}」"
        greeting += "为您精心挑选了几款热门商品：\n\n"

        output = greeting
        for i, product in enumerate(products, 1):
            goods_name = product.get("goods_name", "未命名商品")
            price = product.get("price", "")
            sold_quantity = product.get("sold_quantity", 0)
            quantity = product.get("quantity", 0)
            tag = product.get("tag", "")

            medal = ""
            if i == 1:
                medal = "🥇 "
            elif i == 2:
                medal = "🥈 "
            elif i == 3:
                medal = "🥉 "

            output += f"{medal}【推荐{i}】{goods_name}\n"
            if price:
                output += f"   💰 价格：{price} 元\n"
            if sold_quantity:
                if sold_quantity >= 10000:
                    output += f"   🔥 已售：{sold_quantity // 10000}万+ 人购买\n"
                else:
                    output += f"   🔥 已售：{sold_quantity}+ 人购买\n"
            if quantity:
                if quantity >= 1000:
                    output += f"   📦 库存：充足({quantity})\n"
                elif quantity < 20:
                    output += f"   📦 库存：仅剩{quantity}件\n"
            if tag:
                output += f"   🏷 标签：{tag}\n"
            output += "\n"

        output += "💡 点击商品卡片即可查看详情，告诉我想了解哪款商品，我帮您详细介绍哦~"
        return output

    async def _handle_api_failure(self, context: Context, shop_id: str, user_id: str,
                                   from_uid: str, shop_name: str, error_msg: str):
        processing_ms = 0
        self.logger.error(
            f"[商品推荐-API失败处理] 店铺={shop_id}({shop_name}), "
            f"消费者={from_uid}, 错误详情={error_msg}"
        )

        send_success = False
        try:
            from Channel.pinduoduo.utils.API.send_message import SendMessage
            import random
            variations = [
                "亲亲，请稍等~",
                "亲亲，请稍等哦~",
                "亲亲，请稍等一下~",
                "亲亲，马上为您处理~",
                "亲亲，正在查询中~",
            ]
            fallback_msg = random.choice(variations)
            sender = SendMessage(shop_id, user_id)
            send_result = sender.send_text(from_uid, fallback_msg)
            if send_result:
                send_success = True
                self.logger.info(f"[商品推荐-已回复] 消息='{fallback_msg}' 店铺={shop_id}, 消费者={from_uid}")
            else:
                self.logger.error(f"[商品推荐-发送失败] 消息='{fallback_msg}' 店铺={shop_id}, 消费者={from_uid}")
        except Exception as send_err:
            self.logger.error(f"[商品推荐-发送异常] error={send_err}")

        if not send_success:
            try:
                session_result = db_manager.create_manual_reply_session(
                    shop_id=shop_id,
                    user_id=user_id,
                    from_uid=from_uid,
                    shop_name=shop_name,
                    trigger_reason=f"店铺【{shop_name}】商品推荐API失败（含回复发送失败）",
                    trigger_content=f"消费者请求: {context.content[:200]}, API错误: {error_msg[:300]}, 回复发送状态=失败"
                )
                self.logger.info(
                    f"[商品推荐-人工标记] 已创建人工回复会话, session_created={session_result}, "
                    f"店铺={shop_name}({shop_id}), 触发原因=商品推荐API失败+回复发送失败, 状态=挂起"
                )
            except Exception as db_err:
                self.logger.error(f"[商品推荐-人工标记失败] error={db_err}")

            db_manager.log_product_recommend(
                shop_id=shop_id,
                user_id=user_id,
                from_uid=from_uid,
                shop_name=shop_name,
                consumer_message=context.content,
                status="failed",
                products_count=0,
                recommended_count=0,
                current_season=self._get_season_name(self._get_current_season()),
                error_type="API_FAILURE_SEND_FAILED",
                error_message=f"API错误: {error_msg[:200]}, 回复发送: 失败",
                manual_reply_triggered=True,
                processing_time_ms=0,
            )

            await self.log_message(context, "商品推荐-API失败转人工（含回复失败）",
                                   f"店铺={shop_id}({shop_name}), 错误={error_msg}")
            return

        try:
            session_result = db_manager.create_manual_reply_session(
                shop_id=shop_id,
                user_id=user_id,
                from_uid=from_uid,
                shop_name=shop_name,
                trigger_reason=f"店铺【{shop_name}】商品推荐API失败",
                trigger_content=f"消费者请求: {context.content[:200]}, API错误: {error_msg[:300]}"
            )
            self.logger.info(
                f"[商品推荐-人工标记] 已创建人工回复会话, session_created={session_result}, "
                f"店铺={shop_name}({shop_id}), "
                f"触发原因=商品推荐API失败, "
                f"状态=挂起等待人工介入"
            )
        except Exception as db_err:
            self.logger.error(f"[商品推荐-人工标记失败] error={db_err}")

        db_manager.log_product_recommend(
            shop_id=shop_id,
            user_id=user_id,
            from_uid=from_uid,
            shop_name=shop_name,
            consumer_message=context.content,
            status="failed",
            products_count=0,
            recommended_count=0,
            current_season=self._get_season_name(self._get_current_season()),
            error_type="API_FAILURE",
            error_message=error_msg[:500],
            manual_reply_triggered=True,
            processing_time_ms=0,
        )

        await self.log_message(context, "商品推荐-API失败转人工",
                               f"店铺={shop_id}({shop_name}), 错误={error_msg}")

    async def _handle_exception(self, context: Context, shop_id: Optional[str], user_id: Optional[str],
                                  from_uid: Optional[str], shop_name: str, exception: Exception):
        self.logger.error(
            f"[商品推荐-严重异常] 店铺={shop_id}({shop_name}), "
            f"消费者={from_uid}, "
            f"异常类型={type(exception).__name__}, "
            f"异常内容={str(exception)}"
        )

        if shop_id and user_id and from_uid:
            send_success = False
            try:
                from Channel.pinduoduo.utils.API.send_message import SendMessage
                import random
                variations = [
                    "亲亲，请稍等~",
                    "亲亲，请稍等哦~",
                    "亲亲，请稍等一下~",
                    "亲亲，马上为您处理~",
                    "亲亲，正在查询中~",
                ]
                fallback_msg = random.choice(variations)
                sender = SendMessage(shop_id, user_id)
                send_result = sender.send_text(from_uid, fallback_msg)
                if send_result:
                    send_success = True
                    self.logger.info(f"[商品推荐-异常已回复] 消息='{fallback_msg}'")
                else:
                    self.logger.error(f"[商品推荐-异常回复失败] 消息='{fallback_msg}'")
            except Exception as send_err:
                self.logger.error(f"[商品推荐-异常发送失败] error={send_err}")

            manual_triggered = True
            try:
                session_result = db_manager.create_manual_reply_session(
                    shop_id=shop_id,
                    user_id=user_id,
                    from_uid=from_uid,
                    shop_name=shop_name,
                    trigger_reason=f"店铺【{shop_name}】商品推荐系统异常",
                    trigger_content=f"消费者请求: {context.content[:200] if context.content else ''}, 异常: {str(exception)[:300]}, 回复发送: {'成功' if send_success else '失败'}"
                )
                self.logger.info(f"[商品推荐-异常人工标记] 店铺={shop_name}({shop_id}), session_created={session_result}, 状态=挂起")
            except Exception as db_err:
                self.logger.error(f"[商品推荐-异常人工标记失败] error={db_err}")

            db_manager.log_product_recommend(
                shop_id=shop_id,
                user_id=user_id,
                from_uid=from_uid,
                shop_name=shop_name,
                consumer_message=context.content if context.content else "",
                status="failed",
                products_count=0,
                recommended_count=0,
                current_season=self._get_season_name(self._get_current_season()),
                error_type=type(exception).__name__,
                error_message=str(exception)[:500],
                manual_reply_triggered=True,
                processing_time_ms=0,
            )

        await self.log_message(context, "商品推荐-系统异常转人工",
                               f"店铺={shop_id}({shop_name}), 异常={type(exception).__name__}: {str(exception)}")

    async def _send_reply(self, from_uid: str, shop_id: str, user_id: str,
                            reply: str, context: Context) -> bool:
        try:
            from Channel.pinduoduo.utils.API.send_message import SendMessage
            sender = SendMessage(shop_id, user_id)
            success = sender.send_text(from_uid, reply)
            self.logger.info(
                f"[商品推荐-发送回复] success={success}, "
                f"消费者={from_uid}, "
                f"回复预览={reply[:80]}..."
            )
            if not success:
                self.logger.warning(f"[商品推荐-发送失败]")
            return success
        except Exception as e:
            self.logger.error(f"[商品推荐-发送异常] error={e}")
            return False
