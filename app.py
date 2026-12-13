
import os
import hmac
import secrets
from io import BytesIO

import psycopg2
from flask import (
    Flask, request, redirect, session,
    render_template_string, send_file
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = os.environ["SECRET_KEY"]
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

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

    cur.execute("""
        CREATE TABLE IF NOT EXISTS bot_files (
            id SERIAL PRIMARY KEY,
            username VARCHAR(50) NOT NULL,
            filename VARCHAR(120) NOT NULL,
            file_data BYTEA NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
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
main{padding:20px;max-width:950px;margin:auto}
.card{background:#151e35;border:1px solid #293653;
border-radius:14px;padding:20px;margin:15px 0}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}
input{width:100%;padding:12px;margin:10px 0;
background:#0b1020;border:1px solid #35415e;color:white;border-radius:8px}
button,.btn{background:#7659ee;color:white;border:0;
padding:12px 18px;border-radius:9px;text-decoration:none;
display:inline-block;margin:8px 5px 8px 0}
a{color:#b6a8ff}
p,small{color:#aab6d0}
</style>
"""

def logged_in():
    return "username" in session

@app.route("/")
def home():
    return redirect("/dashboard" if logged_in() else "/login")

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
    <button>Create Account</button>
    </form><a href="/login">Login</a>
    </div></main>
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
    <h1>DEBA X OFC HOSTING</h1><h2>Login</h2>
    <form method="post">
    <input name="username" placeholder="Username" required>
    <input name="password" type="password" placeholder="Password" required>
    <button>Login</button>
    </form><a href="/register">Create Account</a>
    </div></main>
    """)

@app.route("/dashboard")
def dashboard():
    if not logged_in():
        return redirect("/login")

    username = session["username"]
    role = session["role"]

    return render_template_string(STYLE + """
    <header><h1>DEBA X OFC HOSTING</h1>
    <small>Python Bot Hosting Dashboard</small></header>
    <main>
    <h2>Welcome, {{username}}</h2>
    <p>Account role: {{role}}</p>
    <div class="grid">
      <div class="card"><h2>My Bots</h2>
      <p>View your uploaded files</p>
      <a class="btn" href="/bots">Open My Bots</a></div>
      <div class="card"><h2>Bot Upload</h2>
      <p>Upload Python project files</p>
      <a class="btn" href="/upload">Upload File</a></div>
      <div class="card"><h2>Console & Logs</h2>
<p>View bot activity and upload information</p>
<a class="btn" href="/logs">Open Console</a></div>
      {% if role == "admin" %}
      <div class="card"><h2>Admin Panel</h2>
      <p>Administrator access</p></div>
      {% endif %}
    </div>
    <a class="btn" href="/logout">Logout</a>
    </main>
    """, username=username, role=role)

@app.route("/upload", methods=["GET", "POST"])
def upload():
    if not logged_in():
        return redirect("/login")

    message = ""

    if request.method == "POST":
        file = request.files.get("file")

        if not file or not file.filename:
            message = "Please select a file."
        else:
            filename = secure_filename(file.filename)
            ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

            if ext not in ("py", "zip"):
                message = "Only .py and .zip files are allowed."
            elif not filename or len(filename) > 120:
                message = "Invalid filename."
            else:
                data = file.read(2 * 1024 * 1024 + 1)

                if len(data) > 2 * 1024 * 1024:
                    message = "File is larger than 2 MB."
                elif not data:
                    message = "File is empty."
                else:
                    con = db()
                    cur = con.cursor()
                    cur.execute("""
                        INSERT INTO bot_files(username, filename, file_data)
                        VALUES(%s, %s, %s)
                    """, (session["username"], filename, psycopg2.Binary(data)))
                    con.commit()
                    cur.close()
                    con.close()
                    return redirect("/bots")

    return render_template_string(STYLE + """
    <main><div class="card">
    <h1>Upload Python Bot</h1>
    <p>Allowed files: .py and .zip</p>
    <p>Maximum file size: 2 MB</p>
    <form method="post" enctype="multipart/form-data">
    <input type="file" name="file" accept=".py,.zip" required>
    <button>Upload File</button>
    </form>
    <p>{{message}}</p>
    <a href="/dashboard">Back to Dashboard</a>
    </div></main>
    """, message=message)


@app.route("/bots")
def bots():
    if not logged_in():
        return redirect("/login")

    con = db()
    cur = con.cursor()
    cur.execute("""
        SELECT id, filename, created_at
        FROM bot_files
        WHERE username=%s
        ORDER BY id DESC
    """, (session["username"],))

    files = cur.fetchall()
    cur.close()
    con.close()

    return render_template_string(STYLE + """
    <main>
      <div class="card">
        <h1>My Bots</h1>
        <a class="btn" href="/upload">Upload New File</a>

        {% for f in files %}
          <div class="card">
            <b>{{f[1]}}</b>
            <p>Uploaded: {{f[2]}}</p>
            <p>Status: <b>Stopped</b></p>

            <a href="/download/{{f[0]}}">Download</a>

            <form method="post" action="/delete/{{f[0]}}">
              <button type="submit">Delete File</button>
            </form>
          </div>
        {% else %}
          <p>No uploaded files yet.</p>
        {% endfor %}

        <a href="/dashboard">Back to Dashboard</a>
      </div>
    </main>
    """, files=files)


@app.route("/download/<int:file_id>")
def download(file_id):
    if not logged_in():
        return redirect("/login")

    con = db()
    cur = con.cursor()
    cur.execute("""
        SELECT filename, file_data FROM bot_files
        WHERE id=%s AND username=%s
    """, (file_id, session["username"]))
    item = cur.fetchone()
    cur.close()
    con.close()

    if not item:
        return "File not found.", 404

    return send_file(
        BytesIO(bytes(item[1])),
        as_attachment=True,
        download_name=item[0]
    )
@app.route("/delete/<int:file_id>", methods=["POST"])
def delete_file(file_id):
    if "username" not in session:
        return redirect("/login")

    con = db()
    cur = con.cursor()
    cur.execute(
        "DELETE FROM bot_files WHERE id=%s AND username=%s",
        (file_id, session["username"])
    )
    con.commit()
    cur.close()
    con.close()
    return redirect("/bots")
    @app.route("/logs")
def logs():
    if not logged_in():
        return redirect("/login")

    con = db()
    cur = con.cursor()
    cur.execute("""
        SELECT filename, created_at
        FROM bot_files
        WHERE username=%s
        ORDER BY id DESC
    """, (session["username"],))

    files = cur.fetchall()
    cur.close()
    con.close()

    return render_template_string(STYLE + """
    <main>
      <div class="card">
        <h1>Console & Logs</h1>
        <p>Uploaded file activity</p>

        {% for f in files %}
          <div class="card">
            <b>{{f[0]}}</b>
            <p>Uploaded: {{f[1]}}</p>
            <p>Status: Stopped</p>
          </div>
        {% else %}
          <p>No activity yet.</p>
        {% endfor %}

        <a class="btn" href="/dashboard">Back to Dashboard</a>
      </div>
    </main>
    """, files=files)
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/health")
def health():
    return "OK"

@app.errorhandler(413)
def too_large(error):
    return "File too large. Maximum size is 2 MB.", 413

if __name__ == "__main__":
    app.run()
