
from app.services.database import get_connection


def add_document(document: dict):
    with get_connection() as conn:
        insert_document(conn, document)


def insert_document(conn, document: dict):
    conn.execute(
        """
        INSERT INTO documents (
            id,
            name,
            stored_name,
            size,
            status,
            uploaded_at
        )
        VALUES (
            %(id)s,
            %(name)s,
            %(stored_name)s,
            %(size)s,
            %(status)s,
            %(uploaded_at)s
        )
        """,
        document
    )


def get_documents() -> list[dict]:
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT *
            FROM documents
            ORDER BY uploaded_at DESC
            """
        ).fetchall()


def get_document(document_id: str) -> dict | None:
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT *
            FROM documents
            WHERE id = %s
            """,
            (document_id,)
        ).fetchone()


def delete_document(document_id: str) -> bool:
    with get_connection() as conn:
        result = conn.execute(
            """
            DELETE FROM documents
            WHERE id = %s
            """,
            (document_id,)
        )

        return result.rowcount > 0


def update_document_status(document_id: str, status: str):
    with get_connection() as conn:
        conn.execute(
            """
            UPDATE documents
            SET status = %s
            WHERE id = %s
            """,
            (status, document_id)
        )
