
import os
import psycopg2
from flask import Flask, request, redirect, session, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]

DATABASE_URL = os.environ["DATABASE_URL"]
ADMIN_USERNAME = os.environ["ADMIN_USERNAME"]
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]

def db():
    return psycopg2.connect(DATABASE_URL)

def setup():
    con = db()
    cur = con.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id SERIAL PRIMARY KEY,
        username VARCHAR(50) UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role VARCHAR(20) DEFAULT 'user'
    )
    """)
    con.commit()
    cur.close()
    con.close()

@app.route("/")
def home():
    return render_template_string("""
    <h1>DEBA X OFC HOSTING</h1>
    <a href="/login">Login</a> |
    <a href="/register">Register</a>
    """)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        if len(username) < 3 or len(password) < 12:
            return "Username needs 3 characters and password needs 12."

        try:
            con = db()
            cur = con.cursor()
            cur.execute(
                "INSERT INTO users(username,password) VALUES(%s,%s)",
                (username, generate_password_hash(password))
            )
            con.commit()
            cur.close()
            con.close()
            return redirect("/login")
        except psycopg2.IntegrityError:
            return "Username already exists."
    return render_template_string("""
    <h2>Create Account</h2>
    <form method="post">
    <input name="username" placeholder="Username" required>
    <input name="password" type="password" placeholder="Password (12+ characters)" required>
    <button>Register</button>
    </form>
    """)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["username"] = username
            session["role"] = "admin"
            return redirect("/dashboard")

        con = db()
        cur = con.cursor()
        cur.execute("SELECT password FROM users WHERE username=%s", (username,))
        user = cur.fetchone()
        cur.close()
        con.close()

        if user and check_password_hash(user[0], password):
            session["username"] = username
            session["role"] = "user"
            return redirect("/dashboard")
        return "Invalid login details."

    return render_template_string("""
    <h2>Login</h2>
    <form method="post">
    <input name="username" placeholder="Username" required>
    <input name="password" type="password" required>
    <button>Login</button>
    </form>
    """)

@app.route("/dashboard")
def dashboard():
    if "username" not in session:
        return redirect("/login")
    return render_template_string("""
    <h1>DEBA X OFC HOSTING</h1>
    <h2>Welcome {{ username }}</h2>
    <p>Role: {{ role }}</p>
    <a href="/logout">Logout</a>
    """, username=session["username"], role=session["role"])

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/health")
def health():
    return "OK"

@app.before_request
def initialize():
    if request.path != "/health":
        setup()
