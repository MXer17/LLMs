
from app.services.database import get_connection


with get_connection() as conn:
    with conn.cursor() as cursor:
        cursor.execute("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
            ORDER BY table_name;
        """)

        tables = cursor.fetchall()

        for table in tables:
            print(table["table_name"])

print("Database service working!")
