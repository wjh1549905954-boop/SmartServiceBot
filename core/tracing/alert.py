"""
告警规则引擎

基于规则的告警检查，定时评估指标并触发告警。
支持高延迟、高错误率、高兜底率、连接异常等告警规则。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

from .models import AlertRecord
from utils.logger_loguru import get_logger


@dataclass
class AlertRule:
    """告警规则定义"""

    rule_id: str
    name: str
    metric: str  # "duration_p95", "error_rate", "fallback_rate", "error_count"
    service_filter: str  # 服务名称过滤（如 "AIReplyHandler.get_ai_reply"）
    condition: str  # "gt", "lt", "gte", "lte"
    threshold: float
    window_minutes: int = 5  # 统计窗口（分钟）
    cooldown_minutes: int = 10  # 冷却时间
    severity: str = "warning"  # "critical", "warning", "info"
    enabled: bool = True


# 默认告警规则
DEFAULT_ALERT_RULES: List[AlertRule] = [
    AlertRule(
        rule_id="high_ai_latency",
        name="AI回复延迟过高",
        metric="duration_p95",
        service_filter="AIReplyHandler.get_ai_reply",
        condition="gt",
        threshold=10000,  # 10秒
        window_minutes=5,
        cooldown_minutes=10,
        severity="warning",
    ),
    AlertRule(
        rule_id="high_error_rate",
        name="错误率过高",
        metric="error_rate",
        service_filter="AIReplyHandler",
        condition="gt",
        threshold=0.1,  # 10%
        window_minutes=5,
        cooldown_minutes=15,
        severity="critical",
    ),
    AlertRule(
        rule_id="high_fallback_rate",
        name="兜底处理率过高",
        metric="fallback_rate",
        service_filter="AIReplyHandler",
        condition="gt",
        threshold=0.3,  # 30%
        window_minutes=10,
        cooldown_minutes=30,
        severity="warning",
    ),
    AlertRule(
        rule_id="connection_error_spike",
        name="连接异常激增",
        metric="error_count",
        service_filter="PDDChannel",
        condition="gt",
        threshold=5,
        window_minutes=5,
        cooldown_minutes=10,
        severity="critical",
    ),
    AlertRule(
        rule_id="agent_high_latency",
        name="Agent调用延迟过高",
        metric="duration_p95",
        service_filter="CustomerAgent.async_reply",
        condition="gt",
        threshold=15000,  # 15秒
        window_minutes=5,
        cooldown_minutes=10,
        severity="warning",
    ),
]


class AlertEngine:
    """告警引擎

    定时检查追踪数据，评估告警规则，触发告警通知。

    通知方式：
    1. 日志记录（专用告警日志）
    2. 数据库持久化（alerts表）
    3. 预留UI信号接口
    """

    def __init__(
        self,
        storage=None,
        rules: Optional[List[AlertRule]] = None,
        check_interval: int = 60,
    ):
        self._storage = storage
        self._rules: Dict[str, AlertRule] = {}
        self._check_interval = check_interval
        self._logger = get_logger("AlertEngine")
        self._running = False
        self._check_task: Optional[asyncio.Task] = None

        # 冷却记录：rule_id -> 上次触发时间
        self._cooldown: Dict[str, float] = {}

        # 加载规则
        for rule in (rules or DEFAULT_ALERT_RULES):
            self.add_rule(rule)

        self._logger.info(
            f"告警引擎初始化完成，已加载 {len(self._rules)} 条规则"
        )

    def add_rule(self, rule: AlertRule):
        """添加告警规则"""
        self._rules[rule.rule_id] = rule

    def remove_rule(self, rule_id: str):
        """移除告警规则"""
        self._rules.pop(rule_id, None)

    def get_rules(self) -> List[AlertRule]:
        """获取所有规则"""
        return list(self._rules.values())

    async def _check_loop(self) -> None:
        """定时告警检查循环"""
        self._running = True
        self._logger.info(
            f"告警检查循环启动 (interval={self._check_interval}s)"
        )

        while self._running:
            try:
                await asyncio.sleep(self._check_interval)
                await self.evaluate_rules()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self._logger.error(f"告警检查异常: {e}")

    async def evaluate_rules(self) -> List[AlertRecord]:
        """评估所有告警规则，返回触发的告警记录"""
        triggered: List[AlertRecord] = []

        if not self._storage:
            self._logger.warning("存储未设置，跳过告警检查")
            return triggered

        now = time.time()

        for rule in self._rules.values():
            if not rule.enabled:
                continue

            # 检查冷却时间
            last_triggered = self._cooldown.get(rule.rule_id, 0)
            if now - last_triggered < rule.cooldown_minutes * 60:
                continue

            try:
                current_value = await self._evaluate_metric(rule)
                if current_value is None:
                    continue

                # 判断是否触发
                triggered_flag = False
                if rule.condition == "gt":
                    triggered_flag = current_value > rule.threshold
                elif rule.condition == "lt":
                    triggered_flag = current_value < rule.threshold
                elif rule.condition == "gte":
                    triggered_flag = current_value >= rule.threshold
                elif rule.condition == "lte":
                    triggered_flag = current_value <= rule.threshold

                if triggered_flag:
                    alert = AlertRecord(
                        alert_id=uuid.uuid4().hex[:12],
                        rule_id=rule.rule_id,
                        rule_name=rule.name,
                        severity=rule.severity,
                        metric=rule.metric,
                        current_value=round(current_value, 2),
                        threshold=rule.threshold,
                        condition=rule.condition,
                        service_filter=rule.service_filter,
                        triggered_at=now,
                        message=(
                            f"[{rule.severity.upper()}] {rule.name}: "
                            f"{rule.metric}={current_value:.2f} "
                            f"{rule.condition} {rule.threshold}"
                        ),
                    )

                    # 记录冷却时间
                    self._cooldown[rule.rule_id] = now
                    triggered.append(alert)

                    # 通知
                    await self._notify(alert)

            except Exception as e:
                self._logger.error(
                    f"评估告警规则 {rule.rule_id} 失败: {e}"
                )

        return triggered

    async def _evaluate_metric(self, rule: AlertRule) -> Optional[float]:
        """评估单个指标"""
        window_seconds = rule.window_minutes * 60

        spans = await self._storage.get_recent_spans_for_alert(
            rule.service_filter, window_seconds
        )

        if not spans:
            return None

        if rule.metric == "error_count":
            return sum(1 for s in spans if s.status == "error")

        elif rule.metric == "error_rate":
            error_count = sum(1 for s in spans if s.status == "error")
            return error_count / len(spans) if spans else 0

        elif rule.metric == "fallback_rate":
            fallback_count = sum(1 for s in spans if s.status == "fallback")
            return fallback_count / len(spans) if spans else 0

        elif rule.metric == "duration_p95":
            durations = sorted(
                [s.duration_ms for s in spans if s.duration_ms is not None]
            )
            if not durations:
                return None
            idx = int(len(durations) * 0.95)
            return durations[min(idx, len(durations) - 1)]

        elif rule.metric == "duration_avg":
            durations = [s.duration_ms for s in spans if s.duration_ms is not None]
            if not durations:
                return None
            return sum(durations) / len(durations)

        return None

    async def _notify(self, alert: AlertRecord):
        """发送告警通知"""
        # 1. 日志记录
        if alert.severity == "critical":
            self._logger.error(f"告警: {alert.message}")
        elif alert.severity == "warning":
            self._logger.warning(f"告警: {alert.message}")
        else:
            self._logger.info(f"告警: {alert.message}")

        # 2. 数据库持久化
        if self._storage:
            try:
                await self._storage.save_alert(alert)
            except Exception as e:
                self._logger.error(f"保存告警记录失败: {e}")

    async def get_active_alerts(self) -> List[AlertRecord]:
        """获取所有未解决的告警"""
        if self._storage:
            return await self._storage.get_active_alerts()
        return []

    async def shutdown(self):
        """关闭告警引擎"""
        self._running = False
        if self._check_task and not self._check_task.done():
            self._check_task.cancel()
            try:
                await self._check_task
            except asyncio.CancelledError:
                pass
        self._logger.info("告警引擎已关闭")