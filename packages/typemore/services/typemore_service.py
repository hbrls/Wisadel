from dataclasses import dataclass
from typing import Callable

from loguru import logger

from app_state import AppState
from native import accessibility



@dataclass(frozen=True, slots=True)
class InputResult:
    http_status: int
    code: int
    message: str
    data: dict | None = None

    def as_dict(self) -> dict:
        result = {"code": self.code, "message": self.message}
        if self.data is not None:
            result["data"] = self.data
        return result


class TypeMoreService:
    def __init__(
        self,
        state: AppState,
        native_client=accessibility,
        on_result: Callable[[], None] | None = None,
    ) -> None:
        self._state = state
        self._native = native_client
        self._on_result = on_result

    def _notify_result(self) -> None:
        if self._on_result is not None:
            self._on_result()

    def enable_input(self) -> tuple[bool, str]:
        snapshot = self._state.snapshot()
        if snapshot.stopping:
            return False, "应用正在停止"
        if snapshot.http_status != "ready":
            return False, "HTTP 服务尚未就绪"

        trusted = bool(self._native.is_trusted())
        if not trusted:
            message = "未获辅助功能授权，请在系统设置中授权后重试"
            self._state.set_last_result(message)
            self._notify_result()
            return False, message

        if not self._state.enable_if_ready():
            message = "HTTP 服务尚未就绪或应用正在停止"
            self._state.set_last_result(message)
            self._notify_result()
            return False, message
        self._notify_result()
        return True, "文字输入已启用"

    def disable_input(self) -> None:
        self._state.disable_input()
        self._notify_result()

    def type_text(self, text: str) -> InputResult:
        availability = self._state.input_availability()
        if availability == "stopping":
            return self._finish(InputResult(503, 3001, "应用正在停止，无法输入"))
        if availability == "disabled":
            return self._finish(InputResult(409, 2001, "文字输入已停用"))
        if availability == "unavailable":
            return self._finish(InputResult(503, 3001, "HTTP 服务当前不可用"))

        # 原生入口每次写入前查询系统授权，不使用界面状态，也不重复查询。
        native_result = self._native.insert_text(text)
        if native_result.ok:
            logger.info("原生文字输入成功")
            result = InputResult(200, 0, "ok")
        else:
            logger.error(
                "原生文字输入失败 reason={} ax_error={} message={}",
                native_result.reason,
                native_result.ax_error,
                native_result.message,
            )
            if native_result.reason == "unauthorized":
                result = InputResult(403, 2002, native_result.message)
            else:
                result = InputResult(500, 2006, native_result.message)
        return self._finish(result)

    def _finish(self, result: InputResult) -> InputResult:
        logger.info(
            "TypeMore 请求处理完成 http_status={} code={} message={}",
            result.http_status,
            result.code,
            result.message,
        )
        self._state.set_last_result(result.message)
        self._notify_result()
        return result
