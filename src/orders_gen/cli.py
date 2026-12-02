"""Command line: ``python -m orders_gen seed`` and ``simulate``."""

from __future__ import annotations

import argparse
import logging

import psycopg

from orders_gen.db import connect
from orders_gen.seed import seed
from orders_gen.simulate import simulate

logger = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        conn = connect()
    except (KeyError, psycopg.Error) as exc:
        logger.error("could not connect to Postgres: %s", exc)
        return 1
    try:
        if args.command == "seed":
            seed(
                conn,
                customers=args.customers,
                stores=args.stores,
                products_per_store=args.products_per_store,
                drivers=args.drivers,
                seed=args.seed,
            )
        else:
            simulate(
                conn,
                orders_per_minute=args.orders_per_minute,
                duration_seconds=args.duration_seconds,
                seed=args.seed,
                realtime=args.realtime,
            )
    finally:
        conn.close()
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="orders_gen",
        description="Generate realistic data for the orders database.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    seed_cmd = commands.add_parser("seed", help="insert customers, stores, products, drivers")
    seed_cmd.add_argument("--customers", type=_non_negative, default=200)
    seed_cmd.add_argument("--stores", type=_non_negative, default=20)
    seed_cmd.add_argument("--products-per-store", type=_non_negative, default=10)
    seed_cmd.add_argument("--drivers", type=_non_negative, default=30)
    seed_cmd.add_argument("--seed", type=int, default=42)

    simulate_cmd = commands.add_parser(
        "simulate",
        help="create orders and move each one through its lifecycle, tick by tick",
    )
    simulate_cmd.add_argument("--orders-per-minute", type=_non_negative, default=30)
    simulate_cmd.add_argument("--duration-seconds", type=_non_negative, default=120)
    simulate_cmd.add_argument("--seed", type=int, default=42)
    simulate_cmd.add_argument(
        "--realtime",
        action="store_true",
        help="make each tick last one wall-clock second (Ctrl+C stops cleanly)",
    )
    return parser


def _non_negative(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("expected an integer") from exc
    if number < 0:
        raise argparse.ArgumentTypeError("must be zero or positive")
    return number
