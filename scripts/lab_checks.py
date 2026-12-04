"""Скрипт фиксирует результаты этапов 4–9 лабораторной работы.
Запуск: .venv\\Scripts\\python.exe manage.py shell -c "exec(open('scripts/lab_checks.py', encoding='utf-8').read())"
Все результаты пишутся в lab_results.txt в UTF-8.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection, reset_queries, transaction
from django.db.models import Avg, Count, F, Max, Min, Q, Sum
from django.test import Client
from django.test.utils import setup_test_environment

from app.models import Category, Order, OrderItem, Product

setup_test_environment()

OUT = open("lab_results.txt", "w", encoding="utf-8")


def w(*args):
    print(*args, file=OUT)


def section(title):
    w("")
    w("=" * 70)
    w(title)
    w("=" * 70)


# ---------------------------------------------------------------- 4.1 Поиск
section("4.1. Поиск по трём полям через Q")
w("Запрос 'Аксессуары' (слово есть только в названии категории):")
q = Q(title__icontains="Аксессуары") | Q(description__icontains="Аксессуары") | Q(category__title__icontains="Аксессуары")
w("  найдено:", Product.objects.filter(q).count(), "->", list(Product.objects.filter(q).values_list("title", flat=True)))
w("Пустая строка (фильтр не применяется):", Product.objects.count(), "товаров")
w("Строка без совпадений 'zzz':", Product.objects.filter(
    Q(title__icontains="zzz") | Q(description__icontains="zzz") | Q(category__title__icontains="zzz")
).count(), "товаров")

client = Client()
r = client.get("/", {"search": "Аксессуары"})
w("HTTP-проверка /?search=Аксессуары ->", r.status_code, "| товаров в контексте:", r.context["products"].count())
r = client.get("/", {"search": "кабели", "min_price": "600", "max_price": "1000"})
w("HTTP-проверка /?search=кабели&min_price=600&max_price=1000 ->", r.status_code,
  "| товары:", list(r.context["products"].values_list("title", flat=True)))
r = client.get("/", {"search": "нет-такого-товара"})
w("HTTP-проверка без совпадений ->", r.status_code, "| товаров:", r.context["products"].count())

# ---------------------------------------------------------------- 4.2 F
section("4.2. Сумма позиции через F")
lines = OrderItem.objects.annotate(line_total=F("price") * F("quantity"))
w("Все позиции (order_id, товар, line_total):")
for item in lines.select_related("product"):
    w(f"  заказ {item.order_id}: {item.product.title} x{item.quantity} = {item.line_total}")

order_a = Order.objects.get(customer_name="Иван Петров")
w("Заказ А (id=%s) позиции:" % order_a.pk)
for item in order_a.items.select_related("product"):
    w(f"  {item.product.title} x{item.quantity} по {item.price} = {item.price * item.quantity}")
w("Сумма заказа А:", order_a.total_sum)

# ---------------------------------------------------------------- 5.1
section("5.1. Общие показатели каталога")
stats = Product.objects.aggregate(
    total=Count("id"),
    average=Avg("price"),
    cheapest=Min("price"),
    highest=Max("price"),
)
w("stats =", stats)
w("highest =", stats["highest"])
w("Товаров дороже 50 000 ₽:", Product.objects.filter(price__gt=50000).count())
w("Сортировка по цене (мин -> макс):", list(Product.objects.order_by("price").values_list("title", "price")[:2]),
  "...", list(Product.objects.order_by("-price").values_list("title", "price")[:2]))

# ---------------------------------------------------------------- 5.2
section("5.2. Сумма завершённых заказов")
DONE = Order.STATUS_COMPLETED
sold = OrderItem.objects.filter(order__status=DONE)
sales = sold.aggregate(total=Sum(F("price") * F("quantity"), default=Decimal("0")))
sales_before = sales["total"]
w("Завершённых заказов:", Order.objects.filter(status=DONE).count())
w("Сумма продаж:", sales_before)

# ---------------------------------------------------------------- 5.3
section("5.3. Влияние статуса (заказ Б)")
order_b = Order.objects.get(customer_name="Мария Смирнова")
w("Заказ Б:", order_b.pk, "статус:", order_b.status, "| сумма позиций:", order_b.total_sum)
Order.objects.filter(pk=order_b.pk).update(status=DONE)
sales_after = OrderItem.objects.filter(order__status=DONE).aggregate(
    total=Sum(F("price") * F("quantity"), default=Decimal("0")))["total"]
w("После перевода Б в completed:", sales_after, "| разница:", sales_after - sales_before)
Order.objects.filter(pk=order_b.pk).update(status=Order.STATUS_CANCELLED)
sales_restored = OrderItem.objects.filter(order__status=DONE).aggregate(
    total=Sum(F("price") * F("quantity"), default=Decimal("0")))["total"]
w("После возврата в cancelled:", sales_restored, "| совпадает с исходной:", sales_restored == sales_before)

# ---------------------------------------------------------------- 6.1
section("6.1. Статистика категорий")
categories = Category.objects.annotate(
    product_count=Count("products"),
    average_price=Avg("products__price"),
    min_price=Min("products__price"),
    max_price=Max("products__price"),
).order_by("-product_count", "title")
for c in categories:
    w(f"  {c.title}: товаров={c.product_count}, min={c.min_price}, avg={c.average_price}, max={c.max_price}")
w("Категории, где больше 2 товаров:",
  list(categories.filter(product_count__gt=2).values_list("title", flat=True)))

# ---------------------------------------------------------------- 6.2
section("6.2. Группировка заказов по статусам")
statuses = Order.objects.values("status").annotate(total=Count("id")).order_by("-total")
w("statuses =", list(statuses))
w("SQL:", statuses.query)
w("Сумма количеств по статусам:", sum(row["total"] for row in statuses), "| всего заказов:", Order.objects.count())
w("Подписи:", dict(Order._meta.get_field("status").choices))

# ---------------------------------------------------------------- 6.3
section("6.3. Топ-5 товаров")
popular_full = (
    sold.values("product_id", "product__title")
    .annotate(total_sold=Sum("quantity"))
    .order_by("-total_sold", "product_id")
)
popular = popular_full[:5]
w("popular (без среза было бы больше):")
for row in popular:
    w("  ", row)
w("Продажи 'Кабель ЛР':", list(popular_full.filter(product__title="Кабель ЛР")))
w("Продажи 'Чехол ЛР':", list(popular_full.filter(product__title="Чехол ЛР")))

# ---------------------------------------------------------------- 7
section("7. Измерение SQL-запросов")


def measure_products(qs, label):
    reset_queries()
    rows = [(p.title, p.category.title if p.category else "-") for p in qs]
    w(f"{label}: SQL={len(connection.queries)} (товаров {len(rows)})")
    return len(connection.queries)


def measure_categories(qs, label):
    reset_queries()
    rows = [(c.title, list(c.products.all())) for c in qs]
    w(f"{label}: SQL={len(connection.queries)} (категорий {len(rows)})")
    return len(connection.queries)


items = Product.objects.filter(category__isnull=False)
measure_products(items, "Товары без select_related")
measure_products(items.select_related("category"), "Товары с select_related")
reset_queries()
first_sql = str(items.select_related("category").query)
w("JOIN в SQL товаров:", "JOIN" in first_sql)
measure_categories(Category.objects.all(), "Категории без prefetch_related")
measure_categories(Category.objects.prefetch_related("products"), "Категории с prefetch_related")
reset_queries()
Order.objects.prefetch_related("items")
w("Заказы с prefetch_related('items'): проверка построения QuerySet выполнена")

# ---------------------------------------------------------------- 8
section("8. Проверка доступа к странице статистики")
anon = Client()
resp = anon.get("/statistics/")
w("Гость: статус", resp.status_code, "| redirect:", resp.headers.get("Location"))

User = get_user_model()
plain, _ = User.objects.get_or_create(username="plain_user")
plain.set_password("plain_pass_123")
plain.is_staff = False
plain.save()
plain_client = Client()
plain_client.login(username="plain_user", password="plain_pass_123")
resp = plain_client.get("/statistics/")
w("Обычный пользователь: статус", resp.status_code, "| redirect:", resp.headers.get("Location"))

staff_client = Client()
w("Вход сотрудника admin:", staff_client.login(username="admin", password="admin12345"))
resp = staff_client.get("/statistics/")
body = resp.content.decode("utf-8")
w("Сотрудник: статус", resp.status_code, "| заголовок на странице:", "Статистика магазина" in body)
w("На странице есть блок суммы продаж:", "Сумма завершённых заказов" in body)
w("На странице есть топ-5:", "Топ-5 товаров" in body)
plain.delete()

# ---------------------------------------------------------------- 9
section("9. Откат транзакции")
item = Product.objects.filter(title="Кабель ЛР").first()
before = item.price
try:
    with transaction.atomic():
        Product.objects.filter(pk=item.pk).update(price=F("price") + 100)
        item.refresh_from_db()
        w("Внутри блока:", item.price)
        raise ValueError("Учебный откат")
except ValueError as error:
    w("Исключение:", error)
item.refresh_from_db()
w("До и после:", before, item.price, "| откат успешен:", before == item.price)

w("")
w("Готово.")
OUT.close()
