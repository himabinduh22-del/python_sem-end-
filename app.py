from datetime import date, timedelta
from functools import wraps
import sqlite3

from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = "change-this-secret-key-before-deployment"
DATABASE = "library.db"

# Anyone who wants a LIBRARIAN account must type this code on the sign-up page.
# Change it to whatever you like.
LIBRARIAN_SIGNUP_CODE = "LIB2026"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        full_name TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('student', 'librarian')),
        failed_attempts INTEGER NOT NULL DEFAULT 0,
        is_blocked INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS books (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        book_code TEXT UNIQUE NOT NULL,
        title TEXT NOT NULL,
        author TEXT NOT NULL,
        total_copies INTEGER NOT NULL DEFAULT 1,
        available_copies INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS loans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        book_id INTEGER NOT NULL,
        issue_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        return_date TEXT,
        fine REAL NOT NULL DEFAULT 0,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(book_id) REFERENCES books(id)
    );
    """)

    # Demo accounts are inserted only on first run (you can also create your own on /register).
    if db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        db.execute(
            "INSERT INTO users(username, full_name, password_hash, role) VALUES (?, ?, ?, ?)",
            ("student1", "Demo Student", generate_password_hash("student123"), "student")
        )
        db.execute(
            "INSERT INTO users(username, full_name, password_hash, role) VALUES (?, ?, ?, ?)",
            ("librarian", "Library Administrator", generate_password_hash("admin123"), "librarian")
        )

    if db.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
        sample_books = [
            ("B001", "Python Programming", "Reema Thareja", 5, 5),
            ("B002", "Learning Python", "Mark Lutz", 4, 4),
            ("B003", "Clean Code", "Robert C. Martin", 3, 3),
            ("B004", "Database System Concepts", "Abraham Silberschatz", 2, 2),
            ("B005", "Computer Networks", "Andrew S. Tanenbaum", 3, 3),
            ("B006", "Artificial Intelligence", "Stuart Russell", 0, 0),
        ]
        db.executemany(
            "INSERT INTO books(book_code, title, author, total_copies, available_copies) VALUES (?, ?, ?, ?, ?)",
            sample_books
        )
    db.commit()


@app.before_request
def prepare_database():
    init_db()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            if session.get("role") != role:
                flash("You do not have permission to view that page.", "danger")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


@app.route("/")
def home():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    """Let a person create an account with their own username and password."""
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        full_name = request.form.get("full_name", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        role = request.form.get("role", "student")
        code = request.form.get("librarian_code", "").strip()

        if not username or not full_name or not password:
            flash("Please fill in your name, username and password.", "danger")
        elif password != confirm:
            flash("The two passwords do not match.", "danger")
        elif role not in ("student", "librarian"):
            flash("Choose a valid role.", "danger")
        elif role == "librarian" and code != LIBRARIAN_SIGNUP_CODE:
            flash("Wrong librarian sign-up code.", "danger")
        else:
            db = get_db()
            try:
                db.execute(
                    "INSERT INTO users(username, full_name, password_hash, role) VALUES (?, ?, ?, ?)",
                    (username, full_name, generate_password_hash(password), role)
                )
                db.commit()
                flash("Account created. You can log in now.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That username is already taken. Choose another one.", "danger")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

        # No attempt limit: a wrong password just shows a message, and you can try again forever.
        if user is not None and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    if session["role"] == "librarian":
        return redirect(url_for("librarian_dashboard"))
    return redirect(url_for("student_dashboard"))


@app.route("/student")
@login_required
@role_required("student")
def student_dashboard():
    db = get_db()
    loans = db.execute("""
        SELECT loans.*, books.book_code, books.title, books.author
        FROM loans JOIN books ON books.id = loans.book_id
        WHERE loans.user_id = ? AND loans.return_date IS NULL
        ORDER BY loans.due_date
    """, (session["user_id"],)).fetchall()

    today = date.today()
    active_count = len(loans)
    overdue_count = sum(1 for loan in loans if date.fromisoformat(loan["due_date"]) < today)
    books = db.execute("SELECT * FROM books ORDER BY title").fetchall()
    return render_template(
        "student.html", loans=loans, books=books,
        active_count=active_count, overdue_count=overdue_count, today=today
    )


@app.post("/issue/<int:book_id>")
@login_required
@role_required("student")
def issue_book(book_id):
    db = get_db()
    book = db.execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
    if book is None:
        flash("Book not found.", "danger")
        return redirect(url_for("student_dashboard"))

    active = db.execute(
        "SELECT COUNT(*) FROM loans WHERE user_id = ? AND return_date IS NULL",
        (session["user_id"],)
    ).fetchone()[0]
    already_has_book = db.execute(
        "SELECT COUNT(*) FROM loans WHERE user_id = ? AND book_id = ? AND return_date IS NULL",
        (session["user_id"], book_id)
    ).fetchone()[0]

    if already_has_book:
        flash("You have already borrowed this book. The same book cannot be issued twice.", "warning")
    elif active >= 3:
        flash("You can borrow a maximum of 3 books at a time.", "warning")
    elif book["available_copies"] <= 0:
        flash("This book is not available right now.", "danger")
    else:
        issue_day = date.today()
        due_day = issue_day + timedelta(days=7)
        db.execute(
            "INSERT INTO loans(user_id, book_id, issue_date, due_date) VALUES (?, ?, ?, ?)",
            (session["user_id"], book_id, issue_day.isoformat(), due_day.isoformat())
        )
        db.execute("UPDATE books SET available_copies = available_copies - 1 WHERE id = ?", (book_id,))
        db.commit()
        flash(f"Book issued successfully. Please return it by {due_day.strftime('%d-%m-%Y')}.", "success")

    return redirect(url_for("student_dashboard"))


@app.post("/return/<int:loan_id>")
@login_required
@role_required("student")
def return_book(loan_id):
    db = get_db()
    loan = db.execute("""
        SELECT * FROM loans
        WHERE id = ? AND user_id = ? AND return_date IS NULL
    """, (loan_id, session["user_id"])).fetchone()

    if loan is None:
        flash("Active loan not found.", "danger")
        return redirect(url_for("student_dashboard"))

    return_day = date.today()
    due_day = date.fromisoformat(loan["due_date"])
    overdue_days = max(0, (return_day - due_day).days)
    fine = min(overdue_days * 2, 50)

    db.execute(
        "UPDATE loans SET return_date = ?, fine = ? WHERE id = ?",
        (return_day.isoformat(), fine, loan_id)
    )
    db.execute("UPDATE books SET available_copies = available_copies + 1 WHERE id = ?", (loan["book_id"],))
    db.commit()

    if fine:
        flash(f"Book returned. Late by {overdue_days} day(s). Fine: ₹{fine:.2f}.", "warning")
    else:
        flash("Book returned successfully. No fine.", "success")
    return redirect(url_for("student_dashboard"))


@app.route("/librarian")
@login_required
@role_required("librarian")
def librarian_dashboard():
    db = get_db()
    issued = db.execute("""
        SELECT loans.id, loans.issue_date, loans.due_date, users.full_name,
               users.username, books.book_code, books.title
        FROM loans
        JOIN users ON users.id = loans.user_id
        JOIN books ON books.id = loans.book_id
        WHERE loans.return_date IS NULL
        ORDER BY loans.due_date
    """).fetchall()
    books = db.execute("SELECT * FROM books ORDER BY title").fetchall()
    today = date.today()
    overdue_count = sum(1 for item in issued if date.fromisoformat(item["due_date"]) < today)
    return render_template("librarian.html", issued=issued, books=books, overdue_count=overdue_count, today=today)


@app.post("/librarian/add-book")
@login_required
@role_required("librarian")
def add_book():
    code = request.form.get("book_code", "").strip().upper()
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    try:
        copies = int(request.form.get("copies", "1"))
        if not code or not title or not author or copies < 0:
            raise ValueError
        db = get_db()
        db.execute(
            """INSERT INTO books(book_code, title, author, total_copies, available_copies)
               VALUES (?, ?, ?, ?, ?)""",
            (code, title, author, copies, copies)
        )
        db.commit()
        flash("Book added to the catalogue.", "success")
    except sqlite3.IntegrityError:
        flash("That Book ID already exists. Use a unique Book ID.", "danger")
    except ValueError:
        flash("Enter a valid Book ID, title, author, and copies (0 or more).", "danger")
    return redirect(url_for("librarian_dashboard"))


if __name__ == "__main__":
    app.run(debug=True)