import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StrictStr, field_validator

from app.config import MAX_TEXT_BYTES
from app.files_api import router as files_router
from app.tokenizer import tokenize

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="MeCab 形態素解析サービス")
app.include_router(files_router)


class TokenizeRequest(BaseModel):
    text: StrictStr

    @field_validator("text")
    @classmethod
    def must_be_encodable(cls, value: str) -> str:
        # JSONの"\ud800"のような、対になっていないサロゲートはUTF-8にできない。
        try:
            value.encode()
        except UnicodeEncodeError:
            raise ValueError("UTF-8で表せない文字が含まれています") from None
        return value


class TokenResponse(BaseModel):
    surface: str
    pos: str
    pos_detail: list[str]
    base_form: str | None
    reading: str | None


class TokenizeResponse(BaseModel):
    tokens: list[TokenResponse]


class HealthResponse(BaseModel):
    status: str


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
    # 既定の応答は入力値をそのまま含む。入力を返さず、UTF-8にできない文字での500も防ぐ。
    detail = [{key: error[key] for key in ("type", "loc", "msg")} for error in exc.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


# MeCabの処理は同期的なので、defで定義してスレッドプールで動かす。
@app.post("/v1/tokenize", response_model=TokenizeResponse)
def post_tokenize(body: TokenizeRequest) -> dict:
    if len(body.text.encode()) > MAX_TEXT_BYTES:
        raise HTTPException(413, f"textはUTF-8で{MAX_TEXT_BYTES}バイト以下にしてください")
    return {"tokens": tokenize(body.text)}


@app.get("/healthz", response_model=HealthResponse)
def healthz() -> dict:
    try:
        ok = bool(tokenize("猫"))
    except RuntimeError:
        logger.exception("MeCabを読み込めません")
        ok = False
    if not ok:
        raise HTTPException(503, "MeCabを読み込めません")
    return {"status": "ok"}
