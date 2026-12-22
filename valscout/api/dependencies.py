from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from valscout.api.database import connect_store


def get_db() -> Iterator[Any]:
    connection = connect_store()
    try:
        yield connection
    finally:
        connection.close()