# НАШ КРУГ — закрытый фотоархив

Мобильный фотоархив одноклассников: фотографии, цитаты, лайки, комментарии, категории, поиск, полноэкранный просмотр со свайпами, lo-fi вайб и установка на экран телефона (PWA). Всё хранится на сервере в SQLite.

## Пароли входа

| Пароль | Кто | Права |
|---|---|---|
| `2010` | одноклассники | загружать фото, лайкать, комментировать, добавлять цитаты |
| `2026` | одноклассники (старый код) | то же |
| `13241324` | ты (админ) | **всё**: удалять фото, цитаты, комменты + доступ к `/admin` (произвольный SQL) |

Демо-режима нет. Пароли задаются в `app/db.py` → `USER_CODES` и `ADMIN_CODE`.

## Локальный запуск

```bash
cd /home/kikk/projects/photoarchive
uv sync
uv run uvicorn app.main:app --reload --port 8000
```

Открой <http://127.0.0.1:8000>.

## Выкладывание в интернет (бесплатно)

Публичный адрес можно получить только через аккаунт на хостинге — без него я физически не могу открыть сайт внешнему миру. Самый простой бесплатный путь:

### Вариант А: PythonAnywhere (рекомендую, без карты)

1. Зарегистрируйся: **https://www.pythonanywhere.com** → Beginner (free).
2. В **Consoles → Bash**:
   ```bash
   git clone <ссылка-на-твой-репозиторий> photoarchive
   cd photoarchive
   python3 -m venv .venv
   source .venv/bin/activate
   pip install fastapi "uvicorn[standard]" python-multipart Jinja2
   ```
   (если репозитория нет — просто загрузи папку `photoarchive` через файловый менеджер PythonAnywhere.)
3. **Web → Add a new web app → Manual configuration → Python 3.11**:
   - Source code: `/home/<твой-логин>/photoarchive`
   - Virtualenv: `/home/<твой-логин>/photoarchive/.venv`
4. Открой WSGI-файл `/var/www/<твой-логин>_pythonanywhere_com_wsgi.py` и замени содержимое:
   ```python
   import sys
   path = "/home/<твой-логин>/photoarchive"
   if path not in sys.path:
       sys.path.insert(0, path)
   from app.main import app
   ```
5. **Static files**: URL `/static/` → `/home/<твой-логин>/photoarchive/static/`.
6. **Reload**. Готово: `https://<твой-логин>.pythonanywhere.com` — раздавай эту ссылку одноклассникам.

> С 15.01.2026 у новых бесплатных аккаунтов нет MySQL — используется SQLite-файл (лимит диска 512 МБ). Этого хватит с запасом.

### Вариант Б: любой другой хостинг с Docker

В репозитории есть `pyproject.toml`; команда запуска:
```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

## Важное про безопасность

- Пароли передаются как cookie без подписи — это **уровень «свои ребята»**, не банковская защита. Если нужна реальная безопасность — скажи, добавлю хешированный пароль и подпись cookie.
- Обязательно поменяй `13241324` на что-то только твоё, если ссылка уйдёт «в открытую сеть».
- Админка `/admin` доступна только с ролью `admin` (пароль `13241324`).

## Тесты

```bash
uv run pytest -q
```

## Структура

```
app/
  main.py      # страницы, lifespan
  api.py       # JSON API (/api/*), роли user/admin
  db.py        # SQLite, пароли, схема
  admin.py     # админка БД (только admin)
templates/     # krug.html (основной), legacy, admin
static/        # css/krug.css, js/krug.js, uploads/
data/archive.db
```
