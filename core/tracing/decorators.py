"""
@trace() 装饰器

声明式Span追踪，自动捕获函数耗时、参数、异常。
支持同步和异步函数。
"""

from __future__ import annotations

import functools
import inspect
from typing import Callable, List, Optional, Dict, Any

from .span import create_span
from .config import TracingConfig


def trace(
    service_name: str,
    operation_name: Optional[str] = None,
    extract_params: Optional[List[str]] = None,
    extract_result: bool = False,
    on_error: str = "error",
    sample_rate: Optional[float] = None,
) -> Callable:
    """追踪装饰器

    自动为被装饰的函数创建Span，捕获耗时、参数和异常。

    Args:
        service_name: 服务名称（如 "AIReplyHandler", "CustomerAgent"）
        operation_name: 操作名称，默认取函数名
        extract_params: 需要提取的参数名列表，自动截断超长字符串
        extract_result: 是否提取返回结果摘要
        on_error: 错误处理策略 — "error" | "fallback" | "ignore"
        sample_rate: 采样率，默认使用全局配置

    Usage:
        @trace("AIReplyHandler", extract_params=["context", "metadata"])
        async def handle(self, context, metadata):
            ...

        @trace("SendMessage", "send_text_api", extract_result=True)
        async def send_text(self, recipient_uid, message_content):
            ...
    """
    if sample_rate is None:
        try:
            sample_rate = TracingConfig().sample_rate
        except Exception:
            sample_rate = 0.01

    def decorator(func: Callable) -> Callable:
        op_name = operation_name or func.__name__

        if inspect.iscoroutinefunction(func):
            # 异步函数
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                async with create_span(
                    service_name=service_name,
                    operation_name=op_name,
                    sample_rate=sample_rate,
                ) as span:
                    # 设置标签
                    span.set_tag("decorated", "true")

                    # 提取参数
                    if extract_params:
                        params = _extract_named_params(
                            func, args, kwargs, extract_params
                        )
                        if params:
                            span.set_params(params)

                    try:
                        result = await func(*args, **kwargs)

                        # 提取结果
                        if extract_result and result is not None:
                            span.set_result(_extract_result_summary(result))

                        return result

                    except Exception as e:
                        if on_error == "error":
                            span.set_error(e)
                        elif on_error == "fallback":
                            span.set_status("fallback")
                            span.set_metadata("error", str(e))
                        elif on_error == "ignore":
                            span.set_metadata("ignored_error", str(e))
                        else:
                            span.set_error(e)
                        raise

            return async_wrapper

        else:
            # 同步函数
            @functools.wraps(func)
            def sync_wrapper(*args, **kwargs):
                from .span import Span

                span = Span(
                    service_name=service_name,
                    operation_name=op_name,
                    sample_rate=sample_rate,
                )
                span.set_tag("decorated", "true")

                if extract_params:
                    params = _extract_named_params(
                        func, args, kwargs, extract_params
                    )
                    if params:
                        span.set_params(params)

                try:
                    result = func(*args, **kwargs)

                    if extract_result and result is not None:
                        span.set_result(_extract_result_summary(result))

                    return result

                except Exception as e:
                    if on_error == "error":
                        span.set_error(e)
                    elif on_error == "fallback":
                        span.set_status("fallback")
                        span.set_metadata("error", str(e))
                    elif on_error == "ignore":
                        span.set_metadata("ignored_error", str(e))
                    else:
                        span.set_error(e)
                    raise
                finally:
                    span.complete()
                    span_info = span.to_span_info()
                    if span_info:
                        try:
                            from .collector import get_collector
                            collector = get_collector()
                            if collector:
                                collector.collect_span_sync(span_info)
                        except Exception:
                            pass

            return sync_wrapper

    return decorator


def _extract_named_params(
    func: Callable,
    args: tuple,
    kwargs: dict,
    param_names: List[str],
) -> Dict[str, Any]:
    """从函数参数中提取指定名称的参数值"""
    result = {}
    sig = inspect.signature(func)

    # 绑定参数
    bound = sig.bind(*args, **kwargs)
    bound.apply_defaults()

    for name in param_names:
        if name in bound.arguments:
            value = bound.arguments[name]
            result[name] = _sanitize_value(value)

    return result


def _sanitize_value(value: Any, max_length: int = 200) -> Any:
    """清洗参数值，截断超长字符串"""
    if isinstance(value, str):
        if len(value) > max_length:
            return value[:max_length] + "..."
        return value
    elif isinstance(value, (int, float, bool, type(None))):
        return value
    elif isinstance(value, dict):
        return {k: _sanitize_value(v) for k, v in list(value.items())[:5]}
    elif isinstance(value, (list, tuple)):
        return [_sanitize_value(v) for v in list(value)[:5]]
    else:
        return str(value)[:max_length]


def _extract_result_summary(result: Any) -> Dict[str, Any]:
    """从返回值中提取摘要"""
    if isinstance(result, dict):
        return {
            k: _sanitize_value(v)
            for k, v in list(result.items())[:5]
        }
    elif isinstance(result, bool):
        return {"success": result}
    elif isinstance(result, (int, float)):
        return {"value": result}
    elif isinstance(result, str):
        return {"length": len(result)}
    elif result is None:
        return {"result": None}
    elif hasattr(result, "content"):
        return {
            "type": type(result).__name__,
            "content_length": len(getattr(result, "content", "") or ""),
        }
    else:
        return {"type": type(result).__name__}