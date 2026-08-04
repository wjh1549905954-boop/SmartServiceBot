"""
设置界面
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QFrame
from PySide6.QtGui import QFont, QColor, QPalette
from qfluentwidgets import CardWidget, SubtitleLabel, BodyLabel, PushButton, InfoBar, InfoBarPosition, LineEdit, SwitchButton, ComboBox
from utils.logger_loguru import get_logger
from config import config, get_config, set_config, save_config
from ui.design_system import DesignIcons, DesignColors, DesignFonts
import json
import os


class SettingUI(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = get_logger("SettingUI")
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.setup_ui()
        self.load_settings()
        
    def setup_ui(self):
        """初始化界面"""
        self.setObjectName("settingUI")
        self.setMinimumSize(800, 600)
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        # 标题区域
        title_layout = QHBoxLayout()
        title_label = SubtitleLabel("⚙️ 系统设置", self)
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")
        title_layout.addWidget(title_label)
        title_layout.addStretch()
        
        # 保存按钮
        self.save_btn = PushButton("💾 保存设置", self)
        self.save_btn.setIcon(DesignIcons.SAVE)
        self.save_btn.clicked.connect(self.save_settings)
        title_layout.addWidget(self.save_btn)
        
        main_layout.addLayout(title_layout)
        
        # AI模型设置卡片
        ai_card = CardWidget(self)
        ai_layout = QVBoxLayout(ai_card)
        ai_layout.setContentsMargins(20, 15, 20, 15)
        ai_layout.setSpacing(10)
        
        ai_title = SubtitleLabel("🤖 AI模型配置", self)
        ai_layout.addWidget(ai_title)
        
        # API Key
        api_layout = QHBoxLayout()
        api_layout.addWidget(BodyLabel("API Key:", self))
        self.api_key_input = LineEdit(self)
        self.api_key_input.setPlaceholderText("请输入API Key")
        self.api_key_input.setEchoMode(LineEdit.EchoMode.Password)
        api_layout.addWidget(self.api_key_input)
        ai_layout.addLayout(api_layout)
        
        # API Base
        base_layout = QHBoxLayout()
        base_layout.addWidget(BodyLabel("API Base:", self))
        self.api_base_input = LineEdit(self)
        self.api_base_input.setPlaceholderText("https://api.example.com")
        base_layout.addWidget(self.api_base_input)
        ai_layout.addLayout(base_layout)
        
        # 模型选择
        model_layout = QHBoxLayout()
        model_layout.addWidget(BodyLabel("模型:", self))
        self.model_input = LineEdit(self)
        self.model_input.setPlaceholderText("请输入模型名称，如 gpt-4、glm-4、qwen-max 等")
        model_layout.addWidget(self.model_input)
        ai_layout.addLayout(model_layout)
        
        main_layout.addWidget(ai_card)
        
        # 营业时间设置卡片
        hours_card = CardWidget(self)
        hours_layout = QVBoxLayout(hours_card)
        hours_layout.setContentsMargins(20, 15, 20, 15)
        hours_layout.setSpacing(10)
        
        hours_title = SubtitleLabel("🕐 营业时间", self)
        hours_layout.addWidget(hours_title)
        
        time_layout = QHBoxLayout()
        time_layout.addWidget(BodyLabel("开始时间:", self))
        self.start_time_combo = ComboBox(self)
        self.start_time_combo.addItems([f"{h:02d}:00" for h in range(0, 24)])
        self.start_time_combo.setFixedWidth(100)
        time_layout.addWidget(self.start_time_combo)
        
        time_layout.addSpacing(20)
        time_layout.addWidget(BodyLabel("结束时间:", self))
        self.end_time_combo = ComboBox(self)
        self.end_time_combo.addItems([f"{h:02d}:00" for h in range(0, 24)])
        self.end_time_combo.setFixedWidth(100)
        time_layout.addWidget(self.end_time_combo)
        
        time_layout.addStretch()
        hours_layout.addLayout(time_layout)
        
        main_layout.addWidget(hours_card)
        
        # 功能开关卡片
        switch_card = CardWidget(self)
        switch_layout = QVBoxLayout(switch_card)
        switch_layout.setContentsMargins(20, 15, 20, 15)
        switch_layout.setSpacing(10)
        
        switch_title = SubtitleLabel("🔧 功能开关", self)
        switch_layout.addWidget(switch_title)
        
        # 自动回复开关 - 默认开启
        autoreply_layout = QHBoxLayout()
        autoreply_layout.addWidget(BodyLabel("自动回复:", self))
        self.autoreply_switch = SwitchButton(self)
        self.autoreply_switch.setOnText("开启")
        self.autoreply_switch.setOffText("关闭")
        autoreply_layout.addWidget(self.autoreply_switch)
        autoreply_layout.addStretch()
        switch_layout.addLayout(autoreply_layout)
        
        # 违禁词过滤开关 - 默认开启
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(BodyLabel("违禁词过滤:", self))
        self.filter_switch = SwitchButton(self)
        self.filter_switch.setOnText("开启")
        self.filter_switch.setOffText("关闭")
        filter_layout.addWidget(self.filter_switch)
        filter_layout.addStretch()
        switch_layout.addLayout(filter_layout)
        
        # 关键词检测开关 - 默认开启
        keyword_layout = QHBoxLayout()
        keyword_layout.addWidget(BodyLabel("关键词检测(转人工):", self))
        self.keyword_switch = SwitchButton(self)
        self.keyword_switch.setOnText("开启")
        self.keyword_switch.setOffText("关闭")
        keyword_layout.addWidget(self.keyword_switch)
        keyword_layout.addStretch()
        switch_layout.addLayout(keyword_layout)
        
        # 启动时自动开启自动回复
        auto_start_layout = QHBoxLayout()
        auto_start_layout.addWidget(BodyLabel("启动时自动开启自动回复:", self))
        self.auto_start_switch = SwitchButton(self)
        self.auto_start_switch.setOnText("开启")
        self.auto_start_switch.setOffText("关闭")
        auto_start_layout.addWidget(self.auto_start_switch)
        auto_start_layout.addStretch()
        switch_layout.addLayout(auto_start_layout)
        
        # 商品推荐开关 - 默认开启
        goods_layout = QHBoxLayout()
        goods_layout.addWidget(BodyLabel("商品推荐:", self))
        self.goods_switch = SwitchButton(self)
        self.goods_switch.setOnText("开启")
        self.goods_switch.setOffText("关闭")
        goods_layout.addWidget(self.goods_switch)
        goods_layout.addStretch()
        switch_layout.addLayout(goods_layout)
        
        main_layout.addWidget(switch_card)
        
        # 添加伸缩项
        main_layout.addStretch()

    def load_settings(self):
        """加载设置"""
        try:
            # 使用统一的config模块加载配置
            llm = get_config("llm", {})
            self.api_key_input.setText(llm.get("api_key", ""))
            self.api_base_input.setText(llm.get("api_base", ""))
            self.model_input.setText(llm.get("model_name", ""))
            
            hours = get_config("business_hours", {})
            start_time = hours.get("start", "08:00")
            end_time = hours.get("end", "23:00")
            
            start_idx = self.start_time_combo.findText(start_time)
            if start_idx >= 0:
                self.start_time_combo.setCurrentIndex(start_idx)
            else:
                self.start_time_combo.setCurrentText("08:00")
            
            end_idx = self.end_time_combo.findText(end_time)
            if end_idx >= 0:
                self.end_time_combo.setCurrentIndex(end_idx)
            else:
                self.end_time_combo.setCurrentText("23:00")
            
            # 加载功能开关 - 默认全部开启
            features = get_config("features", {})
            
            # 自动回复 - 默认True
            autoreply_enabled = features.get("autoreply", True)
            self.autoreply_switch.setChecked(autoreply_enabled)
            
            # 违禁词过滤 - 默认True
            filter_enabled = features.get("filter_prohibited", True)
            self.filter_switch.setChecked(filter_enabled)
            
            # 关键词检测 - 默认True
            keyword_enabled = features.get("keyword_detection", True)
            self.keyword_switch.setChecked(keyword_enabled)
            
            # 启动时自动开启自动回复 - 默认True
            auto_start_enabled = features.get("auto_start_autoreply", True)
            self.auto_start_switch.setChecked(auto_start_enabled)
            
            # 商品推荐 - 默认True
            goods_enabled = features.get("goods_recommend", True)
            self.goods_switch.setChecked(goods_enabled)
            
            self.logger.info("设置已加载")
        except Exception as e:
            self.logger.error(f"加载设置失败: {e}")
            # 加载失败时设置默认值（全部开启）
            self.autoreply_switch.setChecked(True)
            self.filter_switch.setChecked(True)
            self.keyword_switch.setChecked(True)
            self.goods_switch.setChecked(True)

    def save_settings(self):
        """保存设置"""
        try:
            # 更新LLM配置
            set_config("llm", {
                "api_key": self.api_key_input.text(),
                "api_base": self.api_base_input.text(),
                "model_name": self.model_input.text()
            }, save=False)
            
            # 更新营业时间
            set_config("business_hours", {
                "start": self.start_time_combo.currentText(),
                "end": self.end_time_combo.currentText()
            }, save=False)
            
            # 更新功能开关
            set_config("features", {
                "autoreply": self.autoreply_switch.isChecked(),
                "filter_prohibited": self.filter_switch.isChecked(),
                "keyword_detection": self.keyword_switch.isChecked(),
                "auto_start_autoreply": self.auto_start_switch.isChecked(),
                "goods_recommend": self.goods_switch.isChecked()
            }, save=False)
            
            # 保存所有配置
            save_config()
            
            InfoBar.success(
                title='保存成功',
                content='设置已保存并生效',
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
            self.logger.info("设置已保存")
        except Exception as e:
            InfoBar.error(
                title='保存失败',
                content=str(e),
                orient=Qt.Orientation.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            self.logger.error(f"保存失败: {e}")