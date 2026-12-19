import logging
import sys
from pathlib import Path

from loguru import logger

LOG_FORMAT = "{time:YYYY-MM-DD HH:mm:ss,SSS} {level} {name}: {message}"


class InterceptHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame = logging.currentframe()
        depth = 2
        while frame and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back
            depth += 1
        logger.opt(depth=depth, exception=record.exc_info).log(level, record.getMessage())


def init_logger() -> None:
    logger.remove()
    if sys.stderr is not None:
        logger.add(sys.stderr, level="INFO", format=LOG_FORMAT)

    log_directory = Path.home() / "Library" / "Logs" / "TypeMore"
    log_directory.mkdir(parents=True, exist_ok=True)
    logger.add(
        log_directory / "typemore.log",
        rotation="1 MB",
        retention="10 days",
        level="INFO",
        encoding="utf-8",
        format=LOG_FORMAT,
        enqueue=True,
    )
    logging.basicConfig(handlers=[InterceptHandler()], level=logging.INFO, force=True)
