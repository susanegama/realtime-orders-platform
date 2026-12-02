import random
from decimal import Decimal

import pytest

from orders_gen.build import (
    ItemDraft,
    ProductChoice,
    build_order,
    order_amounts,
    snapshot_unit_price,
)


def test_total_is_subtotal_plus_delivery_fee():
    items = (
        ItemDraft(product_id=1, quantity=2, unit_price=Decimal("10.50")),
        ItemDraft(product_id=2, quantity=1, unit_price=Decimal("3.25")),
    )
    subtotal, delivery_fee, total = order_amounts(items, Decimal("4.99"))
    assert subtotal == Decimal("24.25")
    assert delivery_fee == Decimal("4.99")
    assert total == Decimal("29.24")
    assert total == subtotal + delivery_fee
    assert all(isinstance(amount, Decimal) for amount in (subtotal, delivery_fee, total))


def test_unit_price_is_a_snapshot_of_the_product_price():
    products = (
        ProductChoice(product_id=7, price=Decimal("18.90")),
        ProductChoice(product_id=8, price=Decimal("4.00")),
    )
    changed = tuple(
        ProductChoice(product_id=item.product_id, price=item.price + Decimal("1.00"))
        for item in products
    )
    first = build_order(
        customer_id=1,
        address_id=2,
        store_id=3,
        products=products,
        rng=random.Random(1),
    )
    second = build_order(
        customer_id=1,
        address_id=2,
        store_id=3,
        products=changed,
        rng=random.Random(1),
    )
    assert first.items
    assert [(item.product_id, item.quantity) for item in first.items] == [
        (item.product_id, item.quantity) for item in second.items
    ]
    assert [item.unit_price for item in first.items] == [
        next(product.price for product in products if product.product_id == item.product_id)
        for item in first.items
    ]
    assert [item.unit_price for item in second.items] == [
        item.unit_price + Decimal("1.00") for item in first.items
    ]
    assert first.total == first.subtotal + first.delivery_fee
    assert all(isinstance(item.unit_price, Decimal) for item in first.items)


def test_snapshot_rejects_float():
    with pytest.raises(TypeError):
        snapshot_unit_price(10.5)  # type: ignore[arg-type]


def test_order_amounts_reject_float_fee():
    items = (ItemDraft(product_id=1, quantity=1, unit_price=Decimal("8.00")),)
    with pytest.raises(TypeError):
        order_amounts(items, 4.5)  # type: ignore[arg-type]
