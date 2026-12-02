import ast
import re
from pathlib import Path

from orders_gen import db

UPDATED_AT = re.compile(r"updated_at\s*=\s*now\(\)", re.IGNORECASE)
UPDATE_ADDRESSES = re.compile(r"^\s*UPDATE\s+addresses\b", re.IGNORECASE)


def _sql_strings() -> list[str]:
    source = Path(db.__file__).read_text()
    tree = ast.parse(source)
    statements = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if any(token in node.value.upper() for token in ("SELECT", "INSERT", "UPDATE", "DELETE")):
                statements.append(node.value)
    return statements


def test_sql_is_not_an_fstring():
    source = Path(db.__file__).read_text()
    tree = ast.parse(source)
    for node in ast.walk(tree):
        assert not isinstance(node, ast.JoinedStr)


def test_updates_set_updated_at_and_addresses_are_immutable():
    statements = _sql_strings()
    updates = [s for s in statements if s.lstrip().upper().startswith("UPDATE")]
    assert updates
    for statement in updates:
        assert UPDATED_AT.search(statement), statement
        assert not UPDATE_ADDRESSES.search(statement), statement