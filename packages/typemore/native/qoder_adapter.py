"""Qoder 对话输入框的 AXValue 追加适配器。"""

from loguru import logger
from ApplicationServices import (
    AXUIElementIsAttributeSettable,
    AXUIElementSetAttributeValue,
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


class QoderAdapter:
    """处理 Send task message：AXSelectedText 会假成功，因此仅追加 AXValue。"""

    bundle_identifier = "com.qoder.app"

    def supports_element(self, element) -> bool:
        return (
            _read_role(element, kAXRoleAttribute) == "AXTextArea"
            and _read_role(element, kAXDescriptionAttribute) == "Send task message"
        )

    def insert_text(self, element, text: str) -> AccessibilityResult:
        """保留现有值并在末尾追加，回读不一致时返回失败，不支持选区替换。"""
        error, settable = AXUIElementIsAttributeSettable(element, kAXValueAttribute, None)
        error = int(error)
        logger.info("Qoder AXValue 可写检查 ax_error={} settable={}", error, bool(settable))
        if error != kAXErrorSuccess:
            return _map_query_error("settable", error, element)
        if not bool(settable):
            return _result("unsupported", "Qoder 输入框的 AXValue 不可写", element)

        error, current = _copy_attribute(element, kAXValueAttribute)
        error = int(error)
        if error != kAXErrorSuccess:
            return _map_query_error("settable", error, element)
        if current is None:
            current = ""
        if not isinstance(current, str):
            return _result("unsupported", "Qoder 输入框的 AXValue 不是文本", element)

        updated = current + text
        error = int(AXUIElementSetAttributeValue(element, kAXValueAttribute, updated))
        logger.info(
            "Qoder AXValue 追加写入返回 ax_error={} existing_length={} append_length={}",
            error,
            len(current),
            len(text),
        )
        if error != kAXErrorSuccess:
            return _map_query_error("write", error, element)

        verify_error, verified = _copy_attribute(element, kAXValueAttribute)
        verify_error = int(verify_error)
        if verify_error != kAXErrorSuccess:
            return _map_query_error("write", verify_error, element)
        if verified != updated:
            logger.error(
                "Qoder AXValue 回读校验失败 expected_length={} actual_length={}",
                len(updated),
                len(verified) if isinstance(verified, str) else "非文本",
            )
            return _result("ax_error", "Qoder AXValue 写入后未生效", element)
        logger.info("Qoder AXValue 回读校验成功")
        return _result("success", "输入成功", element, kAXErrorSuccess)
