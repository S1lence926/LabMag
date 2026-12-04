"""
Временный модуль для этапа 1 лабораторной работы.

Используется только для того, чтобы зафиксировать исходное состояние магазина
в SQLite и выгрузить данные командой dumpdata перед переносом в PostgreSQL.

    python manage.py migrate --settings=config.settings_sqlite
    python manage.py seed_demo --settings=config.settings_sqlite
    python -X utf8 manage.py dumpdata --settings=config.settings_sqlite ...

Основной проект всегда работает через config.settings (PostgreSQL).
"""

from .settings import *  # noqa: F401,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}
