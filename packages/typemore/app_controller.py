import os

from loguru import logger
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QMessageBox

from app_state import AppState
from native import accessibility
from services.connection_info import discover_connection, unavailable_connection
from services.http_server import start_http_server
from services.typemore_service import TypeMoreService
from ui.scan_window import ScanWindow
from ui.system_tray import SystemTray


class AppEvents(QObject):
    input_completed = Signal()


class AppController(QObject):
    def __init__(self, app) -> None:
        super().__init__()
        self._app = app
        self._state = AppState()
        self._events = AppEvents()
        self.typemore_service = TypeMoreService(
            self._state,
            on_result=self._events.input_completed.emit,
        )
        self._http_server = None
        logger.info("创建 SystemTray pid={}", os.getpid())
        self._tray = SystemTray()
        logger.info("SystemTray 已创建 pid={}", os.getpid())
        self._scan_window: ScanWindow | None = None
        self._quitting = False
        self._quit_finalized = False

        self._events.input_completed.connect(self._refresh_status)
        self._tray.enable_requested.connect(self._enable_input)
        self._tray.disable_requested.connect(self.typemore_service.disable_input)
        self._tray.permission_requested.connect(self._request_permission)
        self._tray.permission_check_requested.connect(self._refresh_permission_status)
        self._tray.scan_requested.connect(self.open_scan_window)
        self._tray.quit_requested.connect(self.request_quit)
        self._app.aboutToQuit.connect(self._about_to_quit)

    def start(self) -> None:
        logger.info("AppController.start 开始 pid={}", os.getpid())
        self._refresh_permission_status()
        self._state.mark_starting()
        logger.info("启动 HTTP 前 pid={}", os.getpid())
        self._http_server, port = start_http_server(self.typemore_service)
        logger.info("HTTP 已就绪 port={} pid={}", port, os.getpid())
        self._state.mark_ready(port)
        self._refresh_status()
        logger.info("显示 SystemTray 前 pid={}", os.getpid())
        self._tray.show()
        logger.info("SystemTray 已显示 pid={}", os.getpid())

    def open_scan_window(self) -> None:
        if self._quitting:
            return
        if self._scan_window is None:
            self._scan_window = ScanWindow(self._current_connection, self._state.snapshot)
            self._scan_window.destroyed.connect(self._on_scan_destroyed)
        self._scan_window.show()
        self._scan_window.raise_()
        self._scan_window.activateWindow()
        self._scan_window.refresh()

    def request_quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        logger.warning("进入退出流程 pid={}", os.getpid())
        self._state.mark_stopping()
        self._refresh_status()
        if self._scan_window is not None:
            self._scan_window.close()
        if self._http_server is not None:
            self._http_server.should_exit = True
        self._finish_quit()

    def _enable_input(self) -> None:
        self.typemore_service.enable_input()

    def _request_permission(self) -> None:
        if self._quitting:
            return
        trusted = accessibility.request_permission()
        if trusted:
            message = "当前运行身份已获辅助功能授权。每次输入前仍会重新检查。"
        else:
            message = (
                "系统授权提示已请求。请在“系统设置 → 隐私与安全性 → 辅助功能”中"
                "允许当前 TypeMore 运行身份，然后再次启用文字输入。"
            )
        self._state.set_last_result(message)
        self._refresh_status()
        QMessageBox.information(None, "TypeMore · 辅助功能授权", message)

    def _current_connection(self):
        snapshot = self._state.snapshot()
        if snapshot.http_status != "ready" or snapshot.port is None:
            return unavailable_connection(snapshot.address_message)
        details = discover_connection(snapshot.port)
        self._state.update_connection(
            details.base_url,
            details.message,
            details.candidates,
        )
        return details

    def _refresh_status(self) -> None:
        self._refresh_permission_status()
        snapshot = self._state.snapshot()
        self._tray.update_snapshot(snapshot)
        if self._scan_window is not None:
            self._scan_window.update_status(snapshot)

    def _refresh_permission_status(self) -> None:
        """静默查询系统，仅更新菜单文字，不保存可供写入决策的授权缓存。"""
        trusted = accessibility.is_trusted()
        self._tray.update_permission_status(trusted)
        logger.info("刷新辅助功能菜单 trusted={}", trusted)

    def _on_scan_destroyed(self, *args) -> None:
        self._scan_window = None

    def _finish_quit(self) -> None:
        if self._quit_finalized:
            return
        self._quit_finalized = True
        self._tray.hide()
        self._app.quit()

    def _about_to_quit(self) -> None:
        if self._quit_finalized:
            return
        logger.warning("Qt aboutToQuit pid={}", os.getpid())
        self._quitting = True
        self._state.mark_stopping()
        if self._http_server is not None:
            self._http_server.should_exit = True
