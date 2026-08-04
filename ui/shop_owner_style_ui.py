# 店主风格管理界面

from PySide6.QtCore import Qt, Signal, QTimer
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, 
                            QTableWidgetItem, QHeaderView, QFileDialog, QFrame,
                            QInputDialog, QMessageBox, QDialog, QFormLayout,
                            QListWidget, QListWidgetItem, QAbstractItemView)
from PySide6.QtGui import QFont, QColor, QPalette
from qfluentwidgets import (CardWidget, SubtitleLabel, BodyLabel, CaptionLabel,
                           PushButton, PrimaryPushButton,
                           InfoBar, InfoBarPosition, LineEdit, ComboBox, 
                           SpinBox, ScrollArea, StrongBodyLabel, TextEdit,
                           MessageBoxBase, SubtitleLabel)
from ui.design_system import DesignIcons, DesignColors, DesignFonts
from utils.logger_loguru import get_logger
from database.db_manager import db_manager
from config import config, get_config, set_config, save_config
import json
import os
from datetime import datetime
import uuid


class SaveTemplateDialog(MessageBoxBase):
    """保存风格模板对话框"""
    
    def __init__(self, parent=None, style_config=None):
        super().__init__(parent)
        self.style_config = style_config or {}
        self.titleLabel = SubtitleLabel('保存风格模板', self)
        self.viewLayout.addWidget(self.titleLabel)
        
        self.name_edit = LineEdit(self)
        self.name_edit.setPlaceholderText("请输入模板名称，如：热情客服风格")
        self.viewLayout.addWidget(self.name_edit)
        
        self.desc_edit = TextEdit(self)
        self.desc_edit.setPlaceholderText("模板描述（可选）")
        self.desc_edit.setFixedHeight(80)
        self.viewLayout.addWidget(self.desc_edit)
        
        self.yesButton.setText('保存')
        self.cancelButton.setText('取消')
        
        self.widget.setMinimumWidth(350)
    
    def get_template_info(self):
        return {
            "name": self.name_edit.text().strip(),
            "description": self.desc_edit.toPlainText().strip()
        }


class ShopOwnerStyleWidget(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = get_logger("ShopOwnerStyleWidget")
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.chat_data = None
        self.shops_data = []
        self.shop_styles = {}
        self.style_templates = {}
        self.current_distill_config = None
        self._data_loaded = False
        self.setup_ui()
        
    def setup_ui(self):
        self.setObjectName("shopOwnerStyleUI")
        self.setMinimumSize(800, 600)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        scroll = ScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("ScrollArea { border: none; background: transparent; }")
        
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setSpacing(15)
        content_layout.setContentsMargins(10, 10, 10, 10)
        
        # 标题区域
        title_layout = QHBoxLayout()
        title_label = SubtitleLabel("店主风格管理", self)
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        
        self.import_btn = PushButton("导入聊天记录", self)
        self.import_btn.setIcon(DesignIcons.IMPORT)
        self.import_btn.clicked.connect(self.import_chat_history)
        title_layout.addWidget(self.import_btn)
        
        self.distill_btn = PrimaryPushButton("风格蒸馏", self)
        self.distill_btn.setIcon(DesignIcons.SEARCH)
        self.distill_btn.clicked.connect(self.distill_style)
        title_layout.addWidget(self.distill_btn)
        
        content_layout.addLayout(title_layout)
        
        # 说明卡片
        info_card = CardWidget(self)
        info_layout = QVBoxLayout(info_card)
        info_layout.setContentsMargins(20, 15, 20, 15)
        
        info_title = StrongBodyLabel("使用说明", self)
        info_layout.addWidget(info_title)
        
        info_text = BodyLabel(
            "1. 点击「导入聊天记录」加载从拼多多导出的聊天记录JSON文件\n"
            "2. 点击「风格蒸馏」AI将分析聊天风格并生成配置\n"
            "3. 在下方选择应用范围：全局应用或指定店铺单独设置\n"
            "4. 保存后的配置将实时生效，AI客服回复时会模仿店主风格",
            self
        )
        info_layout.addWidget(info_text)
        content_layout.addWidget(info_card)
        
        # ========== 全局风格配置 ==========
        global_card = CardWidget(self)
        global_layout = QVBoxLayout(global_card)
        global_layout.setContentsMargins(20, 15, 20, 15)
        
        global_title = SubtitleLabel("全局风格配置", self)
        global_layout.addWidget(global_title)
        
        # 语气风格
        tone_layout = QHBoxLayout()
        tone_layout.addWidget(BodyLabel("语气风格:", self))
        self.tone_combo = ComboBox(self)
        self.tone_combo.addItems(["专业正式", "亲切友好", "简洁高效", "热情活泼", "稳重可靠"])
        tone_layout.addWidget(self.tone_combo)
        tone_layout.addStretch()
        global_layout.addLayout(tone_layout)
        
        # 回复长度
        length_layout = QHBoxLayout()
        length_layout.addWidget(BodyLabel("回复长度:", self))
        self.length_combo = ComboBox(self)
        self.length_combo.addItems(["简短", "适中", "详细"])
        length_layout.addWidget(self.length_combo)
        length_layout.addStretch()
        global_layout.addLayout(length_layout)
        
        # 表情符号使用频率
        emoji_layout = QHBoxLayout()
        emoji_layout.addWidget(BodyLabel("表情使用:", self))
        self.emoji_combo = ComboBox(self)
        self.emoji_combo.addItems(["不使用", "偶尔使用", "经常使用"])
        emoji_layout.addWidget(self.emoji_combo)
        emoji_layout.addStretch()
        global_layout.addLayout(emoji_layout)
        
        # 称呼方式
        address_layout = QHBoxLayout()
        address_layout.addWidget(BodyLabel("称呼方式:", self))
        self.address_combo = ComboBox(self)
        self.address_combo.addItems(["亲", "您", "你", "老板", "不使用称呼"])
        address_layout.addWidget(self.address_combo)
        address_layout.addStretch()
        global_layout.addLayout(address_layout)
        
        # 自定义风格描述
        desc_layout = QVBoxLayout()
        desc_layout.addWidget(BodyLabel("风格描述（可选）:", self))
        self.style_desc_edit = TextEdit(self)
        self.style_desc_edit.setPlaceholderText(
            "描述店主的说话风格，例如：\n"
            "- 说话简洁，不喜欢啰嗦\n"
            "- 喜欢用'亲'称呼客户\n"
            "- 回复速度快，不喜欢拖泥带水\n"
            "- 对价格问题比较敏感，喜欢强调性价比"
        )
        self.style_desc_edit.setFixedHeight(100)
        desc_layout.addWidget(self.style_desc_edit)
        global_layout.addLayout(desc_layout)
        
        # 蒸馏结果
        distill_layout = QVBoxLayout()
        distill_layout.addWidget(BodyLabel("蒸馏结果:", self))
        self.result_display = TextEdit(self)
        self.result_display.setReadOnly(True)
        self.result_display.setPlaceholderText("蒸馏结果将显示在这里...")
        self.result_display.setFixedHeight(80)
        distill_layout.addWidget(self.result_display)
        global_layout.addLayout(distill_layout)
        
        # 全局应用按钮
        global_btn_layout = QHBoxLayout()
        
        self.save_template_btn = PushButton("保存为模板", self)
        self.save_template_btn.setIcon(DesignIcons.SAVE)
        self.save_template_btn.clicked.connect(self.save_as_template)
        global_btn_layout.addWidget(self.save_template_btn)
        
        self.apply_global_btn = PrimaryPushButton("应用到所有店铺", self)
        self.apply_global_btn.setIcon(DesignIcons.CHECK)
        self.apply_global_btn.clicked.connect(self.apply_global_style)
        global_btn_layout.addStretch()
        global_btn_layout.addWidget(self.apply_global_btn)
        global_layout.addLayout(global_btn_layout)
        
        content_layout.addWidget(global_card)
        
        # ========== 风格模板库 ==========
        template_card = CardWidget(self)
        template_layout = QVBoxLayout(template_card)
        template_layout.setContentsMargins(20, 15, 20, 15)
        
        template_title_row = QHBoxLayout()
        template_title = SubtitleLabel("风格模板库", self)
        template_title_row.addWidget(template_title)
        template_title_row.addStretch()
        
        self.refresh_templates_btn = PushButton("刷新", self)
        self.refresh_templates_btn.setIcon(DesignIcons.REFRESH)
        self.refresh_templates_btn.clicked.connect(self.load_style_templates)
        template_title_row.addWidget(self.refresh_templates_btn)
        template_layout.addLayout(template_title_row)
        
        template_hint = CaptionLabel("保存的风格模板，可快速应用到指定店铺", self)
        template_layout.addWidget(template_hint)
        
        self.template_list = QListWidget(self)
        self.template_list.setAlternatingRowColors(True)
        self.template_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.template_list.setFixedHeight(150)
        self.template_list.itemClicked.connect(self._on_template_clicked)
        self.template_list.itemDoubleClicked.connect(self.apply_selected_template)
        template_layout.addWidget(self.template_list)
        
        template_btn_layout = QHBoxLayout()
        
        self.apply_template_btn = PrimaryPushButton("应用选中模板", self)
        self.apply_template_btn.setIcon(DesignIcons.CHECK)
        self.apply_template_btn.clicked.connect(self._on_apply_template_clicked)
        template_btn_layout.addWidget(self.apply_template_btn)
        
        self.delete_template_btn = PushButton("删除模板", self)
        self.delete_template_btn.setIcon(DesignIcons.DELETE)
        self.delete_template_btn.clicked.connect(self.delete_selected_template)
        template_btn_layout.addWidget(self.delete_template_btn)
        
        template_btn_layout.addStretch()
        template_layout.addLayout(template_btn_layout)
        
        content_layout.addWidget(template_card)
        
        # ========== 店铺单独设置 ==========
        shop_card = CardWidget(self)
        shop_layout = QVBoxLayout(shop_card)
        shop_layout.setContentsMargins(20, 15, 20, 15)
        
        shop_title_row = QHBoxLayout()
        shop_title = SubtitleLabel("店铺单独设置", self)
        shop_title_row.addWidget(shop_title)
        shop_title_row.addStretch()
        
        self.refresh_shops_btn = PushButton("刷新店铺", self)
        self.refresh_shops_btn.setIcon(DesignIcons.REFRESH)
        self.refresh_shops_btn.clicked.connect(self.load_shops)
        shop_title_row.addWidget(self.refresh_shops_btn)
        shop_layout.addLayout(shop_title_row)
        
        shop_hint = CaptionLabel("勾选店铺后，可选择模板批量应用。未勾选时应用全局风格。", self)
        shop_layout.addWidget(shop_hint)
        
        # 店铺列表
        self.shop_table = QTableWidget(self)
        self.shop_table.setColumnCount(6)
        self.shop_table.setHorizontalHeaderLabels(['选择', '店铺名称', '店铺ID', '当前风格', '操作', '状态'])
        self.shop_table.setAlternatingRowColors(True)
        self.shop_table.verticalHeader().setVisible(False)
        self.shop_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.shop_table.setMinimumHeight(200)
        self.shop_table.setRowHeight(0, 45)
        
        header = self.shop_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.shop_table.setColumnWidth(0, 50)
        self.shop_table.setColumnWidth(4, 220)
        self.shop_table.setColumnWidth(5, 180)
        
        shop_layout.addWidget(self.shop_table)
        
        # 批量操作
        batch_layout = QHBoxLayout()
        
        self.select_all_btn = PushButton("全选", self)
        self.select_all_btn.setIcon(DesignIcons.CHECK)
        self.select_all_btn.clicked.connect(self.select_all_shops)
        batch_layout.addWidget(self.select_all_btn)
        
        self.deselect_all_btn = PushButton("取消全选", self)
        self.deselect_all_btn.setIcon(DesignIcons.CLOSE)
        self.deselect_all_btn.clicked.connect(self.deselect_all_shops)
        batch_layout.addWidget(self.deselect_all_btn)
        
        batch_layout.addStretch()
        
        self.batch_apply_btn = PushButton("批量应用全局风格", self)
        self.batch_apply_btn.setIcon(DesignIcons.REFRESH)
        self.batch_apply_btn.clicked.connect(self.batch_apply_global_style)
        batch_layout.addWidget(self.batch_apply_btn)
        
        self.batch_clear_btn = PushButton("清除所有店铺风格", self)
        self.batch_clear_btn.setIcon(DesignIcons.DELETE)
        self.batch_clear_btn.clicked.connect(self.batch_clear_shop_styles)
        batch_layout.addWidget(self.batch_clear_btn)
        
        shop_layout.addLayout(batch_layout)
        
        content_layout.addWidget(shop_card)
        
        # 状态栏
        status_layout = QHBoxLayout()
        self.status_label = BodyLabel("状态: 未配置", self)
        status_layout.addWidget(self.status_label)
        status_layout.addStretch()
        content_layout.addLayout(status_layout)
        
        scroll.setWidget(content)
        main_layout.addWidget(scroll)

    def showEvent(self, event):
        """页面显示时延迟加载数据"""
        super().showEvent(event)
        if not self._data_loaded:
            self._data_loaded = True
            QTimer.singleShot(50, self._load_all_data)
    
    def _load_all_data(self):
        """延迟加载所有数据"""
        try:
            self.load_existing_config()
            self.load_style_templates()
            self.load_shops()
        except Exception as e:
            self.logger.error(f"加载数据失败: {e}")

    def load_existing_config(self):
        """加载已有的风格配置"""
        try:
            style_config = get_config("shop_owner_style", {})
            
            if style_config:
                tone = style_config.get("tone", "亲切友好")
                length = style_config.get("length", "适中")
                emoji = style_config.get("emoji", "偶尔使用")
                address = style_config.get("address", "亲")
                desc = style_config.get("description", "")
                
                idx = self.tone_combo.findText(tone)
                if idx >= 0:
                    self.tone_combo.setCurrentIndex(idx)
                
                idx = self.length_combo.findText(length)
                if idx >= 0:
                    self.length_combo.setCurrentIndex(idx)
                
                idx = self.emoji_combo.findText(emoji)
                if idx >= 0:
                    self.emoji_combo.setCurrentIndex(idx)
                
                idx = self.address_combo.findText(address)
                if idx >= 0:
                    self.address_combo.setCurrentIndex(idx)
                
                self.style_desc_edit.setPlainText(desc)
                self.status_label.setText("状态: 已配置")
                
                self.shop_styles = style_config.get("shop_styles", {})
                
                distill_result = style_config.get("distill_result", "")
                if distill_result:
                    self.result_display.setPlainText(distill_result)
                    
                self.logger.info("已加载风格配置")
        except Exception as e:
            self.logger.error(f"加载风格配置失败: {e}")

    def load_shops(self):
        """从数据库加载店铺列表"""
        try:
            self.shops_data = []
            channels = db_manager.get_all_channels()
            
            self.logger.info(f"加载渠道: {channels}")
            
            for channel in channels:
                channel_name = channel["channel_name"]
                shops = db_manager.get_shops_by_channel(channel_name)
                self.logger.info(f"渠道 {channel_name} 的店铺: {shops}")
                
                for shop in shops:
                    self.shops_data.append({
                        "channel_name": channel_name,
                        "shop_id": shop["shop_id"],
                        "shop_name": shop["shop_name"],
                    })
            
            self.logger.info(f"总共加载 {len(self.shops_data)} 个店铺")
            self.refresh_shop_table()
        except Exception as e:
            self.logger.error(f"加载店铺列表失败: {e}")

    def refresh_shop_table(self):
        """刷新店铺表格"""
        self.shop_table.setRowCount(0)
        self.logger.info(f"开始刷新店铺表格，店铺数据: {self.shops_data}")
        
        for shop in self.shops_data:
            row = self.shop_table.rowCount()
            self.shop_table.insertRow(row)
            self.shop_table.setRowHeight(row, 45)
            
            self.logger.info(f"添加店铺行 {row}: {shop['shop_name']} ({shop['shop_id']})")
            
            check_item = QTableWidgetItem()
            check_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            check_item.setCheckState(Qt.CheckState.Unchecked)
            check_item.setData(Qt.ItemDataRole.UserRole, shop["channel_name"])
            self.shop_table.setItem(row, 0, check_item)
            
            name_item = QTableWidgetItem(shop["shop_name"])
            name_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            name_item.setData(Qt.ItemDataRole.UserRole, shop["shop_id"])
            self.shop_table.setItem(row, 1, name_item)
            
            id_item = QTableWidgetItem(shop["shop_id"])
            id_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            id_item.setData(Qt.ItemDataRole.UserRole, shop["shop_id"])
            self.shop_table.setItem(row, 2, id_item)
            
            shop_key = f"{shop['channel_name']}_{shop['shop_id']}"
            shop_style = self.shop_styles.get(shop_key, {})
            if shop_style:
                template_name = shop_style.get("template_name", "")
                if template_name:
                    style_text = f"模板: {template_name}"
                else:
                    style_text = f"{shop_style.get('tone', '默认')} / {shop_style.get('address', '默认')}"
            else:
                style_text = "使用全局配置"
            style_item = QTableWidgetItem(style_text)
            style_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.shop_table.setItem(row, 3, style_item)
            
            action_widget = QWidget()
            action_layout = QHBoxLayout(action_widget)
            action_layout.setContentsMargins(5, 2, 5, 2)
            
            set_btn = PushButton("设置风格")
            set_btn.setIcon(DesignIcons.EDIT)
            set_btn.setFixedSize(100, 28)
            set_btn.clicked.connect(lambda checked, s=shop: self.set_shop_style(s))
            
            clear_btn = PushButton("清除")
            clear_btn.setIcon(DesignIcons.DELETE)
            clear_btn.setFixedSize(80, 28)
            clear_btn.clicked.connect(lambda checked, s=shop: self.clear_shop_style(s))
            
            action_layout.addWidget(set_btn)
            action_layout.addWidget(clear_btn)
            self.shop_table.setCellWidget(row, 4, action_widget)
            
            has_custom = shop_key in self.shop_styles
            status_text = "自定义" if has_custom else "全局"
            status_item = QTableWidgetItem(status_text)
            status_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.shop_table.setItem(row, 5, status_item)
        
        self.logger.info(f"店铺表格刷新完成，共 {self.shop_table.rowCount()} 行")

    def select_all_shops(self):
        """全选所有店铺"""
        for row in range(self.shop_table.rowCount()):
            item = self.shop_table.item(row, 0)
            if item:
                item.setCheckState(Qt.CheckState.Checked)

    def deselect_all_shops(self):
        """取消全选"""
        for row in range(self.shop_table.rowCount()):
            item = self.shop_table.item(row, 0)
            if item:
                item.setCheckState(Qt.CheckState.Unchecked)

    def import_chat_history(self):
        """导入聊天记录"""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择聊天记录文件", "", "JSON Files (*.json);;All Files (*)"
        )
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    self.chat_data = json.load(f)
                
                total_msg_count = 0
                owner_msg_count = 0
                user_count = 0
                
                if "conversations" in self.chat_data:
                    conversations = self.chat_data.get("conversations", [])
                    user_count = len(conversations)
                    for conv in conversations:
                        messages = conv.get("messages", [])
                        total_msg_count += len(messages)
                        for msg in messages:
                            content = msg.get("content", "")
                            if content.startswith("主账号"):
                                owner_msg_count += 1
                    
                    shop_id = self.chat_data.get("shop_id", "imported_shop")
                    shop_name = self.chat_data.get("shop_name", "导入的店铺")
                    self._ensure_shop_exists(shop_id, shop_name)
                    
                elif "messages" in self.chat_data:
                    messages = self.chat_data.get("messages", [])
                    total_msg_count = len(messages)
                    user_count = len(self.chat_data.get("users", []))
                    for msg in messages:
                        role = msg.get("role", "")
                        if role in ["seller", "owner", "merchant", "客服", "卖家"]:
                            owner_msg_count += 1
                
                InfoBar.success(
                    title='导入成功',
                    content=f'已导入 {total_msg_count} 条消息，{user_count} 个会话，{owner_msg_count} 条店主消息',
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=3000,
                    parent=self
                )
                self.logger.info(f"导入聊天记录: {file_path}, 总消息: {total_msg_count}, 店主消息: {owner_msg_count}")
            except Exception as e:
                InfoBar.error(
                    title='导入失败',
                    content=str(e),
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=3000,
                    parent=self
                )
                self.logger.error(f"导入失败: {e}")

    def _ensure_shop_exists(self, shop_id: str, shop_name: str):
        """确保店铺存在于数据库中"""
        try:
            channel_name = "pinduoduo"
            existing_shop = db_manager.get_shop(channel_name, shop_id)
            if not existing_shop:
                db_manager.add_shop(
                    channel_name=channel_name,
                    shop_id=shop_id,
                    shop_name=shop_name,
                    shop_logo="",
                    description="从聊天记录导入"
                )
                self.logger.info(f"已添加店铺到数据库: {shop_name} ({shop_id})")
                self.load_shops()
            else:
                self.logger.info(f"店铺已存在: {shop_name} ({shop_id})")
        except Exception as e:
            self.logger.error(f"添加店铺失败: {e}")

    def distill_style(self):
        """风格蒸馏 - 分析聊天记录并生成风格配置"""
        if not self.chat_data:
            InfoBar.warning(
                title='请先导入',
                content='请先导入聊天记录再进行风格蒸馏',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        
        InfoBar.info(
            title='蒸馏中',
            content='正在分析聊天风格，请稍候...',
            orient=Qt.Orientation.Horizontal,
            isClosable=False,
            position=InfoBarPosition.TOP,
            duration=3000,
            parent=self
        )
        
        try:
            owner_messages = []
            
            if "conversations" in self.chat_data:
                conversations = self.chat_data.get("conversations", [])
                for conv in conversations:
                    messages = conv.get("messages", [])
                    for msg in messages:
                        content = msg.get("content", "")
                        if content.startswith("主账号"):
                            cleaned = self._clean_owner_message(content)
                            if cleaned:
                                owner_messages.append(cleaned)
            else:
                messages = self.chat_data.get("messages", [])
                for msg in messages:
                    role = msg.get("role", "")
                    content = msg.get("content", "")
                    if role in ["seller", "owner", "merchant", "客服", "卖家"] and content:
                        owner_messages.append(content)
            
            if not owner_messages:
                InfoBar.warning(
                    title='无店主消息',
                    content='未找到店主/客服消息，无法进行风格蒸馏',
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=3000,
                    parent=self
                )
                return
            
            style_result = self._analyze_style(owner_messages)
            
            tone_idx = self.tone_combo.findText(style_result["tone"])
            if tone_idx >= 0:
                self.tone_combo.setCurrentIndex(tone_idx)
            
            length_idx = self.length_combo.findText(style_result["length"])
            if length_idx >= 0:
                self.length_combo.setCurrentIndex(length_idx)
            
            emoji_idx = self.emoji_combo.findText(style_result["emoji"])
            if emoji_idx >= 0:
                self.emoji_combo.setCurrentIndex(emoji_idx)
            
            address_idx = self.address_combo.findText(style_result["address"])
            if address_idx >= 0:
                self.address_combo.setCurrentIndex(address_idx)
            
            self.style_desc_edit.setPlainText(style_result["description"])
            self.result_display.setPlainText(style_result["distill_result"])
            
            self.status_label.setText("状态: 已配置（蒸馏完成）")
            
            InfoBar.success(
                title='蒸馏完成',
                content=f'分析了 {len(owner_messages)} 条店主消息，风格配置已生成',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            
        except Exception as e:
            self.logger.error(f"风格蒸馏失败: {e}")
            InfoBar.error(
                title='蒸馏失败',
                content=str(e),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )

    def _clean_owner_message(self, content: str) -> str:
        """清理店主消息，去除前缀和时间戳"""
        import re
        if content.startswith("主账号"):
            match = re.match(r'^主账号\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}(.*)$', content)
            if match:
                return match.group(1).strip()
            parts = content.split(' ', 2)
            if len(parts) >= 3:
                return parts[2].strip()
            elif len(parts) == 2:
                return parts[1].strip()
        return content

    def _analyze_style(self, messages: list) -> dict:
        """分析消息风格特征"""
        total_msgs = len(messages)
        if total_msgs == 0:
            return {
                "tone": "亲切友好", "length": "适中", "emoji": "偶尔使用",
                "address": "亲", "description": "", 
                "distill_result": "无有效消息可分析"
            }
        
        total_chars = sum(len(m) for m in messages)
        avg_length = total_chars / total_msgs
        
        # 分析语气
        formal_words = ["您好", "感谢", "抱歉", "非常", "请"]
        casual_words = ["亲", "哈", "呢", "哦", "呀", "啦", "嘛"]
        emoji_count = sum(1 for m in messages for c in m if ord(c) > 0x1F000)
        
        formal_score = sum(1 for m in messages for w in formal_words if w in m)
        casual_score = sum(1 for m in messages for w in casual_words if w in m)
        
        if formal_score > casual_score * 2:
            tone = "专业正式"
        elif casual_score > formal_score * 2:
            tone = "热情活泼"
        elif avg_length < 15:
            tone = "简洁高效"
        else:
            tone = "亲切友好"
        
        # 分析长度
        if avg_length < 20:
            length = "简短"
        elif avg_length < 50:
            length = "适中"
        else:
            length = "详细"
        
        # 分析表情
        emoji_ratio = emoji_count / total_msgs if total_msgs > 0 else 0
        if emoji_ratio < 0.1:
            emoji = "不使用"
        elif emoji_ratio < 0.5:
            emoji = "偶尔使用"
        else:
            emoji = "经常使用"
        
        # 分析称呼
        if any("亲" in m for m in messages):
            address = "亲"
        elif any("您" in m for m in messages):
            address = "您"
        elif any("老板" in m for m in messages):
            address = "老板"
        else:
            address = "不使用称呼"
        
        # 生成风格描述
        description_parts = []
        if tone == "专业正式":
            description_parts.append("说话正式、专业")
        elif tone == "热情活泼":
            description_parts.append("说话热情、活泼")
        elif tone == "简洁高效":
            description_parts.append("说话简洁、不啰嗦")
        else:
            description_parts.append("说话亲切、友好")
        
        if length == "简短":
            description_parts.append("回复简短精炼")
        elif length == "详细":
            description_parts.append("回复详细全面")
        
        if emoji != "不使用":
            description_parts.append(f"{'偶尔' if emoji == '偶尔使用' else '经常'}使用表情")
        
        description = "；".join(description_parts)
        
        distill_result = (
            f"分析了 {total_msgs} 条消息，平均长度 {avg_length:.0f} 字\n"
            f"语气风格: {tone} | 回复长度: {length} | 表情使用: {emoji} | 称呼: {address}"
        )
        
        return {
            "tone": tone, "length": length, "emoji": emoji, "address": address,
            "description": description, "distill_result": distill_result
        }

    def _build_style_config(self) -> dict:
        """构建风格配置字典"""
        return {
            "tone": self.tone_combo.currentText(),
            "length": self.length_combo.currentText(),
            "emoji": self.emoji_combo.currentText(),
            "address": self.address_combo.currentText(),
            "description": self.style_desc_edit.toPlainText().strip(),
            "distill_result": self.result_display.toPlainText().strip(),
            "shop_styles": self.shop_styles,
            "updated_at": datetime.now().isoformat()
        }

    def _build_style_prompt(self, style_config: dict = None) -> str:
        """根据风格配置生成AI提示词"""
        cfg = style_config or self._build_style_config()
        
        tone = cfg.get("tone", "亲切友好")
        length = cfg.get("length", "适中")
        emoji = cfg.get("emoji", "偶尔使用")
        address = cfg.get("address", "亲")
        desc = cfg.get("description", "")
        
        # 语气映射
        tone_map = {
            "专业正式": "请使用专业、正式的语气回复，用词规范，避免口语化表达",
            "亲切友好": "请使用亲切、友好的语气回复，让客户感到温暖和被重视",
            "简洁高效": "请使用简洁、高效的语气回复，直接回答问题，不啰嗦",
            "热情活泼": "请使用热情、活泼的语气回复，让客户感到愉快",
            "稳重可靠": "请使用稳重、可靠的语气回复，让客户感到信任",
        }
        
        # 长度映射
        length_map = {
            "简短": "回复尽量简短，控制在20字以内，直接给出答案",
            "适中": "回复长度适中，控制在50字左右，简洁但不失礼貌",
            "详细": "回复可以详细一些，适当展开说明，让客户充分了解",
        }
        
        # 表情映射
        emoji_map = {
            "不使用": "不要使用任何表情符号",
            "偶尔使用": "可以偶尔使用表情符号增加亲和力，但不要过度",
            "经常使用": "可以经常使用表情符号，让回复更生动活泼",
        }
        
        # 称呼映射
        address_map = {
            "亲": "称呼客户为'亲'",
            "您": "称呼客户为'您'，保持尊重",
            "你": "可以使用'你'称呼客户，更亲切自然",
            "老板": "称呼客户为'老板'",
            "不使用称呼": "不需要使用特定称呼",
        }
        
        prompt_parts = [
            "【店主风格要求】",
            tone_map.get(tone, tone_map["亲切友好"]),
            length_map.get(length, length_map["适中"]),
            emoji_map.get(emoji, emoji_map["偶尔使用"]),
            address_map.get(address, address_map["亲"]),
        ]
        
        if desc:
            prompt_parts.append(f"额外的风格描述：{desc}")
        
        return "\n".join(prompt_parts)

    def apply_global_style(self):
        """应用全局风格到所有店铺"""
        try:
            style_config = self._build_style_config()
            style_prompt = self._build_style_prompt(style_config)
            
            set_config("shop_owner_style", style_config, save=False)
            
            current_instructions = get_config("prompt.instructions", [])
            if not isinstance(current_instructions, list):
                current_instructions = []
            
            current_instructions = [
                inst for inst in current_instructions 
                if "店主风格要求" not in inst
            ]
            
            current_instructions.insert(0, style_prompt)
            set_config("prompt.instructions", current_instructions, save=False)
            
            tone = style_config.get("tone", "亲切友好")
            address = style_config.get("address", "亲")
            set_config("prompt.description", f"你是一位{tone}的拼多多店铺客服，称呼客户为'{address}'", save=False)
            
            save_config()
            
            self.status_label.setText("状态: 已配置并应用")
            
            InfoBar.success(
                title='应用成功',
                content='全局风格配置已应用到所有店铺，AI回复将使用新风格',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            self.logger.info(f"全局风格配置已应用: 语气={tone}, 称呼={address}")
            
        except Exception as e:
            self.logger.error(f"应用全局风格失败: {e}")
            InfoBar.error(
                title='应用失败',
                content=str(e),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )

    def set_shop_style(self, shop: dict):
        """为指定店铺设置独立风格"""
        shop_key = f"{shop['channel_name']}_{shop['shop_id']}"
        shop_name = shop['shop_name']
        
        # 弹出风格设置对话框
        dialog = ShopStyleDialog(shop_name, self.shop_styles.get(shop_key, {}), self)
        if dialog.exec() == ShopStyleDialog.DialogCode.Accepted:
            shop_style = dialog.get_style_config()
            self.shop_styles[shop_key] = shop_style
            
            # 保存到配置
            style_config = self._build_style_config()
            set_config("shop_owner_style", style_config, save=True)
            
            self.refresh_shop_table()
            
            InfoBar.success(
                title='设置成功',
                content=f'店铺 "{shop_name}" 的风格配置已更新',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def clear_shop_style(self, shop: dict):
        """清除指定店铺的独立风格"""
        shop_key = f"{shop['channel_name']}_{shop['shop_id']}"
        shop_name = shop['shop_name']
        
        if shop_key in self.shop_styles:
            del self.shop_styles[shop_key]
            
            style_config = self._build_style_config()
            set_config("shop_owner_style", style_config, save=True)
            
            self.refresh_shop_table()
            
            InfoBar.success(
                title='清除成功',
                content=f'店铺 "{shop_name}" 已恢复使用全局风格',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def batch_apply_global_style(self):
        """批量应用全局风格到所有店铺"""
        reply = QMessageBox.question(
            self, '确认操作',
            '确定要将全局风格应用到所有店铺吗？\n这将清除所有店铺的独立风格配置。',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.shop_styles.clear()
            style_config = self._build_style_config()
            set_config("shop_owner_style", style_config, save=True)
            
            self.apply_global_style()
            self.refresh_shop_table()
            
            InfoBar.success(
                title='批量应用成功',
                content='所有店铺已应用全局风格配置',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def batch_clear_shop_styles(self):
        """清除所有店铺的独立风格"""
        reply = QMessageBox.question(
            self, '确认操作',
            '确定要清除所有店铺的独立风格配置吗？\n清除后将使用全局配置。',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.shop_styles.clear()
            style_config = self._build_style_config()
            set_config("shop_owner_style", style_config, save=True)
            
            self.refresh_shop_table()
            
            InfoBar.success(
                title='清除成功',
                content='所有店铺的独立风格已清除',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def load_style_templates(self):
        """加载风格模板"""
        try:
            templates = get_config("style_templates", {})
            if not isinstance(templates, dict):
                templates = {}
            self.style_templates = templates
            
            self.template_list.clear()
            
            if not self.style_templates:
                item = QListWidgetItem("暂无保存的风格模板")
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
                self.template_list.addItem(item)
                return
            
            for template_id, template in self.style_templates.items():
                if not isinstance(template, dict):
                    continue
                name = template.get("name", "未命名模板")
                tone = template.get("tone", "亲切友好")
                address = template.get("address", "亲")
                created = template.get("created_at", "")[:10]
                
                display_text = f"{name} | 语气:{tone} | 称呼:{address} | {created}"
                item = QListWidgetItem(display_text)
                item.setData(Qt.ItemDataRole.UserRole, template_id)
                self.template_list.addItem(item)
            
            self.logger.info(f"已加载 {len(self.style_templates)} 个风格模板")
            
        except Exception as e:
            self.logger.error(f"加载风格模板失败: {e}")
            self.style_templates = {}

    def _on_template_clicked(self, item):
        """模板点击事件"""
        template_id = item.data(Qt.ItemDataRole.UserRole)
        self.logger.info(f"模板被点击: {item.text()}, template_id={template_id}")

    def _on_apply_template_clicked(self):
        """应用模板按钮点击"""
        selected_items = self.template_list.selectedItems()
        self.logger.info(f"选中的模板数量: {len(selected_items)}")
        
        if not selected_items:
            InfoBar.warning(
                title='请选择模板',
                content='请先在模板列表中点击选择一个模板',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        
        self.apply_selected_template(selected_items[0])

    def save_as_template(self):
        """保存当前配置为模板"""
        try:
            style_config = self._build_style_config()
            
            dialog = SaveTemplateDialog(self, style_config)
            if dialog.exec() == SaveTemplateDialog.DialogCode.Accepted:
                info = dialog.get_template_info()
                
                if not info["name"]:
                    InfoBar.warning(
                        title='请输入名称',
                        content='模板名称不能为空',
                        orient=Qt.Orientation.Horizontal,
                        isClosable=True,
                        position=InfoBarPosition.TOP,
                        duration=2000,
                        parent=self
                    )
                    return
                
                template_id = str(uuid.uuid4())[:8]
                template = {
                    "id": template_id,
                    "name": info["name"],
                    "description": info["description"],
                    "created_at": datetime.now().isoformat(),
                    **style_config
                }
                
                self.style_templates[template_id] = template
                set_config("style_templates", self.style_templates, save=True)
                
                self.load_style_templates()
                
                InfoBar.success(
                    title='保存成功',
                    content=f'风格模板 "{info["name"]}" 已保存',
                    orient=Qt.Orientation.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=2000,
                    parent=self
                )
                self.logger.info(f"保存风格模板: {info['name']}")
                
        except Exception as e:
            self.logger.error(f"保存模板失败: {e}")
            InfoBar.error(
                title='保存失败',
                content=str(e),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def apply_selected_template(self, item):
        """应用选中的模板"""
        self.logger.info(f"apply_selected_template called, item={item}")
        
        if not item:
            InfoBar.warning(
                title='请选择模板',
                content='请先选择一个风格模板',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        template_id = item.data(Qt.ItemDataRole.UserRole)
        self.logger.info(f"template_id={template_id}, style_templates keys={list(self.style_templates.keys())}")
        
        if not template_id:
            InfoBar.warning(
                title='模板无效',
                content='该模板无效，请选择其他模板',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        if template_id not in self.style_templates:
            InfoBar.warning(
                title='模板不存在',
                content='模板数据未找到，请刷新模板列表',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            self.load_style_templates()
            return
        
        template = self.style_templates[template_id]
        template_name = template.get("name", "未命名")
        
        shops = self._get_selected_shops()
        self.logger.info(f"selected shops count: {len(shops)}")
        
        if not shops:
            InfoBar.warning(
                title='请选择店铺',
                content='请先在店铺列表中勾选要应用模板的店铺（点击左侧复选框）',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        
        reply = QMessageBox.question(
            self, '确认应用',
            f'确定将模板 "{template_name}" 应用到选中的 {len(shops)} 个店铺吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            for shop in shops:
                shop_key = f"{shop['channel_name']}_{shop['shop_id']}"
                self.shop_styles[shop_key] = {
                    "tone": template.get("tone", "亲切友好"),
                    "length": template.get("length", "适中"),
                    "emoji": template.get("emoji", "偶尔使用"),
                    "address": template.get("address", "亲"),
                    "description": template.get("description", ""),
                    "template_name": template_name
                }
            
            style_config = self._build_style_config()
            set_config("shop_owner_style", style_config, save=True)
            
            self.refresh_shop_table()
            
            InfoBar.success(
                title='应用成功',
                content=f'模板 "{template_name}" 已应用到 {len(shops)} 个店铺',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def delete_selected_template(self):
        """删除选中的模板"""
        item = self.template_list.currentItem()
        if not item:
            InfoBar.warning(
                title='请选择模板',
                content='请先选择要删除的风格模板',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            return
        
        template_id = item.data(Qt.ItemDataRole.UserRole)
        if not template_id or template_id not in self.style_templates:
            return
        
        template_name = self.style_templates[template_id].get("name", "未命名")
        
        reply = QMessageBox.question(
            self, '确认删除',
            f'确定删除风格模板 "{template_name}" 吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            del self.style_templates[template_id]
            set_config("style_templates", self.style_templates, save=True)
            
            self.load_style_templates()
            
            InfoBar.success(
                title='删除成功',
                content=f'风格模板 "{template_name}" 已删除',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )

    def _get_selected_shops(self) -> list:
        """获取选中的店铺列表"""
        selected = []
        for row in range(self.shop_table.rowCount()):
            item = self.shop_table.item(row, 0)
            if item and item.checkState() == Qt.CheckState.Checked:
                shop = {
                    'channel_name': self.shop_table.item(row, 0).data(Qt.ItemDataRole.UserRole),
                    'shop_id': self.shop_table.item(row, 1).data(Qt.ItemDataRole.UserRole),
                    'shop_name': self.shop_table.item(row, 2).text()
                }
                selected.append(shop)
        return selected


class ShopStyleDialog(QDialog):
    """店铺风格设置对话框"""
    
    def __init__(self, shop_name: str, existing_style: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"设置风格 - {shop_name}")
        self.setModal(True)
        self.resize(450, 400)
        
        layout = QFormLayout(self)
        layout.setSpacing(15)
        
        self.tone_combo = ComboBox(self)
        self.tone_combo.addItems(["专业正式", "亲切友好", "简洁高效", "热情活泼", "稳重可靠"])
        if existing_style.get("tone"):
            idx = self.tone_combo.findText(existing_style["tone"])
            if idx >= 0:
                self.tone_combo.setCurrentIndex(idx)
        layout.addRow("语气风格:", self.tone_combo)
        
        self.length_combo = ComboBox(self)
        self.length_combo.addItems(["简短", "适中", "详细"])
        if existing_style.get("length"):
            idx = self.length_combo.findText(existing_style["length"])
            if idx >= 0:
                self.length_combo.setCurrentIndex(idx)
        layout.addRow("回复长度:", self.length_combo)
        
        self.emoji_combo = ComboBox(self)
        self.emoji_combo.addItems(["不使用", "偶尔使用", "经常使用"])
        if existing_style.get("emoji"):
            idx = self.emoji_combo.findText(existing_style["emoji"])
            if idx >= 0:
                self.emoji_combo.setCurrentIndex(idx)
        layout.addRow("表情使用:", self.emoji_combo)
        
        self.address_combo = ComboBox(self)
        self.address_combo.addItems(["亲", "您", "你", "老板", "不使用称呼"])
        if existing_style.get("address"):
            idx = self.address_combo.findText(existing_style["address"])
            if idx >= 0:
                self.address_combo.setCurrentIndex(idx)
        layout.addRow("称呼方式:", self.address_combo)
        
        self.desc_edit = TextEdit(self)
        self.desc_edit.setPlaceholderText("描述该店铺的专属风格...")
        self.desc_edit.setFixedHeight(80)
        if existing_style.get("description"):
            self.desc_edit.setPlainText(existing_style["description"])
        layout.addRow("风格描述:", self.desc_edit)
        
        btn_layout = QHBoxLayout()
        self.ok_btn = PrimaryPushButton("确定", self)
        self.cancel_btn = PushButton("取消", self)
        btn_layout.addStretch()
        btn_layout.addWidget(self.cancel_btn)
        btn_layout.addWidget(self.ok_btn)
        layout.addRow(btn_layout)
        
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
    
    def get_style_config(self) -> dict:
        return {
            "tone": self.tone_combo.currentText(),
            "length": self.length_combo.currentText(),
            "emoji": self.emoji_combo.currentText(),
            "address": self.address_combo.currentText(),
            "description": self.desc_edit.toPlainText().strip(),
        }