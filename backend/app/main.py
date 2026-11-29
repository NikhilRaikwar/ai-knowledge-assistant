"""Uvicorn entrypoint: `uvicorn app.main:app` from the backend directory.

`app` is built on import so the usual uvicorn command works. Tests construct
their own app through app.factory.create_app and do not import this module,
which keeps the embedding model from loading during pytest.
"""

from __future__ import annotations

import logging

from app.factory import create_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)

app = create_app()
