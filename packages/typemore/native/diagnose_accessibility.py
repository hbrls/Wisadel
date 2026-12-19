"""供用户手工运行的 AX 最小能力诊断，不读取剪贴板或自动提交文字。"""

import time

from native.accessibility import insert_text, is_trusted


def main() -> None:
    """接收一段诊断文字，给用户 3 秒设置焦点或选区后输出 AX 结果。"""
    print("TypeMore AX 最小能力诊断")
    print("不会读取或写入剪贴板，也不会自动提交文字。")
    if not is_trusted():
        print("当前运行身份未获辅助功能授权。")
        print("请在“系统设置 → 隐私与安全性 → 辅助功能”中授权后重试。")
        return

    text = input("请输入诊断文字（直接回车验证空字符串）：")
    print("请在 3 秒内点击目标输入框，并设置需要验证的光标或选区。")
    time.sleep(3)
    result = insert_text(text)
    print(f"成功：{result.ok}")
    print(f"原因：{result.reason}")
    print(f"消息：{result.message}")
    print(f"AXError：{result.ax_error}")
    print(f"目标 PID：{result.pid}")
    print(f"AXRole：{result.role}")
    print(f"AXSubrole：{result.subrole}")
    print("请同时检查真实文本、选区变化，以及目标编辑器是否识别本次修改。")


if __name__ == "__main__":
    main()
