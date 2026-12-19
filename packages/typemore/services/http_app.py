import json

from loguru import logger

from fastapi import FastAPI, Request
from pydantic import BaseModel, StrictStr
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse



class TypingRequest(BaseModel):
    text: StrictStr


def _response(status_code: int, code: int, message: str, headers=None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"code": code, "message": message},
        headers=headers,
    )


def create_http_app(typemore_service) -> FastAPI:
    app = FastAPI(
        title="TypeMore",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
    )

    @app.post("/connect")
    def connect():
        return {"code": 0, "message": "ok"}

    @app.post("/typemore")
    def typing(payload: TypingRequest):
        logger.info(
            "收到 /typemore 文字输入请求 text={}",
            json.dumps(payload.text, ensure_ascii=False),
        )
        result = typemore_service.type_text(payload.text)
        return JSONResponse(status_code=result.http_status, content=result.as_dict())

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        messages = {
            404: "接口不存在",
            405: "请求方法不允许",
        }
        message = messages.get(exc.status_code, "HTTP 请求错误")
        return _response(exc.status_code, 1000, message, exc.headers)

    @app.exception_handler(Exception)
    async def internal_error(request: Request, exc: Exception):
        logger.exception("未处理的 HTTP 请求异常 path={}", request.url.path)
        return _response(500, 9000, "应用内部错误")

    return app
