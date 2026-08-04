"""
特殊用户管理界面
标注特殊用户，如白嫖用户，自动发送特定回复
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QFrame, QVBoxLayout, QHBoxLayout, QWidget, 
                            QTableWidget, QTableWidgetItem, QHeaderView, 
                            QAbstractItemView, QMessageBox, QDialog, QFormLayout)
from PySide6.QtGui import QFont, QColor, QPalette
from qfluentwidgets import (SubtitleLabel, CaptionLabel, BodyLabel, 
                           PrimaryPushButton, PushButton, LineEdit, ComboBox,
                           ScrollArea,
                           InfoBar, InfoBarPosition, TextEdit)
from database import db_manager
from utils.logger_loguru import get_logger
from ui.design_system import DesignIcons, DesignColors, DesignFonts


class AddSpecialUserDialog(QDialog):
    """添加特殊用户对话框"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加特殊用户标记")
        self.setModal(True)
        self.resize(400, 300)
        self._load_shops()
        self.setupUI()
    
    def _load_shops(self):
        """加载已登录的店铺列表"""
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
                        "channel_name": channel_name
                    })
        except Exception as e:
            self.shops_data = []
    
    def setupUI(self):
        """设置对话框UI"""
        layout = QFormLayout(self)
        layout.setSpacing(15)
        
        self.shop_id_combo = ComboBox(self)
        if self.shops_data:
            for shop in self.shops_data:
                self.shop_id_combo.addItem(f"{shop['shop_name']} ({shop['shop_id']})", userData=shop['shop_id'])
        else:
            self.shop_id_combo.addItem("暂无已登录店铺", userData="")
        self.shop_id_combo.setFixedSize(300, 32)
        layout.addRow("店铺:", self.shop_id_combo)
        
        self.from_uid_edit = LineEdit(self)
        self.from_uid_edit.setPlaceholderText("可从日志中查看消费者UID")
        self.from_uid_edit.setFixedSize(300, 32)
        layout.addRow("消费者UID:", self.from_uid_edit)
        
        self.consumer_name_edit = LineEdit(self)
        self.consumer_name_edit.setPlaceholderText("消费者名称（可选）")
        self.consumer_name_edit.setFixedSize(300, 32)
        layout.addRow("消费者名称:", self.consumer_name_edit)
        
        self.tag_type_combo = ComboBox(self)
        tag_types = ["白嫖用户", "优质客户", "黑名单", "VIP客户", "其他"]
        for tag in tag_types:
            self.tag_type_combo.addItem(tag)
        self.tag_type_combo.setFixedSize(300, 32)
        layout.addRow("标记类型:", self.tag_type_combo)
        
        self.reply_action_edit = LineEdit(self)
        self.reply_action_edit.setText("🌹🌹🌹")
        self.reply_action_edit.setPlaceholderText("自动回复内容")
        self.reply_action_edit.setFixedSize(300, 32)
        layout.addRow("回复内容:", self.reply_action_edit)
        
        self.note_edit = TextEdit(self)
        self.note_edit.setPlaceholderText("备注说明（可选）")
        self.note_edit.setFixedSize(300, 60)
        layout.addRow("备注:", self.note_edit)
        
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
    
    def validateAndAccept(self):
        """验证输入并接受"""
        shop_id = self.shop_id_combo.currentData()
        if not shop_id:
            QMessageBox.warning(self, "输入错误", "请选择一个店铺！")
            return
        
        if not self.from_uid_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "消费者UID不能为空！\n可从日志界面查看消费者UID")
            return
        
        self.accept()
    
    def getUserInfo(self) -> dict:
        """获取用户信息"""
        return {
            "shop_id": self.shop_id_combo.currentData() or "",
            "from_uid": self.from_uid_edit.text().strip(),
            "consumer_name": self.consumer_name_edit.text().strip(),
            "tag_type": self.tag_type_combo.text(),
            "reply_action": self.reply_action_edit.text().strip(),
            "note": self.note_edit.toPlainText().strip(),
        }


class SpecialUserWidget(QFrame):
    """特殊用户管理界面"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = get_logger("SpecialUserWidget")
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.setup_ui()
        self.load_users()
        
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.load_users)
        self.refresh_timer.start(10000)
    
    def setup_ui(self):
        self.setObjectName("specialUserUI")
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        header_widget = self.create_header()
        main_layout.addWidget(header_widget)
        
        self.users_table = QTableWidget(self)
        self.users_table.setColumnCount(7)
        self.users_table.setHorizontalHeaderLabels(['消费者UID', '店铺ID', '标记类型', '回复内容', '备注', '时间', '操作'])
        self.users_table.setAlternatingRowColors(True)
        self.users_table.verticalHeader().setVisible(False)
        self.users_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.users_table.setMinimumHeight(300)
        
        header = self.users_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Fixed)
        self.users_table.setColumnWidth(0, 120)
        self.users_table.setColumnWidth(1, 100)
        self.users_table.setColumnWidth(2, 100)
        self.users_table.setColumnWidth(5, 150)
        self.users_table.setColumnWidth(6, 150)
        
        main_layout.addWidget(self.users_table)
        
        hint_label = CaptionLabel("提示：标记为特殊用户后，该用户发消息时会自动发送设定的回复内容。消费者UID可从日志界面查看（如：from_uid=4873212048）", self)
        main_layout.addWidget(hint_label)
    
    def create_header(self):
        """创建头部区域"""
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        
        title_label = SubtitleLabel("特殊用户管理", self)
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")
        
        self.stats_label = CaptionLabel("已标记: 0 个", self)
        
        title_area = QWidget()
        title_layout = QVBoxLayout(title_area)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(5)
        title_layout.addWidget(title_label)
        title_layout.addWidget(self.stats_label)
        
        # 设置标题区域背景为透明
        title_area.setStyleSheet(f"background: transparent;")
        
        self.add_btn = PrimaryPushButton("添加标记", self)
        self.add_btn.setIcon(DesignIcons.ADD)
        self.add_btn.setFixedSize(100, 35)
        self.add_btn.clicked.connect(self.on_add_user)
        
        self.refresh_btn = PushButton("刷新", self)
        self.refresh_btn.setIcon(DesignIcons.REFRESH)
        self.refresh_btn.setFixedSize(80, 35)
        self.refresh_btn.clicked.connect(self.load_users)
        
        header_layout.addWidget(title_area)
        header_layout.addStretch()
        header_layout.addWidget(self.add_btn)
        header_layout.addWidget(self.refresh_btn)
        
        return header_widget
    
    def load_users(self):
        """加载特殊用户列表"""
        try:
            users = db_manager.get_all_special_users()
            
            self.users_table.setRowCount(0)
            
            for user in users:
                row = self.users_table.rowCount()
                self.users_table.insertRow(row)
                self.users_table.setRowHeight(row, 45)
                
                from_uid = user.get('from_uid', '未知')
                from_uid_item = QTableWidgetItem(from_uid)
                from_uid_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.users_table.setItem(row, 0, from_uid_item)
                
                shop_id = user.get('shop_id', '未知')
                shop_item = QTableWidgetItem(shop_id)
                shop_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.users_table.setItem(row, 1, shop_item)
                
                tag_type = user.get('tag_type', '')
                tag_item = QTableWidgetItem(tag_type)
                tag_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.users_table.setItem(row, 2, tag_item)
                
                reply_action = user.get('reply_action', '')
                reply_item = QTableWidgetItem(reply_action[:30] + '...' if len(reply_action) > 30 else reply_action)
                reply_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.users_table.setItem(row, 3, reply_item)
                
                note = user.get('note', '')
                note_item = QTableWidgetItem(note[:30] + '...' if len(note) > 30 else note)
                note_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.users_table.setItem(row, 4, note_item)
                
                created_at = user.get('created_at', '')
                time_item = QTableWidgetItem(created_at[:19] if created_at else '')
                time_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.users_table.setItem(row, 5, time_item)
                
                user_id = user.get('id')
                action_widget = QWidget()
                action_layout = QHBoxLayout(action_widget)
                action_layout.setContentsMargins(5, 5, 5, 5)
                action_layout.setSpacing(5)
                
                delete_btn = PushButton("删除", self)
                delete_btn.setIcon(DesignIcons.DELETE)
                delete_btn.setFixedSize(80, 28)
                delete_btn.clicked.connect(lambda checked, uid=user_id: self.on_delete_user(uid))
                action_layout.addWidget(delete_btn)
                
                action_layout.addStretch()
                self.users_table.setCellWidget(row, 6, action_widget)
            
            self.stats_label.setText(f"已标记: {len(users)} 个")
            
        except Exception as e:
            self.logger.error(f"加载特殊用户列表失败: {e}")
    
    def on_add_user(self):
        """添加特殊用户"""
        dialog = AddSpecialUserDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            user_info = dialog.getUserInfo()
            
            success = db_manager.add_special_user(
                shop_id=user_info["shop_id"],
                from_uid=user_info["from_uid"],
                consumer_name=user_info["consumer_name"],
                tag_type=user_info["tag_type"],
                reply_action=user_info["reply_action"],
                note=user_info["note"]
            )
            
            if success:
                self.load_users()
                InfoBar.success(title='添加成功', content=f'已标记用户 {user_info["from_uid"]} 为 {user_info["tag_type"]}',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            else:
                InfoBar.error(title='添加失败', content='该用户可能已被标记',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def on_delete_user(self, user_id: int):
        """删除特殊用户标记"""
        reply = QMessageBox.question(
            self,
            "确认删除",
            "确定要删除该特殊用户标记吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            success = db_manager.delete_special_user(user_id)
            if success:
                self.load_users()
                InfoBar.success(title='删除成功', content='已删除特殊用户标记',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            else:
                InfoBar.error(title='删除失败', content='无法删除',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def showEvent(self, event):
        """显示时刷新数据"""
        super().showEvent(event)
        self.load_users()
    
    def hideEvent(self, event):
        """隐藏时停止刷新"""
        super().hideEvent(event)
        self.refresh_timer.stop()
    
    def show(self):
        """显示时启动刷新"""
        super().show()
        if not self.refresh_timer.isActive():
            self.refresh_timer.start(10000)