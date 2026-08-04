"""
技能管理界面

技能 vs 风格：
- 风格(Style): 店铺说话的方式 → 语气、字数、表情、称呼、回复速度
- 技能(Skill): 店铺回答的专业能力 → 商品知识、售后流程、FAQ、品类专业话术
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, 
                            QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox,
                            QSplitter, QFrame, QAbstractItemView, QScrollArea, QComboBox)
from PySide6.QtGui import QFont, QColor, QPalette
from qfluentwidgets import (CardWidget, SubtitleLabel, BodyLabel, CaptionLabel,
                           FluentIcon as FIF, PushButton, PrimaryPushButton,
                           InfoBar, InfoBarPosition, LineEdit, ComboBox, 
                           ScrollArea, TextEdit, StrongBodyLabel, MessageBoxBase,
                           SwitchButton, SpinBox)
from utils.logger_loguru import get_logger
from database.db_manager import db_manager
from config import get_config, set_config, save_config
from ui.design_system import DesignIcons, DesignColors, DesignStyles, DesignSpacing, DesignFonts, apply_table_style
import json
import os
import uuid
from datetime import datetime


class SkillEditDialog(MessageBoxBase):
    """技能编辑对话框"""
    
    def __init__(self, parent=None, skill_data=None, readonly=False):
        super().__init__(parent)
        self.skill_data = skill_data or {}
        self._readonly = readonly
        self._setup_ui()
    
    def _setup_ui(self):
        self.titleLabel = SubtitleLabel('编辑技能' if not self._readonly else '查看技能', self)
        self.viewLayout.addWidget(self.titleLabel)
        
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setMinimumHeight(400)
        scroll.setMaximumHeight(500)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(16)
        layout.setContentsMargins(8, 8, 8, 8)
        
        layout.addWidget(BodyLabel("技能名称:", self))
        self.name_edit = LineEdit(self)
        self.name_edit.setPlaceholderText("如：美妆专业知识、女装尺码咨询")
        self.name_edit.setText(self.skill_data.get("name", ""))
        if self._readonly:
            self.name_edit.setReadOnly(True)
        layout.addWidget(self.name_edit)
        
        separator1 = QFrame(self)
        separator1.setFrameShape(QFrame.Shape.HLine)
        separator1.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator1)
        
        layout.addWidget(BodyLabel("适用品类:", self))
        self.category_combo = QComboBox(self)
        self.category_combo.addItems([
            "通用", "女装", "男装", "鞋靴", "箱包", "内衣", "美妆", "数码", 
            "食品", "家居", "母婴", "运动", "图书", "宠物用品", "宠物服饰",
            "宠物食品", "宠物健康", "珠宝饰品", "汽车用品", "办公文具"
        ])
        self.category_combo.setEditable(True)
        self.category_combo.lineEdit().setPlaceholderText("选择或输入新品类")
        cat = self.skill_data.get("category", "通用")
        idx = self.category_combo.findText(cat)
        if idx >= 0:
            self.category_combo.setCurrentIndex(idx)
        else:
            self.category_combo.setCurrentText(cat)
        if self._readonly:
            self.category_combo.setEnabled(False)
        layout.addWidget(self.category_combo)
        
        separator2 = QFrame(self)
        separator2.setFrameShape(QFrame.Shape.HLine)
        separator2.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator2)
        
        layout.addWidget(BodyLabel("技能描述:", self))
        self.desc_edit = LineEdit(self)
        self.desc_edit.setPlaceholderText("简短描述该技能的用途")
        self.desc_edit.setText(self.skill_data.get("description", ""))
        if self._readonly:
            self.desc_edit.setReadOnly(True)
        layout.addWidget(self.desc_edit)
        
        separator3 = QFrame(self)
        separator3.setFrameShape(QFrame.Shape.HLine)
        separator3.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator3)
        
        layout.addWidget(BodyLabel("商品专业知识:", self))
        self.product_knowledge_edit = TextEdit(self)
        self.product_knowledge_edit.setPlaceholderText("输入该品类商品的专业知识")
        self.product_knowledge_edit.setPlainText(self.skill_data.get("product_knowledge", ""))
        self.product_knowledge_edit.setMinimumHeight(120)
        if self._readonly:
            self.product_knowledge_edit.setReadOnly(True)
        layout.addWidget(self.product_knowledge_edit)
        
        separator4 = QFrame(self)
        separator4.setFrameShape(QFrame.Shape.HLine)
        separator4.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator4)
        
        layout.addWidget(BodyLabel("售后处理流程:", self))
        self.after_sales_edit = TextEdit(self)
        self.after_sales_edit.setPlaceholderText("输入售后处理流程")
        self.after_sales_edit.setPlainText(self.skill_data.get("after_sales_process", ""))
        self.after_sales_edit.setMinimumHeight(100)
        if self._readonly:
            self.after_sales_edit.setReadOnly(True)
        layout.addWidget(self.after_sales_edit)
        
        separator5 = QFrame(self)
        separator5.setFrameShape(QFrame.Shape.HLine)
        separator5.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator5)
        
        layout.addWidget(BodyLabel("常见FAQ（问题|回答）:", self))
        self.faq_edit = TextEdit(self)
        self.faq_edit.setPlaceholderText("掉色吗|首次清洗有轻微浮色属正常现象")
        self.faq_edit.setPlainText(self.skill_data.get("faq", ""))
        self.faq_edit.setMinimumHeight(100)
        if self._readonly:
            self.faq_edit.setReadOnly(True)
        layout.addWidget(self.faq_edit)
        
        separator6 = QFrame(self)
        separator6.setFrameShape(QFrame.Shape.HLine)
        separator6.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(separator6)
        
        layout.addWidget(BodyLabel("禁止行为:", self))
        self.forbidden_edit = TextEdit(self)
        self.forbidden_edit.setPlaceholderText("AI绝对不会做的事")
        self.forbidden_edit.setPlainText(self.skill_data.get("forbidden_actions", ""))
        self.forbidden_edit.setMinimumHeight(80)
        if self._readonly:
            self.forbidden_edit.setReadOnly(True)
        layout.addWidget(self.forbidden_edit)
        
        layout.addStretch()
        scroll.setWidget(content)
        self.viewLayout.addWidget(scroll)
        
        self.yesButton.setText('保存' if not self._readonly else '关闭')
        self.cancelButton.setVisible(not self._readonly)
        self.widget.setMinimumWidth(500)
        self.widget.setMinimumHeight(550)
        self.widget.setMaximumHeight(700)
    
    def get_skill_data(self) -> dict:
        return {
            "name": self.name_edit.text().strip(),
            "category": self.category_combo.currentText(),
            "description": self.desc_edit.text().strip(),
            "product_knowledge": self.product_knowledge_edit.toPlainText().strip(),
            "after_sales_process": self.after_sales_edit.toPlainText().strip(),
            "faq": self.faq_edit.toPlainText().strip(),
            "forbidden_actions": self.forbidden_edit.toPlainText().strip(),
        }


class SkillManagerWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = get_logger("SkillManagerWidget")
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.skills_data = []
        self.shops_data = []
        self._data_loaded = False
        self.setup_ui()

    def setup_ui(self):
        self.setObjectName("skillManagerUI")
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(12)
        
        # 主标题区域
        title_layout = QHBoxLayout()
        title_label = SubtitleLabel("技能管理", self)
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        main_layout.addLayout(title_layout)
        
        scroll = ScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(12)
        
        concept_card = CardWidget(self)
        concept_layout = QHBoxLayout(concept_card)
        concept_layout.setContentsMargins(20, 12, 20, 12)
        concept_layout.addWidget(BodyLabel("💡 风格 = 怎么说（语气/字数/表情）", self))
        concept_layout.addWidget(BodyLabel("  |  ", self))
        concept_layout.addWidget(BodyLabel("🎯 技能 = 说什么（商品知识/售后/FAQ）", self))
        concept_layout.addStretch()
        content_layout.addWidget(concept_card)
        
        skills_card = CardWidget(self)
        skills_layout = QVBoxLayout(skills_card)
        skills_layout.setContentsMargins(20, 15, 20, 15)
        skills_layout.setSpacing(10)
        
        skills_title_row = QHBoxLayout()
        skills_title = SubtitleLabel("技能列表", self)
        skills_title_row.addWidget(skills_title)
        skills_title_row.addStretch()
        
        self.add_skill_btn = PrimaryPushButton("新建技能", self)
        self.add_skill_btn.setIcon(DesignIcons.ADD)
        self.add_skill_btn.clicked.connect(self.add_skill)
        skills_title_row.addWidget(self.add_skill_btn)
        
        self.batch_add_btn = PushButton("批量导入", self)
        self.batch_add_btn.setIcon(DesignIcons.IMPORT)
        self.batch_add_btn.clicked.connect(self.batch_add_skills)
        skills_title_row.addWidget(self.batch_add_btn)
        
        self.refresh_btn = PushButton("刷新", self)
        self.refresh_btn.setIcon(DesignIcons.REFRESH)
        self.refresh_btn.clicked.connect(self.load_skills)
        skills_title_row.addWidget(self.refresh_btn)
        
        hint_label = CaptionLabel("💡 双击行可编辑技能", self)
        hint_label.setStyleSheet(DesignStyles.HINT_LABEL_STYLE)
        skills_title_row.addWidget(hint_label)
        
        skills_layout.addLayout(skills_title_row)
        
        batch_row = QHBoxLayout()
        batch_row.addWidget(BodyLabel("批量操作:", self))
        
        self.select_all_btn = PushButton("全选", self)
        self.select_all_btn.setFixedSize(60, 28)
        self.select_all_btn.clicked.connect(self.toggle_select_all)
        batch_row.addWidget(self.select_all_btn)
        
        self.batch_copy_btn = PushButton("复制", self)
        self.batch_copy_btn.setIcon(DesignIcons.COPY)
        self.batch_copy_btn.clicked.connect(self.batch_copy_skills)
        batch_row.addWidget(self.batch_copy_btn)
        
        self.batch_delete_btn = PushButton("删除", self)
        self.batch_delete_btn.setIcon(DesignIcons.DELETE)
        self.batch_delete_btn.clicked.connect(self.batch_delete_skills)
        batch_row.addWidget(self.batch_delete_btn)
        
        self.batch_export_btn = PushButton("导出", self)
        self.batch_export_btn.setIcon(DesignIcons.EXPORT)
        self.batch_export_btn.clicked.connect(self.batch_export_skills)
        batch_row.addWidget(self.batch_export_btn)
        
        batch_row.addStretch()
        skills_layout.addLayout(batch_row)
        
        self.skills_table = QTableWidget(self)
        self.skills_table.setColumnCount(6)
        self.skills_table.setHorizontalHeaderLabels(['勾选', '技能名称', '品类', '描述', '来源', '操作'])
        self.skills_table.setAlternatingRowColors(True)
        self.skills_table.verticalHeader().setVisible(False)
        self.skills_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.skills_table.setMinimumHeight(200)
        self.skills_table.itemDoubleClicked.connect(self._on_table_double_clicked)
        
        header = self.skills_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.skills_table.setColumnWidth(0, 50)
        self.skills_table.setColumnWidth(2, 80)
        self.skills_table.setColumnWidth(4, 60)
        self.skills_table.setColumnWidth(5, 180)
        
        skills_layout.addWidget(self.skills_table)
        
        btn_row = QHBoxLayout()
        self.export_btn = PushButton("导出技能", self)
        self.export_btn.setIcon(DesignIcons.EXPORT)
        self.export_btn.clicked.connect(self.export_skills)
        btn_row.addWidget(self.export_btn)
        
        self.import_btn = PushButton("导入技能", self)
        self.import_btn.setIcon(DesignIcons.IMPORT)
        self.import_btn.clicked.connect(self.import_skills)
        btn_row.addWidget(self.import_btn)
        btn_row.addStretch()
        skills_layout.addLayout(btn_row)
        
        content_layout.addWidget(skills_card)
        
        assign_card = CardWidget(self)
        assign_layout = QVBoxLayout(assign_card)
        assign_layout.setContentsMargins(20, 15, 20, 15)
        assign_layout.setSpacing(10)
        
        assign_title = SubtitleLabel("店铺技能分配", self)
        assign_layout.addWidget(assign_title)
        
        assign_hint = CaptionLabel("为店铺分配技能，AI回复时同时使用风格和技能", self)
        assign_layout.addWidget(assign_hint)
        
        self.assign_table = QTableWidget(self)
        self.assign_table.setColumnCount(4)
        self.assign_table.setHorizontalHeaderLabels(['店铺', '当前技能', '分配技能', '操作'])
        self.assign_table.setAlternatingRowColors(True)
        self.assign_table.verticalHeader().setVisible(False)
        self.assign_table.setMinimumHeight(120)
        
        assign_header = self.assign_table.horizontalHeader()
        assign_header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        assign_header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        assign_header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        assign_header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.assign_table.setColumnWidth(3, 80)
        
        assign_layout.addWidget(self.assign_table)
        content_layout.addWidget(assign_card)
        
        content_layout.addStretch()
        scroll.setWidget(content)
        main_layout.addWidget(scroll)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._data_loaded:
            self._data_loaded = True
            QTimer.singleShot(50, self._load_all_data)
    
    def _load_all_data(self):
        try:
            self.load_skills()
            self.load_shops()
        except Exception as e:
            self.logger.error(f"加载数据失败: {e}")

    def load_skills(self):
        try:
            self.skills_data = []
            
            defaults_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'skills', 'defaults')
            if os.path.exists(defaults_dir):
                for filename in os.listdir(defaults_dir):
                    if filename.endswith('.json'):
                        filepath = os.path.join(defaults_dir, filename)
                        try:
                            with open(filepath, 'r', encoding='utf-8') as f:
                                skill = json.load(f)
                                skill['_source'] = 'default'
                                skill['_file'] = filepath
                                
                                skill['category'] = self._extract_category_from_name(skill.get('name', '通用'))
                                
                                knowledge_base = skill.get('knowledgeBase', {})
                                faqs = knowledge_base.get('faqs', [])
                                faq_text = '\n'.join([f"{f.get('q', '')}|{f.get('a', '')}" for f in faqs])
                                
                                forbidden_actions = skill.get('forbiddenActions', [])
                                forbidden_text = '\n'.join(forbidden_actions) if isinstance(forbidden_actions, list) else str(forbidden_actions)
                                
                                skill['product_knowledge'] = skill.get('basePrompt', '')
                                skill['after_sales_process'] = f"发货政策: {knowledge_base.get('shippingPolicy', '')}\n退换政策: {knowledge_base.get('returnPolicy', '')}"
                                skill['faq'] = faq_text
                                skill['forbidden_actions'] = forbidden_text
                                
                                self.skills_data.append(skill)
                        except Exception as e:
                            self.logger.error(f"加载默认技能失败 {filename}: {e}")
            
            custom_skills = get_config("custom_skills", {})
            if not isinstance(custom_skills, dict):
                custom_skills = {}
            for skill_id, skill in custom_skills.items():
                if isinstance(skill, dict):
                    skill['_source'] = 'custom'
                    skill['_id'] = skill_id
                    self.skills_data.append(skill)
            
            self.refresh_skills_table()
            self.logger.info(f"已加载 {len(self.skills_data)} 个技能")
        except Exception as e:
            self.logger.error(f"加载技能失败: {e}")
    
    def _extract_category_from_name(self, name: str) -> str:
        """从技能名称中提取品类"""
        category_map = {
            '美妆': '美妆',
            '服饰': '服装',
            '数码': '数码',
            '食品': '食品',
            '家居': '家居',
        }
        for key, value in category_map.items():
            if key in name:
                return value
        return '通用'

    def load_shops(self):
        try:
            self.shops_data = []
            channels = db_manager.get_all_channels()
            for channel in channels:
                channel_name = channel["channel_name"]
                shops = db_manager.get_shops_by_channel(channel_name)
                for shop in shops:
                    self.shops_data.append({
                        "channel_name": channel_name,
                        "shop_id": shop["shop_id"],
                        "shop_name": shop["shop_name"],
                    })
            self.refresh_assign_table()
        except Exception as e:
            self.logger.error(f"加载店铺失败: {e}")

    def refresh_skills_table(self):
        self.skills_table.setUpdatesEnabled(False)
        self.skills_table.setRowCount(0)
        
        for skill in self.skills_data:
            row = self.skills_table.rowCount()
            self.skills_table.insertRow(row)
            self.skills_table.setRowHeight(row, 36)
            
            check_item = QTableWidgetItem()
            check_item.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            check_item.setCheckState(Qt.CheckState.Unchecked)
            self.skills_table.setItem(row, 0, check_item)
            
            name = skill.get("name", skill.get("familyId", "未命名"))
            if skill.get("_source") == "default":
                name = f"[默认] {name}"
            name_item = QTableWidgetItem(name)
            name_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.skills_table.setItem(row, 1, name_item)
            
            category = skill.get("category", "通用")
            cat_item = QTableWidgetItem(category)
            cat_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.skills_table.setItem(row, 2, cat_item)
            
            desc = skill.get("description", "")
            desc_item = QTableWidgetItem(desc[:30] + "..." if len(desc) > 30 else desc)
            desc_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.skills_table.setItem(row, 3, desc_item)
            
            source = "默认" if skill.get("_source") == "default" else "自定义"
            source_item = QTableWidgetItem(source)
            source_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.skills_table.setItem(row, 4, source_item)
            
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(2, 2, 2, 2)
            action_layout.setSpacing(2)
            
            if skill.get("_source") == "default":
                copy_btn = PushButton("复制")
                copy_btn.setFixedSize(55, 24)
                copy_btn.clicked.connect(lambda checked, r=row: self.copy_and_edit_skill(r))
                action_layout.addWidget(copy_btn)
                
                export_btn = PushButton("导出")
                export_btn.setFixedSize(55, 24)
                export_btn.clicked.connect(lambda checked, r=row: self.export_single_skill(r))
                action_layout.addWidget(export_btn)
            else:
                copy_btn = PushButton("复制")
                copy_btn.setFixedSize(55, 24)
                copy_btn.clicked.connect(lambda checked, r=row: self.copy_and_edit_skill(r))
                action_layout.addWidget(copy_btn)
                
                del_btn = PushButton("删除")
                del_btn.setFixedSize(55, 24)
                del_btn.clicked.connect(lambda checked, r=row: self.delete_skill(r))
                action_layout.addWidget(del_btn)
                
                export_btn = PushButton("导出")
                export_btn.setFixedSize(55, 24)
                export_btn.clicked.connect(lambda checked, r=row: self.export_single_skill(r))
                action_layout.addWidget(export_btn)
            
            action_layout.addStretch()
            self.skills_table.setCellWidget(row, 5, action_widget)
        
        self.skills_table.setUpdatesEnabled(True)

    def refresh_assign_table(self):
        self.assign_table.setRowCount(0)
        
        shop_skills = get_config("shop_skills", {})
        if not isinstance(shop_skills, dict):
            shop_skills = {}
        
        for shop in self.shops_data:
            row = self.assign_table.rowCount()
            self.assign_table.insertRow(row)
            self.assign_table.setRowHeight(row, 40)
            
            name_item = QTableWidgetItem(shop["shop_name"])
            name_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.assign_table.setItem(row, 0, name_item)
            
            shop_key = f"{shop['channel_name']}_{shop['shop_id']}"
            current_skill_name = shop_skills.get(shop_key, "默认技能")
            current_item = QTableWidgetItem(current_skill_name)
            current_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.assign_table.setItem(row, 1, current_item)
            
            skill_combo = ComboBox(self)
            skill_combo.addItem("默认技能")
            for skill in self.skills_data:
                skill_name = skill.get("name", "未命名")
                skill_combo.addItem(skill_name)
            
            current_idx = skill_combo.findText(current_skill_name)
            if current_idx >= 0:
                skill_combo.setCurrentIndex(current_idx)
            
            self.assign_table.setCellWidget(row, 2, skill_combo)
            
            apply_btn = PrimaryPushButton("应用")
            apply_btn.setFixedSize(60, 26)
            apply_btn.clicked.connect(lambda checked, sk=shop_key, cb=skill_combo: self.apply_skill_to_shop(sk, cb))
            
            btn_widget = QWidget()
            btn_layout = QHBoxLayout(btn_widget)
            btn_layout.setContentsMargins(5, 2, 5, 2)
            btn_layout.addWidget(apply_btn)
            self.assign_table.setCellWidget(row, 3, btn_widget)

    def _on_table_double_clicked(self, item):
        row = item.row()
        if row < len(self.skills_data):
            skill = self.skills_data[row]
            if skill.get("_source") == "custom":
                self.edit_skill(row)
            else:
                self.view_skill(row)

    def add_skill(self):
        dialog = SkillEditDialog(self)
        if dialog.exec() == SkillEditDialog.DialogCode.Accepted:
            data = dialog.get_skill_data()
            if not data["name"]:
                InfoBar.warning(title='请输入名称', content='技能名称不能为空',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
                return
            
            skill_id = str(uuid.uuid4())[:8]
            custom_skills = get_config("custom_skills", {})
            if not isinstance(custom_skills, dict):
                custom_skills = {}
            
            custom_skills[skill_id] = {
                "id": skill_id,
                "name": data["name"],
                "category": data["category"],
                "description": data["description"],
                "product_knowledge": data["product_knowledge"],
                "after_sales_process": data["after_sales_process"],
                "faq": data["faq"],
                "forbidden_actions": data["forbidden_actions"],
                "createdAt": datetime.now().isoformat(),
            }
            
            set_config("custom_skills", custom_skills, save=True)
            self.load_skills()
            
            InfoBar.success(title='创建成功', content=f'技能 "{data["name"]}" 已创建',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)

    def batch_add_skills(self):
        """批量导入技能文件"""
        files, _ = QFileDialog.getOpenFileNames(
            self, "选择技能文件", 
            os.path.join(os.getcwd(), "knowledge"),
            "技能文件 (*.txt *.json);;文本文件 (*.txt);;JSON文件 (*.json);;所有文件 (*)"
        )
        if not files:
            return
        
        custom_skills = get_config("custom_skills", {})
        if not isinstance(custom_skills, dict):
            custom_skills = {}
        
        added_count = 0
        failed_files = []
        
        for file_path in files:
            try:
                filename = os.path.basename(file_path)
                
                if filename.endswith('.json'):
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    
                    if 'skill' in data:
                        skills_list = [data['skill']]
                    elif 'skills' in data:
                        skills_list = data['skills']
                    else:
                        skills_list = [data]
                    
                    for skill_data in skills_list:
                        skill_id = str(uuid.uuid4())[:8]
                        custom_skills[skill_id] = {
                            "id": skill_id,
                            "name": skill_data.get("name", "导入技能"),
                            "category": skill_data.get("category", "通用"),
                            "description": skill_data.get("description", f"从文件 {filename} 导入"),
                            "product_knowledge": skill_data.get("product_knowledge", ""),
                            "after_sales_process": skill_data.get("after_sales_process", ""),
                            "faq": skill_data.get("faq", ""),
                            "forbidden_actions": skill_data.get("forbidden_actions", ""),
                            "createdAt": datetime.now().isoformat(),
                            "source_file": file_path,
                        }
                        added_count += 1
                else:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    name_part = filename.replace('.txt', '').replace('.json', '')
                    if name_part.startswith('电商类目_'):
                        category = name_part.replace('电商类目_', '')
                    else:
                        category = name_part
                    
                    first_line = content.split('\n')[0].strip()
                    if first_line.startswith('【') and first_line.endswith('】'):
                        skill_name = first_line[1:-1]
                    else:
                        skill_name = f"{category}专业知识"
                    
                    skill_id = str(uuid.uuid4())[:8]
                    custom_skills[skill_id] = {
                        "id": skill_id,
                        "name": skill_name,
                        "category": category,
                        "description": f"从文件 {filename} 导入",
                        "product_knowledge": content,
                        "after_sales_process": "",
                        "faq": "",
                        "forbidden_actions": "",
                        "createdAt": datetime.now().isoformat(),
                        "source_file": file_path,
                    }
                    added_count += 1
            except Exception as e:
                failed_files.append(os.path.basename(file_path))
        
        set_config("custom_skills", custom_skills, save=True)
        self.load_skills()
        
        if added_count > 0:
            msg = f'已导入 {added_count} 个技能'
            if failed_files:
                msg += f'，{len(failed_files)} 个文件失败'
            InfoBar.success(title='导入完成', content=msg,
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=3000, parent=self)
        else:
            InfoBar.error(title='导入失败', content='未能导入任何技能文件',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=3000, parent=self)

    def edit_skill(self, row):
        if row >= len(self.skills_data):
            return
        skill = self.skills_data[row]
        
        dialog = SkillEditDialog(self, skill)
        if dialog.exec() == SkillEditDialog.DialogCode.Accepted:
            data = dialog.get_skill_data()
            if not data["name"]:
                InfoBar.warning(title='请输入名称', content='技能名称不能为空',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
                return
            
            skill_id = skill.get("_id", "")
            custom_skills = get_config("custom_skills", {})
            if not isinstance(custom_skills, dict):
                custom_skills = {}
            
            if not skill_id:
                skill_id = str(uuid.uuid4())[:8]
            
            custom_skills[skill_id] = {
                "id": skill_id,
                "name": data["name"],
                "category": data["category"],
                "description": data["description"],
                "product_knowledge": data["product_knowledge"],
                "after_sales_process": data["after_sales_process"],
                "faq": data["faq"],
                "forbidden_actions": data["forbidden_actions"],
                "updatedAt": datetime.now().isoformat(),
            }
            
            if skill.get("_source") == "default":
                custom_skills[skill_id]["copiedFrom"] = skill.get("name", "未知")
                custom_skills[skill_id]["createdAt"] = datetime.now().isoformat()
            
            set_config("custom_skills", custom_skills, save=True)
            self.logger.info(f"已保存技能: {data['name']}")
            
            self.load_skills()
            InfoBar.success(title='保存成功', content=f'技能 "{data["name"]}" 已保存',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)

    def view_skill(self, row):
        if row >= len(self.skills_data):
            return
        skill = self.skills_data[row]
        dialog = SkillEditDialog(self, skill, readonly=True)
        dialog.exec()

    def delete_skill(self, row):
        if row >= len(self.skills_data):
            return
        skill = self.skills_data[row]
        
        if skill.get("_source") != "custom":
            InfoBar.warning(title='无法删除', content='默认技能不能删除',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
            return
        
        skill_name = skill.get("name", "未命名")
        reply = QMessageBox.question(self, '确认删除',
            f'确定删除技能 "{skill_name}" 吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            skill_id = skill.get("_id", "")
            custom_skills = get_config("custom_skills", {})
            if skill_id in custom_skills:
                del custom_skills[skill_id]
                set_config("custom_skills", custom_skills, save=True)
                self.load_skills()
                InfoBar.success(title='删除成功', content=f'技能 "{skill_name}" 已删除',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def copy_and_edit_skill(self, row):
        """复制默认技能并编辑"""
        if row >= len(self.skills_data):
            return
        skill = self.skills_data[row]
        
        skill_id = str(uuid.uuid4())[:8]
        new_skill = {
            "id": skill_id,
            "_id": skill_id,
            "_source": "custom",
            "name": skill.get("name", ""),
            "category": skill.get("category", "通用"),
            "description": skill.get("description", ""),
            "product_knowledge": skill.get("product_knowledge", ""),
            "after_sales_process": skill.get("after_sales_process", ""),
            "faq": skill.get("faq", ""),
            "forbidden_actions": skill.get("forbidden_actions", ""),
            "copiedFrom": skill.get("name", "未知"),
        }
        
        dialog = SkillEditDialog(self, new_skill)
        if dialog.exec() == SkillEditDialog.DialogCode.Accepted:
            data = dialog.get_skill_data()
            if not data["name"]:
                InfoBar.warning(title='请输入名称', content='技能名称不能为空',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
                return
            
            custom_skills = get_config("custom_skills", {})
            if not isinstance(custom_skills, dict):
                custom_skills = {}
            
            custom_skills[skill_id] = {
                "id": skill_id,
                "name": data["name"],
                "category": data["category"],
                "description": data["description"],
                "product_knowledge": data["product_knowledge"],
                "after_sales_process": data["after_sales_process"],
                "faq": data["faq"],
                "forbidden_actions": data["forbidden_actions"],
                "createdAt": datetime.now().isoformat(),
                "copiedFrom": skill.get("name", "未知"),
            }
            set_config("custom_skills", custom_skills, save=True)
            self.load_skills()
            InfoBar.success(title='复制成功', content=f'技能 "{data["name"]}" 已创建',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)

    def apply_skill_to_shop(self, shop_key, combo_box):
        skill_name = combo_box.currentText()
        
        shop_skills = get_config("shop_skills", {})
        if not isinstance(shop_skills, dict):
            shop_skills = {}
        
        shop_skills[shop_key] = skill_name
        set_config("shop_skills", shop_skills, save=True)
        
        self.refresh_assign_table()
        InfoBar.success(title='应用成功', content=f'已为店铺分配技能: {skill_name}',
            orient=Qt.Orientation.Horizontal, isClosable=True,
            position=InfoBarPosition.TOP, duration=2000, parent=self)

    def export_skills(self):
        """导出勾选的技能"""
        selected_rows = self._get_selected_rows()
        if not selected_rows:
            InfoBar.warning(title='请勾选技能', content='请先勾选要导出的技能',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
            return
        
        skills_to_export = []
        for row in selected_rows:
            if row < len(self.skills_data):
                skill = self.skills_data[row]
                skills_to_export.append({
                    "name": skill.get("name", ""),
                    "category": skill.get("category", "通用"),
                    "description": skill.get("description", ""),
                    "product_knowledge": skill.get("product_knowledge", ""),
                    "after_sales_process": skill.get("after_sales_process", ""),
                    "faq": skill.get("faq", ""),
                    "forbidden_actions": skill.get("forbidden_actions", ""),
                })
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出技能配置", "skills_export.json", "JSON Files (*.json)")
        if file_path:
            try:
                export_data = {
                    'exported_at': datetime.now().isoformat(),
                    'skills': skills_to_export
                }
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(export_data, f, ensure_ascii=False, indent=2)
                InfoBar.success(title='导出成功', content=f'已导出 {len(skills_to_export)} 个技能',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            except Exception as e:
                self.logger.error(f"导出失败: {e}")
                InfoBar.error(title='导出失败', content=str(e),
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)

    def import_skills(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "导入技能配置", "", "JSON Files (*.json)")
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                skills = data.get('skills', [])
                imported_count = 0
                custom_skills = get_config("custom_skills", {})
                if not isinstance(custom_skills, dict):
                    custom_skills = {}
                
                for skill in skills:
                    if skill.get('_source') != 'default':
                        skill_id = str(uuid.uuid4())[:8]
                        custom_skills[skill_id] = {
                            "id": skill_id,
                            "name": skill.get("name", "导入技能"),
                            "category": skill.get("category", "通用"),
                            "description": skill.get("description", ""),
                            "product_knowledge": skill.get("product_knowledge", ""),
                            "after_sales_process": skill.get("after_sales_process", ""),
                            "faq": skill.get("faq", ""),
                            "forbidden_actions": skill.get("forbidden_actions", ""),
                            "createdAt": datetime.now().isoformat(),
                        }
                        imported_count += 1
                
                set_config("custom_skills", custom_skills, save=True)
                self.load_skills()
                InfoBar.success(title='导入成功', content=f'已导入 {imported_count} 个技能',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            except Exception as e:
                self.logger.error(f"导入失败: {e}")
                InfoBar.error(title='导入失败', content=str(e),
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)

    def _get_selected_rows(self):
        """获取勾选的行索引列表"""
        selected_rows = []
        for row in range(self.skills_table.rowCount()):
            check_item = self.skills_table.item(row, 0)
            if check_item and check_item.checkState() == Qt.CheckState.Checked:
                selected_rows.append(row)
        return selected_rows

    def toggle_select_all(self):
        """全选/取消全选"""
        all_checked = True
        for row in range(self.skills_table.rowCount()):
            check_item = self.skills_table.item(row, 0)
            if check_item and check_item.checkState() == Qt.CheckState.Unchecked:
                all_checked = False
                break
        
        new_state = Qt.CheckState.Unchecked if all_checked else Qt.CheckState.Checked
        for row in range(self.skills_table.rowCount()):
            check_item = self.skills_table.item(row, 0)
            if check_item:
                check_item.setCheckState(new_state)
        
        self.select_all_btn.setText("取消" if not all_checked else "全选")

    def export_single_skill(self, row):
        """导出单个技能"""
        if row >= len(self.skills_data):
            return
        skill = self.skills_data[row]
        skill_name = skill.get("name", "未命名")
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "导出技能", f"{skill_name}.json", "JSON Files (*.json)")
        if file_path:
            try:
                export_data = {
                    'exported_at': datetime.now().isoformat(),
                    'skill': {
                        "name": skill.get("name", ""),
                        "category": skill.get("category", "通用"),
                        "description": skill.get("description", ""),
                        "product_knowledge": skill.get("product_knowledge", ""),
                        "after_sales_process": skill.get("after_sales_process", ""),
                        "faq": skill.get("faq", ""),
                        "forbidden_actions": skill.get("forbidden_actions", ""),
                    }
                }
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(export_data, f, ensure_ascii=False, indent=2)
                InfoBar.success(title='导出成功', content=f'技能 "{skill_name}" 已导出',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            except Exception as e:
                self.logger.error(f"导出失败: {e}")
                InfoBar.error(title='导出失败', content=str(e),
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)

    def batch_copy_skills(self):
        """批量复制技能"""
        selected_rows = self._get_selected_rows()
        if not selected_rows:
            InfoBar.warning(title='请勾选技能', content='请先勾选要复制的技能',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
            return
        
        custom_skills = get_config("custom_skills", {})
        if not isinstance(custom_skills, dict):
            custom_skills = {}
        
        copied_count = 0
        for row in selected_rows:
            if row >= len(self.skills_data):
                continue
            skill = self.skills_data[row]
            
            skill_id = str(uuid.uuid4())[:8]
            new_name = f"{skill.get('name', '未命名')} (副本)"
            
            custom_skills[skill_id] = {
                "id": skill_id,
                "name": new_name,
                "category": skill.get("category", "通用"),
                "description": skill.get("description", ""),
                "product_knowledge": skill.get("product_knowledge", ""),
                "after_sales_process": skill.get("after_sales_process", ""),
                "faq": skill.get("faq", ""),
                "forbidden_actions": skill.get("forbidden_actions", ""),
                "createdAt": datetime.now().isoformat(),
                "copiedFrom": skill.get("name", "未知"),
            }
            copied_count += 1
        
        set_config("custom_skills", custom_skills, save=True)
        self.load_skills()
        InfoBar.success(title='批量复制成功', content=f'已复制 {copied_count} 个技能',
            orient=Qt.Orientation.Horizontal, isClosable=True,
            position=InfoBarPosition.TOP, duration=2000, parent=self)

    def batch_delete_skills(self):
        """批量删除技能"""
        selected_rows = self._get_selected_rows()
        if not selected_rows:
            InfoBar.warning(title='请选择技能', content='请先选择要删除的技能',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
            return
        
        skills_to_delete = []
        for row in selected_rows:
            if row >= len(self.skills_data):
                continue
            skill = self.skills_data[row]
            if skill.get("_source") == "custom":
                skills_to_delete.append(skill)
        
        if not skills_to_delete:
            InfoBar.warning(title='无法删除', content='选中的都是默认技能，不能删除',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
            return
        
        reply = QMessageBox.question(self, '确认批量删除',
            f'确定删除 {len(skills_to_delete)} 个自定义技能吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        
        if reply == QMessageBox.StandardButton.Yes:
            custom_skills = get_config("custom_skills", {})
            if not isinstance(custom_skills, dict):
                custom_skills = {}
            
            deleted_count = 0
            for skill in skills_to_delete:
                skill_id = skill.get("_id", "")
                if skill_id in custom_skills:
                    del custom_skills[skill_id]
                    deleted_count += 1
            
            set_config("custom_skills", custom_skills, save=True)
            self.load_skills()
            InfoBar.success(title='批量删除成功', content=f'已删除 {deleted_count} 个技能',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)

    def batch_export_skills(self):
        """批量导出技能"""
        selected_rows = self._get_selected_rows()
        if not selected_rows:
            InfoBar.warning(title='请勾选技能', content='请先勾选要导出的技能',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
            return
        
        skills_to_export = []
        for row in selected_rows:
            if row >= len(self.skills_data):
                continue
            skill = self.skills_data[row]
            skills_to_export.append({
                "name": skill.get("name", ""),
                "category": skill.get("category", "通用"),
                "description": skill.get("description", ""),
                "product_knowledge": skill.get("product_knowledge", ""),
                "after_sales_process": skill.get("after_sales_process", ""),
                "faq": skill.get("faq", ""),
                "forbidden_actions": skill.get("forbidden_actions", ""),
            })
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "批量导出技能", "skills_batch_export.json", "JSON Files (*.json)")
        if file_path:
            try:
                export_data = {
                    'exported_at': datetime.now().isoformat(),
                    'skills': skills_to_export
                }
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(export_data, f, ensure_ascii=False, indent=2)
                InfoBar.success(title='批量导出成功', content=f'已导出 {len(skills_to_export)} 个技能',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            except Exception as e:
                self.logger.error(f"批量导出失败: {e}")
                InfoBar.error(title='导出失败', content=str(e),
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)