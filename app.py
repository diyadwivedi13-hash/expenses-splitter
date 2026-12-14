import os 
from flask import Flask, render_template, request, session, redirect, url_for
from database import (
    create_tables,
    create_group,
    save_people,
    save_expense,
    get_connection,
    update_expense,
    delete_expense,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "local-development-key")

# ---------- DATABASE HELPERS ----------

def get_group_expenses(group_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT * FROM expenses WHERE group_id = %s ORDER BY id",
        (group_id,)
    )
    records = cursor.fetchall()
    all_expenses = []

    for record in records:
        cursor.execute(
            """
            SELECT person_name, amount
            FROM expense_splits
            WHERE expense_id = %s
            """,
            (record["id"],)
        )
        splits = {
            row["person_name"]: row["amount"]
            for row in cursor.fetchall()
        }

        all_expenses.append({
            "id": record["id"],
            "name": record["name"],
            "amount": record["amount"],
            "paid_by": record["paid_by"],
            "split_method": record["split_method"],
            "splits": splits,
        })

    connection.close()
    return all_expenses


def get_one_group_expense(expense_id, group_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute(
        "SELECT * FROM expenses WHERE id = %s AND group_id = %s",
        (expense_id, group_id)
    )
    record = cursor.fetchone()

    if record is None:
        connection.close()
        return None

    cursor.execute(
        """
        SELECT person_name, amount
        FROM expense_splits
        WHERE expense_id = %s
        """,
        (expense_id,)
    )
    splits = {
        row["person_name"]: row["amount"]
        for row in cursor.fetchall()
    }
    connection.close()

    return {
        "id": record["id"],
        "name": record["name"],
        "amount": record["amount"],
        "paid_by": record["paid_by"],
        "split_method": record["split_method"],
        "splits": splits,
    }


def calculate_split_amounts(form, people, amount):
    """Validate the selected split method and return each person's share."""
    split_method = form.get("split_method", "")
    split_amounts = {}

    if split_method == "equal":
        share = amount / len(people)
        split_amounts = {person: share for person in people}

    elif split_method == "exact":
        try:
            values = {
                person: float(form.get(f"exact_{person}", "0") or 0)
                for person in people
            }
        except (ValueError, TypeError):
            return None, "Please enter valid exact amounts."

        if any(value < 0 for value in values.values()):
            return None, "Exact amounts cannot be negative."
        if abs(sum(values.values()) - amount) > 0.01:
            return None, "Exact amounts must add up to the total expense."
        split_amounts = values

    elif split_method == "percentage":
        try:
            percentages = {
                person: float(form.get(f"percentage_{person}", "0") or 0)
                for person in people
            }
        except (ValueError, TypeError):
            return None, "Please enter valid percentages."

        if any(value < 0 for value in percentages.values()):
            return None, "Percentages cannot be negative."
        if abs(sum(percentages.values()) - 100) > 0.01:
            return None, "Percentages must add up to 100%."
        split_amounts = {
            person: amount * percentages[person] / 100
            for person in people
        }

    elif split_method == "shares":
        try:
            shares = {
                person: float(form.get(f"shares_{person}", "0") or 0)
                for person in people
            }
        except (ValueError, TypeError):
            return None, "Please enter valid share values."

        if any(value < 0 for value in shares.values()):
            return None, "Shares cannot be negative."
        total_shares = sum(shares.values())
        if total_shares <= 0:
            return None, "At least one person's shares must be greater than zero."
        split_amounts = {
            person: amount * shares[person] / total_shares
            for person in people
        }

    elif split_method == "selected":
        selected_people = [
            person for person in people
            if form.get(f"selected_{person}")
        ]
        if not selected_people:
            return None, "Please select at least one person."
        share = amount / len(selected_people)
        split_amounts = {
            person: share if person in selected_people else 0
            for person in people
        }

    else:
        return None, "Please choose a valid split method."

    return split_amounts, None


def render_expense_summary():
    group_id = session.get("group_id")
    if group_id is None:
        return redirect(url_for("group"))
    return render_template(
        "result.html",
        expenses=get_group_expenses(group_id),
        people=session.get("people", []),
    )


# ---------- HOME ----------

@app.route("/")
def home():
    return render_template("index.html")


# ---------- CREATE GROUP ----------

@app.route("/group", methods=["GET", "POST"])
def group():
    if request.method == "GET":
        return render_template("group.html")

    try:
        number_of_people = int(request.form["number_of_people"])
    except (ValueError, KeyError):
        return "<h2>Invalid number of people.</h2><a href='/group'>Go back</a>"

    if not 2 <= number_of_people <= 20:
        return "<h2>Please choose between 2 and 20 people.</h2><a href='/group'>Go back</a>"

    group_id = create_group("Group")
    session["group_id"] = group_id
    session.pop("people", None)

    return render_template("people.html", number_of_people=number_of_people)


# ---------- SAVE PEOPLE ----------

@app.route("/people", methods=["POST"])
def people():
    group_id = session.get("group_id")
    if group_id is None:
        return "<h2>No group found.</h2><a href='/group'>Create a group</a>"

    try:
        number_of_people = int(request.form["number_of_people"])
    except (ValueError, KeyError):
        return "<h2>Invalid number.</h2><a href='/group'>Go back</a>"

    if not 2 <= number_of_people <= 20:
        return "<h2>Please choose between 2 and 20 people.</h2><a href='/group'>Go back</a>"

    people_list = []
    for i in range(number_of_people):
        name = request.form.get(f"person{i}", "").strip()
        if not name:
            return f"<h2>Please enter a name for Person {i + 1}.</h2><a href='/group'>Go back</a>"
        people_list.append(name)

    if len(people_list) != len(set(people_list)):
        return "<h2>Each person must have a different name.</h2><a href='/group'>Go back</a>"

    session["people"] = people_list
    save_people(group_id, people_list)
    return render_template("expense.html", people=people_list)


# ---------- ADD EXPENSE PAGE ----------

@app.route("/add-expense")
def add_expense():
    if "people" not in session or "group_id" not in session:
        return "<h2>No group found.</h2><a href='/group'>Create a group</a>"
    return render_template("expense.html", people=session["people"])


# ---------- SAVE NEW EXPENSE ----------

@app.route("/expense", methods=["POST"])
def expense():
    people = session.get("people")
    group_id = session.get("group_id")
    if not people or group_id is None:
        return "<h2>No group found.</h2><a href='/group'>Create a group</a>"

    expense_name = request.form.get("expense_name", "").strip()
    paid_by = request.form.get("paid_by", "")
    split_method = request.form.get("split_method", "")

    if not expense_name:
        return "<h2>Please enter an expense name.</h2><a href='/add-expense'>Go back</a>"

    try:
        amount = float(request.form.get("amount", "0"))
    except (ValueError, TypeError):
        amount = 0

    if amount <= 0:
        return "<h2>Amount must be greater than zero.</h2><a href='/add-expense'>Go back</a>"

    if paid_by not in people:
        return "<h2>Please choose a valid payer.</h2><a href='/add-expense'>Go back</a>"

    split_amounts, error = calculate_split_amounts(request.form, people, amount)
    if error:
        return f"<h2>{error}</h2><a href='/add-expense'>Go back</a>"

    expense_data = {
        "name": expense_name,
        "amount": amount,
        "paid_by": paid_by,
        "split_method": split_method,
    }
    save_expense(group_id, expense_data, split_amounts)
    return render_expense_summary()


# ---------- EDIT EXPENSE ----------

@app.route("/edit-expense/<int:expense_id>", methods=["GET", "POST"])
def edit_expense(expense_id):
    people = session.get("people")
    group_id = session.get("group_id")

    if not people or group_id is None:
        return "<h2>No active group found.</h2><a href='/group'>Create a group</a>"

    saved_expense = get_one_group_expense(expense_id, group_id)
    if saved_expense is None:
        return "<h2>Expense not found in this group.</h2><a href='/settlement'>Return</a>"

    if request.method == "GET":
        return render_template(
            "edit_expense.html",
            people=people,
            expense=saved_expense,
        )

    expense_name = request.form.get("expense_name", "").strip()
    paid_by = request.form.get("paid_by", "")
    split_method = request.form.get("split_method", "")

    if not expense_name:
        return "<h2>Please enter an expense name.</h2><a href='javascript:history.back()'>Go back</a>"

    try:
        amount = float(request.form.get("amount", "0"))
    except (ValueError, TypeError):
        amount = 0

    if amount <= 0:
        return "<h2>Amount must be greater than zero.</h2><a href='javascript:history.back()'>Go back</a>"

    if paid_by not in people:
        return "<h2>Please choose a valid payer.</h2><a href='javascript:history.back()'>Go back</a>"

    split_amounts, error = calculate_split_amounts(request.form, people, amount)
    if error:
        return f"<h2>{error}</h2><a href='javascript:history.back()'>Go back</a>"

    expense_data = {
        "name": expense_name,
        "amount": amount,
        "paid_by": paid_by,
        "split_method": split_method,
    }

    if not update_expense(expense_id, group_id, expense_data, split_amounts):
        return "<h2>Could not update this expense.</h2><a href='/settlement'>Return</a>"

    return render_expense_summary()


# ---------- DELETE EXPENSE ----------

@app.route("/delete-expense/<int:expense_id>", methods=["POST"])
def remove_expense(expense_id):
    group_id = session.get("group_id")
    if group_id is None:
        return "<h2>No active group found.</h2><a href='/group'>Create a group</a>"

    if not delete_expense(expense_id, group_id):
        return "<h2>Expense not found or already deleted.</h2><a href='/settlement'>Return</a>"

    return render_expense_summary()


# ---------- SETTLEMENT ----------

@app.route("/settlement")
def settlement():
    people = session.get("people")
    group_id = session.get("group_id")

    if not people or group_id is None:
        return "<h2>No group found.</h2><a href='/group'>Create a group</a>"

    all_expenses = get_group_expenses(group_id)
    balances = {person: 0.0 for person in people}

    for item in all_expenses:
        balances[item["paid_by"]] += item["amount"]
        for person in people:
            balances[person] -= item["splits"].get(person, 0)

    creditors = [
        [person, balance]
        for person, balance in balances.items()
        if balance > 0.01
    ]
    debtors = [
        [person, -balance]
        for person, balance in balances.items()
        if balance < -0.01
    ]

    transactions = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        payment = min(debtors[i][1], creditors[j][1])
        transactions.append({
            "from": debtors[i][0],
            "to": creditors[j][0],
            "amount": round(payment, 2),
        })
        debtors[i][1] -= payment
        creditors[j][1] -= payment
        if debtors[i][1] < 0.01:
            i += 1
        if creditors[j][1] < 0.01:
            j += 1

    return render_template(
        "settlement.html",
        balances=balances,
        transactions=transactions,
    )


# ---------- NEW GROUP ----------

@app.route("/new-group")
def new_group():
    session.pop("people", None)
    session.pop("group_id", None)
    return render_template("group.html")


# ---------- RUN APPLICATION ----------

create_tables()

if __name__ == "__main__":
    app.run(debug=True)