"""
Trace上下文管理

利用Python contextvars实现跨异步边界的Trace上下文传播。
支持在asyncio协程中自动传播trace_id和span父子关系。
"""

from __future__ import annotations

import contextvars
import uuid
from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class TraceContext:
    """Trace上下文 - 在一次请求的完整生命周期中传播"""

    trace_id: str  # 全局唯一的Trace ID
    current_span_id: Optional[str] = None  # 当前活跃Span ID
    parent_span_id: Optional[str] = None  # 父Span ID

    # 关联业务信息（用于查询和告警）
    shop_id: Optional[str] = None
    user_id: Optional[str] = None
    channel: Optional[str] = None
    request_id: Optional[str] = None


# === contextvars 定义 ===
# 使用 contextvars 实现异步安全的上下文传播，无需手动传递参数

_trace_context_var: contextvars.ContextVar[Optional[TraceContext]] = contextvars.ContextVar(
    "trace_context", default=None
)

_span_stack_var: contextvars.ContextVar[List[str]] = contextvars.ContextVar(
    "span_stack", default=None
)

# 采样决策（同一Trace内复用）
_sample_decision_var: contextvars.ContextVar[Optional[bool]] = contextvars.ContextVar(
    "sample_decision", default=None
)


def generate_trace_id() -> str:
    """生成Trace ID（16位十六进制，平衡可读性和唯一性）"""
    return uuid.uuid4().hex[:16]


def generate_span_id() -> str:
    """生成Span ID（8位十六进制）"""
    return uuid.uuid4().hex[:8]


def get_current_trace() -> Optional[TraceContext]:
    """获取当前协程的Trace上下文"""
    return _trace_context_var.get()


def set_current_trace(ctx: TraceContext):
    """设置当前协程的Trace上下文"""
    _trace_context_var.set(ctx)


def new_trace(
    shop_id: Optional[str] = None,
    user_id: Optional[str] = None,
    channel: Optional[str] = None,
    request_id: Optional[str] = None,
) -> TraceContext:
    """创建新的Trace并设置为当前上下文的Trace

    Args:
        shop_id: 店铺ID
        user_id: 用户ID
        channel: 渠道类型
        request_id: 关联的请求ID（如message_id）

    Returns:
        TraceContext: 新创建的Trace上下文
    """
    ctx = TraceContext(
        trace_id=generate_trace_id(),
        shop_id=shop_id,
        user_id=user_id,
        channel=channel,
        request_id=request_id,
    )
    _trace_context_var.set(ctx)
    _span_stack_var.set([])
    _sample_decision_var.set(None)
    return ctx


def get_current_span_id() -> Optional[str]:
    """获取当前协程的活跃Span ID"""
    ctx = _trace_context_var.get()
    return ctx.current_span_id if ctx else None


def get_span_stack() -> List[str]:
    """获取当前Span栈"""
    stack = _span_stack_var.get()
    return stack if stack is not None else []


def push_span(span_id: str):
    """将Span ID压入栈"""
    stack = _span_stack_var.get()
    if stack is None:
        stack = []
    stack.append(span_id)
    _span_stack_var.set(stack)

    # 更新当前活跃Span
    ctx = _trace_context_var.get()
    if ctx:
        ctx.parent_span_id = ctx.current_span_id
        ctx.current_span_id = span_id
        _trace_context_var.set(ctx)


def pop_span(span_id: str):
    """将Span ID弹出栈"""
    stack = _span_stack_var.get()
    if stack is None:
        stack = []

    if span_id in stack:
        stack.remove(span_id)
    _span_stack_var.set(stack)

    # 恢复父Span为当前活跃Span
    ctx = _trace_context_var.get()
    if ctx:
        ctx.current_span_id = stack[-1] if stack else None
        _trace_context_var.set(ctx)


def get_sample_decision() -> Optional[bool]:
    """获取当前Trace的采样决策"""
    return _sample_decision_var.get()


def set_sample_decision(decision: bool):
    """设置当前Trace的采样决策"""
    _sample_decision_var.set(decision)


def clear_context():
    """清除当前协程的Trace上下文（在Trace结束时调用）"""
    _trace_context_var.set(None)
    _span_stack_var.set(None)
    _sample_decision_var.set(None)