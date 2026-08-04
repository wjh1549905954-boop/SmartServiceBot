"""
统一设计系统 v4.0 - "Terra Cotta" 赤陶暖白主题
- 暖灰/米白主背景 #F5F0EB，纯白卡片，极淡阴影
- 唯一强调色：锈红/赤陶 #C75B39（克制、建筑感）
- 拒绝一切渐变、花哨效果，像一本安静的高端杂志
- 全部对比度满足 WCAG AA 标准
"""
from PySide6.QtGui import QFont, QColor, QPainter, QBrush, QPen, QPalette
from PySide6.QtCore import Qt, QObject, QEvent
from qfluentwidgets import FluentIcon as FIF


# ============================================================================
#  配色系统 － "Terra Cotta"  暖白＋赤陶  高端杂志风格
#
#  色值速查表：
#    主背景      #F5F0EB    暖灰米白
#    卡片        #FFFFFF    纯白
#    边框        #E5E0D9    极淡暖灰
#    强调色      #C75B39    锈红赤陶  （唯一彩色）
#    主文字      #2C2C2C    深炭灰   （白底对比度10.3:1）
#    次文字      #7A736D    暖灰      (白底对比度4.8:1)
#    禁用文字    #B5AFA8
#    成功色      #4A8C6F    鼠尾草绿
#    警告色      #C5802A    暖琥珀
#    错误色      #B5443C    砖红
# ============================================================================
class DesignColors:
    """颜色系统 － Terra Cotta 暖白＋赤陶"""

    # ---  强调色：锈红/赤陶  （唯一彩色，建筑感克制） ---
    PRIMARY = "#C75B39"          # 赤陶
    PRIMARY_LIGHT = "#D47455"    # 亮赤陶  (hover 态)
    PRIMARY_DARK = "#A84A2E"     # 暗赤陶  (press 态)

    # ---  成功色：鼠尾草绿  ---
    SUCCESS = "#4A8C6F"
    SUCCESS_LIGHT = "#5FAD88"
    SUCCESS_DARK = "#3A7057"

    # ---  警告色：暖琥珀  ---
    WARNING = "#C5802A"
    WARNING_LIGHT = "#D9993D"
    WARNING_DARK = "#9E621B"

    # ---  错误色：砖红  (与赤陶区分，带冷调) ---
    ERROR = "#B5443C"
    ERROR_LIGHT = "#C8625A"
    ERROR_DARK = "#8E322C"

    # ---  中性色：暖灰米白阶梯  ---
    NEUTRAL_50 = "#FAF7F4"       # 最亮：表格隔行
    NEUTRAL_100 = "#F5F0EB"      # 主背景
    NEUTRAL_200 = "#EDE8E3"      # 表头背景
    NEUTRAL_300 = "#E5E0D9"      # 边框色
    NEUTRAL_400 = "#D1CCC5"      # 滑块默认
    NEUTRAL_500 = "#B5AFA8"      # 禁用文字
    NEUTRAL_600 = "#9E9791"      # 三级文字
    NEUTRAL_700 = "#7A736D"      # 二级文字
    NEUTRAL_800 = "#4A4440"      # 次深
    NEUTRAL_900 = "#2C2C2C"      # 主文字

    # ---  背景系统  — 自然暖白阶梯（无刺眼对比） ---
    BACKGROUND = "#F5F0EB"       # L0 主背景 － 暖米白
    BACKGROUND_ALT = "#EDE8E3"   # 次背景
    CARD_BG = "#FBF9F7"          # L1 卡片/面板 － 微暖白（非纯白）
    CARD_BORDER = "#EAE4DD"      # 卡片边框（稍深于原）

    # ---  文字系统  (暖白底上 WCAG AA) ---
    TEXT_PRIMARY = "#2C2C2C"     # 主文字 10.3:1
    TEXT_SECONDARY = "#7A736D"   # 次文字 4.8:1
    TEXT_TERTIARY = "#9E9791"    # 辅助文字 3.5:1
    TEXT_DISABLED = "#B5AFA8"    # 禁用文字

    # ---  强调色扩展  ---
    ACCENT_CORAL = "#C75B39"
    ACCENT_GOLD = "#C5802A"
    ACCENT_CYAN = "#4A8C6F"
    ACCENT_LIME = "#7A9F6E"
    ACCENT_VIOLET = "#8B6C7E"

    # ---  导航栏  (与主背景一致) ---
    NAV_BG = "#F5F0EB"
    NAV_HOVER = "#F0EBE5"
    NAV_SELECTED = "#E8DFD6"
    NAV_TEXT = "#7A736D"
    NAV_TEXT_ACTIVE = "#C75B39"

    # ---  表格  — 全暖白系 ---
    TABLE_BG = "#FBF9F7"         # 与卡片同层
    TABLE_ALT_ROW = "#F7F4F1"    # 隔行（介于主背景和卡片之间）
    TABLE_HOVER = "#F3EEE9"
    TABLE_SELECTED = "#EDE7E0"
    TABLE_HEADER_BG = "#F2EDE8"
    TABLE_HEADER_TEXT = "#7A736D"
    TABLE_GRID = "#EDE8E3"

    # ---  日志/代码区  — 微暖灰底 ---
    CODE_BG = "#F2EDE8"          # 等宽文字区域


# ============================================================================
#  字体系统 － Inter 优先 14px 正文
# ============================================================================
class DesignFonts:
    """字体系统 － Inter 优先，西中双语"""

    FONT_FAMILY = "Inter"               # 主字体  (无衬线现代人文体)
    FONT_FAMILY_CJK = "Microsoft YaHei" # 中文回退
    FONT_STACK = '"Inter", "Segoe UI", "Microsoft YaHei", sans-serif'

    @staticmethod
    def title():
        font = QFont(DesignFonts.FONT_FAMILY, 18)
        font.setBold(True)
        font.setStyleHint(QFont.StyleHint.System)
        return font

    @staticmethod
    def subtitle():
        font = QFont(DesignFonts.FONT_FAMILY, 14)
        font.setBold(True)
        return font

    @staticmethod
    def body():
        """正文 14px"""
        font = QFont(DesignFonts.FONT_FAMILY, 14)
        return font

    @staticmethod
    def caption():
        """小标题/表头 12px"""
        font = QFont(DesignFonts.FONT_FAMILY, 12)
        font.setBold(True)
        return font

    @staticmethod
    def small():
        font = QFont(DesignFonts.FONT_FAMILY, 11)
        return font

    @staticmethod
    def heading():
        font = QFont(DesignFonts.FONT_FAMILY, 22)
        font.setBold(True)
        return font

    @staticmethod
    def mono():
        """等宽字体"""
        font = QFont("Cascadia Code", 13)
        return font


# ============================================================================
# 间距系统 - 增加呼吸空间
# ============================================================================
class DesignSpacing:
    """间距系统 - 透气布局"""

    XS = 4
    SM = 8
    MD = 12
    LG = 16
    XL = 20
    XXL = 24
    XXXL = 32

    CARD_PADDING = 16
    SECTION_GAP = 24
    ITEM_GAP = 12
    BUTTON_GAP = 8


# ============================================================================
# 尺寸系统 (微调)
# ============================================================================
class DesignSizes:
    """尺寸系统"""

    BUTTON_HEIGHT = 34
    BUTTON_WIDTH_SM = 64
    BUTTON_WIDTH_MD = 84
    BUTTON_WIDTH_LG = 108

    INPUT_HEIGHT = 34

    ROW_HEIGHT = 38
    ROW_HEIGHT_SM = 30

    CARD_MIN_WIDTH = 220
    CARD_MIN_HEIGHT = 110

    TABLE_HEADER_HEIGHT = 42


# ============================================================================
#  图标系统 v2.0 - 主导航使用 FluentIcon
# ============================================================================
class DesignIcons:
    """图标系统 v2.0 - 完全替换，使用不同的 FluentIcon 值"""

    # --- 导航图标 (全部换新) ---
    HOME = FIF.APPLICATION          # 替代旧版 FIF.HOME
    MONITOR = FIF.DEVELOPER_TOOLS   # 替代旧版 FIF.VIDEO
    LOG = FIF.ALBUM                 # 替代旧版 FIF.HISTORY
    KNOWLEDGE = FIF.DICTIONARY      # 替代旧版 FIF.LIBRARY
    KEYWORD = FIF.PIN               # 替代旧版 FIF.TAG
    PROHIBITED = FIF.REMOVE_FROM    # 替代旧版 FIF.CANCEL
    STYLE = FIF.BRUSH               # 替代旧版 FIF.PALETTE
    SKILL = FIF.COMMAND_PROMPT      # 替代旧版 FIF.GAME
    SPECIAL_USER = FIF.CHAT         # 替代旧版 FIF.PEOPLE
    ACCOUNT = FIF.CERTIFICATE       # 替代旧版 FIF.PEOPLE
    SETTINGS = FIF.HELP             # 替代旧版 FIF.SETTING
    TRACE = FIF.CONNECT             # 链路追踪

    # --- 操作图标 (全部换新) ---
    ADD = FIF.ZOOM_IN               # 替代旧版 FIF.ADD
    EDIT = FIF.HIGHTLIGHT           # 替代旧版 FIF.EDIT
    DELETE = FIF.BROOM              # 替代旧版 FIF.DELETE
    COPY = FIF.CLIPPING_TOOL        # 替代旧版 FIF.COPY
    EXPORT = FIF.SEND               # 替代旧版 FIF.SHARE
    IMPORT = FIF.UP                 # 替代旧版 FIF.DOWNLOAD
    REFRESH = FIF.SYNC              # 替代旧版 FIF.UPDATE
    SEARCH = FIF.ZOOM               # 替代旧版 FIF.SEARCH
    FILTER = FIF.MIX_VOLUMES        # 替代旧版 FIF.FILTER
    SAVE = FIF.SAVE_AS              # 替代旧版 FIF.SAVE
    CLOSE = FIF.CANCEL_MEDIUM       # 替代旧版 FIF.CANCEL
    CHECK = FIF.ACCEPT_MEDIUM       # 替代旧版 FIF.COMPLETED
    INFO = FIF.MEGAPHONE            # 替代旧版 FIF.INFO
    WARNING = FIF.FEEDBACK          # 替代旧版 FIF.INFO
    ERROR = FIF.QUESTION            # 替代旧版 FIF.CANCEL

    # --- 媒体图标 (全部换新) ---
    PLAY = FIF.MEDIA                # 替代旧版 FIF.PLAY
    PAUSE = FIF.PAUSE_BOLD          # 替代旧版 FIF.PAUSE
    STOP = FIF.STOP_WATCH           # 替代旧版 FIF.CANCEL

    # --- 文件图标 (全部换新) ---
    FOLDER = FIF.FOLDER_ADD         # 替代旧版 FIF.FOLDER
    FILE = FIF.CLOUD                # 替代旧版 FIF.DOCUMENT
    LINK = FIF.CONNECT              # 替代旧版 FIF.LINK


# ============================================================================
#  样式系统 v4.0 － Terra Cotta 暖白杂志风格
#
#  ponytail: 仅保留实际被引用的 TABLE_STYLE(apply_table_style) 与
#  HINT_LABEL_STYLE(skill_ui)。其余 QSS 常量已删——实际样式由各 UI 文件
#  内联 f-string + TerraCottaPaintFilter 事件过滤器提供。
# ============================================================================
class DesignStyles:
    """样式系统 v4.0 － Terra Cotta 暖白杂志（精简：仅保留在用常量）"""

    # 表格 － 纯白，极淡网格
    TABLE_STYLE = f"""
        QTableWidget {{
            background-color: {DesignColors.TABLE_BG};
            border: 1px solid {DesignColors.CARD_BORDER};
            border-radius: 8px;
            gridline-color: {DesignColors.TABLE_GRID};
            color: {DesignColors.TEXT_PRIMARY};
            font-size: 13px;
        }}
        QTableWidget::item {{
            padding: 8px 10px;
            border-bottom: 1px solid {DesignColors.TABLE_GRID};
        }}
        QTableWidget::item:selected {{
            background-color: {DesignColors.TABLE_SELECTED};
            color: {DesignColors.TEXT_PRIMARY};
        }}
        QTableWidget::item:hover {{
            background-color: {DesignColors.TABLE_HOVER};
        }}
        QHeaderView::section {{
            background-color: {DesignColors.TABLE_HEADER_BG};
            color: {DesignColors.TABLE_HEADER_TEXT};
            font-weight: 600;
            padding: 12px 10px;
            border: none;
            border-bottom: 1px solid {DesignColors.CARD_BORDER};
            font-size: 12px;
        }}
        QTableWidget QTableCornerButton::section {{
            background-color: {DesignColors.TABLE_HEADER_BG};
        }}
    """

    # 次级文字标签
    HINT_LABEL_STYLE = f"""
        color: {DesignColors.TEXT_TERTIARY};
        font-size: 12px;
    """


# ============================================================================
# 便捷函数
# ============================================================================

def apply_table_style(table):
    """应用统一的表格样式"""
    table.setStyleSheet(DesignStyles.TABLE_STYLE)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)


# ponytail: 原 GLOBAL_STYLE QSS 常量已删（与 TerraCottaPaintFilter 重复职责）。
# 此处保留 apply_global_style 入口供 app.py / run_ui.py 调用，运行时主题由
# TerraCottaPaintFilter 在 install_terra_cotta_filter 阶段统一覆盖。
def apply_global_style(app):
    """应用全局样式 — 设置主背景色与文字色（最小 QSS）"""
    app.setStyleSheet(f"""
        QWidget {{
            background-color: {DesignColors.BACKGROUND};
            color: {DesignColors.TEXT_PRIMARY};
            font-family: {DesignFonts.FONT_STACK};
            font-size: 13px;
        }}
    """)


# ============================================================================
#  事件过滤器 — 拦截 paintEvent，在 CardWidget 等绘制完成后覆盖暖色背景
#  原理：CardWidget 的 paintEvent 直接 QPainter 画白，QSS/Palette/ProxyStyle 都无法拦截
#  解决方案：让原组件正常画完后，再在顶层覆盖一层我们的颜色
# ============================================================================
class TerraCottaPaintFilter(QObject):
    """事件过滤器 — 拦截所有白色/浅灰背景控件的 Paint 事件，覆盖为暖色"""

    def __init__(self):
        super().__init__()
        self._bg_card = QColor(DesignColors.CARD_BG)          # #FBF9F7
        self._bg_main = QColor(DesignColors.BACKGROUND)       # #F5F0EB
        self._border = QColor(DesignColors.CARD_BORDER)       # #EAE4DD

    # 需要特殊绘制样式的控件（圆角卡片等）
    CARD_WIDGETS = {'CardWidget', 'SimpleCardWidget'}

    # 已知需要跳过的控件（内部子控件不需要处理）
    SKIP_WIDGETS = {
        'SmoothScrollDelegate', 'ScrollBarHandle', 'ScrollBarGroove',
        'FixedStepSmoothScrollEngine', 'AdaptiveSmoothScrollEngine',
        '__qt__pass_through__',  # Qt 内部代理
    }

    # 白色/浅灰背景色值（Qt 默认值）
    _WHITE_COLORS = {
        '#ffffff', '#FFFFFF', '#fff', '#FFF',
        '#f3f3f3', '#f0f0f0', '#fafafa', '#f8f8f8',
        '#fbfbfb', '#fcfcfc', '#fdfdfd',
    }

    def _is_white_bg(self, widget):
        try:
            color = widget.palette().color(QPalette.ColorRole.Window)
            hex_val = color.name().lower()
            return hex_val in self._WHITE_COLORS or \
                   hex_val.startswith('#ff') or \
                   hex_val.startswith('#f0') or \
                   hex_val.startswith('#fa') or \
                   hex_val.startswith('#fb') or \
                   hex_val.startswith('#fc') or \
                   hex_val.startswith('#fd')
        except Exception:
            return False

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Paint:
            cls_name = obj.__class__.__name__

            if cls_name in self.SKIP_WIDGETS:
                return super().eventFilter(obj, event)

            # 特殊控件：FluentTitleBar → 强制覆盖为主背景色
            if cls_name == 'FluentTitleBar':
                result = super().eventFilter(obj, event)
                painter = QPainter(obj)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(self._bg_main))
                painter.drawRect(obj.rect())
                painter.end()
                return result

            # 特殊控件：CardWidget 等需要圆角 + 边框
            if cls_name in self.CARD_WIDGETS:
                result = super().eventFilter(obj, event)
                painter = QPainter(obj)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QBrush(self._bg_card))
                painter.drawRoundedRect(obj.rect().adjusted(1, 1, -1, -1), 8, 8)
                pen = QPen(self._border, 1)
                painter.setPen(pen)
                painter.setBrush(QBrush(Qt.BrushStyle.NoBrush))
                painter.drawRoundedRect(obj.rect().adjusted(1, 1, -1, -1), 8, 8)
                painter.end()
                return result

            # 所有其他白色背景的控件 → 覆盖为主背景色
            if self._is_white_bg(obj):
                result = super().eventFilter(obj, event)
                painter = QPainter(obj)
                painter.fillRect(obj.rect(), self._bg_main)
                painter.end()
                return result

        return super().eventFilter(obj, event)


def install_terra_cotta_filter(root_widget):
    """递归安装事件过滤器到所有 QWidget 上"""
    from PySide6.QtWidgets import QWidget as _QW
    _filter = TerraCottaPaintFilter()

    def _install(w):
        if isinstance(w, _QW):
            w.installEventFilter(_filter)
            for child in w.children():
                _install(child)

    _install(root_widget)
