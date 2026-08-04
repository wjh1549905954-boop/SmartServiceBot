"""
Span管理器

提供Span生命周期管理，包括创建、参数设置、结果记录、错误捕获和完成。
支持同步和异步上下文管理器（with语句）。
"""

from __future__ import annotations

import time
from typing import Optional, Dict, Any, Type
from contextlib import asynccontextmanager

from .models import SpanInfo, SpanStatus
from .trace_context import (
    generate_span_id,
    get_current_trace,
    push_span,
    pop_span,
    get_current_span_id,
    get_sample_decision,
    set_sample_decision,
)


class Span:
    """Span管理器 - 封装一次操作的追踪信息

    生命周期：
    1. 创建（生成span_id，设置为当前活跃span）
    2. 设置参数/标签
    3. 操作执行
    4. 完成/记录错误
    5. 关闭（生成SpanInfo，恢复父span为活跃）
    """

    def __init__(
        self,
        service_name: str,
        operation_name: str = "",
        sample_rate: float = 0.01,
    ):
        self._service_name = service_name
        self._operation_name = operation_name
        self._sample_rate = sample_rate

        # 生成Span ID
        self._span_id = generate_span_id()

        # 获取父Span ID
        trace = get_current_trace()
        self._trace_id = trace.trace_id if trace else ""
        self._parent_span_id = get_current_span_id()

        # 时间信息（使用 time.time() 而非 perf_counter()，
        # 因为 start_time 会被存储到数据库并用于按时间范围查询，
        # perf_counter 返回的是相对计时器值，与 Unix 时间戳不兼容）
        self._start_time = time.time()
        self._end_time: Optional[float] = None
        self._duration_ms: Optional[float] = None

        # 状态
        self._status = SpanStatus.OK.value

        # 错误
        self._error_message: Optional[str] = None
        self._error_type: Optional[str] = None

        # 数据
        self._params: Dict[str, Any] = {}
        self._result: Optional[Dict[str, Any]] = None
        self._tags: Dict[str, str] = {}
        self._metadata: Dict[str, Any] = {}

        # 采样决策
        self._should_sample = self._decide_sample()

        # 是否已完成
        self._completed = False

        # 入栈
        push_span(self._span_id)

    def _decide_sample(self) -> bool:
        """决定是否采样此Span"""
        # 先检查是否已有决策
        decision = get_sample_decision()
        if decision is not None:
            return decision

        # 随机决定
        import random
        decision = random.random() < self._sample_rate
        set_sample_decision(decision)
        return decision

    @property
    def span_id(self) -> str:
        return self._span_id

    @property
    def trace_id(self) -> str:
        return self._trace_id

    @property
    def parent_span_id(self) -> Optional[str]:
        return self._parent_span_id

    @property
    def should_sample(self) -> bool:
        return self._should_sample

    def set_params(self, params: Dict[str, Any]):
        """设置操作参数摘要"""
        if self._should_sample:
            self._params = self._sanitize_dict(params)

    def set_result(self, result: Dict[str, Any]):
        """设置操作结果摘要"""
        if self._should_sample:
            self._result = self._sanitize_dict(result)

    def set_tag(self, key: str, value: str):
        """设置标签"""
        if self._should_sample:
            self._tags[key] = value

    def set_metadata(self, key: str, value: Any):
        """设置元数据"""
        if self._should_sample:
            self._metadata[key] = value

    def set_error(self, error: Exception):
        """记录错误"""
        self._status = SpanStatus.ERROR.value
        self._error_message = str(error)
        self._error_type = type(error).__name__

    def set_status(self, status: str):
        """设置状态"""
        self._status = status

    def complete(self):
        """完成Span"""
        if self._completed:
            return
        self._completed = True

        self._end_time = time.time()
        self._duration_ms = round((self._end_time - self._start_time) * 1000, 2)

        # 出栈
        pop_span(self._span_id)

    def to_span_info(self) -> Optional[SpanInfo]:
        """转换为SpanInfo模型"""
        if not self._completed:
            return None

        if not self._should_sample:
            return None

        return SpanInfo(
            span_id=self._span_id,
            trace_id=self._trace_id,
            parent_span_id=self._parent_span_id,
            service_name=self._service_name,
            operation_name=self._operation_name,
            start_time=self._start_time,
            end_time=self._end_time,
            duration_ms=self._duration_ms,
            status=self._status,
            error_message=self._error_message,
            error_type=self._error_type,
            params=self._params,
            result=self._result,
            tags=self._tags,
            metadata=self._metadata,
        )

    @staticmethod
    def _sanitize_dict(d: Dict[str, Any], max_value_length: int = 500) -> Dict[str, Any]:
        """清洗字典，截断过长的值"""
        result = {}
        for k, v in d.items():
            if isinstance(v, str) and len(v) > max_value_length:
                result[k] = v[:max_value_length] + "..."
            elif isinstance(v, (int, float, bool, type(None))):
                result[k] = v
            elif isinstance(v, dict):
                result[k] = Span._sanitize_dict(v, max_value_length)
            else:
                result[k] = str(v)[:max_value_length]
        return result


def get_active_span() -> Optional[Span]:
    """获取当前活跃的Span（由create_span上下文管理器管理）"""
    # 此函数为外部预留接口，当前通过contextvars栈获取
    return None


@asynccontextmanager
async def create_span(
    service_name: str,
    operation_name: str = "",
    sample_rate: float = 0.01,
):
    """创建Span的异步上下文管理器

    使用方式：
        async with create_span("MyService", "my_op") as span:
            span.set_params({"user_id": "123"})
            result = await do_something()
            span.set_result({"count": len(result)})

    自动处理：
    - 进入：创建Span，设置为当前活跃span
    - 退出：完成Span，收集到TraceCollector
    - 异常：记录错误信息
    """
    span = Span(
        service_name=service_name,
        operation_name=operation_name or "unknown",
        sample_rate=sample_rate,
    )

    try:
        yield span
    except Exception as e:
        span.set_error(e)
        raise
    finally:
        span.complete()

        # 收集到采集器（同步写入，兼容Qt事件循环）
        span_info = span.to_span_info()
        if span_info:
            try:
                from .collector import get_collector
                collector = get_collector()
                if collector:
                    collector.collect_span_sync(span_info)
            except Exception:
                # 采集失败不应影响业务逻辑
                pass