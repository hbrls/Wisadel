import os
import socket
import threading
import time

import uvicorn
from loguru import logger

from services.http_app import create_http_app


def start_http_server(typemore_service):
    logger.info("创建 HTTP socket pid={}", os.getpid())
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("0.0.0.0", 0))
    listener.listen()
    listener.setblocking(False)

    config = uvicorn.Config(
        create_http_app(typemore_service),
        loop="asyncio",
        http="h11",
        ws="none",
        access_log=False,
        log_config={"version": 1, "disable_existing_loggers": False},
    )
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    thread = threading.Thread(target=server.run, args=([listener],), daemon=True)
    thread.start()
    logger.info("Uvicorn 线程已启动 port={} pid={}", listener.getsockname()[1], os.getpid())
    while not server.started:
        if not thread.is_alive():
            listener.close()
            raise RuntimeError("HTTP 服务启动失败")
        time.sleep(0.01)
    logger.info("Uvicorn server.started port={} pid={}", listener.getsockname()[1], os.getpid())
    return server, int(listener.getsockname()[1])
