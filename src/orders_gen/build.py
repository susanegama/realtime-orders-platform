"""Build catalog and order rows.

These functions return data. They do not open connections or run SQL.
Money is ``Decimal`` end to end.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from faker import Faker

from orders_gen.lifecycle import cancellation_status

TWOPLACES = Decimal("0.01")

CATEGORIES: tuple[str, ...] = (
    "Lanches",
    "Pizzas",
    "Brasileira",
    "Japonesa",
    "Sobremesas",
    "Bebidas",
)

DISHES: dict[str, tuple[str, ...]] = {
    "Lanches": (
        "X-burger",
        "X-salada",
        "Hot dog",
        "Batata frita",
        "Coxinha",
        "Pastel de carne",
    ),
    "Pizzas": (
        "Pizza de mussarela",
        "Pizza de calabresa",
        "Pizza de portuguesa",
        "Pizza de frango",
    ),
    "Brasileira": (
        "Feijoada",
        "Picanha",
        "Strogonoff",
        "Escondidinho",
        "Moqueca",
    ),
    "Japonesa": (
        "Combinado",
        "Temaki",
        "Sashimi",
        "Uramaki",
        "Yakisoba",
    ),
    "Sobremesas": (
        "Pudim",
        "Brigadeiro",
        "Açaí",
        "Petit gateau",
        "Sorvete",
    ),
    "Bebidas": (
        "Refrigerante",
        "Suco natural",
        "Água",
        "Cerveja",
        "Café",
    ),
}

# Inclusive lower bound, exclusive upper bound, in cents.
PRICE_CENTS: dict[str, tuple[int, int]] = {
    "Lanches": (1500, 4501),
    "Pizzas": (3500, 8001),
    "Brasileira": (2800, 9001),
    "Japonesa": (2500, 12001),
    "Sobremesas": (800, 2801),
    "Bebidas": (400, 1801),
}

STORE_KINDS: tuple[str, ...] = (
    "Lanches",
    "Pizzaria",
    "Grill",
    "Sushi",
    "Doceria",
    "Bar",
)


def as_money(value: Decimal) -> Decimal:
    """Quantize a Decimal to cents. Floats are rejected."""
    if isinstance(value, float) or not isinstance(value, Decimal):
        raise TypeError("money values must be Decimal, not float")
    return value.quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def snapshot_unit_price(price: Decimal) -> Decimal:
    """Copy the product price at the moment the item is ordered."""
    return as_money(price)


def random_price(rng: random.Random, category: str) -> Decimal:
    low, high = PRICE_CENTS[category]
    cents = rng.randrange(low, high)
    return Decimal(cents) / Decimal(100)


def random_delivery_fee(rng: random.Random) -> Decimal:
    cents = rng.randrange(499, 1500)
    return Decimal(cents) / Decimal(100)


@dataclass(frozen=True)
class ItemDraft:
    product_id: int
    quantity: int
    unit_price: Decimal


def order_amounts(
    items: tuple[ItemDraft, ...] | list[ItemDraft],
    delivery_fee: Decimal,
) -> tuple[Decimal, Decimal, Decimal]:
    """Return ``(subtotal, delivery_fee, total)`` with ``total = subtotal + fee``."""
    if not items:
        raise ValueError("an order needs at least one item")
    subtotal = Decimal("0")
    for item in items:
        if item.quantity <= 0:
            raise ValueError("quantity must be positive")
        subtotal += item.quantity * snapshot_unit_price(item.unit_price)
    fee = as_money(delivery_fee)
    subtotal = as_money(subtotal)
    return subtotal, fee, as_money(subtotal + fee)


@dataclass(frozen=True)
class AddressDraft:
    street: str
    number: str
    neighbourhood: str
    city: str
    state: str
    zip_code: str


@dataclass(frozen=True)
class CustomerDraft:
    name: str
    email: str
    phone: str
    addresses: tuple[tuple[AddressDraft, str, bool], ...]


@dataclass(frozen=True)
class StoreDraft:
    name: str
    area: str
    status: str
    address: AddressDraft


@dataclass(frozen=True)
class ProductDraft:
    store_index: int
    category_index: int
    name: str
    price: Decimal
    is_available: bool


@dataclass(frozen=True)
class DriverDraft:
    name: str
    license_status: str
    status: str


@dataclass(frozen=True)
class Catalog:
    categories: tuple[str, ...]
    customers: tuple[CustomerDraft, ...]
    stores: tuple[StoreDraft, ...]
    products: tuple[ProductDraft, ...]
    drivers: tuple[DriverDraft, ...]


@dataclass(frozen=True)
class CustomerRef:
    customer_id: int
    address_id: int


@dataclass(frozen=True)
class ProductChoice:
    product_id: int
    price: Decimal


@dataclass(frozen=True)
class OrderDraft:
    customer_id: int
    store_id: int
    delivery_address_id: int
    status: str
    items: tuple[ItemDraft, ...]
    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal
    cancel_at: str | None


def _faker(seed: int) -> Faker:
    fake = Faker("pt_BR")
    fake.seed_instance(seed)
    return fake


def _address(fake: Faker) -> AddressDraft:
    return AddressDraft(
        street=fake.street_name(),
        number=str(fake.building_number()),
        neighbourhood=fake.bairro(),
        city=fake.city(),
        state=fake.estado_sigla(),
        zip_code=fake.postcode(),
    )


def _store_status(rng: random.Random, index: int) -> str:
    if index == 0:
        return "open"
    roll = rng.randrange(100)
    if roll < 85:
        return "open"
    if roll < 95:
        return "paused"
    return "closed"


def _driver(rng: random.Random, fake: Faker) -> DriverDraft:
    roll = rng.randrange(100)
    if roll < 80:
        license_status = "valid"
    elif roll < 90:
        license_status = "pending"
    elif roll < 95:
        license_status = "expired"
    else:
        license_status = "suspended"
    if license_status == "valid" and rng.randrange(100) < 85:
        status = "available"
    else:
        status = "offline"
    return DriverDraft(fake.name(), license_status, status)


def build_catalog(
    *,
    customers: int,
    stores: int,
    products_per_store: int,
    drivers: int,
    seed: int,
) -> Catalog:
    """Deterministic catalog for one seed. Same seed, same rows."""
    if min(customers, stores, products_per_store, drivers) < 0:
        raise ValueError("counts must be zero or positive")
    rng = random.Random(seed)
    fake = _faker(seed)

    customer_rows: list[CustomerDraft] = []
    for index in range(customers):
        address_count = 2 if rng.randrange(4) == 0 else 1
        addresses = []
        for slot in range(address_count):
            label = "casa" if slot == 0 else "trabalho"
            addresses.append((_address(fake), label, slot == 0))
        customer_rows.append(
            CustomerDraft(
                name=fake.name(),
                email=f"{fake.user_name()}.{index}@example.com",
                phone=fake.phone_number(),
                addresses=tuple(addresses),
            )
        )

    store_rows: list[StoreDraft] = []
    for index in range(stores):
        store_rows.append(
            StoreDraft(
                name=f"{fake.last_name()} {rng.choice(STORE_KINDS)}",
                area=fake.bairro(),
                status=_store_status(rng, index),
                address=_address(fake),
            )
        )

    product_rows: list[ProductDraft] = []
    for store_index in range(stores):
        drafted: list[ProductDraft] = []
        for _ in range(products_per_store):
            category_index = rng.randrange(len(CATEGORIES))
            category = CATEGORIES[category_index]
            drafted.append(
                ProductDraft(
                    store_index=store_index,
                    category_index=category_index,
                    name=rng.choice(DISHES[category]),
                    price=random_price(rng, category),
                    is_available=rng.randrange(10) != 0,
                )
            )
        if drafted and not any(row.is_available for row in drafted):
            drafted[0] = ProductDraft(
                store_index=drafted[0].store_index,
                category_index=drafted[0].category_index,
                name=drafted[0].name,
                price=drafted[0].price,
                is_available=True,
            )
        product_rows.extend(drafted)

    driver_rows = [_driver(rng, fake) for _ in range(drivers)]
    if driver_rows and not any(
        row.status == "available" and row.license_status == "valid"
        for row in driver_rows
    ):
        driver_rows[0] = DriverDraft(driver_rows[0].name, "valid", "available")

    return Catalog(
        categories=CATEGORIES,
        customers=tuple(customer_rows),
        stores=tuple(store_rows),
        products=tuple(product_rows),
        drivers=tuple(driver_rows),
    )


def build_order(
    *,
    customer_id: int,
    address_id: int,
    store_id: int,
    products: tuple[ProductChoice, ...] | list[ProductChoice],
    rng: random.Random,
) -> OrderDraft:
    """One placed order. Item prices are copied from the products passed in."""
    if not products:
        raise ValueError("store has no products")
    count = rng.randint(1, min(4, len(products)))
    chosen = rng.sample(tuple(products), count)
    items = tuple(
        ItemDraft(
            product_id=product.product_id,
            quantity=rng.randint(1, 3),
            unit_price=snapshot_unit_price(product.price),
        )
        for product in chosen
    )
    subtotal, delivery_fee, total = order_amounts(items, random_delivery_fee(rng))
    return OrderDraft(
        customer_id=customer_id,
        store_id=store_id,
        delivery_address_id=address_id,
        status="placed",
        items=items,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total=total,
        cancel_at=cancellation_status(rng),
    )
