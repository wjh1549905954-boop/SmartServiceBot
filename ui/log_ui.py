"""
日志查看界面
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QFrame
from PySide6.QtGui import QFont, QColor, QPalette
from qfluentwidgets import CardWidget, SubtitleLabel, BodyLabel, PushButton, TeachingTip, TeachingTipTailPosition, LineEdit, ComboBox
from ui.design_system import DesignColors, DesignFonts, DesignIcons
from utils.logger_loguru import get_logger
import os
from datetime import datetime


class LogUI(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = get_logger("LogUI")
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.setup_ui()
        self.log_file_path = "logs/app.log"
        self.load_logs()
        
    def setup_ui(self):
        """初始化界面"""
        self.setObjectName("logUI")
        self.setMinimumSize(800, 600)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        # 标题区域
        title_layout = QHBoxLayout()
        title_label = SubtitleLabel("📋 系统日志", self)
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        
        # 日志级别过滤
        level_label = BodyLabel("级别:", self)
        title_layout.addWidget(level_label)
        
        self.level_combo = ComboBox(self)
        self.level_combo.addItems(["全部", "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"])
        self.level_combo.currentTextChanged.connect(self._on_filter_changed)
        title_layout.addWidget(self.level_combo)
        
        # 刷新按钮
        self.refresh_btn = PushButton("🔄 刷新", self)
        self.refresh_btn.clicked.connect(self.load_logs)
        title_layout.addWidget(self.refresh_btn)
        
        # 清空按钮
        self.clear_btn = PushButton("🗑 清空", self)
        self.clear_btn.clicked.connect(self.clear_logs)
        title_layout.addWidget(self.clear_btn)
        
        main_layout.addLayout(title_layout)
        
        # 搜索框
        search_layout = QHBoxLayout()
        search_label = BodyLabel("搜索:", self)
        search_layout.addWidget(search_label)
        
        self.search_input = LineEdit(self)
        self.search_input.setPlaceholderText("输入关键词搜索日志...")
        self.search_input.textChanged.connect(self._on_filter_changed)
        search_layout.addWidget(self.search_input, 1)
        
        main_layout.addLayout(search_layout)
        
        # 日志显示区域 - 使用原生 QTextEdit
        self.log_display = QTextEdit(self)
        self.log_display.setReadOnly(True)
        self.log_display.setFont(DesignFonts.mono())
        self.log_display.setObjectName("logTextEdit")
        self.log_display.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        self.log_display.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.log_display.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.log_display.setStyleSheet(f"""
            QTextEdit#logTextEdit {{
                background-color: {DesignColors.CODE_BG};
                color: {DesignColors.TEXT_PRIMARY};
                border: 1px solid {DesignColors.CARD_BORDER};
                border-radius: 8px;
                padding: 10px;
            }}
            QTextEdit#logTextEdit QScrollBar:vertical {{
                background: transparent;
                width: 8px;
                margin: 0;
            }}
            QTextEdit#logTextEdit QScrollBar::handle:vertical {{
                background-color: {DesignColors.NEUTRAL_400};
                border-radius: 4px;
                min-height: 20px;
            }}
            QTextEdit#logTextEdit QScrollBar::handle:vertical:hover {{
                background-color: {DesignColors.PRIMARY};
            }}
            QTextEdit#logTextEdit QScrollBar::add-line:vertical,
            QTextEdit#logTextEdit QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
            QTextEdit#logTextEdit QScrollBar::horizontal {{
                background: transparent;
                height: 8px;
                margin: 0;
            }}
            QTextEdit#logTextEdit QScrollBar::handle:horizontal {{
                background-color: {DesignColors.NEUTRAL_400};
                border-radius: 4px;
                min-width: 20px;
            }}
            QTextEdit#logTextEdit QScrollBar::handle:horizontal:hover {{
                background-color: {DesignColors.PRIMARY};
            }}
            QTextEdit#logTextEdit QScrollBar::add-line:horizontal,
            QTextEdit#logTextEdit QScrollBar::sub-line:horizontal {{
                width: 0px;
            }}
        """)
        main_layout.addWidget(self.log_display, 1)
        
        # 状态栏
        status_layout = QHBoxLayout()
        self.log_count_label = BodyLabel("日志条数: 0", self)
        status_layout.addWidget(self.log_count_label)
        status_layout.addStretch()
        self.last_update_label = BodyLabel("最后更新: -", self)
        status_layout.addWidget(self.last_update_label)
        main_layout.addLayout(status_layout)
        
        self.all_logs = []
        self.filtered_logs = []

    def _on_filter_changed(self):
        """过滤器变更（防抖：延迟100ms执行）"""
        QTimer.singleShot(100, self.filter_logs)

    def load_logs(self):
        """加载日志文件"""
        if not os.path.exists(self.log_file_path):
            self.log_display.setPlainText("日志文件不存在")
            return
        
        try:
            with open(self.log_file_path, 'r', encoding='utf-8') as f:
                self.all_logs = f.readlines()
            
            self.filter_logs()
            self.last_update_label.setText(f"最后更新: {datetime.now().strftime('%H:%M:%S')}")
            self.logger.info(f"加载了 {len(self.all_logs)} 条日志")
        except Exception as e:
            self.log_display.setPlainText(f"加载日志失败: {e}")
            self.logger.error(f"加载日志失败: {e}")

    def filter_logs(self):
        """过滤日志"""
        level = self.level_combo.currentText()
        keyword = self.search_input.text().lower()
        
        filtered = []
        for log in self.all_logs:
            if level != "全部":
                if level not in log:
                    continue
            if keyword and keyword not in log.lower():
                continue
            filtered.append(log)
        
        self.filtered_logs = filtered
        self.log_count_label.setText(f"日志条数: {len(filtered)}")
        
        sb = self.log_display.verticalScrollBar()
        was_at_bottom = sb and sb.value() >= sb.maximum() - 10
        
        self.log_display.setPlainText("".join(filtered))
        
        if was_at_bottom or not sb:
            self._scroll_to_bottom()

    def _scroll_to_bottom(self):
        """滚动到日志底部"""
        cursor = self.log_display.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.log_display.setTextCursor(cursor)
        self.log_display.ensureCursorVisible()

    def clear_logs(self):
        """清空日志显示"""
        self.all_logs = []
        self.filtered_logs = []
        self.log_display.clear()
        self.log_count_label.setText("日志条数: 0")
        TeachingTip.create(
            target=self.clear_btn,
            icon=DesignIcons.CHECK,
            content="日志已清空",
            isClosable=False,
            tailPosition=TeachingTipTailPosition.BOTTOM,
            duration=2000,
            parent=self
        )
