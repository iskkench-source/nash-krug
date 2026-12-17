"""JSON API приложения «Наш Круг» с ролиami: user / admin."""

import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse

from .db import ADMIN_CODE, ADMIN_ROLE, UPLOAD_DIR, USER_CODES, USER_ROLE, get_connection

router = APIRouter(prefix="/api", tags=["api"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp", "image/heic", "image/heif"}
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
CATEGORIES = {"bros", "study", "night", "archive"}

ROLE_COOKIE = "nk_role"
SESSION_COOKIE = "nk_session"


def _role(request: Request) -> str | None:
    return request.cookies.get(ROLE_COOKIE)


def _require(request: Request, admin: bool = False):
    role = _role(request)
    if role is None:
        return JSONResponse({"error": "Сначала зайди в круг"}, status_code=401)
    if admin and role != ADMIN_ROLE:
        return JSONResponse({"error": "Только для админа"}, status_code=403)
    return None


@router.post("/gate")
def gate(code: str = Form(...)):
    value = code.strip()
    if value == ADMIN_CODE:
        role = ADMIN_ROLE
    elif value in USER_CODES:
        role = USER_ROLE
    else:
        return JSONResponse({"error": "Неверный код. Свои знают цифры."}, status_code=403)
    response = JSONResponse({"ok": True, "role": role})
    response.set_cookie(ROLE_COOKIE, role, httponly=True, samesite="lax", max_age=60 * 60 * 24 * 365)
    return response


@router.get("/me")
def me(request: Request):
    return JSONResponse({"role": _role(request)})


@router.get("/photos")
def list_photos():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM photos ORDER BY created_at DESC, id DESC").fetchall()
        comments = conn.execute("SELECT * FROM comments ORDER BY id").fetchall()
    by_photo: dict[int, list] = {}
    for c in comments:
        by_photo.setdefault(c["photo_id"], []).append(
            {"id": c["id"], "author": c["author"], "text": c["text"]}
        )
    result = []
    for r in rows:
        result.append(
            {
                "id": r["id"],
                "title": r["title"],
                "category": r["category"],
                "tags": [t for t in (r["tags"] or "").split() if t],
                "note": r["note"],
                "author": r["author"],
                "likes": r["likes"],
                "image": f"/static/uploads/{r['filename']}",
                "comments": by_photo.get(r["id"], []),
                "created_at": r["created_at"],
            }
        )
    return JSONResponse(result)


@router.get("/quotes")
def list_quotes():
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM quotes ORDER BY created_at DESC, id DESC").fetchall()
    return JSONResponse([{"id": r["id"], "text": r["text"], "author": r["author"]} for r in rows])


@router.post("/quotes")
def add_quote(request: Request, text: str = Form(...), author: str = Form("Свой")):
    if err := _require(request):
        return err
    text = text.strip()
    if not text:
        return JSONResponse({"error": "Пустая цитата"}, status_code=400)
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO quotes (text, author) VALUES (?, ?)", (text, author.strip() or "Свой")
        )
        new_id = cur.lastrowid
    return JSONResponse(
        {"id": new_id, "text": text, "author": author.strip() or "Свой"}, status_code=201
    )


@router.post("/photos/upload")
async def upload_photo(
    request: Request,
    file: UploadFile = File(...),
    title: str = Form(""),
    category: str = Form("bros"),
    tags: str = Form(""),
    note: str = Form(""),
    author: str = Form("Свой"),
):
    if err := _require(request):
        return err
    ctype = file.content_type or ""
    if ctype not in ALLOWED_IMAGE_TYPES and not ctype.startswith("image/"):
        return JSONResponse({"error": "Нужен файл картинки"}, status_code=400)

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif"}:
        suffix = ".jpg"
    new_name = f"{uuid.uuid4().hex}{suffix}"
    destination = UPLOAD_DIR / new_name

    size = 0
    with destination.open("wb") as out:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_UPLOAD_BYTES:
                out.close()
                destination.unlink(missing_ok=True)
                return JSONResponse({"error": "Файл больше 20 МБ"}, status_code=413)
            out.write(chunk)

    category = category if category in CATEGORIES else "bros"
    tag_list = " ".join(t.strip() for t in tags.replace(",", " ").split() if t.strip())
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO photos (filename, title, category, tags, note, author) VALUES (?, ?, ?, ?, ?, ?)",
            (new_name, title.strip(), category, tag_list, note.strip(), author.strip() or "Свой"),
        )
        new_id = cur.lastrowid
    return JSONResponse(
        {
            "id": new_id,
            "title": title.strip(),
            "category": category,
            "tags": tag_list.split(),
            "note": note.strip(),
            "author": author.strip() or "Свой",
            "likes": 0,
            "image": f"/static/uploads/{new_name}",
            "comments": [],
        },
        status_code=201,
    )


@router.post("/photos/{photo_id}/like")
def toggle_like(photo_id: int, request: Request):
    if err := _require(request):
        return err
    sid = request.cookies.get(SESSION_COOKIE) or uuid.uuid4().hex
    with get_connection() as conn:
        exists = conn.execute(
            "SELECT 1 FROM likes WHERE photo_id = ? AND session = ?", (photo_id, sid)
        ).fetchone()
        if exists:
            conn.execute("DELETE FROM likes WHERE photo_id = ? AND session = ?", (photo_id, sid))
            liked = False
        else:
            conn.execute("INSERT INTO likes (photo_id, session) VALUES (?, ?)", (photo_id, sid))
            liked = True
        total = conn.execute("SELECT COUNT(*) FROM likes WHERE photo_id = ?", (photo_id,)).fetchone()[0]
        conn.execute("UPDATE photos SET likes = ? WHERE id = ?", (total, photo_id))
    response = JSONResponse({"liked": liked, "likes": total})
    if not request.cookies.get(SESSION_COOKIE):
        response.set_cookie(SESSION_COOKIE, sid, httponly=True, samesite="lax", max_age=60 * 60 * 24 * 365)
    return response


@router.post("/photos/{photo_id}/comments")
def add_comment(photo_id: int, request: Request, text: str = Form(...), author: str = Form("Свой")):
    if err := _require(request):
        return err
    text = text.strip()
    if not text:
        return JSONResponse({"error": "Пустой коммент"}, status_code=400)
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO comments (photo_id, author, text) VALUES (?, ?, ?)",
            (photo_id, author.strip() or "Свой", text),
        )
        cid = cur.lastrowid
    return JSONResponse({"id": cid, "author": author.strip() or "Свой", "text": text}, status_code=201)


@router.delete("/photos/{photo_id}")
def delete_photo(photo_id: int, request: Request):
    if err := _require(request, admin=True):
        return err
    with get_connection() as conn:
        row = conn.execute("SELECT filename FROM photos WHERE id = ?", (photo_id,)).fetchone()
        if row:
            (UPLOAD_DIR / row["filename"]).unlink(missing_ok=True)
            conn.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
    return JSONResponse({"ok": True})


@router.delete("/quotes/{quote_id}")
def delete_quote(quote_id: int, request: Request):
    if err := _require(request, admin=True):
        return err
    with get_connection() as conn:
        conn.execute("DELETE FROM quotes WHERE id = ?", (quote_id,))
    return JSONResponse({"ok": True})


@router.delete("/comments/{comment_id}")
def delete_comment(comment_id: int, request: Request):
    if err := _require(request, admin=True):
        return err
    with get_connection() as conn:
        conn.execute("DELETE FROM comments WHERE id = ?", (comment_id,))
    return JSONResponse({"ok": True})
