"""
追踪配置管理

管理追踪系统的所有配置参数，包括采样率、缓冲大小、刷新间隔、
数据保留策略和性能基准定义。
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional

# 默认性能基准定义
DEFAULT_PERFORMANCE_BASELINES: Dict[str, Dict[str, int]] = {
    "MessageQueue.enqueue":            {"p50_ms": 5,   "p95_ms": 20,   "p99_ms": 50},
    "PDDChannel.receive_message":      {"p50_ms": 10,  "p95_ms": 50,   "p99_ms": 100},
    "AIReplyHandler.handle":           {"p50_ms": 2000, "p95_ms": 5000,  "p99_ms": 10000},
    "AIReplyHandler.get_ai_reply":     {"p50_ms": 1500, "p95_ms": 4000,  "p99_ms": 8000},
    "AIReplyHandler.search_knowledge": {"p50_ms": 50,   "p95_ms": 200,   "p99_ms": 500},
    "AIReplyHandler.handle_image":     {"p50_ms": 3000, "p95_ms": 8000,  "p99_ms": 15000},
    "AIReplyHandler.send_reply":       {"p50_ms": 100,  "p95_ms": 500,   "p99_ms": 2000},
    "CustomerAgent.async_reply":       {"p50_ms": 1800, "p95_ms": 4500,  "p99_ms": 9000},
    "CustomerAgent.vision_reply":      {"p50_ms": 3000, "p95_ms": 8000,  "p99_ms": 15000},
    "CustomerAgent.agent_arun":        {"p50_ms": 1500, "p95_ms": 4000,  "p99_ms": 8000},
    "SendMessage.send_text_api":       {"p50_ms": 200,  "p95_ms": 1000,  "p99_ms": 3000},
    "KeywordDetectionHandler.handle":  {"p50_ms": 5,    "p95_ms": 20,    "p99_ms": 50},
    "ProductRecommendHandler.handle":  {"p50_ms": 200,  "p95_ms": 1000,  "p99_ms": 3000},
    "CatchAllHandler.handle":          {"p50_ms": 50,   "p95_ms": 200,   "p99_ms": 500},
}


class TracingConfig:
    """追踪配置管理器 - 单例模式"""

    _instance: Optional["TracingConfig"] = None

    def __new__(cls):
        if cls._instance is None:
            instance = super().__new__(cls)
            instance._initialized = False
            cls._instance = instance
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True

        # 默认配置值
        self.enabled: bool = True
        self.sample_rate: float = 0.01  # 1%采样
        self.buffer_size: int = 1000
        self.flush_interval_seconds: float = 5.0
        self.retention_days: int = 7
        self.db_path: str = "./temp/trace.db"
        self.log_level: str = "INFO"

        # 性能基准
        self.performance_baselines: Dict[str, Dict[str, int]] = dict(
            DEFAULT_PERFORMANCE_BASELINES
        )

        # 运行时组件引用（由TracingSystem.startup设置）
        self._collector: Any = None
        self._storage: Any = None
        self._alert_engine: Any = None
        self._flush_task: Any = None
        self._alert_task: Any = None
        self._cleanup_task: Any = None

        # 从config.json加载追踪配置
        self._load_from_config()

    def _load_from_config(self):
        """从config.json加载追踪配置"""
        try:
            config_path = Path("config.json")
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                tracing = data.get("tracing", {})
                if tracing:
                    self.enabled = tracing.get("enabled", self.enabled)
                    self.sample_rate = tracing.get("sample_rate", self.sample_rate)
                    self.buffer_size = tracing.get("buffer_size", self.buffer_size)
                    self.flush_interval_seconds = tracing.get(
                        "flush_interval_seconds", self.flush_interval_seconds
                    )
                    self.retention_days = tracing.get("retention_days", self.retention_days)
                    self.db_path = tracing.get("db_path", self.db_path)
                    self.log_level = tracing.get("log_level", self.log_level)

                    # 合并性能基准
                    baselines = tracing.get("performance_baselines", {})
                    if baselines:
                        self.performance_baselines.update(baselines)
        except Exception as e:
            # 配置加载失败，使用默认值
            pass

    def get_baseline(self, service_operation: str) -> Dict[str, int]:
        """获取指定服务的性能基准"""
        return self.performance_baselines.get(
            service_operation,
            {"p50_ms": 1000, "p95_ms": 5000, "p99_ms": 10000},
        )

    @property
    def collector(self):
        """获取采集器实例"""
        return self._collector

    @property
    def storage(self):
        """获取存储实例"""
        return self._storage

    @property
    def alert_engine(self):
        """获取告警引擎实例"""
        return self._alert_engine