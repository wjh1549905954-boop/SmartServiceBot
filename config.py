"""
配置文件管理模块
获取config.json中的配置，提供配置访问接口
提供类型安全、线程安全的配置管理系统
支持配置验证
"""
import json
import threading
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional, Union
from contextlib import contextmanager
from agno.models.openai import OpenAILike
from agno.knowledge.embedder.openai import OpenAIEmbedder
from pydantic import BaseModel, Field, field_validator, ConfigDict
from agno.db.sqlite import SqliteDb


class ModelType(str, Enum):
    """模型类型枚举"""
    OPENAI = "openai"
    DEEPSEEK = "deepseek"
    GEMINI = "gemini"
    KIMI = "kimi"
    CLAUDE = "claude"

class EmbedderConfig(OpenAIEmbedder):
    """嵌入器配置模型"""
    model_config = ConfigDict(arbitrary_types_allowed=True)
    pass
class LLMConfig(OpenAILike):
    """LLM配置模型"""
    model_config = ConfigDict(arbitrary_types_allowed=True)
    pass

class KnowledgeConfig(BaseModel):
    """知识库配置模型"""
    contents_db_path: str = Field(default="", description="内容数据库路径")
    vector_db_path: str = Field(default="", description="向量数据库路径")

class BusinessHoursConfig(BaseModel):
    """营业时间配置模型"""
    start: str = Field(default="08:00", description="开始时间")
    end: str = Field(default="23:00", description="结束时间")

    @field_validator('start', 'end')
    @classmethod
    def validate_time_format(cls, v: str) -> str:
        """验证时间格式 HH:MM"""
        try:
            datetime.strptime(v, '%H:%M')
            return v
        except ValueError:
            raise ValueError('时间格式必须为HH:MM，例如08:00')

class PromptConfig(BaseModel):
    """提示词配置模型"""
    description: str = Field(default="", description="角色描述")
    instructions: list[str] = Field(default=[], description="指令")
    additional_context: str = Field(default="", description="额外提示词")


class ConfigModel(BaseModel):
    """配置模型"""
    model_config = ConfigDict(arbitrary_types_allowed=True)
    business_hours: BusinessHoursConfig = Field(
        default_factory=BusinessHoursConfig,
        description="营业时间配置"
    )
    llm: LLMConfig = Field(
        default_factory=LLMConfig,
        description="LLM配置"
    )
    embedder: EmbedderConfig = Field(
        default_factory=EmbedderConfig,
        description="嵌入器配置"
    )
    knowledge_base: KnowledgeConfig = Field(
        default_factory=KnowledgeConfig,