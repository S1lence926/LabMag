from app.models import Order


def cart(request):
    cart_data = request.session.get("cart", {})
    return {
        "cart_count": sum(cart_data.values()),
        "cart_positions": len(cart_data),
        "completed_status": Order.STATUS_COMPLETED,
    }
