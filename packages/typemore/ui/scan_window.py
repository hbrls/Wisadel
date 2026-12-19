from typing import Callable

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QVBoxLayout, QWidget

from app_state import AppSnapshot
from services.connection_info import ConnectionDetails
from ui.layout_connection_info import LayoutConnectionInfo


class ScanWindow(QWidget):
    def __init__(
        self,
        refresh_connection: Callable[[], ConnectionDetails],
        status_provider: Callable[[], AppSnapshot],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._refresh_connection = refresh_connection
        self._status_provider = status_provider
        self.setWindowTitle("TypeMore · 关于")
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.resize(420, 580)
        layout = QVBoxLayout(self)
        self.connection_info = LayoutConnectionInfo(self)
        layout.addWidget(self.connection_info)
        self._timer = QTimer(self)
        self._timer.setInterval(5000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()
        self.refresh()

    def update_status(self, snapshot: AppSnapshot) -> None:
        self.connection_info.set_snapshot(snapshot)

    def refresh(self) -> None:
        self.update_status(self._status_provider())
        self.connection_info.set_details(self._refresh_connection())

    def closeEvent(self, event) -> None:
        self._timer.stop()
        super().closeEvent(event)
