from dataclasses import dataclass
from threading import RLock


@dataclass(frozen=True, slots=True)
class AppSnapshot:
    enabled: bool
    http_status: str
    port: int | None
    base_url: str | None
    address_message: str
    candidates: tuple[str, ...]
    last_result: str
    stopping: bool


class AppState:
    def __init__(self) -> None:
        self._lock = RLock()
        self._enabled = True
        self._http_status = "stopped"
        self._port: int | None = None
        self._base_url: str | None = None
        self._address_message = "HTTP 服务尚未启动"
        self._candidates: tuple[str, ...] = ()
        self._last_result = "文字输入已启用"
        self._stopping = False

    def snapshot(self) -> AppSnapshot:
        with self._lock:
            return AppSnapshot(
                enabled=self._enabled,
                http_status=self._http_status,
                port=self._port,
                base_url=self._base_url,
                address_message=self._address_message,
                candidates=self._candidates,
                last_result=self._last_result,
                stopping=self._stopping,
            )

    def mark_starting(self) -> None:
        with self._lock:
            self._http_status = "starting"
            self._port = None
            self._base_url = None
            self._address_message = "HTTP 服务正在启动"
            self._candidates = ()
            self._last_result = "HTTP 服务正在启动"

    def mark_ready(self, port: int) -> None:
        with self._lock:
            if self._stopping:
                return
            self._http_status = "ready"
            self._port = port
            self._base_url = None
            self._address_message = "等待刷新局域网地址"
            self._candidates = ()
            self._last_result = f"HTTP 服务已就绪，端口 {port}"

    def mark_failed(self, message: str) -> None:
        with self._lock:
            self._enabled = False
            self._http_status = "failed"
            self._port = None
            self._base_url = None
            self._address_message = message
            self._candidates = ()
            self._last_result = message

    def mark_stopping(self) -> None:
        with self._lock:
            self._stopping = True
            self._enabled = False
            self._http_status = "stopping"
            self._base_url = None
            self._address_message = "应用正在停止"
            self._candidates = ()
            self._last_result = "应用正在停止"

    def mark_stopped(self, message: str = "") -> None:
        with self._lock:
            self._enabled = False
            self._http_status = "stopped"
            self._port = None
            self._base_url = None
            self._address_message = message or "HTTP 服务已停止"
            self._candidates = ()
            self._last_result = message or "HTTP 服务已停止"

    def update_connection(
        self,
        base_url: str | None,
        message: str,
        candidates: tuple[str, ...],
    ) -> None:
        with self._lock:
            if self._http_status != "ready" or self._stopping:
                return
            self._base_url = base_url
            self._address_message = message
            self._candidates = candidates

    def set_last_result(self, message: str) -> None:
        with self._lock:
            self._last_result = message

    def enable_if_ready(self) -> bool:
        with self._lock:
            if self._stopping or self._http_status != "ready":
                return False
            self._enabled = True
            self._last_result = "文字输入已启用"
            return True

    def disable_input(self, message: str = "文字输入已停用") -> None:
        with self._lock:
            self._enabled = False
            self._last_result = message

    def input_availability(self) -> str | None:
        with self._lock:
            if self._stopping or self._http_status in {"stopping", "stopped"}:
                return "stopping"
            if not self._enabled:
                return "disabled"
            if self._http_status != "ready":
                return "unavailable"
            return None
