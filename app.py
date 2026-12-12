
from flask import Flask, render_template_string

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html>
<head>
<title>DEBA X OFC HOSTING</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body {
    background:#080d18;
    color:white;
    font-family:Arial;
    text-align:center;
    padding:25px;
}
.card {
    background:#151f32;
    padding:25px;
    border-radius:15px;
    margin:20px auto;
    max-width:450px;
}
h1 {color:#00d9ff;}
button {
    background:#00d9ff;
    border:0;
    padding:13px 25px;
    border-radius:8px;
    font-weight:bold;
}
</style>
</head>
<body>
<h1>DEBA X OFC HOSTING</h1>
<p>Python Telegram Bot Hosting Platform</p>
<div class="card">
<h2>Welcome to Hosting</h2>
<p>Manage your Telegram bots in one place.</p>
<button>Dashboard Coming Soon</button>
</div>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

