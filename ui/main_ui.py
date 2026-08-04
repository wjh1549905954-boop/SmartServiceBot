import sys
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget
from PySide6.QtGui import QFont, QIcon, QPixmap, QColor, QPalette, QPainter

from qfluentwidgets import FluentWindow, NavigationItemPosition, qconfig, Theme
from qfluentwidgets import FluentIcon as FIF
from qfluentwidgets import SubtitleLabel, TeachingTip, TeachingTipTailPosition, BodyLabel, SimpleCardWidget
from qfluentwidgets import FluentTitleBar
from utils.logger_loguru import get_logger
from ui.design_system import DesignIcons, DesignColors, DesignFonts, DesignStyles, install_terra_cotta_filter
from ui.trace_ui import TraceWidget
import time


class CustomTitleBar(FluentTitleBar):
    """自定义标题栏 - 强制背景色与全局主题一致"""

    def __init__(self, parent):
        super().__init__(parent)
        self._bg_color = QColor(DesignColors.BACKGROUND)  # #F5F0EB

    def paintEvent(self, event):
        """重写绘制事件 - 先画背景色，再调用父类绘制"""
        painter = QPainter(self)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._bg_color)
        painter.drawRect(self.rect())
        painter.end()

        super().paintEvent(event)


class PlaceholderWidget(QFrame):
    """占位符Widget，用于懒加载真实UI"""

    def __init__(self, text: str, parent=None):
        super().__init__(parent=parent)
        self._text = text
        self._loaded = False
        self._placeholder_label = None
        
        # 初始显示占位文字
        self.setObjectName(text.replace(' ', '-'))
        self._placeholder_label = SubtitleLabel(text, self)
        self._placeholder_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self._main_layout = QVBoxLayout(self)
        self._main_layout.setContentsMargins(0, 0, 0, 0)
        self._main_layout.addWidget(self._placeholder_label, 1, Qt.AlignmentFlag.AlignCenter)

    def load_real_widget(self, widget: QWidget):
        """加载真实的UI组件"""
        if self._loaded:
            return
        
        # 移除占位符label
        if self._placeholder_label:
            self._placeholder_label.setParent(None)
            self._placeholder_label.deleteLater()
            self._placeholder_label = None
        
        # 添加真实widget
        self._main_layout.addWidget(widget)
        self._loaded = True

    def is_loaded(self):
        return self._loaded

    def get_text(self):
        return self._text


class HomeWidget(QFrame):
    """首页欢迎界面 - 展示所有模块入口，支持点击跳转"""

    MODULES = [
        ("监控", "实时查看客服消息和回复状态", DesignColors.ACCENT_CORAL, DesignIcons.MONITOR),
        ("链路追踪", "查询和分析系统调用链路", DesignColors.ACCENT_CORAL, DesignIcons.TRACE),
        ("日志", "查看详细的系统运行日志记录", DesignColors.ACCENT_GOLD, DesignIcons.LOG),
        ("知识库", "管理客服知识内容与常见问题", DesignColors.ACCENT_VIOLET, DesignIcons.KNOWLEDGE),
        ("关键词管理", "配置智能自动回复关键词", DesignColors.ACCENT_LIME, DesignIcons.KEYWORD),
        ("违禁词管理", "设置违禁词过滤与拦截规则", DesignColors.ERROR, DesignIcons.PROHIBITED),
        ("店主风格", "自定义店主回复语气与风格", DesignColors.PRIMARY, DesignIcons.STYLE),
        ("技能管理", "管理客服技能与对话流程", DesignColors.ACCENT_CYAN, DesignIcons.SKILL),
        ("特殊用户", "管理VIP与黑名单用户", DesignColors.WARNING, DesignIcons.SPECIAL_USER),
        ("账号管理", "管理多平台客服账号信息", DesignColors.PRIMARY_DARK, DesignIcons.ACCOUNT),
        ("设置", "系统参数与全局配置管理", DesignColors.TEXT_SECONDARY, DesignIcons.SETTINGS),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('首页')
        self.setFrameShape(QFrame.Shape.NoFrame)
        self._main_window = None

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(50, 40, 50, 30)
        main_layout.setSpacing(20)

        accent_line = QFrame(self)
        accent_line.setFixedHeight(3)
        accent_line.setFixedWidth(80)
        accent_line.setStyleSheet(f"background-color: {DesignColors.PRIMARY_LIGHT}; border-radius: 2px;")
        main_layout.addWidget(accent_line, 0, Qt.AlignmentFlag.AlignCenter)

        title = SubtitleLabel("AI 客服助手", self)
        title.setFont(DesignFonts.heading())
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(f"color: {DesignColors.TEXT_PRIMARY}; background: transparent;")
        main_layout.addWidget(title)

        subtitle = BodyLabel("智能客服 · 高效回复 · 多平台支持 · 店主风格", self)
        subtitle.setFont(DesignFonts.body())
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; background: transparent;")
        main_layout.addWidget(subtitle)

        main_layout.addSpacing(10)

        quick_label = BodyLabel("功能模块", self)
        quick_label.setFont(DesignFonts.subtitle())
        quick_label.setStyleSheet(f"color: {DesignColors.TEXT_PRIMARY}; background: transparent;")
        main_layout.addWidget(quick_label)

        grid_container = QWidget(self)
        grid_container.setStyleSheet("background: transparent;")
        grid_layout = QVBoxLayout(grid_container)
        grid_layout.setContentsMargins(0, 0, 0, 0)
        grid_layout.setSpacing(14)

        row_layout = None
        for i, (name, desc, accent_color, icon) in enumerate(self.MODULES):
            if i % 5 == 0:
                row_layout = QHBoxLayout()
                row_layout.setSpacing(14)
                grid_layout.addLayout(row_layout)

            card = QFrame(grid_container)
            card.setFrameShape(QFrame.Shape.StyledPanel)
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            card.setMinimumWidth(180)
            card.setFixedHeight(90)
            card.setProperty("module_name", name)
            card.setStyleSheet(f"""
                QFrame {{
                    background-color: {DesignColors.CARD_BG};
                    border: 1px solid {DesignColors.CARD_BORDER};
                    border-radius: 12px;
                }}
                QFrame:hover {{
                    border-color: {accent_color};
                    background-color: {DesignColors.NEUTRAL_100};
                }}
            """)

            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(16, 12, 16, 12)
            card_layout.setSpacing(4)

            name_label = BodyLabel(name, card)
            name_label.setFont(DesignFonts.caption())
            name_label.setStyleSheet(f"color: {accent_color}; font-size: 14px; font-weight: 600; background: transparent; border: none;")
            card_layout.addWidget(name_label)

            desc_label = BodyLabel(desc, card)
            desc_label.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; font-size: 11px; background: transparent; border: none;")
            card_layout.addWidget(desc_label)

            card.mousePressEvent = lambda event, n=name: self._on_card_click(n)
            row_layout.addWidget(card)

        if row_layout is not None:
            row_layout.addStretch()

        main_layout.addWidget(grid_container)
        main_layout.addStretch()

        version_label = BodyLabel("v2.0 Terra Cotta · PySide6 + qfluentwidgets", self)
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        version_label.setStyleSheet(f"color: {DesignColors.TEXT_DISABLED}; font-size: 10px; background: transparent;")
        main_layout.addWidget(version_label)

    def set_main_window(self, window):
        self._main_window = window

    def _on_card_click(self, module_name):
        if self._main_window is None:
            return
        target_map = {
            "监控": "monitorInterface",
            "链路追踪": "traceInterface",
            "日志": "logInterface",
            "知识库": "knowledgeInterface",
            "关键词管理": "keywordInterface",
            "违禁词管理": "prohibitedWordsInterface",
            "店主风格": "shopOwnerStyleInterface",
            "技能管理": "skillInterface",
            "特殊用户": "specialUserInterface",
            "账号管理": "userInterface",
            "设置": "settingInterface",
        }
        attr = target_map.get(module_name)
        if attr and hasattr(self._main_window, attr):
            target = getattr(self._main_window, attr)
            self._main_window.switchTo(target)


class MainWindow(FluentWindow):
    def __init__(self):
        super().__init__()
        t = time.perf_counter()
        self.setWindowTitle('多平台AI客服助手')
        self.logger = get_logger("MainWindow")
        self.logger.info(f"  基础属性初始化: {time.perf_counter()-t:.2f}s")

        t = time.perf_counter()
        self.initWindow()
        self.logger.info(f"  initWindow: {time.perf_counter()-t:.2f}s")

        self.initNavigation()
        self.logger.info(f"  initNavigation: {time.perf_counter()-t:.2f}s")

        # 监听切换事件
        self.stackedWidget.currentChanged.connect(self._on_view_changed)
        
        # 启动时自动开启自动回复
        QTimer.singleShot(2000, self._auto_start_autoreply)
        
        # 延迟强制覆盖所有 qfluentwidgets 内置组件的白色背景
        QTimer.singleShot(3000, lambda: install_terra_cotta_filter(self))

    def initWindow(self):
        self.resize(900, 600)
        self.setWindowIcon(QIcon("icon/icon.ico"))
        self.setWindowTitle('多平台AI客服助手')
        self.move(100, 100)

        # 关键：使用自定义标题栏替换默认的 FluentTitleBar
        custom_title_bar = CustomTitleBar(self)
        self.setTitleBar(custom_title_bar)

    def initNavigation(self):
        # 设置 qfluentwidgets 主题为浅色 + 赤陶强调色
        qconfig.set(qconfig.themeMode, Theme.LIGHT)
        qconfig.set(qconfig.themeColor, QColor(DesignColors.PRIMARY))
        
        self.homeInterface = HomeWidget(self)
        self.homeInterface.set_main_window(self)
        self.addSubInterface(self.homeInterface, DesignIcons.HOME, '首页')
        
        self.monitorInterface = PlaceholderWidget('监控', self)
        self.addSubInterface(self.monitorInterface, DesignIcons.MONITOR, '监控')
        self.traceInterface = TraceWidget(self)
        self.addSubInterface(self.traceInterface, DesignIcons.TRACE, '链路追踪')
        self.logInterface = PlaceholderWidget('日志', self)
        self.addSubInterface(self.logInterface, DesignIcons.LOG, '日志')
        self.knowledgeInterface = PlaceholderWidget('知识库', self)
        self.addSubInterface(self.knowledgeInterface, DesignIcons.KNOWLEDGE, '知识库')
        self.keywordInterface = PlaceholderWidget('关键词管理', self)
        self.addSubInterface(self.keywordInterface, DesignIcons.KEYWORD, '关键词管理')
        self.prohibitedWordsInterface = PlaceholderWidget('违禁词管理', self)
        self.addSubInterface(self.prohibitedWordsInterface, DesignIcons.PROHIBITED, '违禁词管理')
        self.shopOwnerStyleInterface = PlaceholderWidget('店主风格', self)
        self.addSubInterface(self.shopOwnerStyleInterface, DesignIcons.STYLE, '店主风格')
        self.skillInterface = PlaceholderWidget('技能管理', self)
        self.addSubInterface(self.skillInterface, DesignIcons.SKILL, '技能管理')
        self.specialUserInterface = PlaceholderWidget('特殊用户', self)
        self.addSubInterface(self.specialUserInterface, DesignIcons.SPECIAL_USER, '特殊用户')
        self.userInterface = PlaceholderWidget('账号管理', self)
        self.addSubInterface(self.userInterface, DesignIcons.ACCOUNT, '账号管理')
        self.settingInterface = PlaceholderWidget('设置', self)
        self.addSubInterface(self.settingInterface, DesignIcons.SETTINGS, '设置')

        self.switchTo(self.homeInterface)
        
        # 导航栏样式注入 — 直接 QSS 覆盖 qfluentwidgets 内部面板
        self._apply_navigation_style()
    
    def _apply_navigation_style(self):
        """全局 Terra Cotta 暖白风格 — Palette + QSS 双管齐下"""
        nav = self.navigationInterface
        panel = nav.panel
        BG_COLOR = QColor(DesignColors.BACKGROUND)  # #F5F0EB 与主背景一致

        # ========== 0. 关键：使用 FluentWindow 的 API 设置自定义背景色 ==========
        # 这会同时影响窗口背景和标题栏背景（包括 FluentTitleBar）
        self.setCustomBackgroundColor(BG_COLOR, BG_COLOR)

        # ========== 0.1 直接操作 FluentTitleBar 对象 ==========
        if hasattr(self, 'titleBar') and self.titleBar:
            title_bar = self.titleBar
            # 强制设置标题栏的 Palette
            title_bar.setAutoFillBackground(True)
            p = title_bar.palette()
            p.setColor(QPalette.ColorRole.Window, BG_COLOR)
            p.setColor(QPalette.ColorRole.Base, BG_COLOR)
            p.setColor(QPalette.ColorRole.AlternateBase, BG_COLOR)
            p.setColor(QPalette.ColorRole.Button, BG_COLOR)
            title_bar.setPalette(p)

            # 直接设置 QSS 样式（最高优先级）
            title_bar.setStyleSheet(f"""
                FluentTitleBar {{
                    background-color: {DesignColors.BACKGROUND};
                    border: none;
                }}
                FluentTitleBar > * {{
                    background-color: transparent;
                }}
            """)
            title_bar.repaint()

        # ========== 1. 用 Palette 强制设置所有层级的背景色（绕过 QSS） ==========
        def _set_bg(widget, color):
            if not hasattr(widget, 'setAutoFillBackground'):
                return
            widget.setAutoFillBackground(True)
            p = widget.palette()
            p.setColor(QPalette.ColorRole.Window, color)
            p.setColor(QPalette.ColorRole.Base, color)
            p.setColor(QPalette.ColorRole.AlternateBase, color)
            widget.setPalette(p)

        # --- 顶部标题栏区域 (bg=#f3f3f3 → 主题背景) ---
        _set_bg(self, BG_COLOR)
        for w in self.findChildren(type(self)):
            cls = w.__class__.__name__
            if cls in ('TitleBar', 'FluentWidgetTitleBar', 'FluentTitleBar',
                       'StackedWidget', 'PopUpAniStackedWidget'):
                _set_bg(w, BG_COLOR)

        # --- 导航栏 ---
        _set_bg(nav, BG_COLOR)
        _set_bg(panel, BG_COLOR)

        # 遍历导航栏子控件强制设透明
        from PySide6.QtWidgets import QWidget as _QW
        for child in nav.findChildren(_QW):
            cls_name = child.__class__.__name__
            if cls_name in ('NavigationPanel', 'ScrollArea', 'ScrollBarHandle',
                            'ScrollBarGroove', 'SmoothScrollDelegate',
                            'FixedStepSmoothScrollEngine', 'AdaptiveSmoothScrollEngine',
                            'TitleBar', 'FluentWidgetTitleBar', 'FluentTitleBar'):
                continue
            if child == panel:
                continue
            try:
                _set_bg(child, QColor(0, 0, 0, 0))
            except Exception:
                pass

        # ========== 2. QSS 只负责交互态（hover/checked/边框） ==========
        nav_qss = f"""
            /* 顶部标题栏 */
            TitleBar, FluentWidgetTitleBar, FluentTitleBar {{
                background-color: {DesignColors.BACKGROUND};
                border: none;
            }}
            TitleBar QLabel, FluentTitleBar QLabel {{
                background-color: transparent;
            }}

            /* 面板边框 */
            NavigationPanel {{
                background-color: {DesignColors.BACKGROUND};
                border: none;
                border-right: 1px solid {DesignColors.CARD_BORDER};
            }}
            
            /* 导航条目 */
            NavigationPushButton {{
                background-color: transparent;
                color: {DesignColors.NAV_TEXT};
                border: none;
                border-left: 2px solid transparent;
                padding: 10px 18px;
                font-size: 14px;
            }}
            NavigationPushButton:hover {{
                background-color: {DesignColors.NAV_HOVER};
            }}
            NavigationPushButton:checked,
            NavigationPushButton[isSelected="true"] {{
                background-color: {DesignColors.NAV_SELECTED};
                color: {DesignColors.NAV_TEXT_ACTIVE};
                border-left: 2px solid {DesignColors.PRIMARY};
            }}
            NavigationPushButton QLabel {{
                color: {DesignColors.NAV_TEXT};
                background: transparent;
            }}
            NavigationPushButton:checked QLabel,
            NavigationPushButton[isSelected="true"] QLabel {{
                color: {DesignColors.NAV_TEXT_ACTIVE};
            }}

            /* 工具按钮 */
            NavigationToolButton {{
                background: transparent;
                color: {DesignColors.TEXT_SECONDARY};
                border: none;
                padding: 8px;
                border-radius: 4px;
            }}
            NavigationToolButton:hover {{
                background-color: {DesignColors.NAV_HOVER};
                color: {DesignColors.PRIMARY};
            }}

            /* 滚动条 */
            QScrollBar:vertical {{
                background: transparent;
                width: 6px;
                margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background-color: {DesignColors.NEUTRAL_400};
                border-radius: 3px;
                min-height: 20px;
            }}
            QScrollBar::handle:vertical:hover {{
                background-color: {DesignColors.PRIMARY};
            }}
            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical,
            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {{
                height: 0; width: 0;
                background: none;
            }}
            ScrollBarHandle {{
                background-color: {DesignColors.NEUTRAL_400};
                border-radius: 3px;
            }}
            ScrollBarGroove {{ background: transparent; }}

            /* 分割线 */
            QFrame {{ background-color: {DesignColors.CARD_BORDER}; }}
        """
        # 注入到面板（导航栏交互态）
        panel.setStyleSheet(nav_qss)
        # 同时注入到窗口（标题栏样式生效）
        self.setStyleSheet(nav_qss)

        # 强制重绘
        self.repaint()
        nav.repaint()
        panel.repaint()

    def _auto_start_autoreply(self):
        """启动时自动开启自动回复"""
        try:
            from config import get_config
            features = get_config("features", {})
            auto_start = features.get("auto_start_autoreply", True)
            
            if not auto_start:
                return
            
            self.logger.info("自动启动自动回复功能...")
            
            monitor_widget = self._get_loaded_widget("监控")
            if monitor_widget is None:
                self.logger.info("监控界面尚未加载，正在自动加载...")
                monitor_widget = self._force_load_monitor_view()
            
            if monitor_widget and hasattr(monitor_widget, 'start_all_auto_reply_silent'):
                QTimer.singleShot(1000, monitor_widget.start_all_auto_reply_silent)
                self.logger.info("自动回复已自动启动")
            else:
                self.logger.warning("无法获取监控界面，自动启动自动回复失败")
        except Exception as e:
            self.logger.error(f"自动启动自动回复失败: {e}")

    def _force_load_monitor_view(self):
        """强制加载监控视图（用于启动时自动开启自动回复）"""
        for i in range(self.stackedWidget.count()):
            widget = self.stackedWidget.widget(i)
            if isinstance(widget, PlaceholderWidget) and widget.get_text() == "监控":
                new_view = self._create_monitor_view()
                if new_view:
                    widget.load_real_widget(new_view)
                    if hasattr(new_view, 'loadAccountsFromDB'):
                        new_view.loadAccountsFromDB()
                        self.logger.info("账号数据已加载")
                    self.logger.info("监控界面自动加载完成")
                    return new_view
                self.logger.error("创建监控视图失败")
                return None
        self.logger.warning("未找到监控占位符widget")
        return None

    def _get_loaded_widget(self, text):
        """获取已加载的widget"""
        for i in range(self.stackedWidget.count()):
            widget = self.stackedWidget.widget(i)
            if isinstance(widget, PlaceholderWidget) and widget.get_text() == text and widget.is_loaded():
                return widget.layout().itemAt(0).widget() if widget.layout().count() > 0 else None
        return None

    def _on_view_changed(self, index):
        """当切换视图时，懒加载对应的界面"""
        widget = self.stackedWidget.widget(index)
        if widget is None:
            return
        
        if not isinstance(widget, PlaceholderWidget):
            return
        
        if widget.is_loaded():
            return
        
        text = widget.get_text()
        self.logger.info(f"切换到视图: {text} (index={index})")
        
        view_loader = {
            '监控': self._create_monitor_view,
            '日志': self._create_log_view,
            '知识库': self._create_knowledge_view,
            '关键词管理': self._create_keyword_view,
            '违禁词管理': self._create_prohibited_view,
            '店主风格': self._create_shop_style_view,
            '技能管理': self._create_skill_view,
            '特殊用户': self._create_special_user_view,
            '账号管理': self._create_user_view,
            '设置': self._create_setting_view,
        }
        
        loader = view_loader.get(text)
        if loader:
            try:
                new_view = loader()
                if new_view:
                    widget.load_real_widget(new_view)
                    self.logger.info(f"✅ {text} 视图加载成功")
            except Exception as e:
                self.logger.error(f"❌ 加载 {text} 视图失败: {e}")
                import traceback
                traceback.print_exc()

    def _create_monitor_view(self):
        from ui.auto_reply_ui import AutoReplyUI
        return AutoReplyUI()

    def _create_log_view(self):
        from ui.log_ui import LogUI
        return LogUI()

    def _create_knowledge_view(self):
        from ui.Knowledge_ui import KnowledgeUI
        return KnowledgeUI()

    def _create_keyword_view(self):
        from ui.keyword_ui import KeywordUI
        return KeywordUI()

    def _create_prohibited_view(self):
        from ui.prohibited_words_ui import ProhibitedWordsUI
        return ProhibitedWordsUI()

    def _create_shop_style_view(self):
        from ui.shop_owner_style_ui import ShopOwnerStyleWidget
        return ShopOwnerStyleWidget()

    def _create_skill_view(self):
        from ui.skill_ui import SkillManagerWidget
        return SkillManagerWidget()

    def _create_special_user_view(self):
        from ui.special_user_ui import SpecialUserWidget
        return SpecialUserWidget()

    def _create_user_view(self):
        from ui.user_ui import UserManagerWidget
        return UserManagerWidget()

    def _create_setting_view(self):
        from ui.setting_ui import SettingUI
        return SettingUI()

    def closeEvent(self, a0):
        super().closeEvent(a0)