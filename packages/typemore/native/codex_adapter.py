"""Codex 对话输入框的 Unicode 键盘事件适配器。"""

import time

from loguru import logger
from Quartz import (
    CGEventCreateKeyboardEvent,
    CGEventKeyboardSetUnicodeString,
    CGEventPost,
    kCGHIDEventTap,
)
from ApplicationServices import (
    kAXDescriptionAttribute,
    kAXErrorSuccess,
    kAXRoleAttribute,
    kAXValueAttribute,
)

from native.ax_common import (
    AccessibilityResult,
    _copy_attribute,
    _map_query_error,
    _read_role,
    _result,
)


class CodexAdapter:
    """处理 Work with Codex：仅发送 UTF-16 keyDown，额外 keyUp 会清空输入。"""

    bundle_identifier = "com.openai.codex"

    def supports_element(self, element) -> bool:
        return (
            _read_role(element, kAXRoleAttribute) == "AXTextArea"
            and _read_role(element, kAXDescriptionAttribute) == "Work with Codex"
        )

    def insert_text(self, element, text: str) -> AccessibilityResult:
        """发送 UTF-16 Unicode 并回读 AXValue 确认生效，空字符串暂不支持。"""
        if text == "":
            return _result("unsupported", "Codex 空字符串写入尚未验证", element)

        error, before = _copy_attribute(element, kAXValueAttribute)
        error = int(error)
        if error != kAXErrorSuccess:
            return _map_query_error("settable", error, element)
        if before is None:
            before = ""
        if not isinstance(before, str):
            return _result("unsupported", "Codex 输入框的 AXValue 不是文本", element)

        encoded = text.encode("utf-16-be")
        units = [chr(int.from_bytes(encoded[index:index + 2], "big")) for index in range(0, len(encoded), 2)]
        event = CGEventCreateKeyboardEvent(None, 0, True)
        CGEventKeyboardSetUnicodeString(event, len(units), units)
        logger.info("Codex CGEvent Unicode 发送 keyDown utf16_length={}", len(units))
        CGEventPost(kCGHIDEventTap, event)

        deadline = time.monotonic() + 1.0
        while time.monotonic() < deadline:
            time.sleep(0.05)
            verify_error, after = _copy_attribute(element, kAXValueAttribute)
            verify_error = int(verify_error)
            if verify_error != kAXErrorSuccess:
                return _map_query_error("write", verify_error, element)
            if after != before:
                logger.info(
                    "Codex CGEvent 回读确认生效 before_length={} after_length={}",
                    len(before),
                    len(after) if isinstance(after, str) else "非文本",
                )
                return _result("success", "输入成功", element, kAXErrorSuccess)

        logger.error("Codex CGEvent 写入后真实值未变化")
        return _result("ax_error", "Codex CGEvent 写入后未生效", element)
