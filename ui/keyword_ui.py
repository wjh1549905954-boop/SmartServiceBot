# 关键词管理界面

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QVBoxLayout, QWidget, QLabel, 
                            QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
                            QInputDialog, QMessageBox, QCheckBox)
from PySide6.QtGui import QFont, QIcon, QColor, QPalette
from qfluentwidgets import (SubtitleLabel, CaptionLabel, BodyLabel,
                           PrimaryPushButton, PushButton,
                           ScrollArea, FluentIcon as FIF,
                           TableWidget, LineEdit, TextEdit, MessageBoxBase,
                           InfoBar, InfoBarPosition, ComboBox, SearchLineEdit)
from database.db_manager import db_manager
from config import get_config, set_config, save_config
from ui.design_system import DesignIcons, DesignColors, DesignFonts


class KeywordTableWidget(TableWidget):
    """关键词表格组件"""
    
    edit_clicked = Signal(str)
    delete_clicked = Signal(str)
    edit_reply_clicked = Signal(str)
    reply_changed = Signal(str, str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.checkboxes = []
        self.setupTable()
        
    def setupTable(self):
        self.setColumnCount(5)
        self.setHorizontalHeaderLabels(['选择', '关键词', '触发回复语句', '适用店铺', '操作'])
        
        self.setAlternatingRowColors(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self.verticalHeader().setVisible(False)
        self.cellDoubleClicked.connect(self._on_cell_double_clicked)
        
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        
        self.setColumnWidth(0, 50)
        self.setColumnWidth(1, 130)
        self.setColumnWidth(3, 100)
        self.setColumnWidth(4, 150)
        
        self.verticalHeader().setDefaultSectionSize(50)
        
    def addKeyword(self, keyword: str, reply: str = "", shop: str = "全局"):
        row = self.rowCount()
        self.insertRow(row)
        
        checkbox = QCheckBox()
        checkbox.setStyleSheet("QCheckBox { margin-left: 15px; }")
        self.checkboxes.append(checkbox)
        
        checkbox_widget = QWidget()
        checkbox_layout = QHBoxLayout(checkbox_widget)
        checkbox_layout.addWidget(checkbox)
        checkbox_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        checkbox_layout.setContentsMargins(0, 0, 0, 0)
        self.setCellWidget(row, 0, checkbox_widget)
        
        keyword_item = QTableWidgetItem(keyword)
        keyword_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        self.setItem(row, 1, keyword_item)
        
        reply_item = QTableWidgetItem(reply if reply else "亲亲，请稍等")
        reply_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        self.setItem(row, 2, reply_item)
        
        shop_item = QTableWidgetItem(shop)
        shop_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        self.setItem(row, 3, shop_item)
        
        action_widget = QWidget()
        action_layout = QHBoxLayout(action_widget)
        action_layout.setContentsMargins(5, 5, 5, 5)
        action_layout.setSpacing(5)
        action_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        delete_btn = PushButton("删除")
        delete_btn.setIcon(DesignIcons.DELETE)
        delete_btn.setFixedSize(80, 28)
        delete_btn.clicked.connect(lambda: self.delete_clicked.emit(keyword))
        
        action_layout.addWidget(delete_btn)
        action_layout.addStretch()
        self.setCellWidget(row, 4, action_widget)
    
    def getSelectedKeywords(self):
        """获取选中的关键词列表"""
        selected = []
        for i, checkbox in enumerate(self.checkboxes):
            if checkbox.isChecked():
                keyword_item = self.item(i, 1)
                if keyword_item:
                    selected.append(keyword_item.text())
        return selected
    
    def selectAll(self, checked):
        """全选/取消全选"""
        for checkbox in self.checkboxes:
            checkbox.setChecked(checked)
    
    def _on_cell_double_clicked(self, row, column):
        """双击单元格触发编辑"""
        keyword_item = self.item(row, 1)
        if not keyword_item:
            return
        keyword = keyword_item.text()
        
        if column == 1:
            self.edit_clicked.emit(keyword)
        elif column == 2:
            self.edit_reply_clicked.emit(keyword)
        
    def clearTable(self):
        self.setRowCount(0)
        self.checkboxes.clear()


class KeywordUI(QFrame):
    """关键词管理主界面"""
    
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.keywords_data = []  # 存储关键词数据
        self.setupUI()
        self.loadKeywordsFromDB()
        
    def setupUI(self):
        """设置主界面UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(25)
        
        header_widget = self.createHeaderWidget()
        
        self.table_widget = KeywordTableWidget()
        
        self.table_widget.edit_clicked.connect(self.onEditKeyword)
        self.table_widget.delete_clicked.connect(self.onDeleteKeyword)
        self.table_widget.edit_reply_clicked.connect(self.onEditReply)
        
        self.add_btn.clicked.connect(self.onAddKeyword)
        self.import_btn.clicked.connect(self.onImportKeywords)
        self.batch_edit_btn.clicked.connect(self.onBatchEditReply)
        self.batch_delete_btn.clicked.connect(self.onBatchDelete)
        self.select_all_checkbox.stateChanged.connect(self.onSelectAll)
        
        main_layout.addWidget(header_widget)
        main_layout.addWidget(self.table_widget, 1)
        
        self.setObjectName("关键词管理")
    
    def createHeaderWidget(self):
        """创建头部区域"""
        header_widget = QWidget()
        header_layout = QVBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(15)

        title_row = QWidget()
        title_layout = QHBoxLayout(title_row)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(20)

        title_label = SubtitleLabel("关键词管理")
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")

        self.stats_label = CaptionLabel("共 0 个关键词")

        title_area = QWidget()
        title_layout_inner = QVBoxLayout(title_area)
        title_layout_inner.setContentsMargins(0, 0, 0, 0)
        title_layout_inner.setSpacing(5)
        title_layout_inner.addWidget(title_label)
        title_layout_inner.addWidget(self.stats_label)

        # 设置标题区域背景为透明
        title_area.setStyleSheet(f"background: transparent;")

        # ponytail: 搜索框 - 一行过滤
        self.search_edit = SearchLineEdit(self)
        self.search_edit.setPlaceholderText("搜索关键词...")
        self.search_edit.setFixedSize(200, 40)
        self.search_edit.textChanged.connect(self._filter_table)

        self.add_btn = PrimaryPushButton("添加关键词")
        self.add_btn.setIcon(DesignIcons.ADD)
        self.add_btn.setFixedSize(120, 40)

        self.import_btn = PushButton("批量导入")
        self.import_btn.setIcon(DesignIcons.IMPORT)
        self.import_btn.setFixedSize(120, 40)

        buttons_widget = QWidget()
        buttons_layout = QHBoxLayout(buttons_widget)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        buttons_layout.setSpacing(10)
        buttons_layout.addWidget(self.import_btn)
        buttons_layout.addWidget(self.add_btn)

        title_layout.addWidget(title_area)
        title_layout.addWidget(self.search_edit)
        title_layout.addStretch()
        title_layout.addWidget(buttons_widget)

        batch_row = QWidget()
        batch_layout = QHBoxLayout(batch_row)
        batch_layout.setContentsMargins(0, 0, 0, 0)
        batch_layout.setSpacing(15)

        self.select_all_checkbox = QCheckBox("全选")
        self.select_all_checkbox.setFixedHeight(32)

        self.batch_edit_btn = PushButton("批量编辑回复")
        self.batch_edit_btn.setIcon(DesignIcons.EDIT)
        self.batch_edit_btn.setFixedHeight(32)
        self.batch_edit_btn.setMinimumWidth(130)

        self.batch_delete_btn = PushButton("批量删除")
        self.batch_delete_btn.setIcon(DesignIcons.DELETE)
        self.batch_delete_btn.setFixedHeight(32)
        self.batch_delete_btn.setMinimumWidth(110)

        batch_layout.addWidget(self.select_all_checkbox)
        batch_layout.addWidget(self.batch_edit_btn)
        batch_layout.addWidget(self.batch_delete_btn)
        batch_layout.addStretch()

        header_layout.addWidget(title_row)
        header_layout.addWidget(batch_row)

        return header_widget
    
    def loadKeywordsFromDB(self):
        """从数据库加载关键词数据"""
        try:
            # 从数据库获取所有关键词
            keywords = db_manager.get_all_keywords()
            self.keywords_data = [{"keyword": kw["keyword"]} for kw in keywords]
            
            # 如果数据库为空，初始化示例关键词
            if not self.keywords_data:
                self.initializeSampleKeywords()
            
            self.refreshKeywordList()
        except Exception as e:
            print(f"加载关键词失败: {e}")
            # 如果数据库加载失败，使用示例数据
            self.initializeSampleKeywords()
    
    def initializeSampleKeywords(self):
        """初始化示例关键词到数据库 - 转人工触发词"""
        sample_keywords = [
            # 直接要求人工
            "转人工", "人工客服", "真人", "客服", "人工", "找人工", "换人工",
            "不要机器人", "不要AI", "不是真人", "跟人说话", "真人客服",
            "人工服务", "转接人工", "接人工", "叫人工", "换人",
            # 售后问题
            "退款", "退货", "换货", "售后", "转售后", "转售后客服",
            "质量问题", "破损", "坏了", "坏了", "漏发", "少发", "发错货",
            "与描述不符", "色差", "尺寸不对", "型号不对", "假货",
            # 投诉纠纷
            "投诉", "纠纷", "举报", "差评", "维权", "315", "消费者协会",
            "工商局", "市场监督管理局", "法律", "律师", "起诉",
            # 情绪激烈
            "骗人", "骗子", "欺诈", "诈骗", "坑人", "坑爹", "垃圾",
            "恶心", "无语", "气死", "愤怒", "忍无可忍",
            # 订单操作
            "取消订单", "改地址", "改电话", "改收件人", "备注",
            "催发货", "加急", "延长收货", "取消", "修改订单",
            # 发票相关
            "开发票", "开票", "发票", "增值税", "专票", "普票",
            # 特殊需求
            "过敏", "过敏了", "用不了", "没有效果", "不适",
            "好评返现", "返现", "红包", "优惠", "折扣", "赠品",
            # 平台介入
            "平台介入", "平台客服", "官方客服", "小二",
        ]
        
        for keyword in sample_keywords:
            if db_manager.add_keyword(keyword):
                self.keywords_data.append({"keyword": keyword})
        
        self.refreshKeywordList()
    
    def _filter_table(self, text: str):
        """ponytail: 一行过滤 - 遍历表格行，隐藏不匹配的行"""
        table = self.table_widget.table if hasattr(self.table_widget, "table") else self.table_widget
        for row in range(table.rowCount()):
            kw_item = table.item(row, 0)
            reply_item = table.item(row, 1) if table.columnCount() > 1 else None
            kw = kw_item.text().lower() if kw_item else ""
            reply = reply_item.text().lower() if reply_item else ""
            match = text.lower() in kw or text.lower() in reply
            table.setRowHidden(row, not match if text else False)

    def refreshKeywordList(self):
        """刷新关键词列表"""
        self.table_widget.clearTable()
        
        keyword_replies = get_config("keyword_replies", {})
        if not isinstance(keyword_replies, dict):
            keyword_replies = {}
        global_replies = keyword_replies.get("global", {})
        
        for keyword_data in self.keywords_data:
            keyword = keyword_data["keyword"]
            reply = global_replies.get(keyword, keyword_data.get("reply", ""))
            self.table_widget.addKeyword(keyword, reply, "全局")
        
        self.updateStats()
    
    def updateStats(self):
        """更新统计信息"""
        total_count = len(self.keywords_data)
        self.stats_label.setText(f"共 {total_count} 个关键词")
    
    def onEditKeyword(self, keyword: str):
        """编辑关键词回调"""
        keyword_replies = get_config("keyword_replies", {})
        if not isinstance(keyword_replies, dict):
            keyword_replies = {}
        global_replies = keyword_replies.get("global", {})
        current_reply = global_replies.get(keyword, "亲亲，请稍等")
        
        new_keyword, ok1 = QInputDialog.getText(
            self, '编辑关键词', '请修改关键词:', text=keyword)
        
        if not ok1 or not new_keyword.strip():
            return
        
        new_keyword = new_keyword.strip()
        
        if new_keyword != keyword:
            if not self.updateKeyword(keyword, new_keyword):
                QMessageBox.warning(self, '失败', f'关键词修改失败!')
                return
        
        keyword_replies.setdefault("global", {})[new_keyword] = current_reply
        if new_keyword != keyword and keyword in keyword_replies.get("global", {}):
            del keyword_replies["global"][keyword]
        set_config("keyword_replies", keyword_replies, save=True)
        
        self.loadKeywordsFromDB()
        InfoBar.success(title='保存成功', content=f'关键词 "{new_keyword}" 已更新',
            orient=Qt.Orientation.Horizontal, isClosable=True,
            position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def onEditReply(self, keyword: str):
        """编辑触发回复语句"""
        keyword_replies = get_config("keyword_replies", {})
        if not isinstance(keyword_replies, dict):
            keyword_replies = {}
        global_replies = keyword_replies.get("global", {})
        current_reply = global_replies.get(keyword, "亲亲，请稍等")
        
        new_reply, ok = QInputDialog.getText(
            self, '编辑触发回复语句', 
            f'关键词 "{keyword}" 触发时回复的内容:', 
            text=current_reply)
        
        if not ok:
            return
        
        new_reply = new_reply.strip() if new_reply.strip() else "亲亲，请稍等"
        
        keyword_replies.setdefault("global", {})[keyword] = new_reply
        set_config("keyword_replies", keyword_replies, save=True)
        
        self.loadKeywordsFromDB()
        InfoBar.success(title='保存成功', content=f'关键词 "{keyword}" 的回复已更新',
            orient=Qt.Orientation.Horizontal, isClosable=True,
            position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def onSelectAll(self, state):
        """全选/取消全选"""
        checked = state == Qt.CheckState.Checked.value
        self.table_widget.selectAll(checked)
    
    def onBatchEditReply(self):
        """批量编辑触发回复语句"""
        selected_keywords = self.table_widget.getSelectedKeywords()
        
        if not selected_keywords:
            InfoBar.warning(title='请选择关键词', content='请先勾选要编辑的关键词',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
            return
        
        new_reply, ok = QInputDialog.getText(
            self, '批量编辑触发回复语句', 
            f'已选择 {len(selected_keywords)} 个关键词\n请输入统一的触发回复语句:')
        
        if not ok:
            return
        
        new_reply = new_reply.strip() if new_reply.strip() else "亲亲，请稍等"
        
        keyword_replies = get_config("keyword_replies", {})
        if not isinstance(keyword_replies, dict):
            keyword_replies = {}
        
        keyword_replies.setdefault("global", {})
        for keyword in selected_keywords:
            keyword_replies["global"][keyword] = new_reply
        
        set_config("keyword_replies", keyword_replies, save=True)
        
        self.loadKeywordsFromDB()
        InfoBar.success(title='批量编辑成功', content=f'已更新 {len(selected_keywords)} 个关键词的回复',
            orient=Qt.Orientation.Horizontal, isClosable=True,
            position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def onBatchDelete(self):
        """批量删除关键词"""
        selected_keywords = self.table_widget.getSelectedKeywords()
        
        if not selected_keywords:
            InfoBar.warning(title='请选择关键词', content='请先勾选要删除的关键词',
                orient=Qt.Orientation.Horizontal, isClosable=True,
                position=InfoBarPosition.TOP, duration=2000, parent=self)
            return
        
        reply = QMessageBox.question(
            self, '确认批量删除', 
            f'确定要删除选中的 {len(selected_keywords)} 个关键词吗？\n此操作不可恢复！',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            success_count = 0
            fail_count = 0
            
            for keyword in selected_keywords:
                try:
                    if db_manager.delete_keyword(keyword):
                        self.keywords_data = [k for k in self.keywords_data if k["keyword"] != keyword]
                        success_count += 1
                    else:
                        fail_count += 1
                except Exception as e:
                    print(f"删除关键词出错 {keyword}: {e}")
                    fail_count += 1
            
            self.refreshKeywordList()
            
            message = f'删除完成！\n成功: {success_count} 个\n失败: {fail_count} 个'
            QMessageBox.information(self, '删除结果', message)
    
    def onDeleteKeyword(self, keyword: str):
        """删除关键词回调"""
        reply = QMessageBox.question(
            self, '确认删除', 
            f'确定要删除关键词 "{keyword}" 吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                if db_manager.delete_keyword(keyword):
                    print(f"成功删除关键词: {keyword}")
                    self.keywords_data = [k for k in self.keywords_data if k["keyword"] != keyword]
                    self.refreshKeywordList()
                    InfoBar.success(title='删除成功', content=f'关键词 "{keyword}" 已删除',
                        orient=Qt.Orientation.Horizontal, isClosable=True,
                        position=InfoBarPosition.TOP, duration=2000, parent=self)
                else:
                    print(f"删除关键词失败: {keyword}")
                    InfoBar.error(title='删除失败', content=f'删除关键词 "{keyword}" 失败',
                        orient=Qt.Orientation.Horizontal, isClosable=True,
                        position=InfoBarPosition.TOP, duration=2000, parent=self)
            except Exception as e:
                print(f"删除关键词出错: {e}")
                InfoBar.error(title='错误', content=f'删除关键词时出错: {str(e)}',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
        
    def addKeyword(self, keyword: str):
        """添加新关键词"""
        try:
            # 检查关键词是否为空
            if not keyword.strip():
                print("关键词不能为空")
                return False
                
            # 添加到数据库
            if db_manager.add_keyword(keyword.strip()):
                print(f"成功添加关键词: {keyword}")
                # 添加到本地数据
                self.keywords_data.append({"keyword": keyword.strip()})
                self.refreshKeywordList()
                return True
            else:
                print(f"添加关键词失败: {keyword} (可能已存在)")
                return False
        except Exception as e:
            print(f"添加关键词出错: {e}")
            return False
    
    def removeKeyword(self, keyword: str):
        """移除关键词"""
        try:
            # 从数据库删除
            if db_manager.delete_keyword(keyword):
                # 从本地数据中移除
                self.keywords_data = [k for k in self.keywords_data if k["keyword"] != keyword]
                self.refreshKeywordList()
                return True
            else:
                return False
        except Exception as e:
            print(f"移除关键词出错: {e}")
            return False
            
    def updateKeyword(self, old_keyword: str, new_keyword: str):
        """更新关键词"""
        try:
            # 检查关键词是否为空
            if not new_keyword.strip():
                print("新关键词不能为空")
                return False
                
            # 如果没有修改，直接返回成功
            if old_keyword == new_keyword.strip():
                return True
                
            # 更新数据库
            if db_manager.update_keyword(old_keyword, new_keyword.strip()):
                print(f"成功更新关键词: {old_keyword} -> {new_keyword}")
                
                # 更新本地数据
                for i, kw_data in enumerate(self.keywords_data):
                    if kw_data["keyword"] == old_keyword:
                        self.keywords_data[i]["keyword"] = new_keyword.strip()
                        break
                
                # 刷新界面
                self.refreshKeywordList()
                return True
            else:
                print(f"更新关键词失败: {old_keyword} -> {new_keyword} (可能已存在)")
                return False
        except Exception as e:
            print(f"更新关键词出错: {e}")
            return False
    
    def reloadKeywords(self):
        """重新加载关键词数据"""
        self.loadKeywordsFromDB()
        
    def onAddKeyword(self):
        """添加关键词按钮点击事件"""
        text, ok = QInputDialog.getText(self, '添加关键词', '请输入关键词:')
        if ok and text.strip():
            if self.addKeyword(text.strip()):
                keyword_replies = get_config("keyword_replies", {})
                if not isinstance(keyword_replies, dict):
                    keyword_replies = {}
                keyword_replies.setdefault("global", {})[text.strip()] = "亲亲，请稍等"
                set_config("keyword_replies", keyword_replies, save=True)
                
                InfoBar.success(title='添加成功', content=f'关键词 "{text.strip()}" 已添加',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
            else:
                InfoBar.warning(title='添加失败', content=f'关键词 "{text.strip()}" 已存在或添加失败',
                    orient=Qt.Orientation.Horizontal, isClosable=True,
                    position=InfoBarPosition.TOP, duration=2000, parent=self)
    
    def onImportKeywords(self):
        """批量导入关键词按钮点击事件"""
        text, ok = QInputDialog.getMultiLineText(
            self, '批量导入关键词', 
            '请输入关键词，每行一个:\n(空行将被忽略)'
        )
        if ok and text.strip():
            keywords = [line.strip() for line in text.split('\n') if line.strip()]
            success_count = 0
            duplicate_count = 0
            
            keyword_replies = get_config("keyword_replies", {})
            if not isinstance(keyword_replies, dict):
                keyword_replies = {}
            
            for keyword in keywords:
                if self.addKeyword(keyword):
                    keyword_replies.setdefault("global", {})[keyword] = "亲亲，请稍等"
                    success_count += 1
                else:
                    duplicate_count += 1
            
            set_config("keyword_replies", keyword_replies, save=True)
            
            message = f'导入完成!\n成功: {success_count} 个\n重复/失败: {duplicate_count} 个'
            QMessageBox.information(self, '导入结果', message)