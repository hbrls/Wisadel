from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QIcon, QKeySequence
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from app_state import AppSnapshot
from resources import resource_path


class SystemTray(QSystemTrayIcon):
    enable_requested = Signal()
    disable_requested = Signal()
    permission_requested = Signal()
    permission_check_requested = Signal()
    scan_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent=None) -> None:
        icon = QIcon(str(resource_path("assets", "typemore-tray.svg")))
        icon.setIsMask(True)
        super().__init__(icon, parent)
        self.setToolTip("TypeMore")
        self._menu = QMenu()
        self._menu.aboutToShow.connect(self.permission_check_requested.emit)

        self.enable_action = QAction("启用", self._menu)
        self.enable_action.triggered.connect(self.enable_requested.emit)
        self._menu.addAction(self.enable_action)
        self.disable_action = QAction("停用", self._menu)
        self.disable_action.triggered.connect(self.disable_requested.emit)
        self._menu.addAction(self.disable_action)
        self.permission_action = QAction("辅助功能授权（未检查）", self._menu)
        self.permission_action.triggered.connect(self.permission_requested.emit)
        self._menu.addAction(self.permission_action)
        self.scan_action = QAction("关于", self._menu)
        self.scan_action.triggered.connect(self.scan_requested.emit)
        self._menu.addAction(self.scan_action)
        self._menu.addSeparator()

        self.quit_action = QAction("退出", self._menu)
        self.quit_action.setMenuRole(QAction.MenuRole.NoRole)
        self.quit_action.setShortcut(QKeySequence.StandardKey.Quit)
        self.quit_action.triggered.connect(self.quit_requested.emit)
        self._menu.addAction(self.quit_action)
        self.setContextMenu(self._menu)

    def update_snapshot(self, snapshot: AppSnapshot) -> None:
        can_operate = not snapshot.stopping and snapshot.http_status == "ready"
        self.enable_action.setEnabled(can_operate and not snapshot.enabled)
        self.disable_action.setEnabled(can_operate and snapshot.enabled)
        self.scan_action.setEnabled(not snapshot.stopping)
        self.quit_action.setEnabled(not snapshot.stopping)

    def update_permission_status(self, trusted: bool) -> None:
        status = "已授权" if trusted else "未授权"
        self.permission_action.setText(f"辅助功能授权（{status}）")
