"""
链路追踪核心模块

提供从用户请求接入到最终响应的全链路追踪能力：
- Trace上下文管理（trace_id、span_id生成与跨异步传播）
- Span生命周期管理
- @trace()装饰器 / with create_span()上下文管理器
- 异步数据采集与SQLite持久化
- 多维度查询API
- 告警规则引擎
- 追踪数据导出（JSON/CSV）

使用方式：
    # 装饰器
    from core.tracing import trace
    @trace("MyService")
    async def my_method(self, ...):
        ...

    # 上下文管理器
    from core.tracing import create_span
    async with create_span("MyService", "my_operation") as span:
        span.set_params({"key": "value"})
        ...

    # 启动追踪系统
    from core.tracing import TracingSystem
    await TracingSystem.startup()
"""

from .trace_context import (
    TraceContext,
    generate_trace_id,
    generate_span_id,
    get_current_trace,
    set_current_trace,
    new_trace,
    get_current_span_id,
)
from .models import SpanInfo, TraceInfo, TraceQueryFilter
from .span import Span, SpanStatus, create_span, get_active_span
from .config import TracingConfig, DEFAULT_PERFORMANCE_BASELINES
from .collector import TraceCollector
from .storage import TraceStorage
from .decorators import trace
from .exporter import TraceExporter
from .alert import AlertRule, AlertEngine


class TracingSystem:
    """追踪系统管理器 - 统一管理追踪系统的生命周期"""

    _initialized = False

    @classmethod
    async def startup(
        cls,
        config: "TracingConfig | None" = None,
        collector: "TraceCollector | None" = None,
        storage: "TraceStorage | None" = None,
        alert_engine: "AlertEngine | None" = None,
    ):
        """启动追踪系统

        Args:
            config: 追踪配置，默认从TracingConfig加载
            collector: 采集器实例，默认自动创建
            storage: 存储实例，默认自动创建
            alert_engine: 告警引擎实例，默认自动创建
        """
        if cls._initialized:
            return

        import asyncio
        from utils.logger_loguru import get_logger
        _logger = get_logger("TracingSystem")

        if config is None:
            config = TracingConfig()

        if storage is None:
            storage = TraceStorage(db_path=config.db_path)

        if collector is None:
            collector = TraceCollector(
                buffer_size=config.buffer_size,
                flush_interval=config.flush_interval_seconds,
                storage=storage,
            )

        if alert_engine is None:
            alert_engine = AlertEngine(storage=storage)

        # 启动采集器刷新循环
        _flush_task = asyncio.create_task(collector._flush_loop())

        # 启动告警检查循环
        _alert_task = asyncio.create_task(alert_engine._check_loop())

        # 启动数据清理循环
        _cleanup_task = asyncio.create_task(
            _cleanup_loop(storage, config.retention_days)
        )

        # 存储引用到配置
        config._collector = collector
        config._storage = storage
        config._alert_engine = alert_engine
        config._flush_task = _flush_task
        config._alert_task = _alert_task
        config._cleanup_task = _cleanup_task

        cls._initialized = True
        _logger.info(
            f"追踪系统已启动 "
            f"(buffer={config.buffer_size}, "
            f"flush_interval={config.flush_interval_seconds}s, "
            f"retention={config.retention_days}d)"
        )

    @classmethod
    async def shutdown(cls):
        """关闭追踪系统"""
        if not cls._initialized:
            return

        from utils.logger_loguru import get_logger
        _logger = get_logger("TracingSystem")

        try:
            from .config import TracingConfig
            config = TracingConfig()

            # 取消后台任务
            for task_attr in ("_flush_task", "_alert_task", "_cleanup_task"):
                task = getattr(config, task_attr, None)
                if task and not task.done():
                    task.cancel()
                    try:
                        await task
                    except Exception:
                        pass

            # 最后一次刷新缓冲
            if config._collector:
                await config._collector._flush_buffer()
                await config._collector.shutdown()

            cls._initialized = False
            _logger.info("追踪系统已关闭")
        except Exception as e:
            _logger.error(f"追踪系统关闭异常: {e}")


async def _cleanup_loop(storage: "TraceStorage", retention_days: int):
    """数据清理循环"""
    import asyncio
    from utils.logger_loguru import get_logger
    _logger = get_logger("TracingCleanup")

    while True:
        try:
            # 每天清理一次
            await asyncio.sleep(86400)
            deleted = await storage.cleanup_old_data(retention_days)
            if deleted > 0:
                _logger.info(f"已清理过期追踪数据: {deleted} 条")
        except asyncio.CancelledError:
            break
        except Exception as e:
            _logger.error(f"数据清理异常: {e}")


__all__ = [
    # 上下文管理
    "TraceContext",
    "generate_trace_id",
    "generate_span_id",
    "get_current_trace",
    "set_current_trace",
    "new_trace",
    "get_current_span_id",
    # 数据模型
    "SpanInfo",
    "TraceInfo",
    "TraceQueryFilter",
    # Span管理
    "Span",
    "SpanStatus",
    "create_span",
    "get_active_span",
    # 配置
    "TracingConfig",
    "DEFAULT_PERFORMANCE_BASELINES",
    # 核心组件
    "TraceCollector",
    "TraceStorage",
    "TraceExporter",
    "AlertRule",
    "AlertEngine",
    # 装饰器
    "trace",
    # 系统管理
    "TracingSystem",
]