"""
链路追踪查询与分析界面

提供全链路追踪数据的多维度查询、可视化展示和导出功能。
"""
import asyncio
import json
import time
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any

from PySide6.QtCore import Qt, QTimer, QDateTime
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QTableWidget, QTableWidgetItem, QHeaderView, QSplitter,
    QPushButton, QLineEdit, QComboBox, QDateTimeEdit,
    QScrollArea, QTextEdit, QDialog, QDialogButtonBox,
    QGridLayout, QFileDialog, QMessageBox, QSizePolicy,
)
from PySide6.QtGui import QColor, QPainter, QFont, QFontMetrics

from qfluentwidgets import (
    CardWidget, SubtitleLabel, BodyLabel, PushButton,
    ComboBox, LineEdit, TableView, PrimaryPushButton,
    FluentIcon as FIF, InfoBar, InfoBarPosition,
)

from ui.design_system import DesignColors, DesignFonts, DesignSpacing
from utils.logger_loguru import get_logger
from utils.async_helper import run_async  # ponytail: 复用已有工具


def _format_ms(ms: float) -> str:
    """格式化毫秒显示"""
    if ms < 1:
        return f"{ms * 1000:.0f}μs"
    elif ms < 1000:
        return f"{ms:.1f}ms"
    else:
        return f"{ms / 1000:.2f}s"


def _status_text(status: str) -> str:
    """状态码转中文"""
    mapping = {"ok": "成功", "error": "错误", "fallback": "兜底"}
    return mapping.get(status, status)


class StatCard(CardWidget):
    """统计卡片"""

    def __init__(self, title: str, value: str = "—", subtitle: str = "",
                 accent_color: str = DesignColors.ACCENT_CORAL, parent=None):
        super().__init__(parent)
        self.setMinimumSize(160, 100)
        self.setMaximumHeight(110)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(4)

        self._title_label = BodyLabel(title, self)
        self._title_label.setStyleSheet(
            f"color: {DesignColors.TEXT_SECONDARY}; font-size: 11px; background: transparent;")

        self._value_label = SubtitleLabel(value, self)
        self._value_label.setFont(DesignFonts.heading())
        self._value_label.setStyleSheet(
            f"color: {accent_color}; font-size: 24px; background: transparent;")

        self._subtitle_label = BodyLabel(subtitle, self)
        self._subtitle_label.setStyleSheet(
            f"color: {DesignColors.TEXT_TERTIARY}; font-size: 10px; background: transparent;")

        self._accent_color = accent_color

        layout.addWidget(self._title_label)
        layout.addWidget(self._value_label)
        layout.addStretch()
        layout.addWidget(self._subtitle_label)

    def set_value(self, value: str):
        self._value_label.setText(value)
        self._value_label.setStyleSheet(
            f"color: {self._accent_color}; font-size: 24px; background: transparent;")

    def set_subtitle(self, text: str):
        self._subtitle_label.setText(text)


class StatPanel(QWidget):
    """统计概览面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(DesignSpacing.MD)

        self.total_card = StatCard("今日请求量", "—", "总请求数", DesignColors.ACCENT_CORAL, self)
        self.avg_card = StatCard("平均耗时", "—", "平均响应时间", DesignColors.ACCENT_CYAN, self)
        self.p95_card = StatCard("P95 耗时", "—", "95%请求耗时", DesignColors.ACCENT_GOLD, self)
        self.error_card = StatCard("错误率", "—", "错误请求占比", DesignColors.ERROR, self)
        self.fallback_card = StatCard("兜底率", "—", "兜底回复占比", DesignColors.ACCENT_VIOLET, self)
        self.alert_card = StatCard("活跃告警", "—", "当前活跃告警", DesignColors.WARNING, self)

        layout.addWidget(self.total_card)
        layout.addWidget(self.avg_card)
        layout.addWidget(self.p95_card)
        layout.addWidget(self.error_card)
        layout.addWidget(self.fallback_card)
        layout.addWidget(self.alert_card)
        layout.addStretch()

    def update_stats(self, stats: Dict[str, Any]):
        """更新统计数据"""
        self.total_card.set_value(str(stats.get("total_requests", 0)))
        self.total_card.set_subtitle(f"今日总请求数")

        avg_ms = stats.get("avg_duration_ms", 0)
        self.avg_card.set_value(_format_ms(avg_ms))
        self.avg_card.set_subtitle("平均响应时间")

        p95_ms = stats.get("p95_duration_ms", 0)
        self.p95_card.set_value(_format_ms(p95_ms))
        self.p95_card.set_subtitle("95%请求耗时")

        error_rate = stats.get("error_rate", 0)
        self.error_card.set_value(f"{error_rate:.1%}")
        self.error_card.set_subtitle(f"错误请求占比")

        fallback_rate = stats.get("fallback_rate", 0)
        self.fallback_card.set_value(f"{fallback_rate:.1%}")
        self.fallback_card.set_subtitle("兜底回复占比")

        active_alerts = stats.get("active_alerts", 0)
        self.alert_card.set_value(str(active_alerts))
        self.alert_card.set_subtitle("当前活跃告警")


class TraceQueryBar(QWidget):
    """查询栏"""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(DesignSpacing.SM)

        # 时间范围
        time_label = BodyLabel("时间范围:", self)
        time_label.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; background: transparent;")
        layout.addWidget(time_label)

        self.start_time = QDateTimeEdit(self)
        self.start_time.setCalendarPopup(True)
        self.start_time.setDateTime(QDateTime.currentDateTime().addDays(-1))
        self.start_time.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.start_time.setMinimumHeight(36)
        self.start_time.setMinimumWidth(200)
        self.start_time.setStyleSheet("""
            QDateTimeEdit {
                padding: 6px;
                border: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 6px;
                background-color: white;
            }
            QDateTimeEdit:focus {
                border-color: """ + DesignColors.PRIMARY + """;
            }
            QDateTimeEdit::drop-down {
                width: 36px;
                border: none;
                border-left: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 0px 6px 6px 0px;
            }
            QDateTimeEdit::down-arrow {
                image: none;
                border: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 7px solid """ + DesignColors.TEXT_SECONDARY + """;
                margin-right: 10px;
            }
            QCalendarWidget {
                background-color: white;
                border: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 8px;
                padding: 0px;
            }
            QCalendarWidget QToolButton {
                border: none;
                border-radius: 4px;
                padding: 10px;
                color: """ + DesignColors.TEXT_PRIMARY + """;
                font-size: 14px;
                font-weight: bold;
                min-width: 40px;
            }
            QCalendarWidget QToolButton:hover {
                background-color: """ + DesignColors.NEUTRAL_200 + """;
            }
            QCalendarWidget QToolButton:selected {
                background-color: """ + DesignColors.PRIMARY + """;
                color: white;
            }
            QCalendarWidget QToolButton:pressed {
                background-color: """ + DesignColors.PRIMARY_DARK + """;
            }
            QCalendarWidget QMenu {
                background-color: white;
                border: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 8px;
                padding: 4px;
                min-width: 100px;
            }
            QCalendarWidget QMenu::item {
                padding: 8px 16px;
                border-radius: 4px;
                min-width: 80px;
            }
            QCalendarWidget QMenu::item:selected {
                background-color: """ + DesignColors.NAV_SELECTED + """;
                color: """ + DesignColors.PRIMARY + """;
            }
            QCalendarWidget QWidget#qt_calendar_navigationbar {
                background-color: white;
                border: none;
                padding: 10px;
                min-height: 50px;
            }
            QCalendarWidget QSpinBox {
                background-color: white;
                border: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 4px;
                color: """ + DesignColors.TEXT_PRIMARY + """;
                font-size: 14px;
                font-weight: bold;
                padding: 4px 8px;
                min-width: 80px;
            }
            QCalendarWidget QSpinBox::up-button,
            QCalendarWidget QSpinBox::down-button {
                width: 20px;
                border: none;
                border-radius: 3px;
                background-color: """ + DesignColors.NEUTRAL_200 + """;
            }
            QCalendarWidget QSpinBox::up-button:hover,
            QCalendarWidget QSpinBox::down-button:hover {
                background-color: """ + DesignColors.PRIMARY + """;
            }
        """)
        layout.addWidget(self.start_time)

        dash = BodyLabel("—", self)
        dash.setStyleSheet(f"color: {DesignColors.TEXT_TERTIARY}; background: transparent;")
        layout.addWidget(dash)

        self.end_time = QDateTimeEdit(self)
        self.end_time.setCalendarPopup(True)
        self.end_time.setDateTime(QDateTime.currentDateTime())
        self.end_time.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.end_time.setMinimumHeight(36)
        self.end_time.setMinimumWidth(200)
        self.end_time.setStyleSheet("""
            QDateTimeEdit {
                padding: 6px;
                border: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 6px;
                background-color: white;
            }
            QDateTimeEdit:focus {
                border-color: """ + DesignColors.PRIMARY + """;
            }
            QDateTimeEdit::drop-down {
                width: 36px;
                border: none;
                border-left: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 0px 6px 6px 0px;
            }
            QDateTimeEdit::down-arrow {
                image: none;
                border: none;
                border-left: 5px solid transparent;
                border-right: 5px solid transparent;
                border-top: 7px solid """ + DesignColors.TEXT_SECONDARY + """;
                margin-right: 10px;
            }
            QCalendarWidget {
                background-color: white;
                border: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 8px;
                padding: 0px;
            }
            QCalendarWidget QToolButton {
                border: none;
                border-radius: 4px;
                padding: 10px;
                color: """ + DesignColors.TEXT_PRIMARY + """;
                font-size: 14px;
                font-weight: bold;
                min-width: 40px;
            }
            QCalendarWidget QToolButton:hover {
                background-color: """ + DesignColors.NEUTRAL_200 + """;
            }
            QCalendarWidget QToolButton:selected {
                background-color: """ + DesignColors.PRIMARY + """;
                color: white;
            }
            QCalendarWidget QToolButton:pressed {
                background-color: """ + DesignColors.PRIMARY_DARK + """;
            }
            QCalendarWidget QMenu {
                background-color: white;
                border: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 8px;
                padding: 4px;
                min-width: 100px;
            }
            QCalendarWidget QMenu::item {
                padding: 8px 16px;
                border-radius: 4px;
                min-width: 80px;
            }
            QCalendarWidget QMenu::item:selected {
                background-color: """ + DesignColors.NAV_SELECTED + """;
                color: """ + DesignColors.PRIMARY + """;
            }
            QCalendarWidget QWidget#qt_calendar_navigationbar {
                background-color: white;
                border: none;
                padding: 10px;
                min-height: 50px;
            }
            QCalendarWidget QSpinBox {
                background-color: white;
                border: 1px solid """ + DesignColors.CARD_BORDER + """;
                border-radius: 4px;
                color: """ + DesignColors.TEXT_PRIMARY + """;
                font-size: 14px;
                font-weight: bold;
                padding: 4px 8px;
                min-width: 80px;
            }
            QCalendarWidget QSpinBox::up-button,
            QCalendarWidget QSpinBox::down-button {
                width: 20px;
                border: none;
                border-radius: 3px;
                background-color: """ + DesignColors.NEUTRAL_200 + """;
            }
            QCalendarWidget QSpinBox::up-button:hover,
            QCalendarWidget QSpinBox::down-button:hover {
                background-color: """ + DesignColors.PRIMARY + """;
            }
        """)
        layout.addWidget(self.end_time)

        # 服务名称
        service_label = BodyLabel("服务:", self)
        service_label.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; background: transparent;")
        layout.addWidget(service_label)

        self.service_combo = ComboBox(self)
        self.service_combo.addItem("全部")
        self.service_combo.setMinimumWidth(120)
        layout.addWidget(self.service_combo)

        # 状态筛选
        status_label = BodyLabel("状态:", self)
        status_label.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; background: transparent;")
        layout.addWidget(status_label)

        self.status_combo = ComboBox(self)
        self.status_combo.addItems(["全部", "成功", "错误", "兜底"])
        self.status_combo.setMinimumWidth(80)
        layout.addWidget(self.status_combo)

        # Trace ID
        trace_label = BodyLabel("Trace ID:", self)
        trace_label.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; background: transparent;")
        layout.addWidget(trace_label)

        self.trace_id_input = LineEdit(self)
        self.trace_id_input.setPlaceholderText("输入Trace ID搜索")
        self.trace_id_input.setMinimumWidth(200)
        layout.addWidget(self.trace_id_input)

        # 查询按钮
        self.search_btn = PrimaryPushButton("查询", self)
        self.search_btn.setMinimumHeight(32)
        layout.addWidget(self.search_btn)

        self.export_json_btn = PushButton("导出JSON", self)
        self.export_json_btn.setMinimumHeight(32)
        layout.addWidget(self.export_json_btn)

        self.export_csv_btn = PushButton("导出CSV", self)
        self.export_csv_btn.setMinimumHeight(32)
        layout.addWidget(self.export_csv_btn)

        layout.addStretch()


class SpanWaterfallWidget(QWidget):
    """Span 瀑布图组件

    左侧显示 Span 名称（服务。操作），右侧显示时间瀑布条形图。
    通过颜色区分状态：绿色=成功，红色=错误，橙色=兜底。
    """

    ROW_HEIGHT = 28
    NAME_COL_WIDTH = 200  # 左侧名称列宽度
    CHART_PADDING = 12    # 图表区域右侧留白
    BAR_HEIGHT = 18

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(200)
        self.setMinimumWidth(600)  # 名称列 200 + 图表区至少 400
        self._spans: List[Dict[str, Any]] = []
        self._min_time: float = 0
        self._max_time: float = 1

    def set_spans(self, spans: List[Dict[str, Any]]):
        """设置 Span 数据"""
        self._spans = spans
        if spans:
            timestamps = []
            for s in spans:
                ts = s.get("start_time", 0)
                dur = s.get("duration_ms", 0)
                if ts:
                    timestamps.append(ts)
                    timestamps.append(ts + dur / 1000.0)
            if timestamps:
                self._min_time = min(timestamps)
                self._max_time = max(timestamps)
                if self._max_time == self._min_time:
                    self._max_time = self._min_time + 0.001
        # ponytail: 只设最小高度，不设最大高度——让 scrollArea 自由滚动
        h = max(200, len(spans) * self.ROW_HEIGHT + 60)
        self.setMinimumHeight(h)
        self.setMaximumHeight(16777215)  # QWIDGETSIZE_MAX，取消高度限制
        # 宽度跟随 scrollArea 视口（setWidgetResizable(True) 会自动调整）
        self.setMinimumWidth(600)
        self.update()

    def resizeEvent(self, event):
        """窗口大小变化时重绘"""
        super().resizeEvent(event)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)

            # 图表区域（名称列右侧）
            chart_x = self.NAME_COL_WIDTH
            # 使用完整的 widget 宽度（scrollArea 内容区域的完整宽度）
            chart_w = max(50, self.width() - chart_x - self.CHART_PADDING)
            total_dur = max(self._max_time - self._min_time, 0.001)

            if not self._spans:
                painter.setPen(QColor(DesignColors.TEXT_TERTIARY))
                painter.setFont(DesignFonts.body())
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "请选择一条 Trace 查看 Span 瀑布图")
                return

            font = DesignFonts.small()
            painter.setFont(font)
            fm = QFontMetrics(font)

            # 绘制表头
            header_font = QFont(font)
            header_font.setBold(True)
            painter.setFont(header_font)
            painter.setPen(QColor(DesignColors.TEXT_SECONDARY))
            painter.drawText(4, 16, "操作名称")
            painter.drawText(chart_x, 16, "时间线 (耗时)")

            # 分隔线
            painter.setPen(QColor(DesignColors.TABLE_GRID))
            painter.drawLine(0, 22, self.width(), 22)

            # 时间刻度（在图表区域，显示相对时间）
            painter.setFont(font)
            num_ticks = min(5, max(1, chart_w // 120))
            for i in range(num_ticks + 1):
                frac = i / max(num_ticks, 1)
                x = chart_x + int(frac * chart_w)
                ts_offset = frac * total_dur  # 相对开始时间的偏移（秒）
                if ts_offset < 0.001:
                    label = "0ms"
                elif ts_offset < 1:
                    label = f"{ts_offset * 1000:.0f}ms"
                elif ts_offset < 60:
                    label = f"{ts_offset:.2f}s"
                else:
                    label = f"{ts_offset / 60:.1f}m"
                painter.setPen(QColor(DesignColors.TEXT_TERTIARY))
                painter.drawText(x - 20, 34, label)

            # Span 行
            for i, span in enumerate(self._spans):
                y = 44 + i * self.ROW_HEIGHT
                start_ts = span.get("start_time", self._min_time)
                duration = span.get("duration_ms", 0) / 1000.0
                status = span.get("status", "ok")
                service = span.get("service_name", "")
                operation = span.get("operation_name", "")

                # Span 名称（左侧列，超出自动截断）
                painter.setPen(QColor(DesignColors.TEXT_PRIMARY))
                name = f"{service}.{operation}" if service and operation else span.get("span_id", "")
                elided_name = fm.elidedText(name, Qt.TextElideMode.ElideRight, self.NAME_COL_WIDTH - 8)
                painter.drawText(4, y + 16, elided_name)

                # Span 条形（右侧图表区域）
                if duration > 0 and start_ts:
                    offset = (start_ts - self._min_time) / total_dur
                    bar_w = max(4, int((duration / total_dur) * chart_w))
                    bar_x = chart_x + int(offset * chart_w)

                    # 颜色
                    if status == "error":
                        bar_color = QColor(DesignColors.ERROR)
                    elif status == "fallback":
                        bar_color = QColor(DesignColors.WARNING)
                    else:
                        bar_color = QColor(DesignColors.SUCCESS)

                    painter.fillRect(bar_x, y + 4, bar_w, self.BAR_HEIGHT, bar_color)

                    # 耗时标签
                    dur_text = _format_ms(duration * 1000)
                    painter.setPen(QColor(DesignColors.TEXT_SECONDARY))
                    painter.drawText(bar_x + bar_w + 6, y + 17, dur_text)

                # 行分隔线
                painter.setPen(QColor(DesignColors.TABLE_GRID))
                painter.drawLine(0, y + self.ROW_HEIGHT, self.width(), y + self.ROW_HEIGHT)
        finally:
            painter.end()


class SpanDetailDialog(QDialog):
    """Span 详情弹窗"""

    def __init__(self, span_data: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Span 详情")
        self.setMinimumSize(500, 400)

        layout = QVBoxLayout(self)

        text = QTextEdit(self)
        text.setReadOnly(True)
        text.setFont(DesignFonts.mono())
        text.setStyleSheet(f"""
            QTextEdit {{
                background-color: {DesignColors.CODE_BG};
                color: {DesignColors.TEXT_PRIMARY};
                border: 1px solid {DesignColors.CARD_BORDER};
                border-radius: 6px;
                padding: 8px;
            }}
        """)

        detail = {
            "span_id": span_data.get("span_id", ""),
            "trace_id": span_data.get("trace_id", ""),
            "parent_span_id": span_data.get("parent_span_id", ""),
            "service_name": span_data.get("service_name", ""),
            "operation_name": span_data.get("operation_name", ""),
            "status": span_data.get("status", ""),
            "duration_ms": span_data.get("duration_ms", 0),
            "start_time": span_data.get("start_time", 0),
            "error_message": span_data.get("error_message", ""),
            "params": span_data.get("params", {}),
            "result_summary": span_data.get("result_summary", ""),
            "tags": span_data.get("tags", {}),
        }
        text.setPlainText(json.dumps(detail, ensure_ascii=False, indent=2, default=str))
        layout.addWidget(text)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class TraceTableWidget(QWidget):
    """Trace 列表表格

    列说明：
    - 时间：Trace 开始时间
    - Trace ID：唯一标识一次完整请求链路
    - 服务数：该 Trace 包含的 Span 数量
    - 总耗时：所有 Span 耗时之和
    - 状态：成功(绿) / 错误(红) / 部分错误(黄)
    - 操作：点击查看 Span 详情
    """

    COLUMNS = ["时间", "Trace ID", "Span数", "总耗时", "状态", "操作"]
    COLUMN_TOOLTIPS = {
        "时间": "该 Trace 的起始时间（Span 开始的最早时刻）",
        "Trace ID": "唯一标识一次完整的请求链路，可用于追踪问题",
        "Span数": "该次请求中包含的操作步骤数量（如：消息处理、知识搜索、AI回复等）",
        "总耗时": "所有操作步骤的耗时总和，反映本次请求的整体响应速度",
        "状态": "成功=所有步骤正常 | 错误=有步骤失败 | 部分错误=部分步骤失败",
        "操作": "点击可查看该 Trace 的详细 Span 瀑布图",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.table = QTableWidget(self)
        self.table.setColumnCount(len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)

        # 设置列头提示
        for col_idx, col_name in enumerate(self.COLUMNS):
            item = self.table.horizontalHeaderItem(col_idx)
            if item and col_name in self.COLUMN_TOOLTIPS:
                item.setToolTip(self.COLUMN_TOOLTIPS[col_name])

        # 表头样式
        header = self.table.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)

        self.table.setStyleSheet(f"""
            QTableWidget {{
                background-color: {DesignColors.TABLE_BG};
                border: 1px solid {DesignColors.CARD_BORDER};
                border-radius: 6px;
                gridline-color: {DesignColors.TABLE_GRID};
            }}
            QTableWidget::item {{
                padding: 6px 12px;
                color: {DesignColors.TEXT_PRIMARY};
            }}
            QTableWidget::item:selected {{
                background-color: {DesignColors.TABLE_SELECTED};
                color: {DesignColors.TEXT_PRIMARY};
            }}
            QHeaderView::section {{
                background-color: {DesignColors.TABLE_HEADER_BG};
                color: {DesignColors.TABLE_HEADER_TEXT};
                padding: 8px 12px;
                border: none;
                border-bottom: 1px solid {DesignColors.TABLE_GRID};
                font-weight: 600;
            }}
        """)

        layout.addWidget(self.table)

        self.traces: List[Dict[str, Any]] = []

    def set_traces(self, traces: List[Dict[str, Any]]):
        """设置 Trace 数据"""
        self.traces = traces
        self.table.setRowCount(len(traces))
        for row, trace in enumerate(traces):
            # 时间
            ts = trace.get("start_time", 0)
            time_str = datetime.fromtimestamp(ts).strftime("%H:%M:%S") if ts else "—"
            self.table.setItem(row, 0, QTableWidgetItem(time_str))

            # Trace ID
            self.table.setItem(row, 1, QTableWidgetItem(trace.get("trace_id", "")))

            # 服务数
            self.table.setItem(row, 2, QTableWidgetItem(str(trace.get("span_count", 0))))

            # 总耗时
            dur = trace.get("total_duration_ms", 0)
            self.table.setItem(row, 3, QTableWidgetItem(_format_ms(dur)))

            # 状态
            status = trace.get("status", "ok")
            status_item = QTableWidgetItem(_status_text(status))
            if status == "error":
                status_item.setForeground(QColor(DesignColors.ERROR))
            elif status == "fallback":
                status_item.setForeground(QColor(DesignColors.WARNING))
            else:
                status_item.setForeground(QColor(DesignColors.SUCCESS))
            self.table.setItem(row, 4, status_item)

            # 操作按钮（占位）
            self.table.setItem(row, 5, QTableWidgetItem("查看"))

    def selected_trace(self) -> Optional[Dict[str, Any]]:
        """获取当前选中的 Trace"""
        rows = set()
        for idx in self.table.selectedIndexes():
            rows.add(idx.row())
        if len(rows) == 1:
            row = list(rows)[0]
            if row < len(self.traces):
                return self.traces[row]
        return None


class AlertListWidget(QWidget):
    """告警列表面板"""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        title = SubtitleLabel("活跃告警", self)
        title.setStyleSheet(f"color: {DesignColors.TEXT_PRIMARY}; background: transparent;")
        layout.addWidget(title)

        self.list_widget = QTableWidget(self)
        self.list_widget.setColumnCount(4)
        self.list_widget.setHorizontalHeaderLabels(["时间", "规则", "严重度", "详情"])
        self.list_widget.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.list_widget.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.list_widget.verticalHeader().setVisible(False)
        self.list_widget.setMaximumHeight(150)

        header = self.list_widget.horizontalHeader()
        header.setStretchLastSection(True)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)

        self.list_widget.setStyleSheet(f"""
            QTableWidget {{
                background-color: {DesignColors.TABLE_BG};
                border: 1px solid {DesignColors.CARD_BORDER};
                border-radius: 6px;
                gridline-color: {DesignColors.TABLE_GRID};
            }}
            QTableWidget::item {{
                padding: 4px 8px;
                color: {DesignColors.TEXT_PRIMARY};
            }}
            QHeaderView::section {{
                background-color: {DesignColors.TABLE_HEADER_BG};
                color: {DesignColors.TABLE_HEADER_TEXT};
                padding: 6px 8px;
                border: none;
                border-bottom: 1px solid {DesignColors.TABLE_GRID};
                font-weight: 600;
            }}
        """)

        layout.addWidget(self.list_widget)

    def set_alerts(self, alerts: List[Dict[str, Any]]):
        """设置告警数据"""
        self.list_widget.setRowCount(len(alerts))
        for row, alert in enumerate(alerts):
            ts = alert.get("triggered_at", 0)
            time_str = datetime.fromtimestamp(ts).strftime("%H:%M:%S") if ts else "—"
            self.list_widget.setItem(row, 0, QTableWidgetItem(time_str))

            self.list_widget.setItem(row, 1, QTableWidgetItem(alert.get("rule_name", "")))

            severity = alert.get("severity", "warning")
            severity_item = QTableWidgetItem(severity)
            if severity == "critical":
                severity_item.setForeground(QColor(DesignColors.ERROR))
            elif severity == "warning":
                severity_item.setForeground(QColor(DesignColors.WARNING))
            self.list_widget.setItem(row, 2, severity_item)

            self.list_widget.setItem(row, 3, QTableWidgetItem(alert.get("message", "")))


class TraceWidget(QWidget):
    """链路追踪主界面

    用于追踪系统处理请求的完整链路，帮助定位性能瓶颈和错误根源。
    每次请求会生成一个 Trace（追踪链路），包含多个 Span（操作步骤）。
    通过 Span 瀑布图可以直观看到每个步骤的耗时和状态。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("TraceWidget")  # qfluentwidgets 要求设置 objectName
        self.logger = get_logger("TraceUI")

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(
            DesignSpacing.XXL, DesignSpacing.XXL,
            DesignSpacing.XXL, DesignSpacing.XXL
        )
        main_layout.setSpacing(DesignSpacing.LG)

        # 标题
        title = SubtitleLabel("链路追踪", self)
        title.setFont(DesignFonts.heading())
        title.setStyleSheet(f"color: {DesignColors.TEXT_PRIMARY}; background: transparent;")
        main_layout.addWidget(title)

        # 使用说明卡片（可折叠，默认展开）
        self._help_visible = True
        self._help_card = CardWidget(self)
        self._help_card.setMaximumHeight(200)
        help_layout = QVBoxLayout(self._help_card)
        help_layout.setContentsMargins(16, 12, 16, 12)
        help_layout.setSpacing(6)

        # 标题行（含折叠按钮）
        help_header = QHBoxLayout()
        help_title = SubtitleLabel("使用说明", self)
        help_title.setStyleSheet(f"color: {DesignColors.PRIMARY}; background: transparent; font-size: 13px;")
        help_header.addWidget(help_title)
        help_header.addStretch()
        self._help_toggle_btn = PushButton("收起 ▲", self)
        self._help_toggle_btn.setMaximumHeight(28)
        self._help_toggle_btn.clicked.connect(self._toggle_help)
        help_header.addWidget(self._help_toggle_btn)
        help_layout.addLayout(help_header)

        # 说明内容
        self._help_content = QWidget(self)
        help_content_layout = QVBoxLayout(self._help_content)
        help_content_layout.setContentsMargins(0, 0, 0, 0)
        help_content_layout.setSpacing(4)

        help_lines = [
            ("<b>Trace（追踪链路）</b>",
             "一次完整的请求处理过程，比如用户发消息 → 系统处理 → AI回复。"),
            ("<b>Span（操作步骤）</b>",
             "Trace 中的每个具体操作，如：消息接收、关键词检测、知识搜索、AI生成回复等。"),
            ("<b>状态颜色</b>",
             "<span style='color:#10B981;'>● 成功</span> — 步骤正常完成 | "
             "<span style='color:#EF4444;'>● 错误</span> — 步骤失败 | "
             "<span style='color:#F59E0B;'>● 兜底</span> — 使用了备用方案"),
            ("<b>瀑布图</b>",
             "选中一条 Trace 后，下方显示各步骤的时间线。条形越长=耗时越久，可快速定位性能瓶颈。"),
        ]
        for label_text, desc_text in help_lines:
            line = BodyLabel(f"{label_text} {desc_text}", self)
            line.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; background: transparent; font-size: 11px;")
            line.setWordWrap(True)
            help_content_layout.addWidget(line)

        help_layout.addWidget(self._help_content)
        main_layout.addWidget(self._help_card)

        # 统计概览
        self.stat_panel = StatPanel(self)
        main_layout.addWidget(self.stat_panel)

        # 查询栏
        self.query_bar = TraceQueryBar(self)
        main_layout.addWidget(self.query_bar)

        # 主体区域（Splitter: 上 Trace列表 + 下 Span瀑布图 + 告警）
        splitter = QSplitter(Qt.Orientation.Vertical, self)

        # Trace 列表
        self.trace_table = TraceTableWidget(self)
        splitter.addWidget(self.trace_table)

        # 底部区域 (水平分割：Span 瀑布图 + 告警)
        bottom_splitter = QSplitter(Qt.Orientation.Horizontal, self)
        bottom_splitter.setStretchFactor(0, 1)  # Span 瀑布图可拉伸

        # Span 瀑布图
        span_container = QWidget(self)
        span_layout = QVBoxLayout(span_container)
        span_layout.setContentsMargins(0, 0, 0, 0)
        span_layout.setSpacing(8)
        span_title = SubtitleLabel("Span 瀑布图", self)
        span_title.setStyleSheet(f"color: {DesignColors.TEXT_PRIMARY}; background: transparent;")
        span_layout.addWidget(span_title)

        # 可滚动区域（确保超宽内容能完整显示）
        scroll_area = QScrollArea(self)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.span_waterfall = SpanWaterfallWidget(self)
        scroll_area.setWidget(self.span_waterfall)
        span_layout.addWidget(scroll_area)
        bottom_splitter.addWidget(span_container)

        # 告警面板
        self.alert_panel = AlertListWidget(self)
        bottom_splitter.addWidget(self.alert_panel)

        splitter.addWidget(bottom_splitter)
        splitter.setSizes([300, 300])

        main_layout.addWidget(splitter, 1)

        # 连接信号
        self.query_bar.search_btn.clicked.connect(self._on_search)
        self.query_bar.export_json_btn.clicked.connect(self._on_export_json)
        self.query_bar.export_csv_btn.clicked.connect(self._on_export_csv)
        self.trace_table.table.itemSelectionChanged.connect(self._on_trace_selected)

        # 自动刷新定时器
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self._on_auto_refresh)
        self._refresh_timer.start(30000)  # 30秒刷新

        # 初始加载
        QTimer.singleShot(100, self._on_search)

    def _get_storage(self):
        """获取 TraceStorage 实例，并确保 TraceCollector 已初始化"""
        try:
            from core.di_container import container
            from core.tracing.storage import TraceStorage
            from core.tracing.collector import TraceCollector

            storage = container.get(TraceStorage)

            # 确保采集器已初始化（否则所有Span会静默丢弃）
            # factory lambda 会实例化 TraceCollector，设置 _collector 全局变量
            try:
                container.get(TraceCollector)
            except Exception:
                pass

            return storage
        except Exception as e:
            self.logger.error(f"获取TraceStorage失败: {e}")
            return None

    def _build_filter(self):
        """从查询栏构建过滤器"""
        from core.tracing.models import TraceQueryFilter

        f = TraceQueryFilter()

        # 时间范围
        start = self.query_bar.start_time.dateTime()
        end = self.query_bar.end_time.dateTime()
        if start.isValid() and end.isValid():
            f.start_time = start.toSecsSinceEpoch()
            f.end_time = end.toSecsSinceEpoch()

        # 服务名称
        service = self.query_bar.service_combo.currentText()
        if service and service != "全部":
            f.service_name = service

        # 状态
        status = self.query_bar.status_combo.currentText()
        if status == "成功":
            f.status = "ok"
        elif status == "错误":
            f.status = "error"
        elif status == "兜底":
            f.status = "fallback"

        # Trace ID
        trace_id = self.query_bar.trace_id_input.text().strip()
        if trace_id:
            f.trace_id = trace_id

        f.page_size = 100
        return f

    def _on_search(self):
        """查询追踪数据 — 数据获取在子线程，UI 更新在主线程"""
        storage = self._get_storage()
        if not storage:
            return

        try:
            f = self._build_filter()
            # ponytail: run_async 在子线程跑 async 查询，返回后主线程更新 UI
            traces, total = run_async(storage.query_traces(f))
            self._update_trace_list(traces)

            stats = run_async(self._fetch_stats(storage))
            self.stat_panel.update_stats(stats)

            alerts = run_async(self._fetch_alerts())
            self.alert_panel.set_alerts(alerts)
        except Exception as e:
            self.logger.error(f"查询失败: {e}")

    def _update_trace_list(self, traces: List):
        """更新 Trace 列表（主线程）"""
        trace_dicts = []
        for t in traces:
            if hasattr(t, "to_dict"):
                d = t.to_dict()
            elif hasattr(t, "__dict__"):
                d = {k: v for k, v in t.__dict__.items() if not k.startswith("_")}
            else:
                d = {}
            trace_dicts.append(d)
        self.trace_table.set_traces(trace_dicts)

    async def _fetch_stats(self, storage) -> dict:
        """获取统计数据（子线程执行，返回数据）"""
        try:
            from core.tracing.models import TraceQueryFilter
            today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            f = TraceQueryFilter(
                start_time=today_start.timestamp(),
                end_time=time.time(),
                page_size=1000,
            )

            traces, total = await storage.query_traces(f)

            total_req = len(traces)
            durations = [t.total_duration_ms for t in traces if t.total_duration_ms and t.total_duration_ms > 0]
            avg_dur = sum(durations) / len(durations) if durations else 0
            sorted_dur = sorted(durations)
            p95_idx = int(len(sorted_dur) * 0.95)
            p95_dur = sorted_dur[p95_idx] if sorted_dur else 0

            error_count = sum(1 for t in traces if t.status == "error")
            fallback_count = sum(1 for t in traces if t.status == "fallback")

            return {
                "total_requests": total_req,
                "avg_duration_ms": avg_dur,
                "p95_duration_ms": p95_dur,
                "error_rate": error_count / max(total_req, 1),
                "fallback_rate": fallback_count / max(total_req, 1),
                "active_alerts": 0,
            }
        except Exception as e:
            self.logger.error(f"获取统计失败: {e}")
            return {}

    async def _fetch_alerts(self) -> list:
        """获取告警列表（子线程执行，返回数据）"""
        try:
            from core.tracing.alert import AlertEngine
            from core.di_container import container
            engine = container.get(AlertEngine)
            alerts = await engine.get_active_alerts()
            return [a.to_dict() if hasattr(a, "to_dict") else {} for a in (alerts or [])]
        except Exception as e:
            self.logger.error(f"获取告警失败: {e}")
            return []

    def _on_trace_selected(self):
        """选中 Trace 时加载 Span 瀑布图"""
        trace = self.trace_table.selected_trace()
        if not trace:
            return

        trace_id = trace.get("trace_id", "")
        if not trace_id:
            return

        try:
            spans = run_async(self._fetch_span_detail(trace_id))
            if spans:
                self.span_waterfall.set_spans(spans)
        except Exception as e:
            self.logger.error(f"加载Span失败: {e}")

    async def _fetch_span_detail(self, trace_id: str) -> list:
        """获取 Span 详情（子线程执行，返回数据）"""
        storage = self._get_storage()
        if not storage:
            return []
        detail = await storage.get_trace_detail(trace_id)
        if detail:
            return [s.to_dict() if hasattr(s, "to_dict") else {} for s in detail.spans]
        return []

    def _on_export_json(self):
        """导出 JSON"""
        self._do_export("json")

    def _on_export_csv(self):
        """导出 CSV"""
        self._do_export("csv")

    def _do_export(self, fmt: str):
        """执行导出"""
        filepath, _ = QFileDialog.getSaveFileName(
            self, f"导出{fmt.upper()}", f"trace_export.{fmt}",
            f"{fmt.upper()} Files (*.{fmt})"
        )
        if not filepath:
            return

        storage = self._get_storage()
        if not storage:
            return

        try:
            f = self._build_filter()
            run_async(self._run_export(storage, f, filepath, fmt))
        except Exception as e:
            self.logger.error(f"导出失败: {e}")

    async def _run_export(self, storage, f, filepath: str, fmt: str):
        """异步执行导出"""
        from core.tracing.exporter import TraceExporter
        exporter = TraceExporter(storage)
        if fmt == "json":
            result = await exporter.export_json(f, filepath)
        else:
            result = await exporter.export_csv(f, filepath)
        self.logger.info(f"导出成功: {result}")

    def _toggle_help(self):
        """折叠/展开使用说明"""
        self._help_visible = not self._help_visible
        self._help_content.setVisible(self._help_visible)
        if self._help_visible:
            self._help_toggle_btn.setText("收起 ▲")
            self._help_card.setMaximumHeight(200)
        else:
            self._help_toggle_btn.setText("展开 ▼")
            self._help_card.setMaximumHeight(50)

    def _on_auto_refresh(self):
        """自动刷新"""
        self._on_search()