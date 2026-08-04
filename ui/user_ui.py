# 账号管理界面

import asyncio
from PySide6.QtCore import Qt, Signal, QThread, QTimer
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QVBoxLayout, QWidget, QSizePolicy, QLabel,
                            QInputDialog, QMessageBox, QComboBox, QDialog, QFormLayout)
from PySide6.QtGui import QFont, QIcon, QPixmap, QPainter, QPainterPath, QColor, QPalette
from qfluentwidgets import (CardWidget, SubtitleLabel, CaptionLabel, BodyLabel, 
                           PrimaryPushButton, PushButton, StrongBodyLabel, 
                           InfoBadge, ScrollArea, FluentIcon as FIF)
from database.db_manager import db_manager
from Channel.pinduoduo.pdd_login import login_pdd
from utils.logger_loguru import get_logger
from ui.design_system import DesignIcons, DesignColors, DesignFonts
import requests

logger = get_logger()

class LogoLoaderThread(QThread):
    """异步加载Logo的线程"""
    logo_loaded = Signal(QPixmap)

    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            response = requests.get(self.url, timeout=10)
            response.raise_for_status()
            
            pixmap = QPixmap()
            pixmap.loadFromData(response.content)

            if pixmap.isNull():
                raise ValueError("Loaded data is not a valid image.")

            # 创建圆形pixmap
            size = 60
            circular_pixmap = QPixmap(size, size)
            circular_pixmap.fill(Qt.GlobalColor.transparent)

            painter = QPainter(circular_pixmap)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            
            path = QPainterPath()
            path.addEllipse(0, 0, size, size)
            
            painter.setClipPath(path)
            
            # 缩放并绘制原始图片
            scaled_pixmap = pixmap.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
            painter.drawPixmap(0, 0, scaled_pixmap)
            painter.end()

            self.logo_loaded.emit(circular_pixmap)
        except Exception as e:
            logger.error(f"Failed to load logo from {self.url}: {e}")
            self.logo_loaded.emit(QPixmap())

class LoginThread(QThread):
    """登录验证线程 - 拼多多"""
    login_finished = Signal(object)

    def __init__(self, account_data):
        super().__init__()
        self.account_data = account_data
        self._loop = None

    def run(self):
        """在后台线程中执行登录"""
        try:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)

            # ponytail: 已移除淘宝分支（Channel.taobao 模块从未存在），仅保留拼多多登录
            result = self._loop.run_until_complete(
                login_pdd(
                    name=self.account_data["username"],
                    password=self.account_data["password"]
                )
            )

            self.login_finished.emit(result)
            
        except Exception as e:
            logger.error(f"登录线程异常: {e}")
            self.login_finished.emit(False)
        finally:
            if self._loop and not self._loop.is_closed():
                try:
                    pending = asyncio.all_tasks(self._loop)
                    for task in pending:
                        task.cancel()
                    if pending:
                        self._loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                except Exception as e:
                    logger.debug(f"取消待处理任务时出错: {e}")
                finally:
                    self._loop.close()
                    self._loop = None


class AccountCard(CardWidget):
    """账号卡片组件"""
    
    edit_clicked = Signal(dict)
    delete_clicked = Signal(dict)
    verify_clicked = Signal(dict)
    
    def __init__(self, account_data: dict, parent=None):
        super().__init__(parent)
        self.account_data = account_data
        self.shop_id = account_data.get("shop_id", "")
        self.shop_name = account_data.get("shop_name", "")
        self.shop_logo = account_data.get("shop_logo")
        self.account_name = account_data.get("username", "")
        self.platform = account_data.get("channel_name", "")
        self.status = self.getStatusText(account_data.get("status", 0))
        self.setupUI()
        self.connectSignals()
        self.loadLogo()
    
    def getStatusText(self, status_code: int) -> str:
        """将状态码转换为文本"""
        status_map = {
            0: "休息",
            1: "在线", 
            3: "离线",
            None: "未验证"
        }
        return status_map.get(status_code, "未知")
        
    def setupUI(self):
        """设置卡片UI"""
        self.setFixedHeight(120)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(20, 15, 20, 15)
        layout.setSpacing(20)
        
        logo_widget = self.createLogoWidget()
        info_widget = self.createInfoWidget()
        self.action_widget = self.createActionWidget()
        
        layout.addWidget(logo_widget)
        layout.addWidget(info_widget, 1)
        layout.addWidget(self.action_widget, 0)
    
    def createLogoWidget(self):
        """创建Logo显示区域"""
        self.logo_label = QLabel()
        self.logo_label.setFixedSize(65, 65)
        self.logo_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.logo_label.setStyleSheet(f"border-radius: 30px; border: 1px solid {DesignColors.CARD_BORDER}; background-color: {DesignColors.CARD_BG};")
        self.logo_label.setText("加载中...")
        return self.logo_label
    
    def loadLogo(self):
        """异步加载Logo"""
        if self.shop_logo:
            def _start():
                self.logo_loader_thread = LogoLoaderThread(self.shop_logo)
                self.logo_loader_thread.logo_loaded.connect(self.setLogo)
                self.logo_loader_thread.start()
            QTimer.singleShot(200, _start)
        else:
            self.logo_label.setText("无Logo")

    def setLogo(self, pixmap: QPixmap):
        """设置Logo"""
        if not pixmap.isNull():
            self.logo_label.setPixmap(pixmap)
        else:
            self.logo_label.setText("加载失败")
        
    def createInfoWidget(self):
        """创建信息显示区域"""
        info_widget = QWidget()
        info_layout = QVBoxLayout(info_widget)
        info_layout.setSpacing(8)
        info_layout.setContentsMargins(0, 0, 0, 0)

        first_row = QWidget()
        first_row_layout = QHBoxLayout(first_row)
        first_row_layout.setContentsMargins(0, 0, 0, 0)
        first_row_layout.setSpacing(10)
        
        shop_name_label = StrongBodyLabel(self.shop_name)
        shop_name_label.setFont(DesignFonts.subtitle())
        shop_name_label.setStyleSheet(f"color: {DesignColors.TEXT_PRIMARY};")
        
        platform_badge = InfoBadge.info(self.platform, self)
        platform_badge.setFont(QFont("Microsoft YaHei", 9))

        first_row_layout.addWidget(shop_name_label)
        first_row_layout.addWidget(platform_badge)
        first_row_layout.addStretch()
        
        second_row = self.createInfoRow("店铺ID:", self.shop_id)
        third_row = self.createInfoRow("账号:", self.account_name)
        
        info_layout.addWidget(first_row)
        info_layout.addWidget(second_row)
        info_layout.addWidget(third_row)
        info_layout.addStretch()
        
        return info_widget
    
    def createInfoRow(self, label_text: str, value_text: str):
        """创建信息行"""
        row_widget = QWidget()
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(8)
        
        label = CaptionLabel(label_text)
        label.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; font-weight: 500;")
        label.setFixedWidth(60)
        
        value = BodyLabel(value_text)
        value.setStyleSheet(f"color: {DesignColors.TEXT_PRIMARY};")
        
        row_layout.addWidget(label)
        row_layout.addWidget(value)
        row_layout.addStretch()
        
        return row_widget
    
    def createActionWidget(self):
        """创建操作区域"""
        action_widget = QWidget()
        action_layout = QVBoxLayout(action_widget)
        action_layout.setContentsMargins(0, 0, 0, 0)
        action_layout.setSpacing(10)
        action_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        status_badge = self.createStatusBadge()
        
        buttons_widget = QWidget()
        buttons_layout = QHBoxLayout(buttons_widget)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        buttons_layout.setSpacing(8)
        
        self.verify_btn = PushButton("验证")
        self.verify_btn.setIcon(DesignIcons.REFRESH)
        self.verify_btn.setFixedSize(100, 32)
        
        self.edit_btn = PushButton("编辑")
        self.edit_btn.setIcon(DesignIcons.EDIT)
        self.edit_btn.setFixedSize(100, 32)
       
        self.delete_btn = PushButton("删除")
        self.delete_btn.setIcon(DesignIcons.DELETE)
        self.delete_btn.setFixedSize(100, 32)

        buttons_layout.addWidget(self.verify_btn)
        buttons_layout.addWidget(self.edit_btn)
        buttons_layout.addWidget(self.delete_btn)
        
        action_layout.addWidget(status_badge, 0, Qt.AlignmentFlag.AlignRight)
        action_layout.addWidget(buttons_widget)
        action_layout.addStretch()
        
        return action_widget
    
    def createStatusBadge(self):
        """创建状态标签"""
        if self.status == "在线":
            status_badge = InfoBadge.success("● 在线", self)
        elif self.status == "离线":
            status_badge = InfoBadge.error("● 离线", self)
        elif self.status == "未验证":
            status_badge = InfoBadge.warning("● 未验证", self)
        elif self.status == "休息":
            status_badge = InfoBadge.info("● 休息", self)
        else:
            status_badge = InfoBadge.info(f"● {self.status}", self)
        
        status_badge.setFont(QFont("Microsoft YaHei", 9, QFont.Weight.Bold))
        return status_badge
    
    def connectSignals(self):
        """连接信号"""
        self.verify_btn.clicked.connect(lambda: self.verify_clicked.emit(self.account_data))
        self.edit_btn.clicked.connect(lambda: self.edit_clicked.emit(self.account_data))
        self.delete_btn.clicked.connect(lambda: self.delete_clicked.emit(self.account_data))
    
    def setVerifyStatus(self, is_verifying: bool):
        """设置验证状态"""
        if is_verifying:
            self.verify_btn.setText("验证中...")
            self.verify_btn.setEnabled(False)
        else:
            self.verify_btn.setText("验证")
            self.verify_btn.setEnabled(True)
    
    def updateStatus(self, new_status: int):
        """更新账号状态"""
        self.account_data["status"] = new_status
        self.status = self.getStatusText(new_status)
        
        old_badge = self.action_widget.layout().itemAt(0).widget()
        if old_badge:
            old_badge.deleteLater()
            
        new_badge = self.createStatusBadge()
        self.action_widget.layout().insertWidget(0, new_badge, 0, Qt.AlignmentFlag.AlignRight)


class UserManagerWidget(QFrame):
    """用户管理主界面"""
    
    def __init__(self, parent=None):
        super().__init__(parent=parent)
        
        # 设置背景色为全局主背景色
        self.setAutoFillBackground(True)
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Window, QColor(DesignColors.BACKGROUND))
        self.setPalette(palette)
        
        self.accounts_data = []
        self._loaded_once = False
        self._active_login_threads = []
        self.setupUI()
        QTimer.singleShot(300, self._maybeLoadOnShow)
        
    def showEvent(self, event):
        super().showEvent(event)
        self._maybeLoadOnShow()
    
    def _maybeLoadOnShow(self):
        if not self._loaded_once and self.isVisible():
            self._loaded_once = True
            self.loadAccountsFromDB()
        
    def setupUI(self):
        """设置主界面UI"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(30, 30, 30, 30)
        main_layout.setSpacing(25)
        
        header_widget = self.createHeaderWidget()
        content_widget = self.createContentWidget()
        
        self.add_btn.clicked.connect(self.onAddAccount)
        self.refresh_btn.clicked.connect(self.reloadAccounts)
        
        main_layout.addWidget(header_widget)
        main_layout.addWidget(content_widget, 1)
        
        self.setObjectName("账号管理")
    
    def createHeaderWidget(self):
        """创建头部区域"""
        header_widget = QWidget()
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(20)
        
        title_label = SubtitleLabel("账号管理")
        title_label.setFont(DesignFonts.heading())
        title_label.setStyleSheet(f"background: transparent;")
        self.stats_label = CaptionLabel("共 0 个账号")
        
        title_area = QWidget()
        title_layout = QVBoxLayout(title_area)
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(5)
        title_layout.addWidget(title_label)
        title_layout.addWidget(self.stats_label)
        
        # 设置标题区域背景为透明
        title_area.setStyleSheet(f"background: transparent;")
        
        self.add_btn = PrimaryPushButton("添加账号")
        self.add_btn.setIcon(DesignIcons.ADD)
        self.add_btn.setFixedSize(120, 40)
        
        self.refresh_btn = PushButton("刷新")
        self.refresh_btn.setIcon(DesignIcons.REFRESH)
        self.refresh_btn.setFixedSize(80, 40)
        
        buttons_widget = QWidget()
        buttons_layout = QHBoxLayout(buttons_widget)
        buttons_layout.setContentsMargins(0, 0, 0, 0)
        buttons_layout.setSpacing(10)
        buttons_layout.addWidget(self.refresh_btn)
        buttons_layout.addWidget(self.add_btn)
        
        header_layout.addWidget(title_area)
        header_layout.addStretch()
        header_layout.addWidget(buttons_widget)
        
        return header_widget
    
    def createContentWidget(self):
        """创建内容区域"""
        content_widget = QWidget()
        content_layout = QVBoxLayout(content_widget)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        content_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.scroll_area = ScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setStyleSheet("""
            ScrollArea {
                border: none;
                background-color: transparent;
            }
        """)
        
        self.accounts_container = QWidget()
        self.accounts_layout = QVBoxLayout(self.accounts_container)
        self.accounts_layout.setSpacing(15)
        self.accounts_layout.setContentsMargins(20, 20, 20, 20)
        self.accounts_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self.accounts_container.setStyleSheet("""
            QWidget {
                background-color: transparent;
                border: none;
            }
        """)
        
        self.scroll_area.setWidget(self.accounts_container)
        content_layout.addWidget(self.scroll_area)
        
        return content_widget
    
    def loadAccountsFromDB(self):
        """从数据库加载账号数据"""
        try:
            self.accounts_data = []
            
            channels = db_manager.get_all_channels()
            
            for channel in channels:
                channel_name = channel["channel_name"]
                
                shops = db_manager.get_shops_by_channel(channel_name)
                
                for shop in shops:
                    shop_id = shop["shop_id"]
                    
                    accounts = db_manager.get_accounts_by_shop(channel_name, shop_id)
                    
                    for account in accounts:
                        account_data = {
                            "channel_name": channel_name,
                            "shop_id": shop_id,
                            "shop_name": shop["shop_name"],
                            "shop_logo": shop.get("shop_logo"),
                            "user_id": account["user_id"],
                            "username": account["username"],
                            "password": account["password"],
                            "status": account["status"],
                            "cookies": account.get("cookies")
                        }
                        self.accounts_data.append(account_data)
            
            self.refreshAccountList()
            
        except Exception as e:
            logger.error(f"加载账号数据失败: {e}")

    def refreshAccountList(self):
        """刷新账号列表"""
        self.clearAccountList()
        
        for account_data in self.accounts_data:
            account_card = AccountCard(account_data)
            
            account_card.verify_clicked.connect(self.onVerifyAccount)
            account_card.edit_clicked.connect(self.onEditAccount)
            account_card.delete_clicked.connect(self.onDeleteAccount)
            
            self.accounts_layout.addWidget(account_card)
        
        self.accounts_layout.addStretch()
        self.updateStats()
    
    def clearAccountList(self):
        """清空账号列表"""
        while self.accounts_layout.count():
            child = self.accounts_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
    
    def updateStats(self):
        """更新统计信息"""
        count = len(self.accounts_data)
        self.stats_label.setText(f"共 {count} 个账号")

    def reloadAccounts(self):
        """重新加载账号"""
        self.loadAccountsFromDB()
    
    def onVerifyAccount(self, account_data: dict):
        """验证账号"""
        account_card = None
        for i in range(self.accounts_layout.count() - 1):
            widget = self.accounts_layout.itemAt(i).widget()
            if isinstance(widget, AccountCard) and widget.account_data == account_data:
                account_card = widget
                break
        
        if not account_card:
            return
            
        account_card.setVerifyStatus(True)
        
        self._cleanup_finished_threads()
        
        login_thread = LoginThread(account_data)
        login_thread.login_finished.connect(
            lambda result, t=login_thread: self.onLoginFinished(account_card, account_data, result, t)
        )
        self._active_login_threads.append(login_thread)
        login_thread.start()
    
    def _cleanup_finished_threads(self):
        """清理已完成的登录线程"""
        still_running = []
        for thread in self._active_login_threads:
            if thread.isRunning():
                still_running.append(thread)
            else:
                thread.wait(1000)
        self._active_login_threads = still_running
    
    def onLoginFinished(self, account_card: AccountCard, account_data: dict, result: object, login_thread: LoginThread = None):
        """登录完成回调"""
        account_card.setVerifyStatus(False)
        
        if login_thread and login_thread in self._active_login_threads:
            self._active_login_threads.remove(login_thread)
        
        try:
            if result:
                cookies_updated = db_manager.update_account_cookies(
                    channel_name=account_data["channel_name"],
                    shop_id=account_data["shop_id"],
                    user_id=account_data["user_id"],
                    cookies=result.get("cookies")
                )
                
                status_updated = db_manager.update_account_status(
                    account_data["channel_name"],
                    account_data["shop_id"],
                    account_data["user_id"],
                    1
                )
                
                if cookies_updated and status_updated:
                    account_card.updateStatus(1)
                    QMessageBox.information(self, "验证成功", f"账号 '{account_data['username']}")
               
            else:
                db_manager.update_account_status(
                    account_data["channel_name"],
                    account_data["shop_id"],
                    account_data["user_id"],
                    3
                )
                
                account_card.updateStatus(3)
                
                QMessageBox.warning(self, "验证失败", f"账号 '{account_data['username']}' 验证失败，请检查账号密码！")
                
        except Exception as e:
            QMessageBox.critical(self, "错误", f"更新账号状态时发生错误：{str(e)}")
            
        self.reloadAccounts()

    def onAddAccount(self):
        """通过登录添加账号"""
        dialog = AddAccountDialog(self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            account_info = dialog.getAccountInfo()
            
            self.add_btn.setEnabled(False)
            self.add_btn.setText("添加中...")

            self._cleanup_finished_threads()
            
            add_thread = LoginThread(account_info)
            add_thread.login_finished.connect(
                lambda result, t=add_thread: self.onAddAccountLoginFinished(result, t)
            )
            self._active_login_threads.append(add_thread)
            add_thread.start()

    def onAddAccountLoginFinished(self, result: object, login_thread: LoginThread = None):
        """处理添加账号时的登录结果"""
        self.add_btn.setEnabled(True)
        self.add_btn.setText("添加账号")
        
        if login_thread and login_thread in self._active_login_threads:
            self._active_login_threads.remove(login_thread)

        if not result:
            QMessageBox.warning(self, "添加失败", "登录验证失败，请检查账号和密码后重试。")
            return

        try:
            channel_name = result["channel_name"]
            shop_id = result["shop_id"]
            shop_name = result["shop_name"]
            user_id = result["user_id"]
            username = result["username"]
            
            existing_account = db_manager.get_account(channel_name, shop_id, user_id)
            if existing_account:
                QMessageBox.information(self, "提示", f"账号 '{username}' 已存在于店铺 '{shop_name}' 中，无需重复添加。")
                return

            existing_shop = db_manager.get_shop(channel_name, shop_id)
            if not existing_shop:
                db_manager.add_shop(
                    channel_name=channel_name,
                    shop_id=shop_id,
                    shop_name=shop_name,
                    shop_logo=result.get("shop_logo"),
                    description=f"由登录自动添加"
                )
                logger.info(f"新店铺 '{shop_name}' 已自动添加。")

            success = db_manager.add_account(
                channel_name=channel_name,
                shop_id=shop_id,
                username=username,
                password=result["password"],
                user_id=result.get("user_id"),
                cookies=result.get("cookies")
            )

            if success:
                QMessageBox.information(self, "成功", f"账号 '{username}' 已成功添加到店铺 '{shop_name}'！")
                self.reloadAccounts()
            else:
                QMessageBox.warning(self, "失败", "账号添加失败，数据写入时发生错误。")

        except Exception as e:
            QMessageBox.critical(self, "严重错误", f"添加账号过程中发生严重错误：{str(e)}")
            logger.error(f"添加账号过程中发生错误: {e}")
    
    def onEditAccount(self, account_data: dict):
        """编辑账号回调"""
        dialog = EditAccountDialog(account_data, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            new_data = dialog.getAccountData()
            try:
                username_changed = new_data["username"] != account_data["username"]
                password_changed = new_data["password"] != account_data["password"]
                status_changed = new_data["status"] != account_data["status"]

                if not (username_changed or password_changed or status_changed):
                    QMessageBox.information(self, "提示", "账号信息未发生变化。")
                    return

                update_info_success = True
                update_status_success = True

                if username_changed or password_changed:
                    update_info_success = db_manager.update_account_info(
                        channel_name=new_data["channel_name"],
                        shop_id=new_data["shop_id"],
                        user_id=new_data["user_id"],
                        username=new_data["username"],
                        password=new_data["password"],
                        cookies=account_data.get("cookies")
                    )
                
                if status_changed:
                    update_status_success = db_manager.update_account_status(
                        channel_name=new_data["channel_name"],
                        shop_id=new_data["shop_id"],
                        user_id=new_data["user_id"],
                        status=new_data["status"]
                    )
                
                if update_info_success and update_status_success:
                    QMessageBox.information(self, "成功", "账号信息更新成功！")
                    self.reloadAccounts()
                else:
                    error_parts = []
                    if not update_info_success:
                        error_parts.append("基本信息(用户名/密码)")
                    if not update_status_success:
                        error_parts.append("状态")
                    error_message = f"更新以下信息失败: {', '.join(error_parts)}。\n数据库未找到对应条目或发生错误，请检查日志。"
                    QMessageBox.warning(self, "更新失败", error_message)
                
            except Exception as e:
                QMessageBox.critical(self, "错误", f"更新账号信息时发生错误：{str(e)}")
    
    def onDeleteAccount(self, account_data: dict):
        """删除账号回调"""
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定要删除账号 '{account_data['username']}' 吗？\n"
            f"店铺：{account_data['shop_name']}\n"
            "此操作不可撤销！",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            try:
                success = db_manager.delete_account(
                    account_data["channel_name"],
                    account_data["shop_id"],
                    account_data["user_id"]
                )
                
                if success:
                    QMessageBox.information(self, "成功", "账号删除成功！")
                    self.reloadAccounts()
                else:
                    QMessageBox.warning(self, "失败", "账号删除失败！")
                    
            except Exception as e:
                QMessageBox.critical(self, "错误", f"删除账号时发生错误：{str(e)}")


class EditAccountDialog(QDialog):
    """编辑账号对话框"""
    
    def __init__(self, account_data: dict, parent=None):
        super().__init__(parent)
        self.account_data = account_data
        self.setWindowTitle("编辑账号")
        self.setModal(True)
        self.resize(400, 350)
        self.setupUI()
    
    def setupUI(self):
        """设置对话框UI"""
        from qfluentwidgets import LineEdit, ComboBox
        
        layout = QFormLayout(self)
        
        self.channel_label = QLabel(self.account_data["channel_name"])
        self.channel_label.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; font-weight: bold;")
        layout.addRow("渠道:", self.channel_label)
        
        shop_info = f"{self.account_data['shop_name']} ({self.account_data['shop_id']})"
        self.shop_label = QLabel(shop_info)
        self.shop_label.setStyleSheet(f"color: {DesignColors.TEXT_SECONDARY}; font-weight: bold;")
        layout.addRow("店铺:", self.shop_label)
        
        self.username_edit = LineEdit()
        self.username_edit.setText(self.account_data["username"])
        self.username_edit.setPlaceholderText("请输入用户名")
        layout.addRow("用户名:", self.username_edit)
        
        self.password_edit = LineEdit()
        self.password_edit.setText(self.account_data["password"])
        self.password_edit.setEchoMode(LineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("输入新密码")
        
        self.show_password_btn = PushButton("显示")
        self.show_password_btn.setFixedSize(60, 32)
        self.show_password_btn.clicked.connect(self.togglePasswordVisibility)
        
        password_container = QWidget()
        password_layout = QHBoxLayout(password_container)
        password_layout.setContentsMargins(0, 0, 0, 0)
        password_layout.addWidget(self.password_edit)
        password_layout.addWidget(self.show_password_btn)
        
        layout.addRow("密码:", password_container)
        
        self.status_combo = ComboBox()
        status_options = [
            ("休息", 0),
            ("在线", 1), 
            ("离线", 3),
            ("未验证", None)
        ]
        
        current_status_index = 0
        for i, (text, value) in enumerate(status_options):
            self.status_combo.addItem(text)
            self.status_combo.setItemData(i, value)
            if value == self.account_data["status"]:
                current_status_index = i
        
        self.status_combo.setCurrentIndex(current_status_index)
        layout.addRow("状态:", self.status_combo)
        
        from qfluentwidgets import PrimaryPushButton
        buttons_layout = QHBoxLayout()
        self.ok_btn = PrimaryPushButton("确定")
        self.cancel_btn = PushButton("取消")
        
        buttons_layout.addStretch()
        buttons_layout.addWidget(self.cancel_btn)
        buttons_layout.addWidget(self.ok_btn)
        
        layout.addRow(buttons_layout)
        
        self.ok_btn.clicked.connect(self.validateAndAccept)
        self.cancel_btn.clicked.connect(self.reject)
    
    def togglePasswordVisibility(self):
        """切换密码显示/隐藏"""
        from qfluentwidgets import LineEdit
        if self.password_edit.echoMode() == LineEdit.EchoMode.Password:
            self.password_edit.setEchoMode(LineEdit.EchoMode.Normal)
            self.show_password_btn.setText("隐藏")
        else:
            self.password_edit.setEchoMode(LineEdit.EchoMode.Password)
            self.show_password_btn.setText("显示")
    
    def validateAndAccept(self):
        """验证输入并接受"""
        if not self.username_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "用户名不能为空！")
            return
            
        if not self.password_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "密码不能为空！")
            return
            
        self.accept()
    
    def getAccountData(self) -> dict:
        """获取编辑后的账号数据"""
        return {
            "channel_name": self.account_data["channel_name"],
            "shop_id": self.account_data["shop_id"],
            "shop_name": self.account_data["shop_name"],
            "user_id": self.account_data["user_id"],
            "username": self.username_edit.text().strip(),
            "password": self.password_edit.text().strip(),
            "status": self.status_combo.currentData()
        }


class AddAccountDialog(QDialog):
    """添加账号对话框（通过登录，支持多平台）"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("通过登录添加账号")
        self.setModal(True)
        self.resize(400, 280)
        self.setupUI()
    
    def setupUI(self):
        """设置对话框UI"""
        from qfluentwidgets import LineEdit, PrimaryPushButton, PushButton, ComboBox

        layout = QFormLayout(self)
        layout.setSpacing(15)
        
        self.platform_combo = ComboBox(self)
        self.platform_combo.addItem("拼多多 (pinduoduo)")
        self.platform_combo.setCurrentIndex(0)
        self.platform_combo.setFixedSize(300, 32)
        layout.addRow("平台:", self.platform_combo)
        
        self.username_edit = LineEdit(self)
        self.username_edit.setPlaceholderText("请输入账号用户名")
        self.username_edit.setFixedSize(300, 32)
        self.password_edit = LineEdit(self)
        self.password_edit.setEchoMode(LineEdit.EchoMode.Password)
        self.password_edit.setPlaceholderText("请输入密码")
        self.password_edit.setFixedSize(300, 32)
        layout.addRow("用户名:", self.username_edit)
        layout.addRow("密码:", self.password_edit)
        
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
        if not self.username_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "用户名不能为空！")
            return
            
        if not self.password_edit.text().strip():
            QMessageBox.warning(self, "输入错误", "密码不能为空！")
            return
            
        self.accept()
        
    def getAccountInfo(self) -> dict:
        """获取账号信息"""
        return {
            "channel_name": "pinduoduo",
            "username": self.username_edit.text().strip(),
            "password": self.password_edit.text().strip()
        }