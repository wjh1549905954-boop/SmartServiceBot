"""
追踪数据模型

定义Span、Trace、告警记录、查询过滤条件等核心数据结构。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from enum import Enum


class SpanStatus(str, Enum):
    """Span状态"""
    OK = "ok"
    ERROR = "error"
    FALLBACK = "fallback"


@dataclass
class SpanInfo:
    """Span数据模型 - 追踪树的最小单元

    代表一次具体的操作调用（如 "handle", "search_knowledge", "send_text_api"）。
    多个Span通过 trace_id 组成一个 Trace，通过 parent_span_id 形成调用树。
    """

    span_id: str  # Span唯一ID
    trace_id: str  # 所属Trace ID
    parent_span_id: Optional[str] = None  # 父Span ID

    # 服务标识
    service_name: str = ""  # 如 "AIReplyHandler", "CustomerAgent"
    operation_name: str = ""  # 如 "handle", "async_reply", "search_knowledge"

    # 时间戳
    start_time: float = 0.0  # 开始时间 (Unix timestamp, time.time())
    end_time: Optional[float] = None  # 结束时间
    duration_ms: Optional[float] = None  # 耗时(毫秒)

    # 状态
    status: str = SpanStatus.OK.value

    # 错误信息
    error_message: Optional[str] = None
    error_type: Optional[str] = None

    # 参数与结果摘要
    params: Dict[str, Any] = field(default_factory=dict)
    result: Optional[Dict[str, Any]] = None

    # 标签与元数据
    tags: Dict[str, str] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # 持久化时间戳
    created_at: Optional[float] = None

    def __post_init__(self):
        import time
        if self.created_at is None:
            self.created_at = time.time()

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于序列化）"""
        return {
            "span_id": self.span_id,
            "trace_id": self.trace_id,
            "parent_span_id": self.parent_span_id,
            "service_name": self.service_name,
            "operation_name": self.operation_name,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "error_message": self.error_message,
            "error_type": self.error_type,
            "params": self.params,
            "result": self.result,
            "tags": self.tags,
            "metadata": self.metadata,
            "created_at": self.created_at,
        }


@dataclass
class TraceInfo:
    """Trace数据模型 - 一次完整请求的所有Span集合"""

    trace_id: str  # 全局唯一Trace ID
    root_service: str = ""  # 根服务名称
    start_time: float = 0.0  # 开始时间
    end_time: Optional[float] = None  # 结束时间
    total_duration_ms: Optional[float] = None  # 总耗时
    span_count: int = 0  # Span数量
    error_count: int = 0  # 错误Span数量
    status: str = SpanStatus.OK.value  # "ok", "partial_error", "error"

    # 关联信息
    request_id: Optional[str] = None
    user_id: Optional[str] = None
    shop_id: Optional[str] = None
    channel: Optional[str] = None

    # Spans数据（查询详情时填充）
    spans: List[SpanInfo] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "trace_id": self.trace_id,
            "root_service": self.root_service,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "total_duration_ms": self.total_duration_ms,
            "span_count": self.span_count,
            "error_count": self.error_count,
            "status": self.status,
            "request_id": self.request_id,
            "user_id": self.user_id,
            "shop_id": self.shop_id,
            "channel": self.channel,
            "spans": [s.to_dict() for s in self.spans],
        }


@dataclass
class TraceQueryFilter:
    """Trace查询过滤条件"""

    # 时间范围
    start_time: Optional[float] = None
    end_time: Optional[float] = None

    # 服务筛选
    service_name: Optional[str] = None
    operation_name: Optional[str] = None

    # 状态筛选
    status: Optional[str] = None  # "ok", "error", "fallback"

    # ID筛选
    trace_id: Optional[str] = None
    shop_id: Optional[str] = None
    user_id: Optional[str] = None

    # 分页
    page: int = 1
    page_size: int = 20

    # 排序
    order_by: str = "start_time"  # "start_time", "total_duration_ms"
    order_desc: bool = True


@dataclass
class AlertRecord:
    """告警记录"""

    alert_id: str  # 告警唯一ID
    rule_id: str  # 告警规则ID
    rule_name: str  # 告警规则名称
    severity: str  # "critical", "warning", "info"
    metric: str  # 触发的指标名称
    current_value: float  # 当前指标值
    threshold: float  # 阈值
    condition: str  # "gt", "lt", "gte", "lte"
    service_filter: str  # 服务过滤
    triggered_at: float  # 触发时间
    resolved: bool = False  # 是否已解决
    resolved_at: Optional[float] = None
    message: str = ""  # 告警描述

    def to_dict(self) -> Dict[str, Any]:
        return {
            "alert_id": self.alert_id,
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "severity": self.severity,
            "metric": self.metric,
            "current_value": self.current_value,
            "threshold": self.threshold,
            "condition": self.condition,
            "service_filter": self.service_filter,
            "triggered_at": self.triggered_at,
            "resolved": self.resolved,
            "resolved_at": self.resolved_at,
            "message": self.message,
        }