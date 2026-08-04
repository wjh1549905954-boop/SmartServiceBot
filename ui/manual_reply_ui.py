"""
人工回复管理界面
展示需要人工回复的用户列表，支持开始/完成人工回复
"""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QFrame, QVBoxLayout, QHBoxLayout, QWidget, 
                            QTableWidget, QTableWidgetItem, QHeaderView, 
                            QAbstractItemView, QMessageBox)
from PySide6.QtGui import QFont, QColor
from qfluentwidgets import (SubtitleLabel, CaptionLabel, BodyLabel, 
                           PrimaryPushButton, PushButton, 
                           ScrollArea,
                           InfoBar, InfoBarPosition)
from ui.design_system import DesignIcons, DesignColors, apply_table_style
from database import db_manager
from utils.logger_loguru import get_logger


class ManualReplyWidget(QFrame):
    """人工回复管理界面"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.logger = get_logger("ManualReplyWidget")
        self.setup_ui()
        self.load_sessions()
        
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.load_sessions)
        self.refresh_timer.start(5000)
    
    def setup_ui(self):
        self.setObjectName("manualReplyUI")
        
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(15)
        
        header_widget = self.create_header()
        main_layout.addWidget(header_widget)
        
        self.sessions_table = QTableWidget(self)
        self.sessions_table.setColumnCount(6)
        self.sessions_table.setHorizontalHeaderLabels(['消费者', '店铺', '触发原因', '触发内容', '时间', '操作'])
        self.sessions_table.setAlternatingRowColors(True)
        self.sessions_table.verticalHeader().setVisible(False)
        self.sessions_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sessions_table.setMinimumHeight(300)
        
        header = self.sessions_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Fixed)
        self.sessions_table.setColumnWidth(0, 120)
        self.sessions_table.setColumnWidth(1, 100)
        self.sessions_table.setColumnWidth(4, 150)
        self.sessions_table.setColumnWidth(5, 200)
        
        main_layout.addWidget(self.sessions_table)
        
        hint_label = CaptionLabel("提示：点击'开始处理'暂停自动回复，人工回复后点击'完成'恢复自动回复。若已在后台回复，直接点击'完成'清除标记即可。", self)
        main_layout.addWidget(hint_label)
    
    def create_header(self):
        """创建头部区域"""
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        
        title_label = SubtitleLabel("人工回复管理", self)
        
        self.stats_label = CaptionLabel("待处理: 0 个", self)
        
        title_area = QWidget()
        title_layout = QVBoxLayout(title_area)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(5)
        title_layout.addWidget(title_label)
        title_layout.addWidget(self.stats_label)
        
        self.refresh_btn = PushButton("刷新", self)
        self.refresh_btn.setIcon(DesignIcons.REFRESH)
        self.refresh_btn.setFixedSize(100, 35)
        self.refresh_btn.clicked.connect(self.load_sessions)
        
        header_layout.addWidget(title_area)
        header_layout.addStretch()
        header_layout.addWidget(self.refresh_btn)
        
        return header_widget
    
    def load_sessions(self):
        """加载待处理的人工回复会话"""
        try:
            sessions = db_manager.get_pending_manual_reply_sessions()
            
            self.sessions_table.setRowCount(0)
            
            for session in sessions:
                row = self.sessions_table.rowCount()
                self.sessions_table.insertRow(row)
                self.sessions_table.setRowHeight(row, 45)
                
                consumer_name = session.get('consumer_name') or session.get('from_uid', '未知')
                consumer_item = QTableWidgetItem(consumer_name)
                consumer_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.sessions_table.setItem(row, 0, consumer_item)
                
                shop_id = session.get('shop_id', '未知')
                shop_item = QTableWidgetItem(shop_id)
                shop_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.sessions_table.setItem(row, 1, shop_item)
                
                reason = session.get('trigger_reason', '')
                reason_item = QTableWidgetItem(reason[:50] + '...' if len(reason) > 50 else reason)
                reason_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.sessions_table.setItem(row, 2, reason_item)
                
                content = session.get('trigger_content', '')
                content_item = QTableWidgetItem(content[:50] + '...' if len(content) > 50 else content)
                content_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.sessions_table.setItem(row, 3, content_item)
                
                created_at = session.get('created_at', '')
                time_item = QTableWidgetItem(created_at[:19] if created_at else '')
                time_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                self.sessions_table.setItem(row, 4, time_item)
                
                session_id = session.get('id')
                action_widget = QWidget()
                action_layout = QHBoxLayout(action_widget)
                action_layout.setContentsMargins(5, 5, 5, 5)
                action_layout.setSpacing(5)
                
                status = session.get('status', 0)
                
                if status == 0:
                    start_btn = PrimaryPushButton("开始处理", self)
                    start_btn.setIcon(DesignIcons.PLAY)
                    start_btn.setFixedSize(80, 28)
                    start_btn.clicked.connect(lambda checked, sid=session_id: self.start_manual_reply(sid))
                    action_layout.addWidget(start_btn)
                    
                    complete_btn = PushButton("完成", self)
                    complete_btn.setIcon(DesignIcons.CHECK)
                    complete_btn.setFixedSize(60, 28)
                    complete_btn.clicked.connect(lambda checked, sid=session_id: self.complete_manual_reply(sid))
                    action_layout.addWidget(complete_btn)
                elif status == 1:
                    complete_btn = PushButton("完成", self)
                    complete_btn.setIcon(DesignIcons.CHECK)
                
                action_layout.addStretch()
                self.sessions_table.setCellWidget(row, 5, action_widget)
            
            pending_count = len([s for s in sessions if s.get('status') == 0])
            processing_count = len([s for s in sessions if s.get('status') == 1])
            self.stats_label.setText(f"待处理: {pending_count} 个 | 正在处理: {processing_count} 个")
            
        except Exception as e:
            self.logger.error(f"加载人工回复会话失败: {e}")
    
    def start_manual_reply(self, session_id: int):
        """开始人工回复"""
        try:
            success = db_manager.start_manual_reply(session_id)
            if success:
                self.load_sessions()
                InfoBar.success(title='已开始处理', content='该消费者的自动回复已暂停',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            else:
                InfoBar.error(title='操作失败', content='无法开始处理',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
        except Exception as e:
            self.logger.error(f"开始人工回复失败: {e}")
            InfoBar.error(title='操作失败', content=str(e),
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def complete_manual_reply(self, session_id: int):
        """完成人工回复"""
        try:
            success = db_manager.complete_manual_reply(session_id)
            if success:
                self.load_sessions()
                InfoBar.success(title='已完成', content='人工回复已完成，自动回复已恢复',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            else:
                InfoBar.error(title='操作失败', content='无法完成',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
        except Exception as e:
            self.logger.error(f"完成人工回复失败: {e}")
            InfoBar.error(title='操作失败', content=str(e),
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def showEvent(self, event):
        """显示时刷新数据"""
        super().showEvent(event)
        self.load_sessions()
    
    def hideEvent(self, event):
        """隐藏时停止刷新"""
        super().hideEvent(event)
        self.refresh_timer.stop()
    
    def show(self):
        """显示时启动刷新"""
        super().show()
        if not self.refresh_timer.isActive():
            self.refresh_timer.start(5000)