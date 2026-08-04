from agno.tools import tool
from Channel.pinduoduo.utils.API.product_manager import ProductManager
from Channel.pinduoduo.utils.API.send_message import SendMessage
from agno.run import RunContext
from utils.logger_loguru import get_logger
import json

logger = get_logger("RecommendProductsTool")


@tool(name="recommend_products", description="根据用户需求智能推荐店铺商品。当用户询问商品推荐、想买东西、询问有什么商品时使用此工具。会自动获取店铺商品并根据用户需求筛选推荐。")
def recommend_products(run_context: RunContext, user_need: str = "") -> str:
    """
    根据用户需求智能推荐店铺商品
    
    Args:
        user_need: 用户的需求描述，如"想要便宜的衣服"、"需要保湿护肤品"等
    
    Returns:
        str: 推荐的商品信息，包含商品名称、价格、特点等
    """
    try:
        shop_id = run_context.dependencies.get("shop_id")
        user_id = run_context.dependencies.get("user_id")
        from_uid = run_context.dependencies.get("from_uid")
        
        if not shop_id or not user_id:
            logger.error(f"缺少必要参数: shop_id={shop_id}, user_id={user_id}")
            return "推荐商品失败：缺少必要的店铺信息，请确保已登录店铺"

        logger.info(f"开始获取商品列表: shop_id={shop_id}, user_id={user_id}")
        
        product_manager = ProductManager(shop_id=shop_id, user_id=user_id)
        
        if not product_manager.cookies:
            logger.error("ProductManager cookies为空，可能账号未登录或cookies过期")
            return "推荐商品失败：店铺登录状态已过期，请重新登录店铺"

        result = product_manager.get_product_list(
            page=1,
            size=50,
            filter_status=1
        )
        
        logger.debug(f"商品列表API返回: success={result.get('success') if result else 'None'}, total={result.get('total') if result else 'None'}")

        if not result.get("success"):
            error_msg = result.get("error_msg") or result.get("errorMsg") or "API请求失败"
            logger.error(f"获取商品列表失败: {error_msg}, result={result}")
            
            send_ok = False
            try:
                from Message.utils.fallback_sender import send_fallback_reply_sync
                send_ok = send_fallback_reply_sync(shop_id, user_id, from_uid)
            except Exception as send_err:
                logger.error(f"直接发送回复失败: {send_err}")
            
            if not send_ok:
                logger.error(f"所有兜底回复均发送失败: from_uid={from_uid}")
            
            try:
                from database import db_manager
                db_manager.create_manual_reply_session(
                    shop_id=shop_id,
                    user_id=user_id,
                    from_uid=from_uid,
                    trigger_reason=f"店铺{shop_id}需要人工回复",
                    trigger_content=f"获取商品列表失败: {error_msg}"
                )
                logger.info(f"已创建人工回复会话标记: shop_id={shop_id}, from_uid={from_uid}")
            except Exception as db_err:
                logger.error(f"创建人工回复会话失败: {db_err}")
            
            return "【ALREADY_REPLIED】已直接回复用户并标记人工回复会话，不需要再回复用户。"

        products = result.get("products", [])
        total = result.get("total", 0)

        if not products:
            return "店铺当前暂无在售商品可推荐"

        recommended = _filter_and_rank_products(products, user_need)

        if not recommended:
            return f"店铺共有{total}个商品，但暂时没有完全符合'{user_need}'的商品。您可以浏览其他商品或告诉我更具体的需求。"

        output = _format_recommendation(recommended[:5], user_need)
        
        if from_uid and recommended:
            top_product = recommended[0]
            goods_id = top_product.get("goods_id")
            if goods_id:
                sender = SendMessage(shop_id, user_id)
                send_result = sender.send_mallGoodsCard(from_uid, goods_id, biz_type=2)
                if send_result and send_result.get("success"):
                    output += "\n\n✅ 已为您发送最推荐的商品卡片，请点击查看详情。"
                    logger.info(f"自动发送推荐商品卡片: goods_id={goods_id}")

        return output

    except Exception as e:
        logger.error(f"商品推荐工具执行异常: {str(e)}")
        return f"推荐商品时发生异常: {str(e)}"


def _filter_and_rank_products(products: list, user_need: str) -> list:
    """根据用户需求筛选和排序商品"""
    if not user_need:
        return sorted(products, key=lambda p: p.get("sold_quantity", 0), reverse=True)

    keywords = user_need.lower().split()
    
    scored_products = []
    for product in products:
        goods_name = product.get("goods_name", "").lower()
        tag = product.get("tag", "").lower()
        sold_quantity = product.get("sold_quantity", 0)
        
        match_score = 0
        for keyword in keywords:
            if keyword in goods_name:
                match_score += 10
            if keyword in tag:
                match_score += 5
        
        popularity_score = min(sold_quantity / 100, 10)
        
        total_score = match_score + popularity_score
        
        if match_score > 0 or not user_need:
            scored_products.append({
                "product": product,
                "score": total_score,
                "match_score": match_score
            })
    
    if user_need and keywords:
        scored_products = [p for p in scored_products if p["match_score"] > 0]
    
    scored_products.sort(key=lambda x: x["score"], reverse=True)
    
    return [p["product"] for p in scored_products]


def _format_recommendation(products: list, user_need: str) -> str:
    """格式化推荐结果"""
    if user_need:
        output = f"根据您的需求「{user_need}」，为您推荐以下商品：\n\n"
    else:
        output = "为您推荐店铺热门商品：\n\n"

    for i, product in enumerate(products, 1):
        goods_name = product.get("goods_name", "未命名商品")
        goods_id = product.get("goods_id", "")
        price = product.get("price", "")
        sold_quantity = product.get("sold_quantity", 0)
        quantity = product.get("quantity", 0)
        tag = product.get("tag", "")

        output += f"【推荐{i}】{goods_name}\n"
        if price:
            output += f"   💰 价格: {price} 元\n"
        if sold_quantity:
            output += f"   🔥 已售: {sold_quantity}+ 人购买\n"
        if quantity:
            output += f"   📦 库存充足\n"
        if tag:
            output += f"   🏷 标签: {tag}\n"
        output += "\n"

    output += "💡 您可以直接点击商品卡片查看详情，或告诉我您想了解哪个商品的更多信息。"
    
    return output