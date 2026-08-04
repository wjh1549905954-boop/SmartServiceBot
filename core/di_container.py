"""
依赖注入容器 - 解决全局单例问题，提供更好的依赖管理
"""

from typing import Dict, Any, Callable, Type, Optional
from enum import Enum
import threading
import asyncio
from utils.logger_loguru import get_logger

class ServiceLifetime(Enum):
    """服务生命周期"""
    SINGLETON = "singleton"     # 单例
    TRANSIENT = "transient"     # 每次创建新实例
    SCOPED = "scoped"           # 作用域内单例

class ServiceDescriptor:
    """服务描述符"""
    def __init__(self,
                 service_type: Type,
                 implementation_type: Optional[Type] = None,
                 factory: Optional[Callable] = None,
                 instance: Optional[Any] = None,
                 lifetime: ServiceLifetime = ServiceLifetime.TRANSIENT):
        self.service_type = service_type
        self.implementation_type = implementation_type
        self.factory = factory
        self.instance = instance
        self.lifetime = lifetime

class DIContainer:
    """依赖注入容器 - 支持多种服务生命周期"""

    def __init__(self):
        self._services: Dict[str, ServiceDescriptor] = {}
        self._singletons: Dict[str, Any] = {}
        self._scoped_instances: Dict[str, Any] = {}
        self._lock = threading.RLock()
        self.logger = get_logger("DIContainer")

    def register_singleton(self, service_type: Type, instance: Any = None,
                         factory: Callable = None, implementation_type: Type = None):
        """注册单例服务"""
        if instance is not None:
            descriptor = ServiceDescriptor(
                service_type=service_type,
                instance=instance,
                lifetime=ServiceLifetime.SINGLETON
            )
        elif factory is not None:
            descriptor = ServiceDescriptor(
                service_type=service_type,
                factory=factory,
                lifetime=ServiceLifetime.SINGLETON
            )
        elif implementation_type is not None:
            descriptor = ServiceDescriptor(
                service_type=service_type,
                implementation_type=implementation_type,
                lifetime=ServiceLifetime.SINGLETON
            )
        else:
            raise ValueError("必须提供 instance、factory 或 implementation_type 中的一个")

        with self._lock:
            key = service_type.__name__
            self._services[key] = descriptor
            self.logger.debug(f"注册单例服务: {key}")

        return self

    def register_transient(self, service_type: Type, implementation_type: Type = None,
                          factory: Callable = None):
        """注册瞬态服务（每次都创建新实例）"""
        if implementation_type is not None:
            descriptor = ServiceDescriptor(
                service_type=service_type,
                implementation_type=implementation_type,
                lifetime=ServiceLifetime.TRANSIENT
            )
        elif factory is not None:
            descriptor = ServiceDescriptor(
                service_type=service_type,
                factory=factory,
                lifetime=ServiceLifetime.TRANSIENT
            )
        else:
            raise ValueError("必须提供 implementation_type 或 factory")

        with self._lock:
            key = service_type.__name__
            self._services[key] = descriptor
            self.logger.debug(f"注册瞬态服务: {key}")

        return self

    def register_scoped(self, service_type: Type, implementation_type: Type = None,
                       factory: Callable = None):
        """注册作用域服务（在同一个作用域内是单例）"""
        if implementation_type is not None:
            descriptor = ServiceDescriptor(
                service_type=service_type,
                implementation_type=implementation_type,
                lifetime=ServiceLifetime.SCOPED
            )
        elif factory is not None:
            descriptor = ServiceDescriptor(
                service_type=service_type,
                factory=factory,
                lifetime=ServiceLifetime.SCOPED
            )
        else:
            raise ValueError("必须提供 implementation_type 或 factory")

        with self._lock:
            key = service_type.__name__
            self._services[key] = descriptor
            self.logger.debug(f"注册作用域服务: {key}")

        return self

    def get(self, service_type: Type) -> Any:
        """获取服务实例"""
        key = service_type.__name__

        with self._lock:
            if key not in self._services:
                raise ValueError(f"服务 {service_type.__name__} 未注册")

            descriptor = self._services[key]

            # 处理单例
            if descriptor.lifetime == ServiceLifetime.SINGLETON:
                if key in self._singletons:
                    return self._singletons[key]

                if descriptor.instance is not None:
                    instance = descriptor.instance
                elif descriptor.factory is not None:
                    instance = descriptor.factory()
                elif descriptor.implementation_type is not None:
                    instance = self._create_instance(descriptor.implementation_type)
                else:
                    raise ValueError(f"无法创建单例服务 {service_type.__name__}")

                self._singletons[key] = instance
                return instance

            # 处理作用域
            elif descriptor.lifetime == ServiceLifetime.SCOPED:
                if key in self._scoped_instances:
                    return self._scoped_instances[key]

                if descriptor.factory is not None:
                    instance = descriptor.factory()
                elif descriptor.implementation_type is not None:
                    instance = self._create_instance(descriptor.implementation_type)
                else:
                    raise ValueError(f"无法创建作用域服务 {service_type.__name__}")

                self._scoped_instances[key] = instance
                return instance

            # 处理瞬态
            elif descriptor.lifetime == ServiceLifetime.TRANSIENT:
                if descriptor.factory is not None:
                    return descriptor.factory()
                elif descriptor.implementation_type is not None:
                    return self._create_instance(descriptor.implementation_type)
                else:
                    raise ValueError(f"无法创建瞬态服务 {service_type.__name__}")

    async def get_async(self, service_type: Type) -> Any:
        """异步获取服务实例"""
        key = service_type.__name__

        with self._lock:
            if key not in self._services:
                raise ValueError(f"服务 {service_type.__name__} 未注册")

            descriptor = self._services[key]

            # 处理单例
            if descriptor.lifetime == ServiceLifetime.SINGLETON:
                if key in self._singletons:
                    return self._singletons[key]

                if descriptor.instance is not None:
                    instance = descriptor.instance
                elif hasattr(descriptor.factory, '__call__') and asyncio.iscoroutinefunction(descriptor.factory):
                    instance = await descriptor.factory()
                elif descriptor.factory is not None:
                    instance = descriptor.factory()
                elif descriptor.implementation_type is not None:
                    instance = await self._create_instance_async(descriptor.implementation_type)
                else:
                    raise ValueError(f"无法创建单例服务 {service_type.__name__}")

                self._singletons[key] = instance
                return instance

            # 处理瞬态
            elif descriptor.lifetime == ServiceLifetime.TRANSIENT:
                if hasattr(descriptor.factory, '__call__') and asyncio.iscoroutinefunction(descriptor.factory):
                    return await descriptor.factory()
                elif descriptor.factory is not None:
                    return descriptor.factory()
                elif descriptor.implementation_type is not None:
                    return await self._create_instance_async(descriptor.implementation_type)
                else:
                    raise ValueError(f"无法创建瞬态服务 {service_type.__name__}")

    def _create_instance(self, implementation_type: Type) -> Any:
        """创建实例（自动注入依赖）"""
        try:
            # 检查是否有构造函数参数需要注入
            import inspect
            signature = inspect.signature(implementation_type.__init__)

            if len(signature.parameters) <= 1:  # 只有self参数
                return implementation_type()

            # 需要依赖注入
            kwargs = {}
            for param_name, param in signature.parameters.items():
                if param_name == 'self':
                    continue

                if param.annotation != inspect.Parameter.empty:
                    dependency_type = param.annotation
                    kwargs[param_name] = self.get(dependency_type)

            return implementation_type(**kwargs)
        except Exception as e:
            self.logger.error(f"创建实例失败 {implementation_type.__name__}: {e}")
            raise

    async def _create_instance_async(self, implementation_type: Type) -> Any:
        """异步创建实例（自动注入依赖）"""
        try:
            # 检查是否有构造函数参数需要注入
            import inspect
            signature = inspect.signature(implementation_type.__init__)

            if len(signature.parameters) <= 1:  # 只有self参数
                return implementation_type()

            # 需要依赖注入
            kwargs = {}
            for param_name, param in signature.parameters.items():
                if param_name == 'self':
                    continue

                if param.annotation != inspect.Parameter.empty:
                    dependency_type = param.annotation
                    if inspect.iscoroutinefunction(dependency_type):
                        kwargs[param_name] = dependency_type
                    else:
                        kwargs[param_name] = await self.get_async(dependency_type)

            return implementation_type(**kwargs)
        except Exception as e:
            self.logger.error(f"异步创建实例失败 {implementation_type.__name__}: {e}")
            raise

    def clear_scoped(self):
        """清除作用域实例"""
        with self._lock:
            self._scoped_instances.clear()
            self.logger.debug("已清除所有作用域实例")

    def is_registered(self, service_type: Type) -> bool:
        """检查服务是否已注册"""
        key = service_type.__name__
        return key in self._services

    def get_registered_services(self) -> Dict[str, str]:
        """获取已注册的服务列表"""
        with self._lock:
            return {
                key: f"{descriptor.service_type.__name__} ({descriptor.lifetime.value})"
                for key, descriptor in self._services.items()
            }

    def dispose(self):
        """释放容器资源"""
        with self._lock:
            # 调用单例实例的dispose方法（如果有）
            for instance in self._singletons.values():
                if hasattr(instance, 'dispose') and callable(getattr(instance, 'dispose')):
                    try:
                        instance.dispose()
                    except Exception as e:
                        self.logger.error(f"释放实例失败: {e}")

            # 清除所有实例
            self._singletons.clear()
            self._scoped_instances.clear()
            self.logger.info("依赖注入容器已释放")


# 全局容器实例
container = DIContainer()


def configure_standard_services(config_instance: Any = None) -> 'DIContainer':
    """
    按依赖顺序注册核心标准服务到 DI 容器

    目前仅注册需要 DI 统一管理的服务：
    1. ConnectionStatusManager — 连接状态管理（跨 PDDChannel 实例共享）
    2. DatabaseManager — 数据库管理器

    其他服务（QueueManager、MessageConsumerManager、CacheManager）
    已通过模块级单例直接使用，无需重复注册。

    必须在其他模块导入前调用（通常在 app.py 中），
    以确保服务在需要时可从容器获取。
    """
    # 提前导入，避免 Python 局部变量作用域问题
    from core.connection_status import ConnectionStatusManager
    from database.db_manager import DatabaseManager

    # 1. ConnectionStatusManager（最独立，先注册）
    if not container.is_registered(ConnectionStatusManager):
        container.register_singleton(
            ConnectionStatusManager,
            factory=lambda: ConnectionStatusManager()
        )

    # 2. DatabaseManager
    if not container.is_registered(DatabaseManager):
        db_path = "./temp/channel_shop.db"
        if config_instance is not None:
            db_path = config_instance.get("db_path", db_path)
        container.register_singleton(
            DatabaseManager,
            factory=lambda: DatabaseManager(db_path=db_path)
        )

    # 3. 追踪系统服务（TraceStorage -> TraceCollector -> AlertEngine）
    from core.tracing.storage import TraceStorage
    from core.tracing.collector import TraceCollector
    from core.tracing.alert import AlertEngine
    from core.tracing.config import TracingConfig

    tracing_config = TracingConfig()

    if not container.is_registered(TraceStorage):
        container.register_singleton(
            TraceStorage,
            factory=lambda: TraceStorage(db_path=tracing_config.db_path)
        )

    if not container.is_registered(TraceCollector):
        container.register_singleton(
            TraceCollector,
            factory=lambda: TraceCollector(
                buffer_size=tracing_config.buffer_size,
                flush_interval=tracing_config.flush_interval_seconds,
                storage=container.get(TraceStorage),
            )
        )
        # 立即实例化采集器，确保业务代码中的 Span 不会被丢弃
        # (TraceCollector.__init__ 会设置全局 _collector 变量)
        try:
            container.get(TraceCollector)
        except Exception:
            pass

    if not container.is_registered(AlertEngine):
        container.register_singleton(
            AlertEngine,
            factory=lambda: AlertEngine(
                storage=container.get(TraceStorage),
                check_interval=60,
            )
        )

    # 注：QueueManager、MessageConsumerManager、CacheManager
    # 已在各自模块中定义了模块级单例实例（如 Message/core/queue.py 中的 queue_manager），
    # 代码中通过 `from Message import queue_manager` 直接使用，无需重复注册到 DI 容器，
    # 保持 DI 容器仅管理需要跨模块共享的服务（如 ConnectionStatusManager）。

    container.logger.info(
        f"标准服务配置完成，已注册: {list(container.get_registered_services().keys())}"
    )
    return container

# 便捷装饰器
def injectable(service_type: Type = None, lifetime: ServiceLifetime = ServiceLifetime.TRANSIENT):
    """可注入装饰器"""
    def decorator(cls):
        nonlocal service_type
        if service_type is None:
            service_type = cls

        if lifetime == ServiceLifetime.SINGLETON:
            container.register_singleton(service_type, implementation_type=cls)
        elif lifetime == ServiceLifetime.TRANSIENT:
            container.register_transient(service_type, implementation_type=cls)
        elif lifetime == ServiceLifetime.SCOPED:
            container.register_scoped(service_type, implementation_type=cls)

        return cls
    return decorator