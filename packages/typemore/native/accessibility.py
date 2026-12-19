"""负责授权、AX 焦点解析、适配器选择和通用文字写入。"""

import objc
from AppKit import NSWorkspace
from loguru import logger
from ApplicationServices import (
    AXIsProcessTrusted,
    AXIsProcessTrustedWithOptions,
    AXUIElementCreateApplication,
    AXUIElementCreateSystemWide,
    AXUIElementIsAttributeSettable,
    AXUIElementSetAttributeValue,
    AXUIElementSetMessagingTimeout,
    kAXErrorNoValue,
    kAXErrorSuccess,
    kAXFocusedApplicationAttribute,
    kAXFocusedUIElementAttribute,
    kAXRoleAttribute,
    kAXSelectedTextAttribute,
    kAXTrustedCheckOptionPrompt,
)

from native.ax_common import (
    AccessibilityResult,
    InputAdapter,
    _copy_attribute,
    _map_query_error,
    _read_application_identity,
    _read_diagnostics,
    _read_role,
    _result,
)
from native.codex_adapter import CodexAdapter
from native.qoder_adapter import QoderAdapter

AX_MESSAGE_TIMEOUT_SECONDS = 2.0
AX_ENHANCED_USER_INTERFACE = "AXEnhancedUserInterface"


def is_trusted() -> bool:
    """只检查当前运行身份的辅助功能授权，不触发系统提示。"""
    return bool(AXIsProcessTrusted())


def request_permission() -> bool:
    """由本地菜单主动请求系统授权提示，返回值不代表后续持续有效。"""
    options = {kAXTrustedCheckOptionPrompt: True}
    return bool(AXIsProcessTrustedWithOptions(options))


def _log_target(stage: str, element) -> None:
    pid, role, subrole = _read_diagnostics(element)
    logger.info(
        "AX 目标诊断 stage={} pid={} role={} subrole={}",
        stage,
        pid,
        role,
        subrole,
    )


def _copy_focus(system_wide, stage: str):
    error, focused = _copy_attribute(system_wide, kAXFocusedUIElementAttribute)
    error = int(error)
    logger.info("AX 焦点查询 stage={} ax_error={} found={}", stage, error, focused is not None)
    if error == kAXErrorSuccess and focused is not None:
        _log_target(stage, focused)
    return error, focused


def _selected_text_settable(element, stage: str) -> tuple[int, bool]:
    error, settable = AXUIElementIsAttributeSettable(element, kAXSelectedTextAttribute, None)
    error = int(error)
    logger.info(
        "AXSelectedText 可写检查 stage={} ax_error={} settable={}",
        stage,
        error,
        bool(settable),
    )
    return error, bool(settable)


def _enable_enhanced_user_interface(system_wide) -> bool:
    """开启 AXEnhancedUserInterface；AX 树未开启时通过 NSWorkspace 获取前台 PID。"""
    error, application = _copy_attribute(system_wide, kAXFocusedApplicationAttribute)
    error = int(error)
    if error != kAXErrorSuccess or application is None:
        frontmost = NSWorkspace.sharedWorkspace().frontmostApplication()
        if frontmost is None:
            logger.info("AXEnhancedUserInterface 无法取得前台应用 ax_error={}", error)
            return False
        application = AXUIElementCreateApplication(int(frontmost.processIdentifier()))
        logger.info(
            "使用 NSWorkspace 前台应用回退 pid={} ax_error={}",
            int(frontmost.processIdentifier()),
            error,
        )

    _log_target("focused_application", application)
    error, current = _copy_attribute(application, AX_ENHANCED_USER_INTERFACE)
    if int(error) == kAXErrorSuccess and bool(current):
        logger.info("AXEnhancedUserInterface 已开启")
        return False

    error, settable = AXUIElementIsAttributeSettable(
        application,
        AX_ENHANCED_USER_INTERFACE,
        None,
    )
    error = int(error)
    if error != kAXErrorSuccess or not bool(settable):
        logger.info(
            "AXEnhancedUserInterface 不可设置 ax_error={} settable={}",
            error,
            bool(settable),
        )
        return False

    error = int(AXUIElementSetAttributeValue(application, AX_ENHANCED_USER_INTERFACE, True))
    logger.info("AXEnhancedUserInterface 设置结果 ax_error={}", error)
    return error == kAXErrorSuccess


_ADAPTERS: dict[str, InputAdapter] = {
    adapter.bundle_identifier: adapter
    for adapter in (QoderAdapter(), CodexAdapter())
}


def _select_adapter(element) -> InputAdapter | None:
    """先按元素所属应用选择适配器，再由该适配器检查控件。"""
    pid, bundle_identifier = _read_application_identity(element)
    adapter = _ADAPTERS.get(bundle_identifier)
    if adapter is None:
        logger.info(
            "目标应用未注册专用输入适配器 pid={} bundle_id={}，使用 AXSelectedText",
            pid,
            bundle_identifier,
        )
        return None
    if not adapter.supports_element(element):
        logger.info(
            "目标应用控件不受专用输入适配器支持 pid={} bundle_id={} adapter={}，使用 AXSelectedText",
            pid,
            bundle_identifier,
            adapter.__class__.__name__,
        )
        return None
    logger.info(
        "选择输入适配器 pid={} bundle_id={} adapter={}",
        pid,
        bundle_identifier,
        adapter.__class__.__name__,
    )
    return adapter


def _insert_text(text: str) -> AccessibilityResult:
    """解析系统及嵌套焦点，再选择适配器或通用 AXSelectedText 写入。"""
    system_wide = AXUIElementCreateSystemWide()
    timeout_error = int(AXUIElementSetMessagingTimeout(system_wide, AX_MESSAGE_TIMEOUT_SECONDS))
    if timeout_error != kAXErrorSuccess:
        return _result(
            "ax_error",
            f"无法设置辅助功能调用超时（AXError {timeout_error}）",
            ax_error=timeout_error,
        )

    error, focused = _copy_focus(system_wide, "initial")
    if (error == kAXErrorNoValue or focused is None) and _enable_enhanced_user_interface(system_wide):
        error, focused = _copy_focus(system_wide, "enhanced")
    if error != kAXErrorSuccess:
        return _map_query_error("focus", error, system_wide)
    if focused is None:
        return _result("no_focus", "没有可用焦点输入元素", system_wide)
    adapter = _select_adapter(focused)
    if adapter is not None:
        return adapter.insert_text(focused, text)

    error, settable = _selected_text_settable(focused, "initial")
    if (error != kAXErrorSuccess or not settable) and _enable_enhanced_user_interface(system_wide):
        error, focused = _copy_focus(system_wide, "enhanced")
        if error != kAXErrorSuccess:
            return _map_query_error("focus", error, system_wide)
        if focused is None:
            return _result("no_focus", "没有可用焦点输入元素", system_wide)
        adapter = _select_adapter(focused)
        if adapter is not None:
            return adapter.insert_text(focused, text)
        error, settable = _selected_text_settable(focused, "enhanced")

    if (error != kAXErrorSuccess or not settable) and _read_role(focused, kAXRoleAttribute) == "AXWindow":
        nested_error, nested_focus = _copy_attribute(focused, kAXFocusedUIElementAttribute)
        nested_error = int(nested_error)
        logger.info(
            "AX 窗口嵌套焦点查询 ax_error={} found={}",
            nested_error,
            nested_focus is not None,
        )
        if nested_error == kAXErrorSuccess and nested_focus is not None:
            focused = nested_focus
            _log_target("window_nested", focused)
            error, settable = _selected_text_settable(focused, "window_nested")

    adapter = _select_adapter(focused)
    if adapter is not None:
        return adapter.insert_text(focused, text)
    if error != kAXErrorSuccess:
        return _map_query_error("settable", error, focused)
    if not settable:
        return _result("unsupported", "目标不支持选中文字写入或属性不可写", focused)

    error = int(AXUIElementSetAttributeValue(focused, kAXSelectedTextAttribute, text))
    logger.info("AXSelectedText 实际写入返回 ax_error={}", error)
    if error == kAXErrorSuccess:
        return _result("success", "输入成功", focused, error)
    return _map_query_error("write", error, focused)


def insert_text(text: str) -> AccessibilityResult:
    """每次重新检查授权，在 autorelease_pool 内执行一次输入，不缓存目标。"""
    if not is_trusted():
        return _result("unauthorized", "未获辅助功能授权")
    with objc.autorelease_pool():
        return _insert_text(text)
