import ast
import random
from decimal import Decimal
from pathlib import Path

import orders_gen.build as build
import orders_gen.lifecycle as lifecycle
from orders_gen.build import ProductChoice, build_catalog, build_order


def test_same_seed_builds_the_same_catalog():
    kwargs = dict(customers=20, stores=3, products_per_store=4, drivers=5, seed=42)
    assert build_catalog(**kwargs) == build_catalog(**kwargs)


def test_different_seed_builds_a_different_catalog():
    common = dict(customers=20, stores=3, products_per_store=4, drivers=5)
    assert build_catalog(**common, seed=42) != build_catalog(**common, seed=7)


def test_same_seed_builds_the_same_order():
    products = (
        ProductChoice(product_id=1, price=Decimal("12.00")),
        ProductChoice(product_id=2, price=Decimal("7.50")),
        ProductChoice(product_id=3, price=Decimal("22.00")),
    )
    kwargs = dict(customer_id=4, address_id=9, store_id=2, products=products)
    assert build_order(**kwargs, rng=random.Random(42)) == build_order(
        **kwargs, rng=random.Random(42)
    )


def test_row_builders_do_not_import_the_database():
    for module in (build, lifecycle):
        tree = ast.parse(Path(module.__file__).read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or "", *[alias.name for alias in node.names]]
            else:
                continue
            assert all("psycopg" not in name for name in names)
