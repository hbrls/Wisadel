from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from app_state import AppSnapshot
from services.connection_info import ConnectionDetails, build_qr_matrix


class QrCodeWidget(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._matrix: list[list[bool]] | None = None
        self.setMinimumSize(320, 320)

    def set_payload(self, payload: str | None) -> None:
        self._matrix = build_qr_matrix(payload) if payload is not None else None
        self.update()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#ffffff"))
        if not self._matrix:
            return
        count = len(self._matrix)
        side = min(self.width(), self.height()) / count
        x_offset = (self.width() - side * count) / 2
        y_offset = (self.height() - side * count) / 2
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#000000"))
        for row, values in enumerate(self._matrix):
            for column, dark in enumerate(values):
                if dark:
                    painter.drawRect(
                        int(x_offset + column * side),
                        int(y_offset + row * side),
                        int(side + 1),
                        int(side + 1),
                    )


class LayoutConnectionInfo(QWidget):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        self.service_status_label = QLabel()
        layout.addWidget(self.service_status_label)
        self.last_result_label = QLabel()
        self.last_result_label.setWordWrap(True)
        layout.addWidget(self.last_result_label)
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.qr_widget = QrCodeWidget(self)
        layout.addWidget(self.qr_widget, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.ip_label = QLabel()
        layout.addWidget(self.ip_label)
        self.port_label = QLabel()
        layout.addWidget(self.port_label)
        self.url_label = QLabel()
        self.url_label.setWordWrap(True)
        layout.addWidget(self.url_label)
        self.candidates_label = QLabel()
        self.candidates_label.setWordWrap(True)
        layout.addWidget(self.candidates_label)

    def set_snapshot(self, snapshot: AppSnapshot) -> None:
        status_messages = {
            "starting": "正在启动",
            "ready": "已就绪",
            "failed": "启动失败或意外停止",
            "stopping": "正在停止",
            "stopped": "已停止",
        }
        port = f"，端口 {snapshot.port}" if snapshot.port is not None else ""
        status = status_messages.get(snapshot.http_status, snapshot.http_status)
        self.service_status_label.setText(f"服务状态：{status}{port}")
        self.last_result_label.setText(f"最近结果：{snapshot.last_result}")

    def set_details(self, details: ConnectionDetails) -> None:
        self.status_label.setText(details.message)
        self.qr_widget.set_payload(details.payload)
        self.qr_widget.setVisible(details.payload is not None)
        if details.base_url is None:
            self.ip_label.setText("IP：—")
            self.port_label.setText("端口：—")
            self.url_label.setText("baseUrl：—")
        else:
            address, port = details.base_url.removeprefix("http://").rsplit(":", 1)
            self.ip_label.setText(f"IP：{address}")
            self.port_label.setText(f"端口：{port}")
            self.url_label.setText(f"baseUrl：{details.base_url}")
        candidates = "、".join(details.candidates) if details.candidates else "无"
        self.candidates_label.setText(f"候选地址：{candidates}")
