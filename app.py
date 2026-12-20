from flask import Flask, request, session, redirect, url_for, render_template_string, jsonify
import os
import hashlib
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "super_secret_session_key_change_me")
MASTER_INVITE_PASSWORD = "secret123"
DATABASE_URL = os.environ.get("DATABASE_URL")

def get_db():
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)

def init_db():
    if not DATABASE_URL:
        return
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL
        );
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id SERIAL PRIMARY KEY,
            sender TEXT NOT NULL,
            recipient TEXT NOT NULL,
            text TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.commit()
    cur.close()
    conn.close()

if DATABASE_URL:
    init_db()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Private Pastel Chat</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: Arial, sans-serif; background-color: #D6E6F2; color: #483D8B; display: flex; justify-content: center; padding: 20px; margin: 0; }
        .container { background-color: #B9D7EA; padding: 25px; border-radius: 12px; width: 100%; max-width: 500px; box-shadow: 0 4px 10px rgba(0,0,0,0.1); }
        h2 { text-align: center; color: #483D8B; margin-top: 0; }
        input, select { width: 100%; padding: 10px; margin: 8px 0; border: none; border-radius: 6px; background-color: #F7FBFC; color: #483D8B; box-sizing: border-box; font-size: 14px; }
        button { width: 100%; padding: 10px; background-color: #6A5ACD; color: white; border: none; border-radius: 6px; font-weight: bold; cursor: pointer; margin-top: 8px; font-size: 14px; }
        button:hover { background-color: #483D8B; }
        .chat-box { background-color: #F7FBFC; height: 320px; overflow-y: auto; padding: 15px; border-radius: 8px; margin: 12px 0; }
        .msg { margin-bottom: 10px; line-height: 1.4; }
        .sender { font-weight: bold; color: #6A5ACD; }
        .error { color: #b00020; text-align: center; font-weight: bold; }
        .link { text-align: center; margin-top: 15px; font-size: 14px; }
        a { color: #483D8B; text-decoration: none; font-weight: bold; }
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
        .badge { background-color: #6A5ACD; color: white; padding: 4px 10px; border-radius: 12px; font-size: 12px; }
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
        <div class="top-bar">
            <span class="badge">You: {{ user }}</span>
            <a href="/logout">Log Out</a>
        </div>

        <label for="recipientSelect"><strong>Chatting with:</strong></label>
        <select id="recipientSelect" onchange="changeChat()">
            <option value="ALL">Everyone (Group Chat)</option>
            {% for u in all_users %}
                {% if u != user %}
                    <option value="{{ u }}">{{ u }} (Direct Message)</option>
                {% endif %}
            {% endfor %}
        </select>

        <div class="chat-box" id="chatBox"></div>

        <form id="msgForm" onsubmit="sendMessage(event)">
            <input type="text" id="msgInput" placeholder="Type a message..." required autocomplete="off">
            <button type="submit">Send</button>
        </form>

        <script>
            let currentRecipient = "ALL";
            let lastRenderedCount = -1;

            function changeChat() {
                currentRecipient = document.getElementById("recipientSelect").value;
                lastRenderedCount = -1;
                fetchMessages();
            }

            async function sendMessage(e) {
                e.preventDefault();
                const input = document.getElementById("msgInput");
                const text = input.value.trim();
                if (!text) return;

                input.value = "";
                await fetch("/api/send", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ recipient: currentRecipient, text: text })
                });
                fetchMessages();
            }

            async function fetchMessages() {
                const res = await fetch("/api/messages?with=" + encodeURIComponent(currentRecipient));
                const messages = await res.json();

                if (messages.length === lastRenderedCount) return;
                lastRenderedCount = messages.length;

                const chatBox = document.getElementById("chatBox");
                chatBox.innerHTML = "";
                messages.forEach(m => {
                    const div = document.createElement("div");
                    div.className = "msg";
                    div.innerHTML = `<span class="sender">${escapeHtml(m.sender)}:</span> ${escapeHtml(m.text)}`;
                    chatBox.appendChild(div);
                });
                chatBox.scrollTop = chatBox.scrollHeight;
            }

            function escapeHtml(text) {
                const div = document.createElement("div");
                div.textContent = text;
                return div.innerHTML;
            }

            fetchMessages();
            setInterval(fetchMessages, 2000);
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
    username = request.form["username"].strip()
    password = request.form["password"]
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT password_hash FROM users WHERE username = %s", (username,))
    row = cur.fetchone()
    cur.close()
    conn.close()

    if row and row["password_hash"] == hash_password(password):
        session["user"] = username
        return redirect(url_for("chat"))
    return render_template_string(HTML_TEMPLATE, page="login", error="Invalid username or password.")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        if request.form["invite"] != MASTER_INVITE_PASSWORD:
            return render_template_string(HTML_TEMPLATE, page="register", error="Incorrect invite password!")
        username = request.form["username"].strip()
        pw_hash = hash_password(request.form["password"])

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT username FROM users WHERE username = %s", (username,))
        if cur.fetchone():
            cur.close()
            conn.close()
            return render_template_string(HTML_TEMPLATE, page="register", error="Username already taken.")

        cur.execute("INSERT INTO users (username, password_hash) VALUES (%s, %s)", (username, pw_hash))
        conn.commit()
        cur.close()
        conn.close()
        return render_template_string(HTML_TEMPLATE, page="login", error="Account created! Please log in.")
    return render_template_string(HTML_TEMPLATE, page="register")

@app.route("/chat")
def chat():
    if "user" not in session:
        return redirect(url_for("index"))
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT username FROM users ORDER BY username ASC")
    all_users = [row["username"] for row in cur.fetchall()]
    cur.close()
    conn.close()
    return render_template_string(HTML_TEMPLATE, page="chat", user=session["user"], all_users=all_users)

@app.route("/api/messages")
def api_messages():
    if "user" not in session:
        return jsonify([])
    me = session["user"]
    target = request.args.get("with", "ALL")

    conn = get_db()
    cur = conn.cursor()
    if target == "ALL":
        cur.execute("SELECT sender, text FROM messages WHERE recipient = 'ALL' ORDER BY id ASC")
    else:
        cur.execute("""
            SELECT sender, text FROM messages
            WHERE (sender = %s AND recipient = %s) OR (sender = %s AND recipient = %s)
            ORDER BY id ASC
        """, (me, target, target, me))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(rows)

@app.route("/api/send", methods=["POST"])
def api_send():
    if "user" not in session:
        return jsonify({"status": "unauthorized"}), 401
    data = request.get_json()
    text = data.get("text", "").strip()
    recipient = data.get("recipient", "ALL")

    if text:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO messages (sender, recipient, text) VALUES (%s, %s, %s)", (session["user"], recipient, text))
        conn.commit()
        cur.close()
        conn.close()
    return jsonify({"status": "ok"})

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
