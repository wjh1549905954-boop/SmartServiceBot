"""
异步追踪数据采集器

使用 asyncio.Queue 作为内存缓冲，定时批量写入存储。
非阻塞设计 — collect_span() 失败不影响业务逻辑。
"""

from __future__ import annotations

import asyncio
from typing import Optional, List

from .models import SpanInfo
from utils.logger_loguru import get_logger


# 全局采集器实例（由 TracingSystem.startup 设置）
_collector: Optional["TraceCollector"] = None


def get_collector() -> Optional["TraceCollector"]:
    """获取全局采集器实例"""
    return _collector


class TraceCollector:
    """追踪数据采集器

    职责：
    1. 接收 SpanInfo 并入队到内存缓冲
    2. 定时刷新缓冲区并批量写入存储
    3. 关闭时清空剩余数据
    """

    def __init__(
        self,
        buffer_size: int = 1000,
        flush_interval: float = 5.0,
        storage=None,
    ):
        self._buffer: asyncio.Queue[SpanInfo] = asyncio.Queue(maxsize=buffer_size)
        self._flush_interval = flush_interval
        self._storage = storage
        self._logger = get_logger("TraceCollector")
        self._running = False
        self._flush_task: Optional[asyncio.Task] = None
        self._dropped_count = 0

        # 注册为全局实例
        global _collector
        _collector = self

    async def collect_span(self, span: SpanInfo) -> None:
        """采集一个Span（异步，非阻塞）

        如果缓冲已满，丢弃最旧的Span以避免阻塞业务逻辑。
        """
        try:
            if self._buffer.full():
                try:
                    self._buffer.get_nowait()
                    self._dropped_count += 1
                except asyncio.QueueEmpty:
                    pass
            self._buffer.put_nowait(span)
        except asyncio.QueueFull:
            self._dropped_count += 1

    def collect_span_sync(self, span: SpanInfo) -> None:
        """采集一个Span（同步，直接写入存储）

        绕过异步缓冲队列，直接写入SQLite存储。
        适用于没有运行中asyncio事件循环的场景（如Qt应用）。
        """
        if not self._storage:
            return
        try:
            self._storage.save_span(span)
        except Exception:
            pass  # 采集失败不影响业务逻辑

    async def _flush_loop(self) -> None:
        """定期刷新缓冲到存储"""
        self._running = True
        self._logger.info(
            f"采集器刷新循环启动 (interval={self._flush_interval}s)"
        )

        while self._running:
            try:
                await asyncio.sleep(self._flush_interval)
                await self._flush_buffer()
            except asyncio.CancelledError:
                break
            except Exception as e:
                self._logger.error(f"刷新循环异常: {e}")

    async def _flush_buffer(self) -> None:
        """批量写入存储"""
        if self._buffer.empty():
            return

        spans: List[SpanInfo] = []
        while not self._buffer.empty():
            try:
                spans.append(self._buffer.get_nowait())
            except asyncio.QueueEmpty:
                break

        if not spans:
            return

        if self._storage:
            try:
                await self._storage.save_spans(spans)
                self._logger.debug(
                    f"已刷新 {len(spans)} 条Span到存储"
                    f"{f' (丢弃 {self._dropped_count})' if self._dropped_count else ''}"
                )
                self._dropped_count = 0
            except Exception as e:
                self._logger.error(f"批量写入存储失败: {e}")
        else:
            self._logger.warning(
                f"存储未设置，跳过 {len(spans)} 条Span"
            )

    async def shutdown(self) -> None:
        """关闭采集器，清空剩余缓冲"""
        self._running = False

        if self._flush_task and not self._flush_task.done():
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass

        # 最后一次刷新
        await self._flush_buffer()
        self._logger.info("采集器已关闭")

        global _collector
        _collector = None