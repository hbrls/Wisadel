import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()

import atexit
import os
import signal
import sys
import tempfile

from loguru import logger
from AppKit import NSApplication, NSApplicationActivationPolicyAccessory
from PySide6.QtCore import QLockFile
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app_controller import AppController
from logger_config import init_logger
from resources import resource_path


def log_stage(stage: str) -> None:
    logger.info("启动阶段 stage={} pid={} ppid={}", stage, os.getpid(), os.getppid())


def log_exit_signal(signum, frame) -> None:
    logger.warning("收到退出信号 signal={} pid={} ppid={}", signum, os.getpid(), os.getppid())
    raise SystemExit(128 + signum)


def main() -> int:
    """启动 Qt 与 HTTP；freeze_support 用于防止辅助进程重复执行主程序，见 https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html#multi-processing 。"""
    init_logger()
    logger.info(
        "TypeMore 进程入口 pid={} ppid={} frozen={} executable={} argv={} meipass={}",
        os.getpid(),
        os.getppid(),
        getattr(sys, "frozen", False),
        sys.executable,
        sys.argv,
        getattr(sys, "_MEIPASS", None),
    )
    atexit.register(lambda: logger.info("Python atexit pid={}", os.getpid()))
    instance_lock = QLockFile(os.path.join(tempfile.gettempdir(), "typemore.lock"))
    if not instance_lock.tryLock(0):
        logger.warning("已有 TypeMore 实例运行，拒绝重复启动 pid={} ppid={}", os.getpid(), os.getppid())
        return 0
    log_stage("单实例锁已获取")

    for signum in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(signum, log_exit_signal)

    log_stage("创建 QApplication 前")
    app = QApplication(sys.argv)
    # 源码启动也采用菜单栏应用身份；打包产物同时通过 LSUIElement 配置。
    NSApplication.sharedApplication().setActivationPolicy_(NSApplicationActivationPolicyAccessory)
    app.setApplicationName("TypeMore")
    app.setApplicationDisplayName("TypeMore")
    app.setOrganizationName("com.lisitede.typemore")
    app.setWindowIcon(QIcon(str(resource_path("assets", "typemore.svg"))))
    app.setQuitOnLastWindowClosed(False)
    log_stage("QApplication 已创建")

    controller = AppController(app)
    log_stage("AppController 已创建")
    controller.start()
    log_stage("AppController 启动完成，进入 Qt 事件循环")
    exit_code = app.exec()
    log_stage(f"Qt 事件循环已返回 exit_code={exit_code}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
