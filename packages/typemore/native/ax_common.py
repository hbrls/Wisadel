"""输入适配器共享的结果模型和 AX 属性工具。"""

from dataclasses import dataclass
from typing import Protocol

from AppKit import NSRunningApplication
from loguru import logger
from ApplicationServices import (
    AXUIElementCopyAttributeValue,
    AXUIElementGetPid,
    kAXErrorAPIDisabled,
    kAXErrorAttributeUnsupported,
    kAXErrorCannotComplete,
    kAXErrorInvalidUIElement,
    kAXErrorNoValue,
    kAXErrorSuccess,
    kAXRoleAttribute,
    kAXSubroleAttribute,
)


@dataclass(frozen=True, slots=True)
class AccessibilityResult:
    ok: bool
    reason: str
    message: str
    ax_error: int | None = None
    pid: int | None = None
    role: str | None = None
    subrole: str | None = None


class InputAdapter(Protocol):
    """针对一个明确的应用身份，检查其控件并执行文字写入。"""

    bundle_identifier: str

    def supports_element(self, element) -> bool: ...

    def insert_text(self, element, text: str) -> AccessibilityResult: ...


def _copy_attribute(element, attribute):
    error, value = AXUIElementCopyAttributeValue(element, attribute, None)
    return int(error), value


def _read_role(element, attribute) -> str | None:
    error, value = _copy_attribute(element, attribute)
    if error == kAXErrorSuccess and value is not None:
        return str(value)
    return None


def _read_application_identity(element) -> tuple[int | None, str | None]:
    """从 AX 元素所属 PID 解析应用身份，不使用当前前台应用替代。"""
    error, pid = AXUIElementGetPid(element, None)
    if int(error) != kAXErrorSuccess:
        logger.info("AX 目标应用 PID 查询失败 ax_error={}", int(error))
        return None, None
    pid = int(pid)
    application = NSRunningApplication.runningApplicationWithProcessIdentifier_(pid)
    if application is None:
        return pid, None
    bundle_identifier = application.bundleIdentifier()
    return pid, str(bundle_identifier) if bundle_identifier else None


def _read_diagnostics(element) -> tuple[int | None, str | None, str | None]:
    error, pid = AXUIElementGetPid(element, None)
    pid_value = int(pid) if int(error) == kAXErrorSuccess else None
    return pid_value, _read_role(element, kAXRoleAttribute), _read_role(element, kAXSubroleAttribute)


def _result(
    reason: str,
    message: str,
    element=None,
    ax_error: int | None = None,
) -> AccessibilityResult:
    pid = role = subrole = None
    if element is not None:
        pid, role, subrole = _read_diagnostics(element)
    logger.info(
        "AX 操作结束 reason={} ax_error={} pid={} role={} subrole={}",
        reason,
        ax_error,
        pid,
        role,
        subrole,
    )
    return AccessibilityResult(
        ok=reason == "success",
        reason=reason,
        message=message,
        ax_error=ax_error,
        pid=pid,
        role=role,
        subrole=subrole,
    )


def _map_query_error(reason_prefix: str, error: int, element) -> AccessibilityResult:
    if error == kAXErrorAPIDisabled:
        return _result("unauthorized", "未获辅助功能授权", element, error)
    if error == kAXErrorInvalidUIElement:
        return _result("invalid_target", "焦点输入元素已失效", element, error)
    if error == kAXErrorCannotComplete and reason_prefix == "write":
        return _result("unknown", "原生写入未完成或超时，无法确认写入结果", element, error)
    if error == kAXErrorCannotComplete:
        return _result("ax_error", f"辅助功能查询未完成（AXError {error}）", element, error)
    if error == kAXErrorNoValue and reason_prefix == "focus":
        return _result("no_focus", "没有可用焦点输入元素", element, error)
    if error == kAXErrorAttributeUnsupported:
        return _result("unsupported", "目标不支持所需插入属性", element, error)
    return _result("ax_error", f"辅助功能调用失败（AXError {error}）", element, error)
