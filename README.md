# ЛабМаг — учебный интернет-магазин на Django + PostgreSQL

Проект для лабораторной работы «Перенос магазина в PostgreSQL и аналитика продаж».
Магазин с каталогом, поиском, корзиной, оформлением заказа и закрытой страницей
статистики для сотрудников.

## Что реализовано

- Каталог товаров, карточка товара, корзина в сессии, оформление заказа.
- Поиск по названию товара, описанию и названию категории (`Q`), фильтр по цене.
- Сумма позиции через `F("price") * F("quantity")`.
- Оформление заказа в `transaction.atomic()`: заказ, позиции и остатки.
- Страница `/statistics/` только для `is_staff`: общие показатели, цены,
  статистика категорий (включая пустую), группировка заказов по статусам,
  топ-5 товаров по продажам.
- Оптимизация запросов: `select_related`, `prefetch_related`, `annotate`.
- Админка с товарами, категориями, заказами и позициями.
- Демо-данные: 4 категории (одна пустая), 7 товаров, 5 заказов.

## Быстрый старт

```powershell
# 1. Виртуальное окружение и зависимости
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# 2. Роль и база PostgreSQL (из-под пользователя postgres)
#    CREATE ROLE shop_user LOGIN PASSWORD 'ваш_пароль';
#    CREATE DATABASE shop_db OWNER shop_user;
#    либо:
#    createuser -U postgres -P shop_user
#    createdb -U postgres -O shop_user shop_db

# 3. Настройки
Copy-Item .env.example .env
# откройте .env и укажите SECRET_KEY, DB_PASSWORD и остальные значения

# 4. Схема и данные
python manage.py migrate
python manage.py seed_demo

# 5. Запуск
python manage.py runserver
```

Сайт: http://127.0.0.1:8000/
Админка: http://127.0.0.1:8000/admin/
Статистика: http://127.0.0.1:8000/statistics/

Учебная учётная запись сотрудника: **admin / admin12345**
(создаётся командой `seed_demo`; смените пароль вне учебного стенда).

## Переменные окружения

| Ключ | Назначение |
| --- | --- |
| `SECRET_KEY` | секретный ключ Django |
| `DB_NAME` | имя базы (`shop_db`) |
| `DB_USER` | роль PostgreSQL (`shop_user`) |
| `DB_PASSWORD` | пароль роли |
| `DB_HOST`, `DB_PORT` | адрес и порт сервера |
| `DEBUG`, `ALLOWED_HOSTS` | режим разработки и разрешённые хосты |

`.env` в репозиторий не добавляется; шаблон — `.env.example`.

## Перенос данных из SQLite

В проекте есть временный модуль `config/settings_sqlite.py` — он использовался,
чтобы зафиксировать исходное состояние магазина в SQLite и выгрузить данные:

```powershell
python manage.py migrate --settings=config.settings_sqlite
python manage.py seed_demo --settings=config.settings_sqlite
python -X utf8 manage.py dumpdata --settings=config.settings_sqlite `
    --natural-foreign --exclude contenttypes --exclude auth.permission `
    --exclude sessions --output data.json

python manage.py migrate
python -X utf8 manage.py loaddata data.json
```

Подробный протокол: `lab_notes.txt`, сырые результаты проверок: `lab_results.txt`.

## Структура

```
manage.py
config/                 настройки, urls, settings_sqlite для экспорта
app/
  models.py             Category, Product, Order, OrderItem
  views.py              каталог, корзина, заказ, статистика
  urls.py
  admin.py
  management/commands/seed_demo.py
  templates/app/        base, catalog, product, cart, checkout, statistics
  static/app/style.css
scripts/lab_checks.py   протокол этапов 4–9
docs/statistics.png     снимок страницы аналитики
```

## Технологии

- Python 3.14, Django 6.0 (примеры ORM совместимы с методичкой для Django 5.2)
- PostgreSQL 18, psycopg 3
- python-dotenv
