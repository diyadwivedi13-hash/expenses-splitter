import sqlite3


DATABASE = "expenses.db"


def get_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def create_tables():

    connection = get_connection()
    cursor = connection.cursor()

    # Groups table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
    """)

    # People table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS people (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            FOREIGN KEY (group_id) REFERENCES groups(id)
        )
    """)

    # Expenses table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            amount REAL NOT NULL,
            paid_by TEXT NOT NULL,
            split_method TEXT NOT NULL,
            FOREIGN KEY (group_id) REFERENCES groups(id)
        )
    """)

    # Expense split details
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expense_splits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            expense_id INTEGER NOT NULL,
            person_name TEXT NOT NULL,
            amount REAL NOT NULL,
            FOREIGN KEY (expense_id) REFERENCES expenses(id)
        )
    """)

def create_group(group_name):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "INSERT INTO groups (name) VALUES (?)",
        (group_name,)
    )

    group_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return group_id


def save_people(group_id, people_list):

    connection = get_connection()
    cursor = connection.cursor()

    for person_name in people_list:
        cursor.execute(
            """
            INSERT INTO people (group_id, name)
            VALUES (?, ?)
            """,
            (group_id, person_name)
        )

    connection.commit()
    connection.close()


def show_saved_people():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM people")
    records = cursor.fetchall()

    for record in records:
        print(dict(record))

    connection.close()


def save_expense(group_id, expense_data, split_amounts):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO expenses
        (group_id, name, amount, paid_by, split_method)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            group_id,
            expense_data["name"],
            expense_data["amount"],
            expense_data["paid_by"],
            expense_data["split_method"]
        )
    )

    expense_id = cursor.lastrowid

    for person_name, amount in split_amounts.items():
        cursor.execute(
            """
            INSERT INTO expense_splits
            (expense_id, person_name, amount)
            VALUES (?, ?, ?)
            """,
            (expense_id, person_name, amount)
        )

    connection.commit()
    connection.close()

    return expense_id


def update_expense(expense_id, group_id, expense_data, split_amounts):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        UPDATE expenses
        SET name = ?, amount = ?, paid_by = ?, split_method = ?
        WHERE id = ? AND group_id = ?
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
        connection.close()
        return False

    cursor.execute(
        "DELETE FROM expense_splits WHERE expense_id = ?",
        (expense_id,)
    )

    for person_name, amount in split_amounts.items():
        cursor.execute(
            """
            INSERT INTO expense_splits
            (expense_id, person_name, amount)
            VALUES (?, ?, ?)
            """,
            (expense_id, person_name, amount)
        )

    connection.commit()
    connection.close()

    return True


def delete_expense(expense_id, group_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        DELETE FROM expense_splits
        WHERE expense_id IN (
            SELECT id FROM expenses
            WHERE id = ? AND group_id = ?
        )
        """,
        (expense_id, group_id)
    )

    cursor.execute(
        "DELETE FROM expenses WHERE id = ? AND group_id = ?",
        (expense_id, group_id)
    )

    deleted = cursor.rowcount > 0

    connection.commit()
    connection.close()

    return deleted
