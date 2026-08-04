# 违禁词管理界面

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QVBoxLayout, QWidget, QLabel, 
                            QTableWidget, QTableWidgetItem, QHeaderView, QAbstractItemView,
                            QInputDialog, QMessageBox)
from PySide6.QtGui import QFont, QIcon, QColor, QPalette
from qfluentwidgets import (SubtitleLabel, CaptionLabel, BodyLabel,
                           PrimaryPushButton, PushButton,
                           ScrollArea,
                           TableWidget, SearchLineEdit)
from database.db_manager import db_manager
from ui.design_system import DesignIcons, DesignColors, DesignFonts


class ProhibitedWordTableWidget(TableWidget):
    """违禁词表格组件"""
    
    # 定义信号
    edit_clicked = Signal(str)  # 编辑按钮点击信号，传递违禁词
    delete_clicked = Signal(str)  # 删除按钮点击信号，传递违禁词
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setupTable()
        
    def setupTable(self):
        """设置表格"""
        # 设置列数和表头
        self.setColumnCount(2)
        self.setHorizontalHeaderLabels(['违禁词', '操作'])
        
        # 设置表格属性
        self.setAlternatingRowColors(True)  # 交替行颜色
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)  # 选择整行
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)  # 单选
        self.verticalHeader().setVisible(False)  # 隐藏行号
        
        # 设置列宽
        header = self.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)  # 违禁词列自动拉伸
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)   # 操作列固定宽度
        
        self.setColumnWidth(1, 250)  # 操作列
        
        # 设置行高
        self.verticalHeader().setDefaultSectionSize(50)
        
    def addWord(self, word: str):
        """添加违禁词到表格"""
        row = self.rowCount()
        self.insertRow(row)
        
        # 违禁词
        word_item = QTableWidgetItem(word)
        word_item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
        self.setItem(row, 0, word_item)
        
        # 操作按钮
        action_widget = QWidget()
        action_layout = QHBoxLayout(action_widget)
        action_layout.setContentsMargins(5, 5, 5, 5)
        action_layout.setSpacing(5)
        action_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # 编辑按钮
        edit_btn = PushButton("编辑")
        edit_btn.setIcon(DesignIcons.EDIT)
        edit_btn.setFixedSize(100, 30)
        edit_btn.clicked.connect(lambda: self.edit_clicked.emit(word))
        
        # 删除按钮
        delete_btn = PushButton("删除")
        delete_btn.setIcon(DesignIcons.DELETE)
        delete_btn.setFixedSize(100, 30)
        delete_btn.clicked.connect(lambda: self.delete_clicked.emit(word))
        
        action_layout.addWidget(edit_btn)
        action_layout.addWidget(delete_btn)
        self.setCellWidget(row, 1, action_widget)
        
    def clearTable(self):
        """清空表格"""
        self.setRowCount(0)


class ProhibitedWordsUI(QFrame):
    """违禁词管理主界面"""
    
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.words_data = []  # 存储违禁词数据
        self.setupUI()
        self.loadWordsFromDB()
        
    def setupUI(self):
        """设置主界面UI"""
        # 主布局
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(25)
        
        # 创建头部区域
        header_widget = self.createHeaderWidget()
        
        # 创建内容区域（表格）
        self.table_widget = ProhibitedWordTableWidget()
        
        # 连接表格信号
        self.table_widget.edit_clicked.connect(self.onEditWord)
        self.table_widget.delete_clicked.connect(self.onDeleteWord)
        
        # 连接按钮信号
        self.add_btn.clicked.connect(self.onAddWord)
        self.import_btn.clicked.connect(self.onImportWords)
        
        # 添加到主布局
        main_layout.addWidget(header_widget)
        main_layout.addWidget(self.table_widget, 1)
        
        # 设置对象名
        self.setObjectName("违禁词管理")
    
    def createHeaderWidget(self):
        """创建头部区域"""
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(20)
        
        # 标题
        title_label = SubtitleLabel("违禁词管理")
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")
        
        # 统计信息
        self.stats_label = CaptionLabel("共 0 个违禁词")
        
        # 左侧标题区域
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
        self.search_edit.setPlaceholderText("搜索违禁词...")
        self.search_edit.setFixedSize(200, 40)
        self.search_edit.textChanged.connect(self._filter_table)

        # 添加违禁词按钮
        self.add_btn = PrimaryPushButton("添加违禁词")
        self.add_btn.setIcon(DesignIcons.ADD)
        self.add_btn.setFixedSize(120, 40)

        # 批量导入按钮
        self.import_btn = PushButton("批量导入")
        self.import_btn.setIcon(DesignIcons.IMPORT)
        self.import_btn.setFixedSize(120, 40)

        # 按钮容器
        buttons_widget = QWidget()
        buttons_layout = QHBoxLayout(buttons_widget)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        buttons_layout.setSpacing(10)
        buttons_layout.addWidget(self.import_btn)
        buttons_layout.addWidget(self.add_btn)

        # 添加到头部布局
        header_layout.addWidget(title_area)
        header_layout.addWidget(self.search_edit)
        header_layout.addStretch()
        header_layout.addWidget(buttons_widget)
        
        return header_widget
    
    def loadWordsFromDB(self):
        """从数据库加载违禁词数据"""
        try:
            # 从数据库获取所有违禁词
            words = db_manager.get_all_prohibited_words()
            self.words_data = [{"word": w["word"]} for w in words]
            
            # 如果数据库为空，初始化示例违禁词
            if not self.words_data:
                self.initializeSampleWords()
            
            self.refreshWordList()
        except Exception as e:
            print(f"加载违禁词失败: {e}")
            # 如果数据库加载失败，使用示例数据
            self.initializeSampleWords()
    
    def initializeSampleWords(self):
        """初始化示例违禁词到数据库"""
        sample_words = [
            # 第三方平台名称（罚款10万）
            "淘宝", "天猫", "京东", "蘑菇街", "唯品会", "苏宁", "当当", "小红书",
            "闲鱼", "转转", "拼多多", "考拉", "网易严选",
            # 社交/支付平台（罚款10万）
            "微信", "QQ", "支付宝", "财付通", "云闪付",
            # 第三方平台暗示词
            "淘", "天猫同款", "京东同款", "某宝", "某东", "某猫",
            # 引导其他交易方式（罚款10万）
            "加微信", "加QQ", "加我", "加好友", "加V", "加v",
            "微信支付", "QQ钱包", "线下交易", "上门提货", "货到付款",
            "转账", "转账到", "汇款", "打款", "打钱", "发红包",
            "私聊", "私信", "站外", "外链",
            # 最系列敏感词
            "最好", "最棒", "最佳", "最好用", "最适合", "最便宜", "最低价",
            "最优惠", "最新", "最全", "最大", "最小", "最强", "最安全",
            # 绝对系列敏感词
            "绝对", "绝对好", "绝对没问题", "绝对不会", "绝对安全", "绝对正品",
            "绝对有效", "绝对可靠", "绝对放心",
            # 第一系列敏感词
            "第一", "行业第一", "排名第一", "第一名", "全国第一", "全球第一",
            "销量第一", "口碑第一", "第一品牌",
            # 全网系列敏感词
            "全网最低", "全网最便宜", "全网独家", "全网首发",
            "全网销量第一", "全网第一",
            # 终极系列敏感词
            "顶级", "极致", "终极", "巅峰", "极品", "顶级品质",
            # 唯一系列敏感词
            "唯一", "唯一选择", "唯一推荐", "独家", "独家秘方",
            # 价格系列敏感词
            "史上最低", "史上最便宜", "史无前例", "空前绝后",
            "零风险", "包赚", "稳赚", "暴利",
            # 宝贝称呼
            "宝贝", "亲宝贝",
            # 联系方式相关
            "电话号码", "手机号", "微信号", "QQ号", "座机号",
            # 刷单相关
            "刷单", "刷好评", "刷销量", "代刷", "互刷",
            # 辱骂用语
            "傻逼", "滚", "去死", "白痴", "脑残", "废物",
            "神经病", "有病", "变态", "滚蛋",
            # 诱导性词汇
            "限时免费", "免费送", "零元购", "白拿",
            "马上抢", "不买后悔", "错过再等一年",
        ]
        
        for word in sample_words:
            if db_manager.add_prohibited_word(word):
                self.words_data.append({"word": word})
        
        self.refreshWordList()
    
    def refreshWordList(self):
        """刷新违禁词列表"""
        # 清空表格
        self.table_widget.clearTable()
        
        # 添加违禁词到表格
        for word_data in self.words_data:
            self.table_widget.addWord(word_data["word"])
        
        # 更新统计信息
        self.updateStats()
    
    def updateStats(self):
        """更新统计信息"""
        total_count = len(self.words_data)
        self.stats_label.setText(f"共 {total_count} 个违禁词")

    def _filter_table(self, text: str):
        """ponytail: 一行过滤 - 遍历表格行，隐藏不匹配的行"""
        for row in range(self.table_widget.rowCount()):
            word_item = self.table_widget.item(row, 0)
            match = word_item and text.lower() in word_item.text().lower()
            self.table_widget.setRowHidden(row, not match if text else False)
    
    def onEditWord(self, word: str):
        """编辑违禁词回调"""
        text, ok = QInputDialog.getText(
            self, '编辑违禁词', 
            '请修改违禁词:', 
            text=word  # 预填充当前违禁词
        )
        
        if ok and text.strip():
            new_word = text.strip()
            
            # 如果没有修改，直接返回
            if new_word == word:
                return
                
            # 使用统一的更新方法
            if self.updateWord(word, new_word):
                QMessageBox.information(self, '成功', f'违禁词修改成功!\n"{word}" -> "{new_word}"')
            else:
                QMessageBox.warning(self, '失败', f'违禁词修改失败!\n新词 "{new_word}" 可能已存在或为空')
    
    def onDeleteWord(self, word: str):
        """删除违禁词回调"""
        # 确认删除
        reply = QMessageBox.question(
            self, '确认删除', 
            f'确定要删除违禁词 "{word}" 吗？',
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                # 从数据库删除违禁词
                if db_manager.delete_prohibited_word(word):
                    print(f"成功删除违禁词: {word}")
                    # 从本地数据中移除
                    self.words_data = [w for w in self.words_data if w["word"] != word]
                    self.refreshWordList()
                    QMessageBox.information(self, '成功', f'违禁词 "{word}" 删除成功!')
                else:
                    print(f"删除违禁词失败: {word}")
                    QMessageBox.warning(self, '失败', f'删除违禁词 "{word}" 失败!')
            except Exception as e:
                print(f"删除违禁词出错: {e}")
                QMessageBox.critical(self, '错误', f'删除违禁词时出错: {str(e)}')
    
    def addWord(self, word: str):
        """添加新违禁词"""
        try:
            # 检查违禁词是否为空
            if not word.strip():
                print("违禁词不能为空")
                return False
                
            # 添加到数据库
            if db_manager.add_prohibited_word(word.strip()):
                print(f"成功添加违禁词: {word}")
                # 添加到本地数据
                self.words_data.append({"word": word.strip()})
                self.refreshWordList()
                return True
            else:
                print(f"添加违禁词失败: {word} (可能已存在)")
                return False
        except Exception as e:
            print(f"添加违禁词出错: {e}")
            return False
    
    def removeWord(self, word: str):
        """移除违禁词"""
        try:
            # 从数据库删除
            if db_manager.delete_prohibited_word(word):
                # 从本地数据中移除
                self.words_data = [w for w in self.words_data if w["word"] != word]
                self.refreshWordList()
                return True
            else:
                return False
        except Exception as e:
            print(f"移除违禁词出错: {e}")
            return False
            
    def updateWord(self, old_word: str, new_word: str):
        """更新违禁词"""
        try:
            # 检查违禁词是否为空
            if not new_word.strip():
                print("新违禁词不能为空")
                return False
                
            # 如果没有修改，直接返回成功
            if old_word == new_word.strip():
                return True
                
            # 更新数据库
            if db_manager.update_prohibited_word(old_word, new_word.strip()):
                print(f"成功更新违禁词: {old_word} -> {new_word}")
                
                # 更新本地数据
                for i, w_data in enumerate(self.words_data):
                    if w_data["word"] == old_word:
                        self.words_data[i]["word"] = new_word.strip()
                        break
                
                # 刷新界面
                self.refreshWordList()
                return True
            else:
                print(f"更新违禁词失败: {old_word} -> {new_word} (可能已存在)")
                return False
        except Exception as e:
            print(f"更新违禁词出错: {e}")
            return False
    
    def reloadWords(self):
        """重新加载违禁词数据"""
        self.loadWordsFromDB()
        
    def onAddWord(self):
        """添加违禁词按钮点击事件"""
        text, ok = QInputDialog.getText(self, '添加违禁词', '请输入违禁词:')
        if ok and text.strip():
            if self.addWord(text.strip()):
                QMessageBox.information(self, '成功', f'违禁词 "{text.strip()}" 添加成功!')
            else:
                QMessageBox.warning(self, '失败', f'违禁词 "{text.strip()}" 添加失败，可能已存在!')
    
    def onImportWords(self):
        """批量导入违禁词按钮点击事件"""
        text, ok = QInputDialog.getMultiLineText(
            self, '批量导入违禁词', 
            '请输入违禁词，每行一个:\n(空行将被忽略)'
        )
        if ok and text.strip():
            words = [line.strip() for line in text.split('\n') if line.strip()]
            success_count = 0
            duplicate_count = 0
            
            for word in words:
                if self.addWord(word):
                    success_count += 1
                else:
                    duplicate_count += 1
            
            message = f'导入完成!\n成功: {success_count} 个\n重复/失败: {duplicate_count} 个'
            QMessageBox.information(self, '导入结果', message)