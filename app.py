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
    <title>Private Pastel Chat & Arcade</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: Arial, sans-serif; background-color: #D6E6F2; color: #483D8B; display: flex; justify-content: center; padding: 20px; margin: 0; }
        .container { background-color: #B9D7EA; padding: 25px; border-radius: 12px; width: 100%; max-width: 520px; box-shadow: 0 4px 10px rgba(0,0,0,0.1); }
        h2, h3 { text-align: center; color: #483D8B; margin-top: 0; }
        input, select { width: 100%; padding: 10px; margin: 8px 0; border: none; border-radius: 6px; background-color: #F7FBFC; color: #483D8B; box-sizing: border-box; font-size: 14px; }
        button { width: 100%; padding: 10px; background-color: #6A5ACD; color: white; border: none; border-radius: 6px; font-weight: bold; cursor: pointer; margin-top: 8px; font-size: 14px; }
        button:hover { background-color: #483D8B; }
        .chat-box { background-color: #F7FBFC; height: 300px; overflow-y: auto; padding: 15px; border-radius: 8px; margin: 12px 0; }
        .msg { margin-bottom: 10px; line-height: 1.4; }
        .sender { font-weight: bold; color: #6A5ACD; }
        .error { color: #b00020; text-align: center; font-weight: bold; }
        .link { text-align: center; margin-top: 15px; font-size: 14px; }
        a { color: #483D8B; text-decoration: none; font-weight: bold; }
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
        .badge { background-color: #6A5ACD; color: white; padding: 5px 12px; border-radius: 12px; font-size: 12px; font-weight: bold; }
        .nav-tabs { display: flex; gap: 8px; margin-bottom: 15px; }
        .tab-btn { flex: 1; padding: 10px; background-color: #D6E6F2; color: #483D8B; border: 2px solid #6A5ACD; border-radius: 8px; font-weight: bold; cursor: pointer; margin-top: 0; }
        .tab-btn.active { background-color: #6A5ACD; color: white; }
        .game-selector { display: flex; gap: 8px; margin-bottom: 12px; }
        .game-card { background-color: #F7FBFC; border-radius: 10px; padding: 12px; text-align: center; }
        canvas { background-color: #D6E6F2; border-radius: 8px; border: 2px solid #6A5ACD; display: block; margin: 10px auto; max-width: 100%; cursor: pointer; touch-action: none; }
        .score-bar { display: flex; justify-content: space-around; font-weight: bold; font-size: 15px; margin-bottom: 6px; }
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

        <div class="nav-tabs">
            <button type="button" class="tab-btn active" id="tabChat" onclick="switchPage('chat')">Page 1: Chat</button>
            <button type="button" class="tab-btn" id="tabGames" onclick="switchPage('games')">Page 2: Mini Games</button>
        </div>

        <div id="pageChat">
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
        </div>

        <div id="pageGames" style="display: none;">
            <div class="game-selector">
                <button type="button" class="tab-btn active" id="btnHoop" onclick="selectGame('hoop')">Hoop Shooting</button>
                <button type="button" class="tab-btn" id="btnBomb" onclick="selectGame('bomb')">Click the Bombs</button>
            </div>

            <div id="gameHoop" class="game-card">
                <div class="score-bar">
                    <span>Score: <span id="hoopScore">0</span></span>
                    <span>Best: <span id="hoopBest">0</span></span>
                </div>
                <p style="font-size: 13px; margin: 4px 0;">Drag backward from the ball & release to shoot into the moving hoop!</p>
                <canvas id="hoopCanvas" width="420" height="320"></canvas>
                <button type="button" onclick="resetHoop()">Reset Ball</button>
            </div>

            <div id="gameBomb" class="game-card" style="display: none;">
                <div class="score-bar">
                    <span>Defused: <span id="bombScore">0</span></span>
                    <span>Lives: <span id="bombLives">3</span></span>
                </div>
                <p style="font-size: 13px; margin: 4px 0;">Click the dark bombs before they explode! Avoid the purple decoys.</p>
                <canvas id="bombCanvas" width="420" height="320"></canvas>
                <button type="button" onclick="startBombGame()">Start / Restart Game</button>
            </div>
        </div>

        <script>
            const currentUser = "{{ user }}";
            let currentRecipient = "ALL";
            let lastRenderedCount = -1;

            function switchPage(page) {
                document.getElementById("pageChat").style.display = page === "chat" ? "block" : "none";
                document.getElementById("pageGames").style.display = page === "games" ? "block" : "none";
                document.getElementById("tabChat").classList.toggle("active", page === "chat");
                document.getElementById("tabGames").classList.toggle("active", page === "games");
            }

            function selectGame(game) {
                document.getElementById("gameHoop").style.display = game === "hoop" ? "block" : "none";
                document.getElementById("gameBomb").style.display = game === "bomb" ? "block" : "none";
                document.getElementById("btnHoop").classList.toggle("active", game === "hoop");
                document.getElementById("btnBomb").classList.toggle("active", game === "bomb");
                if (game === "bomb" && !bombRunning) startBombGame();
            }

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

            async function fetchUsers() {
                const res = await fetch("/api/users");
                const users = await res.json();
                const select = document.getElementById("recipientSelect");
                const savedVal = select.value;

                select.innerHTML = '<option value="ALL">Everyone (Group Chat)</option>';
                users.forEach(u => {
                    if (u !== currentUser) {
                        const opt = document.createElement("option");
                        opt.value = u;
                        opt.textContent = `${u} (Direct Message)`;
                        select.appendChild(opt);
                    }
                });
                if ([...select.options].some(o => o.value === savedVal)) {
                    select.value = savedVal;
                }
            }

            function escapeHtml(text) {
                const div = document.createElement("div");
                div.textContent = text;
                return div.innerHTML;
            }

            fetchMessages();
            setInterval(fetchMessages, 2000);
            setInterval(fetchUsers, 5000);

            const hCanvas = document.getElementById("hoopCanvas");
            const hCtx = hCanvas.getContext("2d");
            let hoopScore = 0, hoopBest = 0;
            let hoopX = 280, hoopY = 100, hoopDir = 2;
            let ball = { x: 100, y: 260, r: 14, vx: 0, vy: 0, shooting: false, scored: false };
            let dragging = false, dragStart = { x: 0, y: 0 }, dragEnd = { x: 0, y: 0 };

            function resetHoop() {
                ball = { x: 100, y: 260, r: 14, vx: 0, vy: 0, shooting: false, scored: false };
            }

            function getPos(canvas, e) {
                const rect = canvas.getBoundingClientRect();
                const clientX = e.touches ? e.touches.clientX : e.clientX;
                const clientY = e.touches ? e.touches.clientY : e.clientY;
                return {
                    x: (clientX - rect.left) * (canvas.width / rect.width),
                    y: (clientY - rect.top) * (canvas.height / rect.height)
                };
            }

            hCanvas.addEventListener("pointerdown", e => {
                if (ball.shooting) return;
                const p = getPos(hCanvas, e);
                if (Math.hypot(p.x - ball.x, p.y - ball.y) < 45) {
                    dragging = true;
                    dragStart = { x: ball.x, y: ball.y };
                    dragEnd = p;
                }
            });

            hCanvas.addEventListener("pointermove", e => {
                if (dragging) dragEnd = getPos(hCanvas, e);
            });

            hCanvas.addEventListener("pointerup", () => {
                if (!dragging) return;
                dragging = false;
                ball.vx = (dragStart.x - dragEnd.x) * 0.16;
                ball.vy = (dragStart.y - dragEnd.y) * 0.16;
                ball.shooting = true;
            });

            function loopHoop() {
                hCtx.clearRect(0, 0, hCanvas.width, hCanvas.height);

                hoopX += hoopDir;
                if (hoopX > 340 || hoopX < 180) hoopDir *= -1;

                hCtx.fillStyle = "#483D8B";
                hCtx.fillRect(hoopX + 32, hoopY - 45, 8, 55);
                hCtx.strokeStyle = "#6A5ACD";
                hCtx.lineWidth = 5;
                hCtx.beginPath();
                hCtx.moveTo(hoopX - 28, hoopY);
                hCtx.lineTo(hoopX + 32, hoopY);
                hCtx.stroke();

                if (dragging) {
                    hCtx.strokeStyle = "#6A5ACD";
                    hCtx.setLineDash([5, 5]);
                    hCtx.lineWidth = 2;
                    hCtx.beginPath();
                    hCtx.moveTo(ball.x, ball.y);
                    hCtx.lineTo(ball.x + (dragStart.x - dragEnd.x), ball.y + (dragStart.y - dragEnd.y));
                    hCtx.stroke();
                    hCtx.setLineDash([]);
                }

                if (ball.shooting) {
                    ball.x += ball.vx;
                    ball.y += ball.vy;
                    ball.vy += 0.42;

                    if (!ball.scored && ball.vy > 0 && Math.abs(ball.x - hoopX) < 24 && Math.abs(ball.y - hoopY) < 12) {
                        ball.scored = true;
                        hoopScore++;
                        if (hoopScore > hoopBest) hoopBest = hoopScore;
                        document.getElementById("hoopScore").textContent = hoopScore;
                        document.getElementById("hoopBest").textContent = hoopBest;
                    }

                    if (ball.y > hCanvas.height + 20 || ball.x > hCanvas.width + 20 || ball.x < -20) {
                        if (!ball.scored) {
                            hoopScore = 0;
                            document.getElementById("hoopScore").textContent = 0;
                        }
                        resetHoop();
                    }
                }

                hCtx.fillStyle = "#6A5ACD";
                hCtx.beginPath();
                hCtx.arc(ball.x, ball.y, ball.r, 0, Math.PI * 2);
                hCtx.fill();
                hCtx.strokeStyle = "#F7FBFC";
                hCtx.lineWidth = 2;
                hCtx.stroke();

                requestAnimationFrame(loopHoop);
            }
            loopHoop();

            const bCanvas = document.getElementById("bombCanvas");
            const bCtx = bCanvas.getContext("2d");
            let targets = [], bombScore = 0, bombLives = 3, bombRunning = false, spawnTimer = 0;

            function startBombGame() {
                targets = [];
                bombScore = 0;
                bombLives = 3;
                bombRunning = true;
                document.getElementById("bombScore").textContent = 0;
                document.getElementById("bombLives").textContent = 3;
            }

            bCanvas.addEventListener("pointerdown", e => {
                if (!bombRunning) return;
                const p = getPos(bCanvas, e);
                for (let i = targets.length - 1; i >= 0; i--) {
                    const t = targets[i];
                    if (Math.hypot(p.x - t.x, p.y - t.y) <= t.r + 6) {
                        targets.splice(i, 1);
                        if (t.isBomb) {
                            bombScore++;
                            document.getElementById("bombScore").textContent = bombScore;
                        } else {
                            bombLives--;
                            document.getElementById("bombLives").textContent = bombLives;
                            if (bombLives <= 0) bombRunning = false;
                        }
                        break;
                    }
                }
            });

            function loopBombs() {
                bCtx.clearRect(0, 0, bCanvas.width, bCanvas.height);

                if (!bombRunning) {
                    bCtx.fillStyle = "#483D8B";
                    bCtx.font = "bold 20px Arial";
                    bCtx.textAlign = "center";
                    bCtx.fillText(bombLives <= 0 ? "BOOM! Game Over! Score: " + bombScore : "Press Start to Play!", bCanvas.width / 2, bCanvas.height / 2);
                    requestAnimationFrame(loopBombs);
                    return;
                }

                spawnTimer++;
                if (spawnTimer > Math.max(25, 65 - bombScore * 2)) {
                    spawnTimer = 0;
                    targets.push({
                        x: 40 + Math.random() * (bCanvas.width - 80),
                        y: 40 + Math.random() * (bCanvas.height - 80),
                        r: 22,
                        life: 110,
                        isBomb: Math.random() > 0.25
                    });
                }

                for (let i = targets.length - 1; i >= 0; i--) {
                    const t = targets[i];
                    t.life--;

                    if (t.isBomb) {
                        bCtx.fillStyle = "#483D8B";
                        bCtx.beginPath();
                        bCtx.arc(t.x, t.y, t.r, 0, Math.PI * 2);
                        bCtx.fill();
                        bCtx.strokeStyle = "#b00020";
                        bCtx.lineWidth = 3;
                        bCtx.beginPath();
                        bCtx.moveTo(t.x, t.y - t.r);
                        bCtx.lineTo(t.x + 8, t.y - t.r - 10);
                        bCtx.stroke();
                    } else {
                        bCtx.fillStyle = "#8A7CE0";
                        bCtx.beginPath();
                        bCtx.arc(t.x, t.y, t.r, 0, Math.PI * 2);
                        bCtx.fill();
                        bCtx.fillStyle = "#FFFFFF";
                        bCtx.font = "bold 12px Arial";
                        bCtx.textAlign = "center";
                        bCtx.fillText("SAFE", t.x, t.y + 4);
                    }

                    if (t.life <= 0) {
                        targets.splice(i, 1);
                        if (t.isBomb) {
                            bombLives--;
                            document.getElementById("bombLives").textContent = bombLives;
                            if (bombLives <= 0) bombRunning = false;
                        }
                    }
                }
                requestAnimationFrame(loopBombs);
            }
            loopBombs();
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


@app.route("/api/users")
def api_users():
    if "user" not in session:
        return jsonify([])
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT username FROM users ORDER BY username ASC")
    users = [row["username"] for row in cur.fetchall()]
    cur.close()
    conn.close()
    return jsonify(users)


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
