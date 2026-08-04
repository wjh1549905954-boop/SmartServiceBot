"""
兜底消息发送工具 - 自动防重复
"""
import random
import time
from utils.logger_loguru import get_logger

logger = get_logger("FallbackSender")

FALLBACK_MESSAGES = [
    "亲亲，请稍等~",
    "亲亲，请稍等哦~",
    "亲亲，请稍等一下~",
    "亲亲，马上为您处理~",
    "亲亲，正在查询中~",
    "亲亲，正在帮您确认~",
    "亲亲，马上帮您看看~",
    "亲亲，这就为您处理~",
    "亲亲，我帮您查一下~",
    "亲亲，收到您的消息啦~",
    "亲亲，请稍等片刻哈~",
    "亲亲，这就帮您核实~",
    "亲亲，正在努力处理中~",
    "亲亲，立即为您安排~",
    "亲亲，服务马上开启~",
    "亲亲，稍安勿躁哦~",
    "亲亲，马上响应您~",
    "亲亲，已收到您的咨询~",
    "亲亲，正在为您解答~",
    "亲亲，您的专属客服来啦~",
    "收到，请稍等~",
    "好的，马上处理~",
    "好嘞，这就安排~",
    "明白啦，请稍等~",
    "收到亲，正在处理~",
    "好的亲，马上帮您~",
    "嗯嗯，请稍等一下~",
    "好哒，正在查询哦~",
    "收到啦，马上处理哈~",
    "好的呢，这就为您安排~",
    "已收到，正在处理中~",
    "收到！马上为您服务~",
    "好的，立即为您处理~",
    "收到，正在帮您确认中~",
    "好嘞亲，马上安排哦~",
    "嗯嗯收到，稍等片刻~",
    "好的亲亲，马上来~",
    "收到收到，正在查询~",
    "好哒好哒，稍等一下~",
    "明白了，马上帮您看看~",
]

_used_index = 0


def _get_next_message() -> str:
    global _used_index
    msg = FALLBACK_MESSAGES[_used_index % len(FALLBACK_MESSAGES)]
    _used_index += 1
    return msg


def _send_fallback_reply_impl(shop_id: str, user_id: str, from_uid: str, max_retries: int = 5) -> bool:
    if not all([shop_id, user_id, from_uid]):
        logger.warning(f"FallbackSender 缺少参数: shop_id={shop_id}, user_id={user_id}, from_uid={from_uid}")
        return False

    try:
        from Channel.pinduoduo.utils.API.send_message import SendMessage

        used_messages = set()
        sender = SendMessage(shop_id, user_id)

        for attempt in range(max_retries):
            if attempt == 0:
                msg = _get_next_message()
            else:
                available = [m for m in FALLBACK_MESSAGES if m not in used_messages]
                if available:
                    msg = random.choice(available)
                else:
                    suffix = str(int(time.time() * 1000))[-4:]
                    msg = f"亲亲，请稍等~ {suffix}"

            used_messages.add(msg)

            try:
                result = sender.send_text(from_uid, msg)
                if result:
                    logger.info(f"FallbackSender 发送成功 (attempt={attempt+1}): '{msg}'")
                    return True
                logger.warning(f"FallbackSender 发送失败 (attempt={attempt+1}): '{msg}'")
            except Exception as send_err:
                logger.warning(f"FallbackSender 发送异常 (attempt={attempt+1}): {send_err}")
                time.sleep(0.5)

        logger.error(f"FallbackSender 所有{max_retries}次尝试均失败, from_uid={from_uid}")
        return False

    except Exception as e:
        logger.error(f"FallbackSender 异常: {e}")
        return False


async def send_fallback_reply(shop_id: str, user_id: str, from_uid: str, max_retries: int = 5) -> bool:
    """异步版本 - 自动处理 PDD 反重复拦截"""
    return _send_fallback_reply_impl(shop_id, user_id, from_uid, max_retries)


def send_fallback_reply_sync(shop_id: str, user_id: str, from_uid: str, max_retries: int = 5) -> bool:
    """同步版本 - 供 agno 同步工具使用"""
    return _send_fallback_reply_impl(shop_id, user_id, from_uid, max_retries)
