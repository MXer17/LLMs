
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from pgvector.psycopg import register_vector

from app.config import settings


@contextmanager
def get_connection():
    with psycopg.connect(
        settings.database_url,
        row_factory=dict_row
    ) as conn:
        register_vector(conn)
        yield conn
