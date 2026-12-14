
from database import get_connection

connection = get_connection()
cursor = connection.cursor()

print("\n--- SAVED GROUPS ---")
cursor.execute("SELECT * FROM groups")
for row in cursor.fetchall():
    print(dict(row))

print("\n--- SAVED PEOPLE ---")
cursor.execute("SELECT * FROM people")
for row in cursor.fetchall():
    print(dict(row))

print("\n--- SAVED EXPENSES ---")
cursor.execute("SELECT * FROM expenses")
for row in cursor.fetchall():
    print(dict(row))

print("\n--- SAVED EXPENSE SPLITS ---")
cursor.execute("SELECT * FROM expense_splits")
for row in cursor.fetchall():
    print(dict(row))

connection.close()

