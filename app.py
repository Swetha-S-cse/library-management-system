"""
Library Management System — Flask web application.

Run with:
    python app.py

Then open http://127.0.0.1:5000 in a browser.
"""

from flask import Flask, render_template, request, redirect, url_for, flash

import database as db
from exceptions import LibraryError

app = Flask(__name__)
app.secret_key = "dev-secret-key-change-this-in-production"

with app.app_context():
    db.init_db()


# --------------------------------------------------------------------------
# Dashboard
# --------------------------------------------------------------------------

@app.route("/")
def dashboard():
    stats = db.get_dashboard_stats()
    recent_issues = db.list_issues()[:5]
    return render_template("index.html", stats=stats, recent_issues=recent_issues)


# --------------------------------------------------------------------------
# Book Management
# --------------------------------------------------------------------------

@app.route("/books")
def books_list():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    books = db.list_books(query=query or None, category=category or None)
    categories = db.list_categories()
    return render_template(
        "books.html", books=books, categories=categories, query=query, selected_category=category
    )


@app.route("/books/new", methods=["GET", "POST"])
def book_new():
    if request.method == "POST":
        try:
            db.add_book(
                title=request.form.get("title"),
                author=request.form.get("author"),
                isbn=request.form.get("isbn"),
                category=request.form.get("category"),
                publisher=request.form.get("publisher"),
                total_copies=request.form.get("total_copies"),
            )
            flash("Book added.", "success")
            return redirect(url_for("books_list"))
        except LibraryError as e:
            flash(str(e), "error")
            return render_template("book_form.html", book=request.form, mode="new")
    return render_template("book_form.html", book={}, mode="new")


@app.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
def book_edit(book_id):
    try:
        book = db.get_book(book_id)
    except LibraryError as e:
        flash(str(e), "error")
        return redirect(url_for("books_list"))

    if request.method == "POST":
        try:
            db.update_book(
                book_id=book_id,
                title=request.form.get("title"),
                author=request.form.get("author"),
                isbn=request.form.get("isbn"),
                category=request.form.get("category"),
                publisher=request.form.get("publisher"),
                total_copies=request.form.get("total_copies"),
            )
            flash("Book updated.", "success")
            return redirect(url_for("books_list"))
        except LibraryError as e:
            flash(str(e), "error")
            merged = dict(book)
            merged.update(request.form)
            return render_template("book_form.html", book=merged, mode="edit", book_id=book_id)

    return render_template("book_form.html", book=book, mode="edit", book_id=book_id)


@app.route("/books/<int:book_id>/delete", methods=["POST"])
def book_delete(book_id):
    try:
        db.delete_book(book_id)
        flash("Book deleted.", "success")
    except LibraryError as e:
        flash(str(e), "error")
    return redirect(url_for("books_list"))


# --------------------------------------------------------------------------
# Member Management
# --------------------------------------------------------------------------

@app.route("/members")
def members_list():
    query = request.args.get("q", "").strip()
    members = db.list_members(query=query or None)
    return render_template("members.html", members=members, query=query)


@app.route("/members/new", methods=["GET", "POST"])
def member_new():
    if request.method == "POST":
        try:
            db.add_member(
                name=request.form.get("name"),
                email=request.form.get("email"),
                phone=request.form.get("phone"),
                address=request.form.get("address"),
            )
            flash("Member added.", "success")
            return redirect(url_for("members_list"))
        except LibraryError as e:
            flash(str(e), "error")
            return render_template("member_form.html", member=request.form, mode="new")
    return render_template("member_form.html", member={}, mode="new")


@app.route("/members/<int:member_id>/edit", methods=["GET", "POST"])
def member_edit(member_id):
    try:
        member = db.get_member(member_id)
    except LibraryError as e:
        flash(str(e), "error")
        return redirect(url_for("members_list"))

    if request.method == "POST":
        try:
            db.update_member(
                member_id=member_id,
                name=request.form.get("name"),
                email=request.form.get("email"),
                phone=request.form.get("phone"),
                address=request.form.get("address"),
                status=request.form.get("status"),
            )
            flash("Member updated.", "success")
            return redirect(url_for("members_list"))
        except LibraryError as e:
            flash(str(e), "error")
            merged = dict(member)
            merged.update(request.form)
            return render_template("member_form.html", member=merged, mode="edit", member_id=member_id)

    return render_template("member_form.html", member=member, mode="edit", member_id=member_id)


@app.route("/members/<int:member_id>/delete", methods=["POST"])
def member_delete(member_id):
    try:
        db.delete_member(member_id)
        flash("Member deleted.", "success")
    except LibraryError as e:
        flash(str(e), "error")
    return redirect(url_for("members_list"))


# --------------------------------------------------------------------------
# Issue & Return
# --------------------------------------------------------------------------

@app.route("/issues")
def issues_list():
    status = request.args.get("status", "").strip()
    query = request.args.get("q", "").strip()
    issues = db.list_issues(status=status or None, query=query or None)
    return render_template("issues.html", issues=issues, status=status, query=query)


@app.route("/issues/new", methods=["GET", "POST"])
def issue_new():
    if request.method == "POST":
        try:
            book_id = int(request.form.get("book_id"))
            member_id = int(request.form.get("member_id"))
            db.issue_book(book_id, member_id)
            flash("Book issued.", "success")
            return redirect(url_for("issues_list"))
        except (TypeError, ValueError):
            flash("Please choose both a book and a member.", "error")
        except LibraryError as e:
            flash(str(e), "error")

    books = [b for b in db.list_books() if b["available_copies"] > 0]
    members = [m for m in db.list_members() if m["status"] == "Active"]
    return render_template("issue_form.html", books=books, members=members)


@app.route("/issues/<int:issue_id>/return", methods=["POST"])
def issue_return(issue_id):
    try:
        fine = db.return_book(issue_id)
        if fine > 0:
            flash(f"Book returned. Late fine: ₹{fine:.2f}", "warning")
        else:
            flash("Book returned. No fine due.", "success")
    except LibraryError as e:
        flash(str(e), "error")
    return redirect(url_for("issues_list"))


# --------------------------------------------------------------------------
# Search (books + members combined view)
# --------------------------------------------------------------------------

@app.route("/search")
def search():
    query = request.args.get("q", "").strip()
    books, members = [], []
    if query:
        books = db.list_books(query=query)
        members = db.list_members(query=query)
    return render_template("search.html", query=query, books=books, members=members)


# --------------------------------------------------------------------------
# Error handlers
# --------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("500.html"), 500


if __name__ == "__main__":
    app.run(debug=True)
