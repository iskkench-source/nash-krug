"""Веб-админка БД — только для роли admin."""

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from .api import ROLE_COOKIE
from .db import ADMIN_ROLE, BASE_DIR, get_connection

router = APIRouter(prefix="/admin", tags=["admin"])
templates = Jinja2Templates(directory=BASE_DIR / "templates")


def _is_admin(request: Request) -> bool:
    return request.cookies.get(ROLE_COOKIE) == ADMIN_ROLE


@router.get("", response_class=HTMLResponse)
def admin_home(request: Request):
    if not _is_admin(request):
        return RedirectResponse("/", status_code=303)

    with get_connection() as conn:
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        data = {}
        for table in tables:
            name = table["name"]
            has_id = any(row[1] == "id" for row in conn.execute(f"PRAGMA table_info({name})"))
            order = "ORDER BY id DESC" if has_id else ""
            data[name] = conn.execute(f"SELECT * FROM {name} {order} LIMIT 100").fetchall()
    return templates.TemplateResponse(
        request,
        "admin.html",
        {"tables": [t["name"] for t in tables], "data": data},
    )


@router.post("/sql", response_class=HTMLResponse)
def run_sql(request: Request, query: str = ""):
    if not _is_admin(request):
        return RedirectResponse("/", status_code=303)
    message = ""
    try:
        with get_connection() as conn:
            conn.execute(query)
            conn.commit()
        message = "OK: запрос выполнен"
    except Exception as exc:  # админка показывает ошибку SQL пользователю
        message = f"Ошибка: {exc}"
    return HTMLResponse(f'<p>{message}</p><a href="/admin">← Назад</a>')
