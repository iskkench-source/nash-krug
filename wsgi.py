"""WSGI-файл для PythonAnywhere.

Скопируй содержимое этого файла в
/var/www/<твой-логин>_pythonanywhere_com_wsgi.py
(через вкладку Web → WSGI configuration file), затем нажми Reload.
"""

import sys
from pathlib import Path

# ВАЖНО: замени <твой-логин> на свой логин PythonAnywhere
PROJECT_DIR = Path("/home/<твой-логин>/photoarchive")

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from app.main import app  # noqa: E402  — импорт после настройки sys.path
