# Expense Splitter

Expense Splitter is a web application built using Python and Flask that helps groups manage shared expenses and calculate who owes whom.

## Features

- Create expense groups.
- Add group members.
- Add and manage expenses.
- Split expenses using five methods:
  - Equal Split
  - Exact Amount
  - Percentage
  - Shares / Ratio
  - Selected People
- Edit and delete expenses.
- Calculate individual balances.
- Generate settlement transactions.

## Technologies Used

- Python
- Flask
- PostgreSQL (Neon)
- Psycopg
- HTML
- CSS
- JavaScript

## How to Run Locally

1. Install Python.
2. Clone this repository.
3. Open the project folder in VS Code.
4. Install the required packages:

   ```bash
   pip install -r requirements.txt
   ```

5. Create a `.env` file in the project folder and add your Neon database connection string:

   ```env
   DATABASE_URL=your_neon_connection_string
   ```

6. Start the application:

   ```bash
   python app.py
   ```

7. Open `http://127.0.0.1:5000` in your browser.

## Database

The application uses Neon PostgreSQL to store groups, people, expenses, and expense split details.

Keep your `.env` file private. Never upload database credentials to GitHub.

## Project Status

The main application features have been implemented and tested.
