"""
追踪中间件

在消息入口处自动创建Trace上下文，在消息处理完成后自动清理。
支持跨队列传播trace_id。
"""

from __future__ import annotations

import time
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any

from .trace_context import (
    new_trace,
    get_current_trace,
    set_current_trace,
    clear_context,
    TraceContext,
    set_sample_decision,
)
from .span import create_span
from utils.logger_loguru import get_logger


@asynccontextmanager
async def trace_middleware(
    channel: str = "unknown",
    shop_id: Optional[str] = None,
    user_id: Optional[str] = None,
    request_id: Optional[str] = None,
    extra_tags: Optional[Dict[str, str]] = None,
):
    """追踪中间件 — 异步上下文管理器

    在消息处理链路入口处创建Trace上下文，在整个处理过程中自动传播。

    Usage:
        async with trace_middleware(
            channel="pinduoduo",
            shop_id="123",
            user_id="456",
            request_id=msg_id,
        ) as trace:
            # trace.trace_id 可用于后续传播
            await process_message(msg)
    """
    logger = get_logger("TraceMiddleware")

    # 创建新的Trace上下文
    trace = new_trace(
        shop_id=shop_id,
        user_id=user_id,
        channel=channel,
        request_id=request_id,
    )

    logger.debug(
        f"Trace started: {trace.trace_id} "
        f"(channel={channel}, shop={shop_id}, user={user_id})"
    )

    # 创建根Span
    async with create_span(
        service_name=f"{channel.upper() if channel else 'Unknown'}Channel",
        operation_name="receive_message",
        sample_rate=1.0,  # 根Span始终采样
    ) as span:
        span.set_params({
            "channel": channel,
            "shop_id": shop_id,
            "user_id": user_id,
            "request_id": request_id,
        })

        if extra_tags:
            for k, v in extra_tags.items():
                span.set_tag(k, v)

        try:
            yield trace
        except Exception as e:
            span.set_error(e)
            raise
        finally:
            logger.debug(f"Trace ended: {trace.trace_id}")
            clear_context()


def inject_trace_to_wrapper(wrapper) -> Optional[str]:
    """将当前trace_id注入到MessageWrapper中

    用于跨队列传播trace上下文。

    Args:
        wrapper: MessageWrapper实例

    Returns:
        注入的trace_id，如果无当前trace则返回None
    """
    trace = get_current_trace()
    if trace:
        trace_id = trace.trace_id
        # 动态添加trace_id属性
        wrapper.trace_id = trace_id
        return trace_id
    return None


def restore_trace_from_wrapper(wrapper) -> Optional[TraceContext]:
    """从MessageWrapper恢复trace上下文

    在消费者处理消息时调用，恢复之前注入的trace上下文。

    Args:
        wrapper: MessageWrapper实例

    Returns:
        恢复的TraceContext，如果wrapper无trace_id则返回None
    """
    trace_id = getattr(wrapper, "trace_id", None)
    if not trace_id:
        return None

    # 恢复trace上下文（仅保留trace_id，其他信息由消费者补充）
    ctx = TraceContext(trace_id=trace_id)

    # 恢复shop_id/user_id
    if hasattr(wrapper, "context"):
        context = wrapper.context
        if hasattr(context, "kwargs"):
            kwargs = context.kwargs
            ctx.shop_id = str(kwargs.shop_id) if hasattr(kwargs, "shop_id") and kwargs.shop_id else None
            ctx.user_id = str(kwargs.user_id) if hasattr(kwargs, "user_id") and kwargs.user_id else None

    set_current_trace(ctx)
    # 确保恢复的Trace内所有子Span都被采样
    set_sample_decision(True)
    return ctx