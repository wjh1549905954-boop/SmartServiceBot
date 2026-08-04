"""
追踪数据存储

基于SQLite的轻量级追踪数据持久化存储。
使用aiosqlite实现异步数据库操作，支持批量写入和索引优化。
"""

from __future__ import annotations

import sqlite3
import time
import uuid
from typing import Optional, List, Dict, Any
from pathlib import Path

from .models import SpanInfo, TraceInfo, TraceQueryFilter, AlertRecord
from utils.logger_loguru import get_logger


class TraceStorage:
    """追踪数据SQLite存储"""

    def __init__(self, db_path: str = "./temp/trace.db"):
        self.db_path = db_path
        self._logger = get_logger("TraceStorage")

        # 确保目录存在
        db_dir = Path(db_path).parent
        db_dir.mkdir(parents=True, exist_ok=True)

        # 初始化数据库表
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        """获取数据库连接"""
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA journal_mode=WAL")  # WAL模式提升并发写入
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """初始化数据库表结构"""
        conn = self._get_conn()
        try:
            conn.executescript("""
                -- Spans表：存储每次操作的追踪信息
                CREATE TABLE IF NOT EXISTS spans (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    span_id TEXT NOT NULL UNIQUE,
                    trace_id TEXT NOT NULL,
                    parent_span_id TEXT,
                    service_name TEXT NOT NULL,
                    operation_name TEXT NOT NULL,
                    start_time REAL NOT NULL,
                    end_time REAL,
                    duration_ms REAL,
                    status TEXT NOT NULL DEFAULT 'ok',
                    error_message TEXT,
                    error_type TEXT,
                    params TEXT,
                    result TEXT,
                    tags TEXT,
                    metadata TEXT,
                    created_at REAL NOT NULL
                );

                -- 索引优化查询
                CREATE INDEX IF NOT EXISTS idx_spans_trace_id ON spans(trace_id);
                CREATE INDEX IF NOT EXISTS idx_spans_service ON spans(service_name, operation_name);
                CREATE INDEX IF NOT EXISTS idx_spans_start_time ON spans(start_time);
                CREATE INDEX IF NOT EXISTS idx_spans_status ON spans(status);
                CREATE INDEX IF NOT EXISTS idx_spans_created_at ON spans(created_at);

                -- 告警记录表
                CREATE TABLE IF NOT EXISTS alerts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    alert_id TEXT NOT NULL UNIQUE,
                    rule_id TEXT NOT NULL,
                    rule_name TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    metric TEXT,
                    current_value REAL,
                    threshold REAL,
                    condition TEXT,
                    service_filter TEXT,
                    triggered_at REAL NOT NULL,
                    resolved INTEGER DEFAULT 0,
                    resolved_at REAL,
                    message TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_alerts_triggered ON alerts(triggered_at);
                CREATE INDEX IF NOT EXISTS idx_alerts_resolved ON alerts(resolved);
            """)
            conn.commit()
            self._logger.info(f"追踪数据库初始化完成: {self.db_path}")
        except Exception as e:
            self._logger.error(f"追踪数据库初始化失败: {e}")
            raise
        finally:
            conn.close()

    async def save_spans(self, spans: List[SpanInfo]):
        """批量保存Spans"""
        if not spans:
            return
        self._save_spans_impl(spans)

    def save_span(self, span: SpanInfo):
        """同步保存单个Span（直接写入SQLite，无需异步事件循环）"""
        self._save_spans_impl([span])

    def _save_spans_impl(self, spans: List[SpanInfo]):

        conn = self._get_conn()
        try:
            import json

            rows = []
            for span in spans:
                rows.append((
                    span.span_id,
                    span.trace_id,
                    span.parent_span_id,
                    span.service_name,
                    span.operation_name,
                    span.start_time,
                    span.end_time,
                    span.duration_ms,
                    span.status,
                    span.error_message,
                    span.error_type,
                    json.dumps(span.params, ensure_ascii=False) if span.params else None,
                    json.dumps(span.result, ensure_ascii=False) if span.result else None,
                    json.dumps(span.tags, ensure_ascii=False) if span.tags else None,
                    json.dumps(span.metadata, ensure_ascii=False) if span.metadata else None,
                    span.created_at or time.time(),
                ))

            conn.executemany(
                """INSERT OR REPLACE INTO spans
                   (span_id, trace_id, parent_span_id, service_name, operation_name,
                    start_time, end_time, duration_ms, status,
                    error_message, error_type, params, result, tags, metadata, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                rows,
            )
            conn.commit()
        except Exception as e:
            self._logger.error(f"批量保存Spans失败: {e}")
        finally:
            conn.close()

    async def query_traces(self, filters: TraceQueryFilter) -> tuple[List[TraceInfo], int]:
        """多维度查询Traces

        Returns:
            (traces列表, 总条数)
        """
        conn = self._get_conn()
        try:
            import json

            where_clauses = []
            params = []

            if filters.start_time:
                where_clauses.append("s.start_time >= ?")
                params.append(filters.start_time)
            if filters.end_time:
                where_clauses.append("s.start_time <= ?")
                params.append(filters.end_time)
            if filters.service_name:
                where_clauses.append("s.service_name = ?")
                params.append(filters.service_name)
            if filters.operation_name:
                where_clauses.append("s.operation_name = ?")
                params.append(filters.operation_name)
            if filters.status:
                where_clauses.append("s.status = ?")
                params.append(filters.status)
            if filters.trace_id:
                where_clauses.append("s.trace_id = ?")
                params.append(filters.trace_id)

            where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

            # 首先按trace_id聚合查询
            order_by = filters.order_by or "start_time"
            order_dir = "DESC" if filters.order_desc else "ASC"
            offset = (filters.page - 1) * filters.page_size

            # 统计总数
            count_sql = f"""
                SELECT COUNT(DISTINCT trace_id) as total
                FROM spans s
                WHERE {where_sql}
            """
            count_row = conn.execute(count_sql, params).fetchone()
            total = count_row["total"] if count_row else 0

            # 查询trace列表
            query_sql = f"""
                SELECT
                    s.trace_id,
                    MIN(s.start_time) as start_time,
                    MAX(s.end_time) as end_time,
                    SUM(CASE WHEN s.duration_ms IS NOT NULL THEN s.duration_ms ELSE 0 END) as total_duration_ms,
                    COUNT(*) as span_count,
                    SUM(CASE WHEN s.status = 'error' THEN 1 ELSE 0 END) as error_count,
                    GROUP_CONCAT(DISTINCT s.service_name) as services
                FROM spans s
                WHERE {where_sql}
                GROUP BY s.trace_id
                ORDER BY MIN(s.{order_by}) {order_dir}
                LIMIT ? OFFSET ?
            """
            rows = conn.execute(query_sql, params + [filters.page_size, offset]).fetchall()

            traces = []
            for row in rows:
                # 额外过滤 shop_id/user_id
                if filters.shop_id or filters.user_id:
                    tags_sql = "SELECT tags FROM spans WHERE trace_id = ? AND tags IS NOT NULL LIMIT 1"
                    tags_row = conn.execute(tags_sql, [row["trace_id"]]).fetchone()
                    if tags_row:
                        tags = json.loads(tags_row["tags"]) if tags_row["tags"] else {}
                        if filters.shop_id and tags.get("shop_id") != filters.shop_id:
                            continue
                        if filters.user_id and tags.get("user_id") != filters.user_id:
                            continue

                status = "ok"
                if row["error_count"] > 0:
                    status = "error" if row["error_count"] == row["span_count"] else "partial_error"

                traces.append(TraceInfo(
                    trace_id=row["trace_id"],
                    root_service=row["services"].split(",")[0] if row["services"] else "",
                    start_time=row["start_time"] or 0,
                    end_time=row["end_time"],
                    total_duration_ms=row["total_duration_ms"],
                    span_count=row["span_count"],
                    error_count=row["error_count"],
                    status=status,
                ))

            return traces, total

        except Exception as e:
            self._logger.error(f"查询Traces失败: {e}")
            return [], 0
        finally:
            conn.close()

    async def get_trace_detail(self, trace_id: str) -> Optional[TraceInfo]:
        """获取完整Trace详情（包含所有Spans）"""
        conn = self._get_conn()
        try:
            import json

            rows = conn.execute(
                """SELECT * FROM spans WHERE trace_id = ? ORDER BY start_time""",
                [trace_id],
            ).fetchall()

            if not rows:
                return None

            spans = []
            for row in rows:
                spans.append(SpanInfo(
                    span_id=row["span_id"],
                    trace_id=row["trace_id"],
                    parent_span_id=row["parent_span_id"],
                    service_name=row["service_name"],
                    operation_name=row["operation_name"],
                    start_time=row["start_time"],
                    end_time=row["end_time"],
                    duration_ms=row["duration_ms"],
                    status=row["status"],
                    error_message=row["error_message"],
                    error_type=row["error_type"],
                    params=json.loads(row["params"]) if row["params"] else {},
                    result=json.loads(row["result"]) if row["result"] else None,
                    tags=json.loads(row["tags"]) if row["tags"] else {},
                    metadata=json.loads(row["metadata"]) if row["metadata"] else {},
                    created_at=row["created_at"],
                ))

            # 聚合trace信息
            error_count = sum(1 for s in spans if s.status == "error")
            status = "ok"
            if error_count > 0:
                status = "error" if error_count == len(spans) else "partial_error"

            return TraceInfo(
                trace_id=trace_id,
                root_service=spans[0].service_name if spans else "",
                start_time=spans[0].start_time if spans else 0,
                end_time=spans[-1].end_time if spans else None,
                total_duration_ms=(
                    round((spans[-1].end_time - spans[0].start_time) * 1000, 2)
                    if spans and spans[-1].end_time
                    else None
                ),
                span_count=len(spans),
                error_count=error_count,
                status=status,
                spans=spans,
            )
        except Exception as e:
            self._logger.error(f"获取Trace详情失败: {e}")
            return None
        finally:
            conn.close()

    async def save_alert(self, alert: AlertRecord):
        """保存告警记录"""
        conn = self._get_conn()
        try:
            conn.execute(
                """INSERT OR REPLACE INTO alerts
                   (alert_id, rule_id, rule_name, severity, metric,
                    current_value, threshold, condition, service_filter,
                    triggered_at, resolved, resolved_at, message)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    alert.alert_id,
                    alert.rule_id,
                    alert.rule_name,
                    alert.severity,
                    alert.metric,
                    alert.current_value,
                    alert.threshold,
                    alert.condition,
                    alert.service_filter,
                    alert.triggered_at,
                    1 if alert.resolved else 0,
                    alert.resolved_at,
                    alert.message,
                ),
            )
            conn.commit()
        except Exception as e:
            self._logger.error(f"保存告警记录失败: {e}")
        finally:
            conn.close()

    async def get_active_alerts(self) -> List[AlertRecord]:
        """获取所有未解决的告警"""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT * FROM alerts WHERE resolved = 0 ORDER BY triggered_at DESC"""
            ).fetchall()

            alerts = []
            for row in rows:
                alerts.append(AlertRecord(
                    alert_id=row["alert_id"],
                    rule_id=row["rule_id"],
                    rule_name=row["rule_name"],
                    severity=row["severity"],
                    metric=row["metric"] or "",
                    current_value=row["current_value"] or 0,
                    threshold=row["threshold"] or 0,
                    condition=row["condition"] or "gt",
                    service_filter=row["service_filter"] or "",
                    triggered_at=row["triggered_at"],
                    resolved=bool(row["resolved"]),
                    resolved_at=row["resolved_at"],
                    message=row["message"] or "",
                ))
            return alerts
        except Exception as e:
            self._logger.error(f"获取活跃告警失败: {e}")
            return []
        finally:
            conn.close()

    async def get_recent_spans_for_alert(
        self, service_filter: str, window_seconds: int
    ) -> List[SpanInfo]:
        """获取指定时间窗口内的Spans，用于告警评估"""
        conn = self._get_conn()
        try:
            import json

            cutoff = time.time() - window_seconds
            rows = conn.execute(
                """SELECT * FROM spans
                   WHERE service_name || '.' || operation_name = ?
                   AND created_at >= ?
                   ORDER BY created_at""",
                [service_filter, cutoff],
            ).fetchall()

            spans = []
            for row in rows:
                spans.append(SpanInfo(
                    span_id=row["span_id"],
                    trace_id=row["trace_id"],
                    parent_span_id=row["parent_span_id"],
                    service_name=row["service_name"],
                    operation_name=row["operation_name"],
                    start_time=row["start_time"],
                    end_time=row["end_time"],
                    duration_ms=row["duration_ms"],
                    status=row["status"],
                    error_message=row["error_message"],
                    error_type=row["error_type"],
                    created_at=row["created_at"],
                ))
            return spans
        except Exception as e:
            self._logger.error(f"获取告警评估Spans失败: {e}")
            return []
        finally:
            conn.close()

    async def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        conn = self._get_conn()
        try:
            today_start = time.time() - (time.time() % 86400)

            total_traces = conn.execute(
                "SELECT COUNT(DISTINCT trace_id) FROM spans"
            ).fetchone()[0]

            today_traces = conn.execute(
                "SELECT COUNT(DISTINCT trace_id) FROM spans WHERE created_at >= ?",
                [today_start],
            ).fetchone()[0]

            avg_duration = conn.execute(
                "SELECT AVG(duration_ms) FROM spans WHERE duration_ms IS NOT NULL"
            ).fetchone()[0] or 0

            error_rate_row = conn.execute(
                """SELECT
                    CAST(SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END) AS REAL) / MAX(COUNT(*), 1)
                   FROM spans"""
            ).fetchone()
            error_rate = error_rate_row[0] if error_rate_row[0] is not None else 0

            p95_duration = conn.execute(
                """SELECT duration_ms FROM spans
                   WHERE duration_ms IS NOT NULL
                   ORDER BY duration_ms
                   LIMIT 1 OFFSET (SELECT CAST(COUNT(*) * 0.95 AS INTEGER) FROM spans WHERE duration_ms IS NOT NULL)"""
            ).fetchone()

            fallback_count = conn.execute(
                "SELECT COUNT(*) FROM spans WHERE status = 'fallback'"
            ).fetchone()[0]

            return {
                "total_traces": total_traces,
                "today_traces": today_traces,
                "avg_duration_ms": round(avg_duration, 2),
                "error_rate": round(error_rate * 100, 2),
                "p95_duration_ms": round(p95_duration[0], 2) if p95_duration else 0,
                "fallback_count": fallback_count,
            }
        except Exception as e:
            self._logger.error(f"获取统计信息失败: {e}")
            return {}
        finally:
            conn.close()

    async def cleanup_old_data(self, retention_days: int = 7) -> int:
        """清理过期数据"""
        conn = self._get_conn()
        try:
            cutoff = time.time() - (retention_days * 86400)
            cursor = conn.execute(
                "DELETE FROM spans WHERE created_at < ?", [cutoff]
            )
            deleted = cursor.rowcount
            conn.commit()
            return deleted
        except Exception as e:
            self._logger.error(f"清理过期数据失败: {e}")
            return 0
        finally:
            conn.close()