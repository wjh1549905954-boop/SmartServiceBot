"""
知识库管理界面
支持按类别添加知识库、店铺关联、格式模板展示
"""
from typing import Optional, List, Dict, Any
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFileDialog, QFrame, 
                            QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
                            QMessageBox, QDialog, QFormLayout, QTabWidget, QScrollArea, QSizePolicy,
                            QComboBox)
from PySide6.QtGui import QFont, QColor, QPalette
from qfluentwidgets import (CardWidget, SubtitleLabel, BodyLabel, CaptionLabel,
                           FluentIcon as FIF, PushButton, PrimaryPushButton,
                           LineEdit, ComboBox, TextEdit, InfoBar, InfoBarPosition, SearchLineEdit)
from database import db_manager
from utils.logger_loguru import get_logger
from ui.design_system import DesignIcons, DesignColors, DesignStyles, DesignSpacing, DesignFonts, apply_table_style
import os
import json


KNOWLEDGE_CATEGORIES = [
    "产品知识", "售后政策", "常见问题", "店铺介绍", "促销活动", "品牌故事",
    "女装", "男装", "鞋靴", "箱包", "内衣", "美妆护肤", "母婴",
    "食品", "家居家纺", "数码家电", "运动户外",
    "宠物用品", "宠物服饰", "宠物食品", "宠物健康",
    "其他"
]
KNOWLEDGE_FORMATS = ["text", "json", "csv", "pdf", "docx", "xlsx"]
FORMAT_FILE_EXT_MAP = {
    "txt": "text", "text": "text",
    "json": "json",
    "csv": "csv",
    "pdf": "pdf",
    "docx": "docx", "doc": "docx",
    "xlsx": "xlsx", "xls": "xlsx"
}

FORMAT_TEMPLATES = {
    "json": {
        "description": "JSON格式 - 适合结构化的问答知识",
        "template": """[
    {
        "question": "问题内容",
        "answer": "回答内容",
        "keywords": ["关键词1", "关键词2"]
    },
    {
        "question": "另一个问题",
        "answer": "另一个回答",
        "keywords": ["关键词"]
    }
]""",
        "example": "示例：产品FAQ、常见问题解答"
    },
    "csv": {
        "description": "CSV格式 - 适合批量导入问答",
        "template": """问题,回答,关键词
这个产品怎么使用？,请按照说明书步骤操作...,使用方法
保修期多久？,我们提供一年保修服务...,保修
退货流程是什么？,请联系客服申请退货...,退货""",
        "example": "示例：批量问答导入"
    },
    "text": {
        "description": "文本格式 - 适合自由格式的知识内容",
        "template": """【产品介绍】
产品名称：XXX
产品特点：...

【使用方法】
步骤1：...
步骤2：...

【注意事项】
- 注意事项1
- 注意事项2""",
        "example": "示例：产品说明书、店铺介绍"
    },
    "pdf": {
        "description": "PDF格式 - 适合官方文档、说明书",
        "template": "直接上传PDF文件即可，系统会自动解析内容",
        "example": "示例：官方产品说明书、售后政策文档"
    },
    "docx": {
        "description": "Word文档格式 - 适合编辑好的知识文档",
        "template": "直接上传.docx文件即可",
        "example": "示例：编辑好的知识文档"
    },
    "xlsx": {
        "description": "Excel格式 - 适合表格化的知识数据",
        "template": """第一列：问题/标题
第二列：回答/内容
第三列：分类/标签""",
        "example": "示例：产品参数表、规格说明"
    }
}


class AddKnowledgeDialog(QDialog):
    """添加知识库对话框"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加知识库")
        self.setModal(True)
        self.resize(600, 550)
        self.setupUI()
    
    def setupUI(self):
        """设置对话框UI"""
        layout = QFormLayout(self)
        layout.setSpacing(15)
        
        self.name_edit = LineEdit(self)
        self.name_edit.setPlaceholderText("请输入知识库名称")
        self.name_edit.setFixedSize(450, 32)
        layout.addRow("知识库名称:", self.name_edit)
        
        self.category_combo = QComboBox(self)
        for cat in KNOWLEDGE_CATEGORIES:
            self.category_combo.addItem(cat)
        self.category_combo.setFixedSize(450, 32)
        self.category_combo.setEditable(True)
        self.category_combo.lineEdit().setPlaceholderText("选择或输入新类别")
        layout.addRow("知识库类别:", self.category_combo)
        
        self.format_combo = ComboBox(self)
        for fmt in KNOWLEDGE_FORMATS:
            self.format_combo.addItem(fmt)
        self.format_combo.setFixedSize(450, 32)
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)
        layout.addRow("文件格式:", self.format_combo)
        
        self.format_desc_label = CaptionLabel("", self)
        self.format_desc_label.setWordWrap(True)
        self.format_desc_label.setMaximumWidth(450)
        layout.addRow("格式说明:", self.format_desc_label)
        
        self.content_edit = TextEdit(self)
        self.content_edit.setPlaceholderText("请输入知识库内容...\n\n支持自由格式的文本内容，系统会自动解析并导入知识库。\n\n例如：\n【问题】这个产品怎么使用？\n【回答】请按照说明书步骤操作...\n\n【问题】保修期多久？\n【回答】我们提供一年保修服务...")
        self.content_edit.setFixedSize(450, 200)
        layout.addRow("知识库内容:", self.content_edit)
        
        self.description_edit = TextEdit(self)
        self.description_edit.setPlaceholderText("知识库描述（可选）")
        self.description_edit.setFixedSize(450, 60)
        layout.addRow("描述:", self.description_edit)
        
        self._on_format_changed(0)
        
        buttons_widget = QWidget()
        buttons_layout = QHBoxLayout(buttons_widget)
        buttons_layout.setContentsMargins(0, 15, 0, 0)
        buttons_layout.addStretch()
        
        self.ok_btn = PrimaryPushButton("确定")
        self.cancel_btn = PushButton("取消")
        
        buttons_layout.addWidget(self.cancel_btn)
        buttons_layout.addWidget(self.ok_btn)
        
        layout.addRow(buttons_widget)
        
        self.ok_btn.clicked.connect(self.validateAndAccept)
        self.cancel_btn.clicked.connect(self.reject)
    
    def _on_format_changed(self, index):
        """格式选择变化时更新模板显示"""
        format_type = KNOWLEDGE_FORMATS[index]
        template_info = FORMAT_TEMPLATES.get(format_type, {})
        
        self.format_desc_label.setText(template_info.get("description", ""))
        
        template = template_info.get("template", "")
        self.content_edit.setPlaceholderText(f"请输入知识库内容...\n\n{template}")
    
    def validateAndAccept(self):
        """验证输入并接受"""
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "知识库名称不能为空！")
            return
        
        if not self.content_edit.toPlainText().strip():
            QMessageBox.warning(self, "输入错误", "知识库内容不能为空！")
            return
        
        self.accept()
    
    def getKnowledgeInfo(self) -> dict:
        """获取知识库信息"""
        return {
            "name": self.name_edit.text().strip(),
            "category": self.category_combo.currentText(),
            "format_type": self.format_combo.currentText(),
            "description": self.description_edit.toPlainText().strip(),
            "content": self.content_edit.toPlainText().strip(),
        }


class EditKnowledgeDialog(QDialog):
    """编辑知识库对话框"""
    
    def __init__(self, parent=None, kb_data=None):
        super().__init__(parent)
        self.kb_data = kb_data or {}
        self.setWindowTitle("编辑知识库")
        self.setModal(True)
        self.resize(600, 550)
        self.setupUI()
        self._load_data()
    
    def setupUI(self):
        """设置对话框UI"""
        layout = QFormLayout(self)
        layout.setSpacing(15)
        
        self.name_edit = LineEdit(self)
        self.name_edit.setPlaceholderText("请输入知识库名称")
        self.name_edit.setFixedSize(450, 32)
        layout.addRow("知识库名称:", self.name_edit)
        
        self.category_combo = QComboBox(self)
        for cat in KNOWLEDGE_CATEGORIES:
            self.category_combo.addItem(cat)
        self.category_combo.setFixedSize(450, 32)
        self.category_combo.setEditable(True)
        self.category_combo.lineEdit().setPlaceholderText("选择或输入新类别")
        layout.addRow("知识库类别:", self.category_combo)
        
        self.format_combo = ComboBox(self)
        for fmt in KNOWLEDGE_FORMATS:
            self.format_combo.addItem(fmt)
        self.format_combo.setFixedSize(450, 32)
        layout.addRow("文件格式:", self.format_combo)
        
        self.content_edit = TextEdit(self)
        self.content_edit.setPlaceholderText("请输入知识库内容...")
        self.content_edit.setFixedSize(450, 200)
        layout.addRow("知识库内容:", self.content_edit)
        
        self.description_edit = TextEdit(self)
        self.description_edit.setPlaceholderText("知识库描述（可选）")
        self.description_edit.setFixedSize(450, 60)
        layout.addRow("描述:", self.description_edit)
        
        buttons_widget = QWidget()
        buttons_layout = QHBoxLayout(buttons_widget)
        buttons_layout.setContentsMargins(0, 15, 0, 0)
        buttons_layout.addStretch()
        
        self.ok_btn = PrimaryPushButton("保存")
        self.cancel_btn = PushButton("取消")
        
        buttons_layout.addWidget(self.cancel_btn)
        buttons_layout.addWidget(self.ok_btn)
        
        layout.addRow(buttons_widget)
        
        self.ok_btn.clicked.connect(self.validateAndAccept)
        self.cancel_btn.clicked.connect(self.reject)
    
    def _load_data(self):
        """加载现有数据"""
        self.name_edit.setText(self.kb_data.get("name", ""))
        
        category = self.kb_data.get("category", "")
        idx = self.category_combo.findText(category)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)
        else:
            self.category_combo.setCurrentText(category)
        
        format_type = self.kb_data.get("format_type", "text")
        idx = self.format_combo.findText(format_type)
        if idx >= 0:
            self.format_combo.setCurrentIndex(idx)
        
        self.description_edit.setText(self.kb_data.get("description", ""))
        
        content = self.kb_data.get("content", "")
        if content:
            self.content_edit.setText(content)
    
    def validateAndAccept(self):
        """验证输入并接受"""
        if not self.name_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "知识库名称不能为空！")
            return
        self.accept()
    
    def getKnowledgeInfo(self) -> dict:
        """获取知识库信息"""
        return {
            "name": self.name_edit.text().strip(),
            "category": self.category_combo.currentText(),
            "format_type": self.format_combo.currentText(),
            "description": self.description_edit.toPlainText().strip(),
            "content": self.content_edit.toPlainText().strip(),
        }


class AssignKnowledgeDialog(QDialog):
    """店铺-知识库关联对话框"""
    
    def __init__(self, knowledge_id: int, knowledge_name: str, parent=None):
        super().__init__(parent)
        self.knowledge_id = knowledge_id
        self.knowledge_name = knowledge_name
        self.setWindowTitle(f"为知识库 '{knowledge_name}' 分配店铺")
        self.setModal(True)
        self.resize(400, 300)
        self._load_shops()
        self.setupUI()
    
    def _load_shops(self):
        """加载店铺列表"""
        try:
            channels = db_manager.get_all_channels()
            self.shops_data = []
            for channel in channels:
                channel_name = channel["channel_name"]
                shops = db_manager.get_shops_by_channel(channel_name)
                for shop in shops:
                    self.shops_data.append({
                        "shop_id": shop["shop_id"],
                        "shop_name": shop["shop_name"],
                    })
            
            self.assigned_shops = db_manager.get_knowledge_base_shops(self.knowledge_id)
        except Exception as e:
            self.shops_data = []
            self.assigned_shops = []
    
    def setupUI(self):
        """设置对话框UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        
        hint_label = CaptionLabel("勾选要使用此知识库的店铺：", self)
        layout.addWidget(hint_label)
        
        from PySide6.QtWidgets import QCheckBox, QScrollArea
        
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(200)
        
        shops_widget = QWidget()
        shops_layout = QVBoxLayout(shops_widget)
        shops_layout.setSpacing(5)
        
        self.shop_checkboxes = []
        for shop in self.shops_data:
            checkbox = QCheckBox(f"{shop['shop_name']} ({shop['shop_id']})")
            checkbox.setChecked(shop['shop_id'] in self.assigned_shops)
            checkbox.shop_id = shop['shop_id']
            self.shop_checkboxes.append(checkbox)
            shops_layout.addWidget(checkbox)
        
        shops_layout.addStretch()
        scroll.setWidget(shops_widget)
        layout.addWidget(scroll)
        
        buttons_layout = QHBoxLayout()
        buttons_layout.addStretch()
        
        self.ok_btn = PrimaryPushButton("确定")
        self.cancel_btn = PushButton("取消")
        
        buttons_layout.addWidget(self.cancel_btn)
        buttons_layout.addWidget(self.ok_btn)
        
        layout.addLayout(buttons_layout)
        
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
    
    def getSelectedShops(self) -> list:
        """获取选中的店铺列表"""
        return [cb.shop_id for cb in self.shop_checkboxes if cb.isChecked()]


class KnowledgeUI(QFrame):
    """知识库管理界面"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = get_logger("KnowledgeUI")
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.setup_ui()
        self.load_knowledge_bases()
        
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.load_knowledge_bases)
        self.refresh_timer.start(10000)
    
    def setup_ui(self):
        """初始化界面"""
        self.setObjectName("knowledgeUI")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        header_widget = self.create_header()
        main_layout.addWidget(header_widget)
        
        tabs = QTabWidget(self)
        tabs.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        
        knowledge_tab = QWidget()
        knowledge_layout = QVBoxLayout(knowledge_tab)
        knowledge_layout.setContentsMargins(0, 0, 0, 0)
        
        self.knowledge_table = QTableWidget(self)
        self.knowledge_table.setColumnCount(6)
        self.knowledge_table.setHorizontalHeaderLabels(['名称', '类别', '格式', '内容数', '创建时间', '操作'])
        self.knowledge_table.setAlternatingRowColors(True)
        self.knowledge_table.verticalHeader().setVisible(False)
        self.knowledge_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.knowledge_table.setMinimumHeight(200)
        self.knowledge_table.setMaximumHeight(400)
        self.knowledge_table.itemDoubleClicked.connect(self._on_table_double_clicked)
        
        header = self.knowledge_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.knowledge_table.setColumnWidth(1, 100)
        self.knowledge_table.setColumnWidth(2, 80)
        self.knowledge_table.setColumnWidth(3, 80)
        self.knowledge_table.setColumnWidth(4, 150)
        self.knowledge_table.setColumnWidth(5, 230)
        
        knowledge_layout.addWidget(self.knowledge_table)
        tabs.addTab(knowledge_tab, "知识库列表")
        
        template_scroll = QScrollArea(self)
        template_scroll.setWidgetResizable(True)
        template_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        template_scroll.setMinimumHeight(300)
        template_scroll.setMaximumHeight(500)
        
        template_container = QWidget()
        template_layout = QVBoxLayout(template_container)
        template_layout.setContentsMargins(10, 10, 10, 10)
        template_layout.setSpacing(10)
        
        template_hint = CaptionLabel("各格式模板示例（可复制使用）：", self)
        template_layout.addWidget(template_hint)
        
        for fmt, info in FORMAT_TEMPLATES.items():
            fmt_card = CardWidget(self)
            fmt_card.setMinimumHeight(150)
            fmt_card.setMaximumHeight(180)
            fmt_card_layout = QVBoxLayout(fmt_card)
            fmt_card_layout.setContentsMargins(15, 10, 15, 10)
            fmt_card_layout.setSpacing(5)
            
            fmt_title = BodyLabel(f"{fmt.upper()} 格式", self)
            fmt_title.setFont(QFont("Microsoft YaHei", 11, QFont.Weight.Bold))
            fmt_card_layout.addWidget(fmt_title)
            
            fmt_desc = CaptionLabel(info.get("description", ""), self)
            fmt_desc.setWordWrap(True)
            fmt_card_layout.addWidget(fmt_desc)
            
            template_text = TextEdit(self)
            template_text.setText(info.get("template", ""))
            template_text.setFixedHeight(60)
            template_text.setReadOnly(True)
            fmt_card_layout.addWidget(template_text)
            
            template_layout.addWidget(fmt_card)
        
        template_layout.addStretch()
        template_scroll.setWidget(template_container)
        tabs.addTab(template_scroll, "格式模板")
        
        main_layout.addWidget(tabs)
        
        hint_label = CaptionLabel("提示：双击行可编辑知识库 | 添加知识库后，可在操作列点击'分配店铺'为指定店铺启用该知识库", self)
        main_layout.addWidget(hint_label)
    
    def create_header(self):
        """创建头部区域"""
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(15)

        title_label = SubtitleLabel("知识库管理", self)
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")

        self.stats_label = CaptionLabel("知识库: 0 个", self)

        title_area = QWidget()
        title_layout = QVBoxLayout(title_area)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(5)
        title_layout.addWidget(title_label)
        title_layout.addWidget(self.stats_label)

        # 设置标题区域背景为透明
        title_area.setStyleSheet(f"background: transparent;")

        # ponytail: 搜索框 - 一行过滤
        self.search_edit = SearchLineEdit(self)
        self.search_edit.setPlaceholderText("搜索知识库...")
        self.search_edit.setFixedSize(200, 35)
        self.search_edit.textChanged.connect(self._filter_table)

        self.add_btn = PrimaryPushButton("添加知识库", self)
        self.add_btn.setIcon(DesignIcons.ADD)
        self.add_btn.setFixedSize(130, 35)
        self.add_btn.clicked.connect(self.on_add_knowledge)

        self.import_btn = PushButton("导入文件", self)
        self.import_btn.setIcon(DesignIcons.IMPORT)
        self.import_btn.setFixedSize(110, 35)
        self.import_btn.clicked.connect(self.on_import_file)

        self.batch_import_btn = PushButton("批量导入", self)
        self.batch_import_btn.setIcon(DesignIcons.ADD)
        self.batch_import_btn.setFixedSize(110, 35)
        self.batch_import_btn.clicked.connect(self.on_batch_import)

        self.refresh_btn = PushButton("刷新", self)
        self.refresh_btn.setIcon(DesignIcons.REFRESH)
        self.refresh_btn.setFixedSize(90, 35)
        self.refresh_btn.clicked.connect(self.load_knowledge_bases)

        header_layout.addWidget(title_area)
        header_layout.addWidget(self.search_edit)
        header_layout.addStretch()
        header_layout.addWidget(self.add_btn)
        header_layout.addWidget(self.import_btn)
        header_layout.addWidget(self.batch_import_btn)
        header_layout.addWidget(self.refresh_btn)

        return header_widget
    
    def _filter_table(self, text: str):
        """ponytail: 一行过滤 - 遍历表格行，隐藏不匹配的行"""
        for row in range(self.knowledge_table.rowCount()):
            name_item = self.knowledge_table.item(row, 0)
            cat_item = self.knowledge_table.item(row, 1)
            name = name_item.text().lower() if name_item else ""
            cat = cat_item.text().lower() if cat_item else ""
            match = text.lower() in name or text.lower() in cat
            self.knowledge_table.setRowHidden(row, not match if text else False)

    def load_knowledge_bases(self):
        """加载知识库列表"""
        try:
            kbs = db_manager.get_all_knowledge_bases()
            
            self.knowledge_table.setRowCount(0)
            
            for kb in kbs:
                row = self.knowledge_table.rowCount()
                self.knowledge_table.insertRow(row)
                self.knowledge_table.setRowHeight(row, 45)
                
                name = kb.get('name', '未知')
                name_item = QTableWidgetItem(name)
                name_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.knowledge_table.setItem(row, 0, name_item)
                
                category = kb.get('category', '')
                category_item = QTableWidgetItem(category)
                category_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.knowledge_table.setItem(row, 1, category_item)
                
                format_type = kb.get('format_type', '')
                format_item = QTableWidgetItem(format_type.upper())
                format_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.knowledge_table.setItem(row, 2, format_item)
                
                content_count = kb.get('content_count', 0)
                count_item = QTableWidgetItem(str(content_count))
                count_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.knowledge_table.setItem(row, 3, count_item)
                
                created_at = kb.get('created_at', '')
                time_item = QTableWidgetItem(created_at[:19] if created_at else '')
                time_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.knowledge_table.setItem(row, 4, time_item)
                
                kb_id = kb.get('id')
                action_widget = QWidget()
                action_layout = QHBoxLayout(action_widget)
                action_layout.setContentsMargins(5, 5, 5, 5)
                action_layout.setSpacing(5)
                
                assign_btn = PushButton("分配店铺", self)
                assign_btn.setIcon(DesignIcons.LINK)
                assign_btn.setFixedSize(110, 32)
                assign_btn.clicked.connect(lambda checked, kid=kb_id, kname=name: self.on_assign_shop(kid, kname))
                action_layout.addWidget(assign_btn)
                
                delete_btn = PushButton("删除", self)
                delete_btn.setIcon(DesignIcons.DELETE)
                delete_btn.setFixedSize(80, 32)
                delete_btn.clicked.connect(lambda checked, kid=kb_id: self.on_delete_knowledge(kid))
                action_layout.addWidget(delete_btn)
                
                action_layout.addStretch()
                self.knowledge_table.setCellWidget(row, 5, action_widget)
            
            self.stats_label.setText(f"知识库: {len(kbs)} 个")
            
        except Exception as e:
            self.logger.error(f"加载知识库列表失败: {e}")
    
    def on_add_knowledge(self):
        """添加知识库"""
        dialog = AddKnowledgeDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            kb_info = dialog.getKnowledgeInfo()
            
            success = db_manager.add_knowledge_base(
                name=kb_info["name"],
                category=kb_info["category"],
                format_type=kb_info["format_type"],
                description=kb_info["description"]
            )
            
            if success:
                content_count = self._import_content_to_vector_db(kb_info["name"], kb_info["content"])
                if content_count > 0:
                    kbs = db_manager.get_all_knowledge_bases()
                    for kb in kbs:
                        if kb.get("name") == kb_info["name"]:
                            db_manager.update_knowledge_base(kb.get("id"), content_count=content_count)
                            break
                
                self.load_knowledge_bases()
                InfoBar.success(title='添加成功', content=f'知识库 "{kb_info["name"]}" 已添加，共导入 {content_count} 条内容',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            else:
                InfoBar.error(title='添加失败', content='知识库名称可能已存在',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def _import_content_to_vector_db(self, name: str, content: str) -> int:
        """将内容导入知识库（使用关键词匹配，不需要向量嵌入）"""
        try:
            # 获取刚添加的知识库
            kbs = db_manager.get_all_knowledge_bases()
            knowledge_id = None
            for kb in kbs:
                if kb.get('name') == name:
                    knowledge_id = kb.get('id')
                    break
            
            if not knowledge_id:
                self.logger.error(f"找不到知识库记录: {name}")
                return 0
            
            # 解析内容为条目
            contents = self._parse_knowledge_content(content, knowledge_id)
            
            # 批量添加到数据库
            count = db_manager.batch_add_knowledge_contents(contents)
            
            self.logger.info(f"导入内容成功: {name}, 共{count}条")
            return count
        except Exception as e:
            self.logger.error(f"导入内容失败: {e}")
            return 0
    
    def on_import_file(self):
        """导入知识文件"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择知识文件", "", 
            "Text Files (*.txt);;JSON Files (*.json);;CSV Files (*.csv);;PDF Files (*.pdf);;Word Files (*.docx *.doc);;Excel Files (*.xlsx *.xls);;All Files (*)"
        )
        
        if file_path:
            file_ext = os.path.splitext(file_path)[1].lower().replace('.', '')
            file_name = os.path.splitext(os.path.basename(file_path))[0]
            
            self.logger.info(f"导入文件: {file_path}, 扩展名: {file_ext}")
            
            format_type = FORMAT_FILE_EXT_MAP.get(file_ext)
            if not format_type:
                InfoBar.warning(title='格式不支持', content=f'不支持的文件格式: .{file_ext}',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
                return
            
            category = self._guess_category(file_name)
            
            success = db_manager.add_knowledge_base(
                name=file_name,
                category=category,
                format_type=format_type,
                file_path=file_path
            )
            
            if success:
                content_count = self._import_to_vector_db(file_path)
                self.load_knowledge_bases()
                InfoBar.success(title='导入成功', content=f'知识库 "{file_name}" 已添加，共导入 {content_count} 条内容',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=3000, parent=self)
            else:
                InfoBar.error(title='导入失败', content='知识库可能已存在',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def on_batch_import(self):
        """批量导入知识文件"""
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "选择知识文件（可多选）", "", 
            "Knowledge Files (*.txt *.json *.csv *.pdf *.docx *.doc *.xlsx *.xls);;Text Files (*.txt);;JSON Files (*.json);;CSV Files (*.csv);;All Files (*)"
        )
        
        if not file_paths:
            return
        
        success_count = 0
        fail_count = 0
        total_contents = 0
        
        for file_path in file_paths:
            file_ext = os.path.splitext(file_path)[1].lower().replace('.', '')
            file_name = os.path.splitext(os.path.basename(file_path))[0]
            
            format_type = FORMAT_FILE_EXT_MAP.get(file_ext)
            if not format_type:
                self.logger.warning(f"跳过不支持的文件格式: {file_path}")
                fail_count += 1
                continue
            
            category = self._guess_category(file_name)
            
            success = db_manager.add_knowledge_base(
                name=file_name,
                category=category,
                format_type=format_type,
                file_path=file_path
            )
            
            if success:
                content_count = self._import_to_vector_db(file_path)
                total_contents += content_count
                success_count += 1
            else:
                self.logger.warning(f"知识库已存在，跳过: {file_name}")
                fail_count += 1
        
        self.load_knowledge_bases()
        
        if success_count > 0:
            InfoBar.success(title='批量导入完成', 
                content=f'成功导入 {success_count} 个知识库，共 {total_contents} 条内容{f"，{fail_count} 个跳过" if fail_count > 0 else ""}',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=3000, parent=self)
        else:
            InfoBar.warning(title='批量导入失败', 
                content=f'所有文件导入失败或已存在（{fail_count} 个）',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=3000, parent=self)
    
    def _guess_category(self, file_name: str) -> str:
        """根据文件名猜测知识库类别"""
        name_lower = file_name.lower()
        
        if any(kw in name_lower for kw in ['产品', '商品', 'goods', 'product']):
            return "产品知识"
        elif any(kw in name_lower for kw in ['售后', '退货', '保修', 'refund', 'warranty']):
            return "售后政策"
        elif any(kw in name_lower for kw in ['faq', '问题', 'qa', '问答']):
            return "常见问题"
        elif any(kw in name_lower for kw in ['店铺', 'shop', 'store', '介绍']):
            return "店铺介绍"
        elif any(kw in name_lower for kw in ['促销', '活动', 'sale', 'promo']):
            return "促销活动"
        elif any(kw in name_lower for kw in ['品牌', 'brand', '故事']):
            return "品牌故事"
        elif any(kw in name_lower for kw in ['女装', '女衣', 'women']):
            return "女装"
        elif any(kw in name_lower for kw in ['男装', '男衣', 'men']):
            return "男装"
        elif any(kw in name_lower for kw in ['鞋', '靴', 'shoe', 'footwear']):
            return "鞋靴"
        elif any(kw in name_lower for kw in ['箱包', '包', 'bag', 'luggage']):
            return "箱包"
        elif any(kw in name_lower for kw in ['内衣', 'underwear', 'lingerie']):
            return "内衣"
        elif any(kw in name_lower for kw in ['美妆', '护肤', '化妆', 'beauty', 'skincare', 'cosmetics']):
            return "美妆护肤"
        elif any(kw in name_lower for kw in ['母婴', '婴儿', 'baby', 'maternity']):
            return "母婴"
        elif any(kw in name_lower for kw in ['食品', '零食', 'food', 'snack']):
            return "食品"
        elif any(kw in name_lower for kw in ['家居', '家纺', 'home', 'textile']):
            return "家居家纺"
        elif any(kw in name_lower for kw in ['数码', '家电', 'digital', 'electronics', 'appliance']):
            return "数码家电"
        elif any(kw in name_lower for kw in ['运动', '户外', 'sport', 'outdoor', 'fitness']):
            return "运动户外"
        elif any(kw in name_lower for kw in ['宠物食品', '猫粮', '狗粮', 'pet food']):
            return "宠物食品"
        elif any(kw in name_lower for kw in ['宠物服饰', '宠物衣服', 'pet cloth']):
            return "宠物服饰"
        elif any(kw in name_lower for kw in ['宠物健康', '宠物医疗', 'pet health']):
            return "宠物健康"
        elif any(kw in name_lower for kw in ['宠物', 'pet', '猫', '狗']):
            return "宠物用品"
        else:
            return "其他"
    
    def _import_to_vector_db(self, file_path: str) -> int:
        """导入文件到知识库（使用关键词匹配，不需要向量嵌入）"""
        try:
            # 获取刚添加的知识库
            kbs = db_manager.get_all_knowledge_bases()
            knowledge_id = None
            for kb in kbs:
                if kb.get('file_path') == file_path:
                    knowledge_id = kb.get('id')
                    break
            
            if not knowledge_id:
                self.logger.error(f"找不到知识库记录: {file_path}")
                return 0
            
            # 读取文件内容
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 解析内容为条目
            contents = self._parse_knowledge_content(content, knowledge_id)
            
            # 批量添加到数据库
            count = db_manager.batch_add_knowledge_contents(contents)
            
            # 更新内容数量
            if count > 0:
                db_manager.update_knowledge_base(knowledge_id, content_count=count)
            
            self.logger.info(f"导入知识库成功: {file_path}, 共{count}条内容")
            return count
        except Exception as e:
            self.logger.error(f"导入知识库失败: {e}")
            return 0
    
    def _parse_knowledge_content(self, content: str, knowledge_id: int) -> List[Dict[str, Any]]:
        """解析知识库内容为条目列表"""
        results = []
        
        # 按段落分割
        sections = content.split('【')
        
        for section in sections:
            if not section.strip():
                continue
            
            # 提取标题
            title_end = section.find('】')
            if title_end > 0:
                title = section[:title_end].strip()
                body = section[title_end+1:].strip()
                
                # 提取关键词（从标题和内容中）
                keywords = self._extract_keywords(title, body)
                
                results.append({
                    'knowledge_id': knowledge_id,
                    'title': title,
                    'content': body[:2000] if len(body) > 2000 else body,  # 限制长度
                    'keywords': keywords,
                    'category': None,
                    'source': 'file_import'
                })
        
        # 如果没有按【】分割的格式，按段落分割
        if not results:
            paragraphs = content.split('\n\n')
            for i, para in enumerate(paragraphs):
                if para.strip() and len(para.strip()) > 20:
                    # 提取关键词
                    keywords = self._extract_keywords(None, para)
                    
                    results.append({
                        'knowledge_id': knowledge_id,
                        'title': f'内容条目{i+1}',
                        'content': para.strip()[:2000],
                        'keywords': keywords,
                        'category': None,
                        'source': 'file_import'
                    })
        
        return results
    
    def _extract_keywords(self, title: str, content: str) -> str:
        """从内容中提取关键词"""
        keywords = []
        
        if title:
            for word in title.replace('/', ' ').replace('、', ' ').split():
                if len(word) > 1:
                    keywords.append(word)
        
        all_keywords = [
            '尺码', '面料', '洗涤', '搭配', '款式', '颜色', 
            '价格', '质量', '退货', '发货', '保修', '使用',
            '纯棉', '真丝', '羊毛', '涤纶', '雪纺', '蕾丝',
            '连衣裙', '衬衫', '裤子', '外套', '针织衫',
            'S码', 'M码', 'L码', 'XL码', 'XXL码',
            '缩水', '起球', '褪色', '透气', '异味', '变形',
            '机洗', '手洗', '干洗', '晾晒', '熨烫', '收纳',
            '梨形', '苹果形', '沙漏', 'H形', '倒三角',
            'A字裙', '阔腿裤', '直筒裤', '风衣', '西装',
            '棉涤', '亚麻', '灯芯绒', '羊绒', '尼龙', '莱卡',
            '春夏', '秋冬', '夏季', '冬季', '春秋',
            '显瘦', '修身', '宽松', '高腰', '中腰', '低腰',
            '胸围', '腰围', '臀围', '身高', '体重',
            '国标码', '欧码', '美码', '国际码',
            '去污', '油渍', '血渍', '果汁渍', '牛仔裤',
            '羽绒服', '毛衣', 'T恤', '半身裙', '包臀裙',
        ]
        
        content_lower = (content or '').lower()
        title_lower = (title or '').lower()
        for kw in all_keywords:
            if kw.lower() in content_lower or kw.lower() in title_lower:
                if kw not in keywords:
                    keywords.append(kw)
        
        return ','.join(keywords[:15]) if keywords else ''
    
    def on_assign_shop(self, knowledge_id: int, knowledge_name: str):
        """分配店铺"""
        dialog = AssignKnowledgeDialog(knowledge_id, knowledge_name, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            selected_shops = dialog.getSelectedShops()
            
            current_shops = db_manager.get_knowledge_base_shops(knowledge_id)
            
            for shop_id in selected_shops:
                if shop_id not in current_shops:
                    db_manager.assign_knowledge_to_shop(shop_id, knowledge_id)
            
            for shop_id in current_shops:
                if shop_id not in selected_shops:
                    db_manager.remove_knowledge_from_shop(shop_id, knowledge_id)
            
            InfoBar.success(title='分配成功', content=f'已为 {len(selected_shops)} 个店铺分配知识库',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def on_delete_knowledge(self, knowledge_id: int):
        """删除知识库"""
        reply = QMessageBox.question(
            self, "确认删除", 
            "确定要删除该知识库吗？\n删除后关联的店铺将无法使用此知识库。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            success = db_manager.delete_knowledge_base(knowledge_id)
            if success:
                self.load_knowledge_bases()
                InfoBar.success(title='删除成功', content='知识库已删除',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            else:
                InfoBar.error(title='删除失败', content='无法删除',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def _on_table_double_clicked(self, item):
        """双击表格行编辑知识库"""
        row = item.row()
        kbs = db_manager.get_all_knowledge_bases()
        if row < len(kbs):
            kb = kbs[row]
            self.on_edit_knowledge(kb)
    
    def on_edit_knowledge(self, kb_data: dict):
        """编辑知识库"""
        kb_id = kb_data.get("id")
        
        contents = db_manager.get_knowledge_contents_by_knowledge_id(kb_id) or []
        kb_content = "\n\n".join([c.get("content", "") for c in contents if c.get("content")])
        
        edit_data = {
            "id": kb_id,
            "name": kb_data.get("name", ""),
            "category": kb_data.get("category", ""),
            "format_type": kb_data.get("format_type", "text"),
            "description": kb_data.get("description", ""),
            "content": kb_content,
        }
        
        dialog = EditKnowledgeDialog(self, edit_data)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            kb_info = dialog.getKnowledgeInfo()
            
            content = kb_info.get("content", "")
            format_type = kb_info.get("format_type", "text")
            
            format_valid = True
            if format_type == "json" and content:
                try:
                    json.loads(content)
                except:
                    format_valid = False
            elif format_type == "csv" and content:
                if "," not in content and "\t" not in content:
                    format_valid = False
            
            if not format_valid:
                reply = QMessageBox.question(self, '格式不匹配',
                    f'内容格式与选择的 "{format_type}" 格式不匹配，是否继续保存？',
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)
                if reply == QMessageBox.StandardButton.No:
                    return
            
            success = db_manager.update_knowledge_base(
                kb_id=kb_id,
                name=kb_info["name"],
                category=kb_info["category"],
                format_type=kb_info["format_type"],
                description=kb_info["description"]
            )
            
            if success:
                if kb_info["content"]:
                    self._import_content_to_vector_db(kb_info["name"], kb_info["content"])
                
                self.load_knowledge_bases()
                InfoBar.success(title='更新成功', content=f'知识库 "{kb_info["name"]}" 已更新',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            else:
                InfoBar.error(title='更新失败', content='无法更新知识库',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def showEvent(self, event):
        """显示时刷新数据"""
        super().showEvent(event)
        self.load_knowledge_bases()
    
    def hideEvent(self, event):
        """隐藏时停止刷新"""
        super().hideEvent(event)
        self.refresh_timer.stop()
    
    def show(self):
        """显示时启动刷新"""
        super().show()
        if not self.refresh_timer.isActive():
            self.refresh_timer.start(10000)