from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from app.models import Category, Order, OrderItem, Product


class Command(BaseCommand):
    help = "Заполняет магазин учебными данными (категории, товары, заказы)."

    @transaction.atomic
    def handle(self, *args, **options):
        categories = {}
        for title, description in [
            ("Кабели", "Кабели для зарядки и передачи данных."),
            ("Аксессуары", "Чехлы, мыши и другие аксессуары."),
            ("Ноутбуки", "Портативные компьютеры."),
            ("Пустая категория", "Категория без товаров для проверки страницы."),
        ]:
            category, _ = Category.objects.update_or_create(
                title=title, defaults={"description": description}
            )
            categories[title] = category

        products_data = [
            ("Кабель ЛР", Decimal("500.00"), "Кабели", 50,
             "Кабель для лабораторных работ, длина 1.5 м."),
            ("Кабель USB-C", Decimal("700.00"), "Кабели", 40,
             "Кабель USB-C на USB-C, 2 м, быстрая зарядка."),
            ("Чехол ЛР", Decimal("800.00"), "Аксессуары", 30,
             "Защитный чехол для лабораторного планшета."),
            ("Мышь беспроводная", Decimal("2500.00"), "Аксессуары", 25,
             "Беспроводная мышь с тихими кнопками."),
            ("Клавиатура беспроводная", Decimal("4500.00"), "Аксессуары", 20,
             "Компактная клавиатура с русской раскладкой."),
            ("Ноутбук Pro 14", Decimal("89990.00"), "Ноутбуки", 3,
             "Ноутбук для разработки: 16 ГБ ОЗУ, SSD 512 ГБ."),
            ("Ноутбук Air 13", Decimal("64990.00"), "Ноутбуки", 5,
             "Лёгкий ноутбук для учёбы и офисных задач."),
        ]
        products = {}
        for title, price, category, stock, description in products_data:
            product, _ = Product.objects.update_or_create(
                title=title,
                defaults={
                    "price": price,
                    "category": categories[category],
                    "stock": stock,
                    "description": description,
                    "is_active": True,
                },
            )
            products[title] = product

        if not Order.objects.exists():
            def create_order(status, customer, phone, rows):
                order = Order.objects.create(
                    status=status,
                    customer_name=customer,
                    phone=phone,
                    email="",
                    address="г. Москва, учебная доставка",
                )
                for product in rows:
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=rows[product],
                        price=product.price,
                    )
                return order

            # Контрольный заказ А: 2 × 500 + 1 × 800 = 1800 ₽ (завершён).
            create_order(
                Order.STATUS_COMPLETED,
                "Иван Петров",
                "+7 900 000-00-01",
                {products["Кабель ЛР"]: 2, products["Чехол ЛР"]: 1},
            )
            # Контрольный заказ Б: 3 × 500 = 1500 ₽ (отменён, в продажи не входит).
            create_order(
                Order.STATUS_CANCELLED,
                "Мария Смирнова",
                "+7 900 000-00-02",
                {products["Кабель ЛР"]: 3},
            )
            create_order(
                Order.STATUS_COMPLETED,
                "Олег Кузнецов",
                "+7 900 000-00-03",
                {products["Мышь беспроводная"]: 1, products["Ноутбук Air 13"]: 1},
            )
            create_order(
                Order.STATUS_NEW,
                "Анна Волкова",
                "+7 900 000-00-04",
                {products["Кабель USB-C"]: 1},
            )
            create_order(
                Order.STATUS_PAID,
                "Сергей Орлов",
                "+7 900 000-00-05",
                {products["Чехол ЛР"]: 2},
            )

        User = get_user_model()
        if not User.objects.filter(username="admin").exists():
            User.objects.create_superuser(
                username="admin",
                email="admin@example.com",
                password="admin12345",
            )

        self.stdout.write(self.style.SUCCESS("Демо-данные готовы."))
        self.stdout.write(
            f"Категорий: {Category.objects.count()}, "
            f"товаров: {Product.objects.count()}, "
            f"заказов: {Order.objects.count()}, "
            f"позиций: {OrderItem.objects.count()}."
        )
