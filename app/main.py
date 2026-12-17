"""Фотоархив одноклассников — FastAPI приложение."""

import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .admin import router as admin_router
from .api import router as api_router
from .db import UPLOAD_DIR, get_connection, init_db

BASE_DIR = Path(__file__).resolve().parent.parent
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 МБ

@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Наш Круг — закрытый фотоархив", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
app.include_router(admin_router)
app.include_router(api_router)


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request, "krug.html")


@app.get("/legacy", response_class=HTMLResponse)
def legacy_index(request: Request):
    with get_connection() as conn:
        photos = conn.execute("SELECT * FROM photos ORDER BY created_at DESC").fetchall()
        quotes = conn.execute("SELECT * FROM quotes ORDER BY created_at DESC").fetchall()
    return templates.TemplateResponse(
        request,
        "index.html",
        {"photos": photos, "quotes": quotes},
    )


@app.post("/photos/upload")
async def upload_photo(
    file: UploadFile = File(...),
    caption: str = Form(""),
    author: str = Form(""),
):
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        return HTMLResponse("Можно загружать только JPG, PNG, GIF или WebP", status_code=400)

    suffix = Path(file.filename or "").suffix.lower() or ".jpg"
    new_name = f"{uuid.uuid4().hex}{suffix}"
    destination = UPLOAD_DIR / new_name

    size = 0
    with destination.open("wb") as out:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                out.close()
                destination.unlink(missing_ok=True)
                return HTMLResponse("Файл слишком большой (максимум 15 МБ)", status_code=413)
            out.write(chunk)

    with get_connection() as conn:
        conn.execute(
            "INSERT INTO photos (filename, caption, author) VALUES (?, ?, ?)",
            (new_name, caption.strip(), author.strip()),
        )
    return RedirectResponse("/", status_code=303)


@app.post("/quotes/add")
def add_quote(text: str = Form(...), author: str = Form("")):
    text = text.strip()
    if not text:
        return HTMLResponse("Цитата не может быть пустой", status_code=400)
    with get_connection() as conn:
        conn.execute(
            "INSERT INTO quotes (text, author) VALUES (?, ?)",
            (text, author.strip()),
        )
    return RedirectResponse("/", status_code=303)


@app.post("/photos/{photo_id}/delete")
def delete_photo(photo_id: int):
    with get_connection() as conn:
        row = conn.execute("SELECT filename FROM photos WHERE id = ?", (photo_id,)).fetchone()
        if row:
            (UPLOAD_DIR / row["filename"]).unlink(missing_ok=True)
            conn.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
    return RedirectResponse("/", status_code=303)


@app.post("/quotes/{quote_id}/delete")
def delete_quote(quote_id: int):
    with get_connection() as conn:
        conn.execute("DELETE FROM quotes WHERE id = ?", (quote_id,))
    return RedirectResponse("/", status_code=303)
