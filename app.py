from flask import Flask, request, session, redirect, url_for, render_template_string
import json
import os
import hashlib

app = Flask(__name__)
app.secret_key = "chat_1_2_3"
MASTER_INVITE_PASSWORD = "openchat"  # Change this to your secret password!
DATA_FILE = "chat_data.json"

def load_data():
    if not os.path.exists(DATA_FILE):
        return {"users": {}, "messages": []}
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Private Pastel Chat</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: Arial, sans-serif; background-color: #D6E6F2; color: #483D8B; display: flex; justify-content: center; padding: 20px; }
        .container { background-color: #B9D7EA; padding: 25px; border-radius: 12px; width: 100%; max-width: 450px; box-shadow: 0 4px 10px rgba(0,0,0,0.1); }
        h2 { text-align: center; color: #483D8B; }
        input { width: 100%; padding: 10px; margin: 8px 0; border: none; border-radius: 6px; background-color: #F7FBFC; color: #483D8B; box-sizing: border-box; }
        button { width: 100%; padding: 10px; background-color: #6A5ACD; color: white; border: none; border-radius: 6px; font-weight: bold; cursor: pointer; margin-top: 10px; }
        button:hover { background-color: #483D8B; }
        .chat-box { background-color: #F7FBFC; height: 300px; overflow-y: auto; padding: 15px; border-radius: 8px; margin-bottom: 15px; }
        .msg { margin-bottom: 10px; }
        .sender { font-weight: bold; color: #6A5ACD; }
        .error { color: #b00020; text-align: center; font-weight: bold; }
        .link { text-align: center; margin-top: 15px; font-size: 14px; }
        a { color: #483D8B; }
    </style>
</head>
<body>
<div class="container">
    {% if error %}<p class="error">{{ error }}</p>{% endif %}

    {% if page == 'login' %}
        <h2>Welcome Back</h2>
        <form method="POST" action="/login">
            <input type="text" name="username" placeholder="Username" required>
            <input type="password" name="password" placeholder="Your Password" required>
            <button type="submit">Log In</button>
        </form>
        <div class="link"><a href="/register">Have an Invite Code? Create Account</a></div>

    {% elif page == 'register' %}
        <h2>Create Account</h2>
        <form method="POST" action="/register">
            <input type="password" name="invite" placeholder="Secret Invite Password" required>
            <input type="text" name="username" placeholder="Choose Username" required>
            <input type="password" name="password" placeholder="Create Password" required>
            <button type="submit">Register</button>
        </form>
        <div class="link"><a href="/">Back to Login</a></div>

    {% elif page == 'chat' %}
        <h2>Logged in as {{ user }}</h2>
        <div class="chat-box" id="chatBox">
            {% for m in messages %}
                <div class="msg"><span class="sender">{{ m.sender }}:</span> {{ m.text }}</div>
            {% endfor %}
        </div>
        <form method="POST" action="/send">
            <input type="text" name="message" placeholder="Type a message..." required autofocus>
            <button type="submit">Send</button>
        </form>
        <div class="link"><a href="/chat">Refresh Messages</a> | <a href="/logout">Log Out</a></div>
        <script>
            var chatBox = document.getElementById("chatBox");
            chatBox.scrollTop = chatBox.scrollHeight;
        </script>
    {% endif %}
</div>
</body>
</html>
"""

@app.route("/")
def index():
    if "user" in session:
        return redirect(url_for("chat"))
    return render_template_string(HTML_TEMPLATE, page="login")

@app.route("/login", methods=["POST"])
def login():
    data = load_data()
    username = request.form["username"].strip()
    password = request.form["password"]
    if username in data["users"] and data["users"][username] == hash_password(password):
        session["user"] = username
        return redirect(url_for("chat"))
    return render_template_string(HTML_TEMPLATE, page="login", error="Invalid username or password.")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        if request.form["invite"] != MASTER_INVITE_PASSWORD:
            return render_template_string(HTML_TEMPLATE, page="register", error="Incorrect invite password!")
        data = load_data()
        username = request.form["username"].strip()
        if username in data["users"]:
            return render_template_string(HTML_TEMPLATE, page="register", error="Username already taken.")
        data["users"][username] = hash_password(request.form["password"])
        save_data(data)
        return render_template_string(HTML_TEMPLATE, page="login", error="Account created! Please log in.")
    return render_template_string(HTML_TEMPLATE, page="register")

@app.route("/chat")
def chat():
    if "user" not in session:
        return redirect(url_for("index"))
    data = load_data()
    return render_template_string(HTML_TEMPLATE, page="chat", user=session["user"], messages=data["messages"])

@app.route("/send", methods=["POST"])
def send():
    if "user" in session:
        data = load_data()
        data["messages"].append({"sender": session["user"], "text": request.form["message"].strip()})
        save_data(data)
    return redirect(url_for("chat"))

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
