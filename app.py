
import os
import psycopg2
import hmac
from flask import Flask, request, redirect, session, render_template_string
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

DATABASE_URL = os.environ["DATABASE_URL"]
ADMIN_USERNAME = os.environ["ADMIN_USERNAME"]
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]

db_ready = False

def db():
    return psycopg2.connect(DATABASE_URL)

def setup():
    global db_ready
    if db_ready:
        return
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
    db_ready = True

@app.before_request
def initialize():
    if request.path != "/health":
        setup()

STYLE = """
<style>
*{box-sizing:border-box}
body{margin:0;background:#0b1020;color:#edf1ff;font-family:Arial}
header{padding:22px;background:#141b30;border-bottom:1px solid #29334d}
h1{color:#9b8cff;margin:0;font-size:24px}
main{padding:22px;max-width:1000px;margin:auto}
.card{background:#151e35;border:1px solid #293653;
border-radius:15px;padding:20px;margin:15px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}
h2{font-size:19px}
p{color:#aab6d0}
button,.btn{background:#7659ee;color:white;border:0;
padding:12px 18px;border-radius:9px;text-decoration:none;
display:inline-block;margin-top:10px}
input{width:100%;padding:13px;margin:8px 0;
background:#0b1020;border:1px solid #35415e;color:white;border-radius:8px}
a{color:#b6a8ff}
small{color:#9ba8c4}
</style>
"""

@app.route("/")
def home():
    return redirect("/dashboard" if "username" in session else "/login")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        if len(username) < 3 or len(password) < 12:
            return "Username needs 3 characters and password needs 12."

        con = db()
        cur = con.cursor()
        try:
            cur.execute(
                "INSERT INTO users(username,password) VALUES(%s,%s)",
                (username, generate_password_hash(password))
            )
            con.commit()
        except psycopg2.IntegrityError:
            con.rollback()
            cur.close()
            con.close()
            return "Username already exists."
        cur.close()
        con.close()
        return redirect("/login")

    return render_template_string(STYLE + """
    <main><div class="card">
    <h1>DEBA X OFC HOSTING</h1><h2>Create Account</h2>
    <form method="post">
    <input name="username" placeholder="Username" required>
    <input name="password" type="password" placeholder="Password (12+ characters)" required>
    <button>Create Account</button></form>
    <a href="/login">Login</a></div></main>
    """)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        if (hmac.compare_digest(username, ADMIN_USERNAME)
            and hmac.compare_digest(password, ADMIN_PASSWORD)):
            session.clear()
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
            session.clear()
            session["username"] = username
            session["role"] = "user"
            return redirect("/dashboard")

        return "Invalid login details."

    return render_template_string(STYLE + """
    <main><div class="card">
    <h1>DEBA X OFC HOSTING</h1><h2>Welcome Back</h2>
    <form method="post">
    <input name="username" placeholder="Username" required>
    <input name="password" type="password" placeholder="Password" required>
    <button>Login</button></form>
    <a href="/register">Create Account</a></div></main>
    """)

@app.route("/dashboard")
def dashboard():
    if "username" not in session:
        return redirect("/login")

    username = session["username"]
    role = session["role"]
    total_users = 0

    if role == "admin":
        con = db()
        cur = con.cursor()
        cur.execute("SELECT COUNT(*) FROM users")
        total_users = cur.fetchone()[0]
        cur.close()
        con.close()

    return render_template_string(STYLE + """
    <header><h1>DEBA X OFC HOSTING</h1>
    <small>Python Bot Hosting Dashboard</small></header>
    <main>
    <h2>Welcome, {{username}} 👋</h2>
    <p>Account role: {{role}}</p>
    <div class="grid">
      <div class="card"><h2>My Bots</h2>
      <p>Bot management section</p>
      <small>Coming soon</small></div>
      <div class="card"><h2>Bot Upload</h2>
      <p>Python project upload</p>
      <small>Coming soon</small></div>
      <div class="card"><h2>Console & Logs</h2>
      <p>Bot activity monitoring</p>
      <small>Coming soon</small></div>
      {% if role == "admin" %}
      <div class="card"><h2>Admin Panel</h2>
      <p>Total registered users: {{total_users}}</p>
      <small>Administrator access</small></div>
      {% endif %}
    </div>
    <a class="btn" href="/logout">Logout</a>
    </main>
    """, username=username, role=role, total_users=total_users)

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/health")
def health():
    return "OK"

if __name__ == "__main__":
    app.run()
