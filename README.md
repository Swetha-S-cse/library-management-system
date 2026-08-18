# Shelfwise — Library Management System

A Python web application for managing books, members, and book issue/return
records. Built with **Flask** and **SQLite**, with a clean custom UI (no
Bootstrap) styled around a library-desk theme.

Built as an internship project to demonstrate CRUD operations, relational
data modeling, search/filtering, and structured exception handling in a
real, runnable web app.

## Features

- **Book Management** — add, edit, delete, and list books (title, author,
  ISBN, category, publisher, total/available copies)
- **Member Management** — add, edit, delete, and list members (name, email,
  phone, address, active/inactive status)
- **Issue & Return Books** — issue a book to a member (with a 14-day loan
  period), return a book, and automatically calculate late fines
- **Search & Filter** — search books by title/author/ISBN and filter by
  category; search members by name/email/phone; filter issue records by
  Issued / Overdue / Returned; a combined search page across books and
  members
- **Data Storage** — persisted in a local SQLite database (`library.db`),
  created automatically on first run from `schema.sql`
- **Exception Handling** — custom exception classes (`exceptions.py`) for
  every failure case — duplicate ISBN/email, book not available, member
  loan limit exceeded, deleting a book/member with active loans, invalid
  form input, etc. — each caught in the Flask routes and shown to the user
  as a clear message instead of a crash

## Business rules

- A book can only be issued if it has at least one available copy.
- A member can hold a maximum of **3** books at once.
- The loan period is **14 days**; returning late adds a fine of **₹5/day**.
- Books and members with active (unreturned) loans cannot be deleted.

## Project structure

```
library_management/
├── app.py                 # Flask routes (the web application)
├── database.py            # Data access layer + business rules
├── exceptions.py          # Custom exception classes
├── schema.sql              # SQLite table definitions
├── requirements.txt
├── README.md
├── static/
│   └── css/style.css      # Application styling
└── templates/
    ├── base.html           # Shared layout + navigation
    ├── index.html          # Dashboard
    ├── books.html / book_form.html
    ├── members.html / member_form.html
    ├── issues.html / issue_form.html
    ├── search.html
    ├── 404.html / 500.html
```

## Getting started

### 1. Requirements

- Python 3.9+

### 2. Set up a virtual environment (recommended)

```bash
python -m venv venv
source venv/bin/activate       # on Windows: venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the app

```bash
python app.py
```

The database file `library.db` is created automatically on first run —
no manual setup needed. Open your browser to:

```
http://127.0.0.1:5000
```

## Using the app

1. **Books** → add a few titles with copy counts.
2. **Members** → register a few borrowers.
3. **Issue / Return** → issue a book to a member; it disappears from the
   available list until it's marked returned.
4. **Search** → look up anything across both books and members from one box.

## Tech stack

| Layer      | Choice                          |
|------------|----------------------------------|
| Backend    | Python, Flask                   |
| Database   | SQLite (via the `sqlite3` module) |
| Frontend   | Jinja2 templates, hand-written CSS |
| Fonts      | Fraunces, Inter, IBM Plex Mono (Google Fonts) |

## Publishing to GitHub

```bash
git init
git add .
git commit -m "Library Management System"
git branch -M main
git remote add origin https://github.com/<your-username>/<repo-name>.git
git push -u origin main
```

(`library.db` is excluded via `.gitignore` since it's generated locally —
each clone gets a fresh, empty database on first run.)

## Possible extensions

- User authentication (librarian login)
- Email/SMS due-date reminders
- CSV export of reports
- Pagination for large catalogs
