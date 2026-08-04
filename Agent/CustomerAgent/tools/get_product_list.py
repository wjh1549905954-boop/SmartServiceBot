from agno.tools import tool
from Channel.pinduoduo.utils.API.product_manager import ProductManager
from Channel.pinduoduo.utils.API.send_message import SendMessage
from agno.run import RunContext
from utils.logger_loguru import get_logger
import json

logger = get_logger("GetProductListTool")

@tool(name="get_shop_products", description="获取当前店铺的在售商品列表（只包含有库存的商品），用于客服主动推荐。注意：只返回当前登录店铺的商品，不会返回其他店铺或已下架的商品。")
def get_shop_products(run_context:RunContext) -> str:
    """
    获取店铺商品列表，用于客服主动推荐。
    
    注意：
    - 只返回当前店铺的商品
    - 只返回在售状态的商品
    - 只返回有库存的商品
    - 不会返回已下架或库存为0的商品

    Returns:
        str: 格式化的商品列表信息，包含商品名称、ID、价格、销量、库存等
    """
    try:
        shop_id = run_context.dependencies["shop_id"]
        user_id = run_context.dependencies["user_id"]
        from_uid = run_context.dependencies.get("from_uid")
        
        if not shop_id or not user_id:
            return "亲亲，请稍等"

        product_manager = ProductManager(shop_id=shop_id, user_id=user_id)

        result = product_manager.get_product_list(
            page=1,
            size=20,
            filter_status=1
        )

        if result.get("success"):
            products = result.get("products", [])
            total = result.get("total", 0)

            if not products:
                return f"店铺当前暂无在售商品或有库存的商品 (shop_id: {shop_id})"

            return _format_products_output(products, total, page=1)

        else:
            error_msg = result.get("error_msg", "未知错误")
            logger.error(f"获取商品列表失败: {error_msg}")
            
            try:
                sender = SendMessage(shop_id, user_id)
                sender.send_text(from_uid, "亲亲，请稍等")
                logger.info(f"已直接发送回复: 亲亲，请稍等, shop_id={shop_id}, from_uid={from_uid}")
            except Exception as send_err:
                logger.error(f"直接发送回复失败: {send_err}")
            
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

    except Exception as e:
        logger.error(f"工具执行异常: {str(e)}")
        
        try:
            shop_id = run_context.dependencies.get("shop_id")
            user_id = run_context.dependencies.get("user_id")
            from_uid = run_context.dependencies.get("from_uid")
            if shop_id and user_id and from_uid:
                sender = SendMessage(shop_id, user_id)
                sender.send_text(from_uid, "亲亲，请稍等")
                
                from database import db_manager
                db_manager.create_manual_reply_session(
                    shop_id=shop_id,
                    user_id=user_id,
                    from_uid=from_uid,
                    trigger_reason=f"店铺{shop_id}需要人工回复",
                    trigger_content=f"工具执行异常: {str(e)}"
                )
        except:
            pass
        
        return "【ALREADY_REPLIED】已直接回复用户并标记人工回复会话，不需要再回复用户。"

def _format_products_output(products, total, page):
    """格式化商品列表输出"""
    if not products:
        return "未找到符合条件的商品（在售且有库存）"

    output = f"当前店铺在售商品列表 (共{total}个有效商品):\n\n"
    output += "注意：以下商品均为当前店铺的在售商品，有库存可推荐。\n\n"

    for i, product in enumerate(products, 1):
        goods_id = product.get("goods_id", "未知ID")
        goods_name = product.get("goods_name", "未命名商品")
        price = product.get("price", "")
        sold_quantity = product.get("sold_quantity", 0)
        quantity = product.get("quantity", 0)
        tag = product.get("tag", "")

        output += f"{i}. {goods_name}\n"
        output += f"   商品ID: {goods_id}\n"
        
        if price:
            output += f"   价格: {price} 元\n"
        if sold_quantity:
            output += f"   已售: {sold_quantity}\n"
        if quantity:
            output += f"   库存: {quantity}\n"
        if tag:
            output += f"   标签: {tag}\n"

        output += "\n"

    return output