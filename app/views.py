from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db import transaction
from django.db.models import Avg, Count, F, Max, Min, Prefetch, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import Category, Order, OrderItem, Product

# Код завершённого заказа из Order.STATUS_CHOICES.
DONE = Order.STATUS_COMPLETED


def _get_cart(request):
    return request.session.get("cart", {})


def _save_cart(request, cart):
    request.session["cart"] = cart
    request.session.modified = True


def _to_decimal(value):
    try:
        return Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        return None


def catalog(request):
    """Каталог: поиск по трём полям и диапазон цены."""
    products = Product.objects.filter(is_active=True).select_related("category")

    search = request.GET.get("search", "").strip()
    if search:
        products = products.filter(
            Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(category__title__icontains=search)
        )

    min_price = _to_decimal(request.GET.get("min_price", "").strip())
    max_price = _to_decimal(request.GET.get("max_price", "").strip())
    if min_price is not None:
        products = products.filter(price__gte=min_price)
    if max_price is not None:
        products = products.filter(price__lte=max_price)

    context = {
        "products": products,
        "categories": Category.objects.all(),
        "search": search,
        "min_price": request.GET.get("min_price", ""),
        "max_price": request.GET.get("max_price", ""),
        "cart_count": sum(_get_cart(request).values()),
    }
    return render(request, "app/catalog.html", context)


def product_detail(request, pk):
    product = get_object_or_404(
        Product.objects.select_related("category"), pk=pk, is_active=True
    )
    context = {
        "product": product,
        "cart_count": sum(_get_cart(request).values()),
    }
    return render(request, "app/product_detail.html", context)


@require_POST
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    try:
        quantity = max(1, int(request.POST.get("quantity", 1)))
    except (TypeError, ValueError):
        quantity = 1

    cart = _get_cart(request)
    key = str(product.pk)
    current = cart.get(key, 0)
    if product.stock and current >= product.stock:
        messages.warning(request, f"«{product.title}» закончился на складе.")
        return redirect(request.POST.get("next") or "app:cart")
    if product.stock and current + quantity > product.stock:
        quantity = product.stock - current
        messages.warning(request, f"На складе осталось {product.stock} шт.")
    cart[key] = current + quantity
    _save_cart(request, cart)
    messages.success(request, f"«{product.title}» добавлен в корзину.")
    return redirect(request.POST.get("next") or "app:cart")


def cart_detail(request):
    cart = _get_cart(request)
    products = Product.objects.filter(pk__in=cart.keys()).select_related("category")
    items = []
    total = Decimal("0")
    for product in products:
        quantity = cart.get(str(product.pk), 0)
        line_total = product.price * quantity
        total += line_total
        items.append({"product": product, "quantity": quantity, "line_total": line_total})
    context = {
        "items": items,
        "total": total,
        "cart_count": sum(cart.values()),
    }
    return render(request, "app/cart.html", context)


@require_POST
def update_cart(request):
    cart = _get_cart(request)
    for key, value in list(cart.items()):
        raw = request.POST.get(f"qty_{key}")
        if raw is None:
            continue
        try:
            quantity = int(raw)
        except (TypeError, ValueError):
            quantity = 0
        if quantity <= 0:
            cart.pop(key, None)
        else:
            cart[key] = quantity
    _save_cart(request, cart)
    return redirect("app:cart")


@require_POST
def remove_from_cart(request, product_id):
    cart = _get_cart(request)
    cart.pop(str(product_id), None)
    _save_cart(request, cart)
    return redirect("app:cart")


def checkout(request):
    cart = _get_cart(request)
    if not cart:
        messages.info(request, "Корзина пуста.")
        return redirect("app:catalog")

    if request.method == "POST":
        customer_name = request.POST.get("customer_name", "").strip()
        phone = request.POST.get("phone", "").strip()
        email = request.POST.get("email", "").strip()
        address = request.POST.get("address", "").strip()
        comment = request.POST.get("comment", "").strip()

        if not customer_name or not phone:
            messages.error(request, "Укажите имя и телефон.")
        else:
            # Заказ и все его позиции создаются одной транзакцией:
            # при ошибке в любой позиции не останется «половины» заказа.
            with transaction.atomic():
                products = {
                    p.pk: p
                    for p in Product.objects.select_for_update().filter(pk__in=cart.keys())
                }
                order = Order.objects.create(
                    customer_name=customer_name,
                    phone=phone,
                    email=email,
                    address=address,
                    comment=comment,
                )
                for key, quantity in cart.items():
                    product = products.get(int(key))
                    if product is None:
                        continue
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=quantity,
                        price=product.price,
                    )
                    if product.stock:
                        Product.objects.filter(pk=product.pk).update(
                            stock=F("stock") - min(quantity, product.stock)
                        )
            _save_cart(request, {})
            messages.success(request, f"Заказ №{order.pk} оформлен.")
            return redirect("app:order_success", order_id=order.pk)

    context = {
        "items": cart_detail_items(cart),
        "total": cart_total(cart),
        "cart_count": sum(cart.values()),
    }
    return render(request, "app/checkout.html", context)


def cart_detail_items(cart):
    products = Product.objects.filter(pk__in=cart.keys())
    return [
        {
            "product": product,
            "quantity": cart.get(str(product.pk), 0),
            "line_total": product.price * cart.get(str(product.pk), 0),
        }
        for product in products
    ]


def cart_total(cart):
    return sum((item["line_total"] for item in cart_detail_items(cart)), Decimal("0"))


def order_success(request, order_id):
    items = OrderItem.objects.select_related("product").annotate(
        line_total=F("price") * F("quantity")
    )
    order = get_object_or_404(
        Order.objects.prefetch_related(Prefetch("items", queryset=items)), pk=order_id
    )
    context = {
        "order": order,
        "cart_count": sum(_get_cart(request).values()),
    }
    return render(request, "app/order_success.html", context)


@staff_member_required
def statistics(request):
    stats = Product.objects.aggregate(
        total=Count("id"),
        average=Avg("price"),
        cheapest=Min("price"),
        highest=Max("price"),
    )
    expensive_count = Product.objects.filter(price__gt=50000).count()

    sold = OrderItem.objects.filter(order__status=DONE)
    sales = sold.aggregate(total=Sum(F("price") * F("quantity"), default=Decimal("0")))

    categories = Category.objects.annotate(
        product_count=Count("products"),
        average_price=Avg("products__price"),
        min_price=Min("products__price"),
        max_price=Max("products__price"),
    ).order_by("-product_count", "title")

    status_labels = dict(Order.STATUS_CHOICES)
    statuses = [
        {
            "status": row["status"],
            "label": status_labels.get(row["status"], row["status"]),
            "total": row["total"],
        }
        for row in Order.objects.values("status")
        .annotate(total=Count("id"))
        .order_by("-total")
    ]

    popular = (
        sold.values("product_id", "product__title")
        .annotate(total_sold=Sum("quantity"))
        .order_by("-total_sold", "product_id")[:5]
    )

    context = {
        "stats": stats,
        "sales": sales,
        "average": stats["average"],
        "categories": categories,
        "statuses": statuses,
        "popular": popular,
        "order_count": Order.objects.count(),
        "category_count": Category.objects.count(),
        "expensive_count": expensive_count,
    }
    return render(request, "app/statistics.html", context)
