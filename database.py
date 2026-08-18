"""
Data access layer for the Library Management System.

All SQLite access is funneled through this module so app.py (the Flask
routes) never writes raw SQL. Business rules — a member can't hold more
than MAX_BOOKS_PER_MEMBER books, a book can't be issued with zero
copies available, fines accrue at FINE_PER_DAY once a book is overdue —
live here too, and are enforced by raising the custom exceptions in
exceptions.py rather than failing silently or with a bare traceback.
"""

import sqlite3
import os
from datetime import datetime, timedelta

from exceptions import (
    InvalidDataError,
    DuplicateISBNError,
    DuplicateEmailError,
    BookNotFoundError,
    MemberNotFoundError,
    IssueNotFoundError,
    BookNotAvailableError,
    MemberLimitExceededError,
    BookAlreadyReturnedError,
    BookHasActiveIssuesError,
    MemberHasActiveIssuesError,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "library.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

LOAN_PERIOD_DAYS = 14
FINE_PER_DAY = 5.0          # currency units per day overdue
MAX_BOOKS_PER_MEMBER = 3
DATE_FMT = "%Y-%m-%d"


def get_connection():
    """Open a connection with row access by column name and FKs enforced."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables if the database file/schema doesn't exist yet."""
    with open(SCHEMA_PATH, "r") as f:
        schema = f.read()
    conn = get_connection()
    try:
        conn.executescript(schema)
        conn.commit()
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Validation helpers
# --------------------------------------------------------------------------

def _require(value, field_name):
    if value is None or str(value).strip() == "":
        raise InvalidDataError(f"{field_name} is required.")
    return str(value).strip()


def _require_positive_int(value, field_name):
    try:
        n = int(value)
    except (TypeError, ValueError):
        raise InvalidDataError(f"{field_name} must be a whole number.")
    if n <= 0:
        raise InvalidDataError(f"{field_name} must be greater than zero.")
    return n


def _require_email(value):
    value = _require(value, "Email")
    if "@" not in value or "." not in value.split("@")[-1]:
        raise InvalidDataError("Enter a valid email address.")
    return value


# --------------------------------------------------------------------------
# Book Management
# --------------------------------------------------------------------------

def add_book(title, author, isbn, category, publisher, total_copies):
    title = _require(title, "Title")
    author = _require(author, "Author")
    isbn = _require(isbn, "ISBN")
    category = _require(category, "Category")
    publisher = (publisher or "").strip()
    total_copies = _require_positive_int(total_copies, "Total copies")

    conn = get_connection()
    try:
        try:
            cur = conn.execute(
                """INSERT INTO books
                   (title, author, isbn, category, publisher, total_copies, available_copies)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (title, author, isbn, category, publisher, total_copies, total_copies),
            )
            conn.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            raise DuplicateISBNError(f"A book with ISBN '{isbn}' already exists.")
    finally:
        conn.close()


def update_book(book_id, title, author, isbn, category, publisher, total_copies):
    title = _require(title, "Title")
    author = _require(author, "Author")
    isbn = _require(isbn, "ISBN")
    category = _require(category, "Category")
    publisher = (publisher or "").strip()
    total_copies = _require_positive_int(total_copies, "Total copies")

    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if not existing:
            raise BookNotFoundError(f"Book #{book_id} was not found.")

        issued_out = existing["total_copies"] - existing["available_copies"]
        if total_copies < issued_out:
            raise InvalidDataError(
                f"Cannot set total copies below {issued_out}: that many copies are currently issued out."
            )
        new_available = total_copies - issued_out

        try:
            conn.execute(
                """UPDATE books SET title=?, author=?, isbn=?, category=?,
                   publisher=?, total_copies=?, available_copies=? WHERE id=?""",
                (title, author, isbn, category, publisher, total_copies, new_available, book_id),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            raise DuplicateISBNError(f"A book with ISBN '{isbn}' already exists.")
    finally:
        conn.close()


def delete_book(book_id):
    conn = get_connection()
    try:
        book = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if not book:
            raise BookNotFoundError(f"Book #{book_id} was not found.")
        active = conn.execute(
            "SELECT COUNT(*) c FROM issues WHERE book_id = ? AND status = 'Issued'", (book_id,)
        ).fetchone()["c"]
        if active > 0:
            raise BookHasActiveIssuesError(
                "This book cannot be deleted while copies are still issued out."
            )
        conn.execute("DELETE FROM books WHERE id = ?", (book_id,))
        conn.commit()
    finally:
        conn.close()


def get_book(book_id):
    conn = get_connection()
    try:
        book = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if not book:
            raise BookNotFoundError(f"Book #{book_id} was not found.")
        return dict(book)
    finally:
        conn.close()


def list_books(query=None, category=None):
    """Return all books, optionally filtered by a search term and/or category."""
    sql = "SELECT * FROM books WHERE 1=1"
    params = []
    if query:
        sql += " AND (title LIKE ? OR author LIKE ? OR isbn LIKE ?)"
        like = f"%{query.strip()}%"
        params += [like, like, like]
    if category:
        sql += " AND category = ?"
        params.append(category)
    sql += " ORDER BY title COLLATE NOCASE"

    conn = get_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def list_categories():
    conn = get_connection()
    try:
        rows = conn.execute("SELECT DISTINCT category FROM books ORDER BY category").fetchall()
        return [r["category"] for r in rows]
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Member Management
# --------------------------------------------------------------------------

def add_member(name, email, phone, address):
    name = _require(name, "Name")
    email = _require_email(email)
    phone = _require(phone, "Phone")
    address = (address or "").strip()

    conn = get_connection()
    try:
        try:
            cur = conn.execute(
                "INSERT INTO members (name, email, phone, address) VALUES (?, ?, ?, ?)",
                (name, email, phone, address),
            )
            conn.commit()
            return cur.lastrowid
        except sqlite3.IntegrityError:
            raise DuplicateEmailError(f"A member with email '{email}' already exists.")
    finally:
        conn.close()


def update_member(member_id, name, email, phone, address, status):
    name = _require(name, "Name")
    email = _require_email(email)
    phone = _require(phone, "Phone")
    address = (address or "").strip()
    status = status if status in ("Active", "Inactive") else "Active"

    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        if not existing:
            raise MemberNotFoundError(f"Member #{member_id} was not found.")
        try:
            conn.execute(
                "UPDATE members SET name=?, email=?, phone=?, address=?, status=? WHERE id=?",
                (name, email, phone, address, status, member_id),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            raise DuplicateEmailError(f"A member with email '{email}' already exists.")
    finally:
        conn.close()


def delete_member(member_id):
    conn = get_connection()
    try:
        member = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        if not member:
            raise MemberNotFoundError(f"Member #{member_id} was not found.")
        active = conn.execute(
            "SELECT COUNT(*) c FROM issues WHERE member_id = ? AND status = 'Issued'", (member_id,)
        ).fetchone()["c"]
        if active > 0:
            raise MemberHasActiveIssuesError(
                "This member cannot be deleted while they still have books issued out."
            )
        conn.execute("DELETE FROM members WHERE id = ?", (member_id,))
        conn.commit()
    finally:
        conn.close()


def get_member(member_id):
    conn = get_connection()
    try:
        member = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        if not member:
            raise MemberNotFoundError(f"Member #{member_id} was not found.")
        return dict(member)
    finally:
        conn.close()


def list_members(query=None):
    sql = "SELECT * FROM members WHERE 1=1"
    params = []
    if query:
        sql += " AND (name LIKE ? OR email LIKE ? OR phone LIKE ?)"
        like = f"%{query.strip()}%"
        params += [like, like, like]
    sql += " ORDER BY name COLLATE NOCASE"

    conn = get_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Issue & Return
# --------------------------------------------------------------------------

def issue_book(book_id, member_id):
    conn = get_connection()
    try:
        book = conn.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if not book:
            raise BookNotFoundError(f"Book #{book_id} was not found.")
        member = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        if not member:
            raise MemberNotFoundError(f"Member #{member_id} was not found.")

        if book["available_copies"] <= 0:
            raise BookNotAvailableError(f"'{book['title']}' has no copies available right now.")

        active_count = conn.execute(
            "SELECT COUNT(*) c FROM issues WHERE member_id = ? AND status = 'Issued'", (member_id,)
        ).fetchone()["c"]
        if active_count >= MAX_BOOKS_PER_MEMBER:
            raise MemberLimitExceededError(
                f"{member['name']} already has {MAX_BOOKS_PER_MEMBER} books issued "
                f"and cannot borrow more until one is returned."
            )

        issue_date = datetime.now()
        due_date = issue_date + timedelta(days=LOAN_PERIOD_DAYS)

        conn.execute(
            """INSERT INTO issues (book_id, member_id, issue_date, due_date, status)
               VALUES (?, ?, ?, ?, 'Issued')""",
            (book_id, member_id, issue_date.strftime(DATE_FMT), due_date.strftime(DATE_FMT)),
        )
        conn.execute(
            "UPDATE books SET available_copies = available_copies - 1 WHERE id = ?", (book_id,)
        )
        conn.commit()
    finally:
        conn.close()


def return_book(issue_id):
    conn = get_connection()
    try:
        issue = conn.execute("SELECT * FROM issues WHERE id = ?", (issue_id,)).fetchone()
        if not issue:
            raise IssueNotFoundError(f"Issue record #{issue_id} was not found.")
        if issue["status"] == "Returned":
            raise BookAlreadyReturnedError("This book has already been returned.")

        return_date = datetime.now()
        due_date = datetime.strptime(issue["due_date"], DATE_FMT)
        days_late = (return_date.date() - due_date.date()).days
        fine = round(days_late * FINE_PER_DAY, 2) if days_late > 0 else 0.0

        conn.execute(
            "UPDATE issues SET return_date=?, status='Returned', fine=? WHERE id=?",
            (return_date.strftime(DATE_FMT), fine, issue_id),
        )
        conn.execute(
            "UPDATE books SET available_copies = available_copies + 1 WHERE id = ?",
            (issue["book_id"],),
        )
        conn.commit()
        return fine
    finally:
        conn.close()


def list_issues(status=None, query=None):
    """Return issue records joined with book/member info, optionally filtered."""
    sql = """
        SELECT issues.*, books.title AS book_title, books.isbn AS isbn,
               members.name AS member_name, members.email AS member_email
        FROM issues
        JOIN books ON books.id = issues.book_id
        JOIN members ON members.id = issues.member_id
        WHERE 1=1
    """
    params = []
    if status == "Overdue":
        sql += " AND issues.status = 'Issued' AND issues.due_date < ?"
        params.append(datetime.now().strftime(DATE_FMT))
    elif status in ("Issued", "Returned"):
        sql += " AND issues.status = ?"
        params.append(status)

    if query:
        sql += " AND (books.title LIKE ? OR members.name LIKE ?)"
        like = f"%{query.strip()}%"
        params += [like, like]

    sql += " ORDER BY issues.status ASC, issues.due_date ASC"

    conn = get_connection()
    try:
        rows = conn.execute(sql, params).fetchall()
        today = datetime.now().strftime(DATE_FMT)
        result = []
        for r in rows:
            d = dict(r)
            d["is_overdue"] = d["status"] == "Issued" and d["due_date"] < today
            result.append(d)
        return result
    finally:
        conn.close()


# --------------------------------------------------------------------------
# Dashboard stats
# --------------------------------------------------------------------------

def get_dashboard_stats():
    conn = get_connection()
    try:
        total_books = conn.execute("SELECT COALESCE(SUM(total_copies),0) c FROM books").fetchone()["c"]
        available_books = conn.execute("SELECT COALESCE(SUM(available_copies),0) c FROM books").fetchone()["c"]
        total_members = conn.execute("SELECT COUNT(*) c FROM members").fetchone()["c"]
        issued_now = conn.execute("SELECT COUNT(*) c FROM issues WHERE status='Issued'").fetchone()["c"]
        overdue = conn.execute(
            "SELECT COUNT(*) c FROM issues WHERE status='Issued' AND due_date < ?",
            (datetime.now().strftime(DATE_FMT),),
        ).fetchone()["c"]
        return {
            "total_titles": conn.execute("SELECT COUNT(*) c FROM books").fetchone()["c"],
            "total_books": total_books,
            "available_books": available_books,
            "total_members": total_members,
            "issued_now": issued_now,
            "overdue": overdue,
        }
    finally:
        conn.close()
