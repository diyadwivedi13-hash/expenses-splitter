
import os
import psycopg
from psycopg.rows import dict_row
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.environ.get("DATABASE_URL")


def get_connection():
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is missing. Please configure your Neon connection string."
        )

    return psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row
    )


def create_tables():
    connection = get_connection()

    try:
        with connection.cursor() as cursor:

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS groups (
                    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    name TEXT NOT NULL
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS people (
                    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    group_id INTEGER NOT NULL REFERENCES groups(id),
                    name TEXT NOT NULL
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    group_id INTEGER NOT NULL REFERENCES groups(id),
                    name TEXT NOT NULL,
                    amount DOUBLE PRECISION NOT NULL,
                    paid_by TEXT NOT NULL,
                    split_method TEXT NOT NULL
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS expense_splits (
                    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    expense_id INTEGER NOT NULL REFERENCES expenses(id),
                    person_name TEXT NOT NULL,
                    amount DOUBLE PRECISION NOT NULL
                )
            """)
        connection.commit()
    finally:
        connection.close()


def create_group(group_name):
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO groups (name) VALUES (%s) RETURNING id",
                (group_name,)
            )
            group_id = cursor.fetchone()["id"]

        connection.commit()
        return group_id

    finally:
        connection.close()


def save_people(group_id, people_list):
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            for person_name in people_list:
                cursor.execute(
                    """
                    INSERT INTO people (group_id, name)
                    VALUES (%s, %s)
                    """,
                    (group_id, person_name)
                )

        connection.commit()

    finally:
        connection.close()


def show_saved_people():
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT * FROM people")
            records = cursor.fetchall()

            for record in records:
                print(record)

    finally:
        connection.close()


def save_expense(group_id, expense_data, split_amounts):
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO expenses
                (group_id, name, amount, paid_by, split_method)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    group_id,
                    expense_data["name"],
                    expense_data["amount"],
                    expense_data["paid_by"],
                    expense_data["split_method"]
                )
            )

            expense_id = cursor.fetchone()["id"]

            for person_name, amount in split_amounts.items():
                cursor.execute(
                    """
                    INSERT INTO expense_splits
                    (expense_id, person_name, amount)
                    VALUES (%s, %s, %s)
                    """,
                    (expense_id, person_name, amount)
                )

        connection.commit()
        return expense_id

    finally:
        connection.close()


def update_expense(expense_id, group_id, expense_data, split_amounts):
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE expenses
                SET name = %s, amount = %s, paid_by = %s, split_method = %s
                WHERE id = %s AND group_id = %s
                """,
                (
                    expense_data["name"],
                    expense_data["amount"],
                    expense_data["paid_by"],
                    expense_data["split_method"],
                    expense_id,
                    group_id
                )
            )

            if cursor.rowcount == 0:
                connection.rollback()
                return False

            cursor.execute(
                "DELETE FROM expense_splits WHERE expense_id = %s",
                (expense_id,)
            )

            for person_name, amount in split_amounts.items():
                cursor.execute(
                    """
                    INSERT INTO expense_splits
                    (expense_id, person_name, amount)
                    VALUES (%s, %s, %s)
                    """,
                    (expense_id, person_name, amount)
                )

        connection.commit()
        return True

    finally:
        connection.close()


def delete_expense(expense_id, group_id):
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM expense_splits
                WHERE expense_id IN (
                    SELECT id FROM expenses
                    WHERE id = %s AND group_id = %s
                )
                """,
                (expense_id, group_id)
            )

            cursor.execute(
                "DELETE FROM expenses WHERE id = %s AND group_id = %s",
                (expense_id, group_id)
            )

            deleted = cursor.rowcount > 0

        connection.commit()
        return deleted

    finally:
        connection.close()
