"""
追踪数据导出器

将追踪数据导出为JSON/CSV格式文件。
"""

from __future__ import annotations

import json
import csv
import os
from pathlib import Path
from typing import Optional

from .models import TraceQueryFilter
from utils.logger_loguru import get_logger


class TraceExporter:
    """追踪数据导出器"""

    def __init__(self, storage):
        """
        Args:
            storage: TraceStorage实例
        """
        self._storage = storage
        self._logger = get_logger("TraceExporter")

    async def export_json(
        self,
        filters: TraceQueryFilter,
        filepath: str,
    ) -> str:
        """导出为JSON格式

        Args:
            filters: 查询过滤条件
            filepath: 输出文件路径

        Returns:
            输出文件的绝对路径
        """
        traces, _ = await self._storage.query_traces(filters)

        # 获取每个trace的详细数据
        export_data = []
        for trace in traces:
            detail = await self._storage.get_trace_detail(trace.trace_id)
            if detail:
                export_data.append(detail.to_dict())

        # 确保目录存在
        output_path = Path(filepath)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)

        self._logger.info(
            f"已导出 {len(export_data)} 条Trace到 {filepath}"
        )
        return str(output_path.absolute())

    async def export_csv(
        self,
        filters: TraceQueryFilter,
        filepath: str,
    ) -> str:
        """导出为CSV格式（扁平化Span数据）

        Args:
            filters: 查询过滤条件
            filepath: 输出文件路径

        Returns:
            输出文件的绝对路径
        """
        traces, _ = await self._storage.query_traces(filters)

        # 获取每个trace的详细spans
        all_spans = []
        for trace in traces:
            detail = await self._storage.get_trace_detail(trace.trace_id)
            if detail and detail.spans:
                for span in detail.spans:
                    all_spans.append({
                        "trace_id": span.trace_id,
                        "span_id": span.span_id,
                        "parent_span_id": span.parent_span_id or "",
                        "service_name": span.service_name,
                        "operation_name": span.operation_name,
                        "start_time": span.start_time,
                        "end_time": span.end_time or "",
                        "duration_ms": span.duration_ms or "",
                        "status": span.status,
                        "error_message": span.error_message or "",
                        "error_type": span.error_type or "",
                        "params": json.dumps(span.params, ensure_ascii=False) if span.params else "",
                        "result": json.dumps(span.result, ensure_ascii=False) if span.result else "",
                    })

        # 确保目录存在
        output_path = Path(filepath)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if all_spans:
            with open(filepath, "w", encoding="utf-8", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=all_spans[0].keys())
                writer.writeheader()
                writer.writerows(all_spans)

        self._logger.info(
            f"已导出 {len(all_spans)} 条Span到 {filepath}"
        )
        return str(output_path.absolute())