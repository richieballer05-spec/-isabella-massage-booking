from flask import Flask, request, jsonify, render_template, session, redirect, url_for
import sqlite3
from datetime import datetime
from pathlib import Path
from functools import wraps
import os

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")

DB = Path("bookings.db")

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change-this-password")


def init_db():
    with sqlite3.connect(DB) as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_code TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            email TEXT,
            service TEXT NOT NULL,
            date TEXT NOT NULL,
            time TEXT NOT NULL,
            message TEXT,
            created_at TEXT NOT NULL
        )
        """)


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return wrapper


@app.route("/")
def home():
    return render_template("index.html")


@app.post("/api/bookings")
def create_booking():
    data = request.get_json(force=True)

    required = ["name", "phone", "service", "date", "time"]

    if any(not str(data.get(k, "")).strip() for k in required):
        return jsonify({
            "ok": False,
            "error": "Please complete all required fields."
        }), 400

    with sqlite3.connect(DB) as con:
        n = con.execute(
            "SELECT COUNT(*) FROM bookings"
        ).fetchone()[0] + 1

        code = f"IM{n:04d}"

        while con.execute(
            "SELECT 1 FROM bookings WHERE booking_code=?",
            (code,)
        ).fetchone():
            n += 1
            code = f"IM{n:04d}"

        con.execute("""
        INSERT INTO bookings
        (booking_code, name, phone, email, service, date, time, message, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            code,
            data["name"].strip(),
            data["phone"].strip(),
            data.get("email", "").strip(),
            data["service"].strip(),
            data["date"],
            data["time"],
            data.get("message", "").strip(),
            datetime.now().isoformat(timespec="seconds")
        ))

    return jsonify({
        "ok": True,
        "booking_code": code
    })


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None

    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["admin_logged_in"] = True
            return redirect(url_for("admin"))

        error = "Incorrect username or password."

    return render_template("login.html", error=error)


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


@app.route("/admin")
@admin_required
def admin():
    with sqlite3.connect(DB) as con:
        con.row_factory = sqlite3.Row

        rows = con.execute("""
        SELECT *
        FROM bookings
        ORDER BY id DESC
        """).fetchall()

    return render_template(
        "admin.html",
        bookings=rows
    )


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    init_db()

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000))
    )
