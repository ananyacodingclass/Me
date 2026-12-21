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
    cur.execute("""
        CREATE TABLE IF NOT EXISTS scores (
            username TEXT NOT NULL,
            game TEXT NOT NULL,
            best_score INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (username, game)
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
        .container { background-color: #B9D7EA; padding: 25px; border-radius: 12px; width: 100%; max-width: 540px; box-shadow: 0 4px 10px rgba(0,0,0,0.1); }
        h2, h3 { text-align: center; color: #483D8B; margin-top: 0; }
        input, select { width: 100%; padding: 10px; margin: 8px 0; border: none; border-radius: 6px; background-color: #F7FBFC; color: #483D8B; box-sizing: border-box; font-size: 14px; }
        button { width: 100%; padding: 10px; background-color: #6A5ACD; color: white; border: none; border-radius: 6px; font-weight: bold; cursor: pointer; margin-top: 8px; font-size: 14px; }
        button:hover { background-color: #483D8B; }
        .btn-danger { background-color: #9B4D6A; width: auto; padding: 6px 12px; font-size: 12px; margin-top: 0; }
        .btn-danger:hover { background-color: #7A3852; }
        .chat-box { background-color: #F7FBFC; height: 300px; overflow-y: auto; padding: 15px; border-radius: 8px; margin: 12px 0; }
        .msg { margin-bottom: 10px; line-height: 1.4; display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
        .msg-text { word-break: break-word; }
        .del-msg-btn { background: transparent; color: #9B4D6A; border: none; width: auto; padding: 0 4px; margin: 0; font-size: 13px; cursor: pointer; font-weight: bold; }
        .del-msg-btn:hover { background: transparent; color: #483D8B; }
        .sender { font-weight: bold; color: #6A5ACD; }
        .error { color: #b00020; text-align: center; font-weight: bold; }
        .link { text-align: center; margin-top: 15px; font-size: 14px; }
        a { color: #483D8B; text-decoration: none; font-weight: bold; }
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
        .chat-controls { display: flex; justify-content: space-between; align-items: center; margin-top: 6px; }
        .badge { background-color: #6A5ACD; color: white; padding: 5px 12px; border-radius: 12px; font-size: 12px; font-weight: bold; }
        .nav-tabs { display: flex; gap: 6px; margin-bottom: 15px; }
        .tab-btn { flex: 1; padding: 9px 6px; background-color: #D6E6F2; color: #483D8B; border: 2px solid #6A5ACD; border-radius: 8px; font-weight: bold; cursor: pointer; margin-top: 0; font-size: 13px; }
        .tab-btn.active { background-color: #6A5ACD; color: white; }
        .game-selector { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px; }
        .game-card { background-color: #F7FBFC; border-radius: 10px; padding: 12px; text-align: center; }
        canvas { background-color: #D6E6F2; border-radius: 8px; border: 2px solid #6A5ACD; display: block; margin: 10px auto; max-width: 100%; cursor: pointer; touch-action: none; }
        .score-bar { display: flex; justify-content: space-around; font-weight: bold; font-size: 15px; margin-bottom: 6px; }
        .lb-card { background-color: #F7FBFC; border-radius: 10px; padding: 12px; margin-bottom: 12px; }
        .lb-row { display: flex; justify-content: space-between; padding: 6px 8px; border-bottom: 1px solid #D6E6F2; font-size: 14px; }
        .lb-row:last-child { border-bottom: none; }
        .lb-rank { font-weight: bold; color: #6A5ACD; }
        .dpad { display: grid; grid-template-columns: repeat(3, 56px); gap: 8px; justify-content: center; margin-top: 10px; margin-bottom: 28px; }
        .dpad button { margin: 0; padding: 12px; font-size: 16px; }
        .snake-restart-wrap { border-top: 1px solid #D6E6F2; padding-top: 14px; margin-top: 8px; }
        .snake-restart-btn { background-color: #483D8B; width: 65%; margin: 0 auto; display: block; }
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
            <button type="button" class="tab-btn" id="tabGames" onclick="switchPage('games')">Page 2: Games</button>
            <button type="button" class="tab-btn" id="tabBoard" onclick="switchPage('board')">Page 3: Leaderboard</button>
        </div>

        <!-- PAGE 1: CHAT -->
        <div id="pageChat">
            <div class="chat-controls">
                <label for="recipientSelect"><strong>Chatting with:</strong></label>
                <button type="button" class="btn-danger" onclick="clearCurrentChat()">Clear Chat</button>
            </div>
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

        <!-- PAGE 2: MINI GAMES -->
        <div id="pageGames" style="display: none;">
            <div class="game-selector">
                <button type="button" class="tab-btn active" id="btnHoop" onclick="selectGame('hoop')">Hoop Shooting</button>
                <button type="button" class="tab-btn" id="btnBomb" onclick="selectGame('bomb')">Click the Bombs</button>
                <button type="button" class="tab-btn" id="btnSnake" onclick="selectGame('snake')">Pastel Snake</button>
                <button type="button" class="tab-btn" id="btnCatch" onclick="selectGame('catch')">Star Catcher</button>
            </div>

            <!-- GAME 1: HOOP SHOOTING -->
            <div id="gameHoop" class="game-card">
                <div class="score-bar">
                    <span>Score: <span id="hoopScore">0</span></span>
                    <span>Best: <span id="hoopBest">0</span></span>
                </div>
                <p style="font-size: 13px; margin: 4px 0;">Drag backward from the ball & release — bank shots off the backboard count too!</p>
                <canvas id="hoopCanvas" width="420" height="300"></canvas>
                <button type="button" onclick="resetHoop()">Reset Ball</button>
            </div>

            <!-- GAME 2: CLICK THE BOMBS -->
            <div id="gameBomb" class="game-card" style="display: none;">
                <div class="score-bar">
                    <span>Defused: <span id="bombScore">0</span></span>
                    <span>Lives: <span id="bombLives">3</span></span>
                </div>
                <p style="font-size: 13px; margin: 4px 0;">Click the dark bombs before they explode! Avoid the SAFE decoys.</p>
                <canvas id="bombCanvas" width="420" height="300"></canvas>
                <button type="button" onclick="startBombGame()">Start / Restart Game</button>
            </div>

            <!-- GAME 3: PASTEL SNAKE -->
            <div id="gameSnake" class="game-card" style="display: none;">
                <div class="score-bar">
                    <span>Score: <span id="snakeScore">0</span></span>
                    <span>Best: <span id="snakeBest">0</span></span>
                </div>
                <p style="font-size: 13px; margin: 4px 0;">Use Arrow Keys or the D-Pad below to eat pastel orbs!</p>
                <canvas id="snakeCanvas" width="400" height="280"></canvas>
                <div class="dpad">
                    <div></div><button type="button" onclick="setSnakeDir(0,-1)">▲</button><div></div>
                    <button type="button" onclick="setSnakeDir(-1,0)">◀</button>
                    <button type="button" onclick="setSnakeDir(0,1)">▼</button>
                    <button type="button" onclick="setSnakeDir(1,0)">▶</button>
                </div>
                <div class="snake-restart-wrap">
                    <button type="button" class="snake-restart-btn" onclick="startSnake()">Start / Restart Snake</button>
                </div>
            </div>

            <!-- GAME 4: STAR CATCHER -->
            <div id="gameCatch" class="game-card" style="display: none;">
                <div class="score-bar">
                    <span>Caught: <span id="catchScore">0</span></span>
                    <span>Lives: <span id="catchLives">3</span></span>
                </div>
                <p style="font-size: 13px; margin: 4px 0;">Move mouse or drag finger to catch purple orbs & dodge red hazards!</p>
                <canvas id="catchCanvas" width="420" height="300"></canvas>
                <button type="button" onclick="startCatchGame()">Start / Restart Catcher</button>
            </div>
        </div>

        <!-- PAGE 3: LEADERBOARD -->
        <div id="pageBoard" style="display: none;">
            <h3>Arcade High Scores</h3>
            <div id="leaderboardContainer"></div>
            <button type="button" onclick="fetchLeaderboard()">Refresh Leaderboard</button>
        </div>

        <script>
            const currentUser = "{{ user }}";
            let currentRecipient = "ALL";
            let lastMsgSignature = "";

            function switchPage(page) {
                document.getElementById("pageChat").style.display = page === "chat" ? "block" : "none";
                document.getElementById("pageGames").style.display = page === "games" ? "block" : "none";
                document.getElementById("pageBoard").style.display = page === "board" ? "block" : "none";
                document.getElementById("tabChat").classList.toggle("active", page === "chat");
                document.getElementById("tabGames").classList.toggle("active", page === "games");
                document.getElementById("tabBoard").classList.toggle("active", page === "board");
                if (page === "board") fetchLeaderboard();
            }

            function selectGame(game) {
                ["hoop", "bomb", "snake", "catch"].forEach(g => {
                    const cap = g.charAt(0).toUpperCase() + g.slice(1);
                    document.getElementById("game" + cap).style.display = game === g ? "block" : "none";
                    document.getElementById("btn" + cap).classList.toggle("active", game === g);
                });
                if (game === "bomb" && !bombRunning) startBombGame();
                if (game === "snake" && !snakeRunning) startSnake();
                if (game === "catch" && !catchRunning) startCatchGame();
            }

            async function submitScore(game, score) {
                if (score <= 0) return;
                await fetch("/api/score", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ game: game, score: score })
                });
            }

            async function fetchLeaderboard() {
                const res = await fetch("/api/leaderboard");
                const data = await res.json();
                const container = document.getElementById("leaderboardContainer");
                const titles = {
                    hoop: "🏀 Hoop Shooting",
                    bomb: "💣 Click the Bombs",
                    snake: "🐍 Pastel Snake",
                    catch: "⭐ Star Catcher"
                };
                container.innerHTML = "";
                Object.keys(titles).forEach(gameKey => {
                    const card = document.createElement("div");
                    card.className = "lb-card";
                    let html = `<h4 style="margin: 0 0 8px 0; color: #483D8B;">${titles[gameKey]}</h4>`;
                    const list = data[gameKey] || [];
                    if (list.length === 0) {
                        html += `<div style="font-size: 13px; color: #6A5ACD;">No scores yet — play to claim #1!</div>`;
                    } else {
                        list.forEach((entry, idx) => {
                            html += `<div class="lb-row"><span><span class="lb-rank">#${idx + 1}</span> ${escapeHtml(entry.username)}</span><strong>${entry.best_score}</strong></div>`;
                        });
                    }
                    card.innerHTML = html;
                    container.appendChild(card);
                });
            }

            // --- CHAT & DELETE FUNCTIONS ---
            function changeChat() {
                currentRecipient = document.getElementById("recipientSelect").value;
                lastMsgSignature = "";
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

            async function deleteOneMessage(id) {
                await fetch("/api/delete_message", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ id: id })
                });
                fetchMessages();
            }

            async function clearCurrentChat() {
                const label = currentRecipient === "ALL" ? "the entire Group Chat" : "your chat with " + currentRecipient;
                if (!confirm("Delete all messages in " + label + "?")) return;
                await fetch("/api/clear_chat", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ recipient: currentRecipient })
                });
                lastMsgSignature = "";
                fetchMessages();
            }

            async function fetchMessages() {
                const res = await fetch("/api/messages?with=" + encodeURIComponent(currentRecipient));
                const messages = await res.json();
                const sig = messages.map(m => m.id).join(",");
                if (sig === lastMsgSignature) return;
                lastMsgSignature = sig;

                const chatBox = document.getElementById("chatBox");
                chatBox.innerHTML = "";
                messages.forEach(m => {
                    const div = document.createElement("div");
                    div.className = "msg";
                    const delBtn = m.sender === currentUser
                        ? `<button type="button" class="del-msg-btn" title="Delete message" onclick="deleteOneMessage(${m.id})">✕</button>`
                        : "";
                    div.innerHTML = `<div class="msg-text"><span class="sender">${escapeHtml(m.sender)}:</span> ${escapeHtml(m.text)}</div>${delBtn}`;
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

            function getPos(canvas, e) {
                const rect = canvas.getBoundingClientRect();
                const clientX = e.touches ? e.touches[0].clientX : e.clientX;
                const clientY = e.touches ? e.touches[0].clientY : e.clientY;
                return {
                    x: (clientX - rect.left) * (canvas.width / rect.width),
                    y: (clientY - rect.top) * (canvas.height / rect.height)
                };
            }

            // --- GAME 1: HOOP SHOOTING (WITH SOLID BOUNCING BACKBOARD & RIM) ---
            const hCanvas = document.getElementById("hoopCanvas");
            const hCtx = hCanvas.getContext("2d");
            let hoopScore = 0, hoopBest = 0;
            let hoopX = 280, hoopY = 110, hoopDir = 1.8;
            let ball = { x: 95, y: 245, r: 14, vx: 0, vy: 0, shooting: false, scored: false };
            let dragging = false, dragStart = { x: 0, y: 0 }, dragEnd = { x: 0, y: 0 };

            function resetHoop() {
                ball = { x: 95, y: 245, r: 14, vx: 0, vy: 0, shooting: false, scored: false };
            }

            hCanvas.addEventListener("pointerdown", e => {
                if (ball.shooting) return;
                const p = getPos(hCanvas, e);
                if (Math.hypot(p.x - ball.x, p.y - ball.y) < 48) {
                    dragging = true;
                    dragStart = { x: ball.x, y: ball.y };
                    dragEnd = p;
                }
            });
            hCanvas.addEventListener("pointermove", e => { if (dragging) dragEnd = getPos(hCanvas, e); });
            hCanvas.addEventListener("pointerup", () => {
                if (!dragging) return;
                dragging = false;
                ball.vx = (dragStart.x - dragEnd.x) * 0.16;
                ball.vy = (dragStart.y - dragEnd.y) * 0.16;
                ball.shooting = true;
            });

            function loopHoop() {
                hCtx.clearRect(0, 0, hCanvas.width, hCanvas.height);

                // Move hoop + backboard assembly
                hoopX += hoopDir;
                if (hoopX > 335 || hoopX < 190) hoopDir *= -1;

                // Backboard rectangle coordinates
                const bbX = hoopX + 30;
                const bbY = hoopY - 62;
                const bbW = 12;
                const bbH = 76;

                // Draw Backboard with inner shooter's square
                hCtx.fillStyle = "#F7FBFC";
                hCtx.fillRect(bbX, bbY, bbW, bbH);
                hCtx.strokeStyle = "#483D8B";
                hCtx.lineWidth = 3;
                hCtx.strokeRect(bbX, bbY, bbW, bbH);
                hCtx.fillStyle = "#6A5ACD";
                hCtx.fillRect(bbX, hoopY - 26, 4, 24);

                // Draw Rim
                const rimLeftX = hoopX - 28;
                const rimRightX = hoopX + 30;
                hCtx.strokeStyle = "#6A5ACD";
                hCtx.lineWidth = 5;
                hCtx.beginPath();
                hCtx.moveTo(rimLeftX, hoopY);
                hCtx.lineTo(rimRightX, hoopY);
                hCtx.stroke();

                // Aim guide line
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

                // Ball physics + Backboard & Front Rim Bounce Collisions
                if (ball.shooting) {
                    ball.x += ball.vx;
                    ball.y += ball.vy;
                    ball.vy += 0.42;

                    // 1. Backboard collision (circle vs rectangle)
                    const closestX = Math.max(bbX, Math.min(ball.x, bbX + bbW));
                    const closestY = Math.max(bbY, Math.min(ball.y, bbY + bbH));
                    const dx = ball.x - closestX;
                    const dy = ball.y - closestY;
                    const dist = Math.hypot(dx, dy);

                    if (dist < ball.r) {
                        const overlap = ball.r - dist;
                        if (Math.abs(dx) > Math.abs(dy)) {
                            // Hit front or back face of backboard -> bounce horizontally!
                            const sign = dx >= 0 ? 1 : -1;
                            ball.x += sign * overlap;
                            ball.vx = -ball.vx * 0.65 + (sign * hoopDir * 0.4);
                        } else {
                            // Hit top or bottom edge of backboard -> bounce vertically!
                            const sign = dy >= 0 ? 1 : -1;
                            ball.y += sign * overlap;
                            ball.vy = -ball.vy * 0.65;
                        }
                    }

                    // 2. Front rim tip bounce collision
                    const rimDx = ball.x - rimLeftX;
                    const rimDy = ball.y - hoopY;
                    const rimDist = Math.hypot(rimDx, rimDy);
                    if (rimDist < ball.r + 3 && rimDist > 0) {
                        const nx = rimDx / rimDist;
                        const ny = rimDy / rimDist;
                        ball.x = rimLeftX + nx * (ball.r + 3);
                        ball.y = hoopY + ny * (ball.r + 3);
                        const dot = ball.vx * nx + ball.vy * ny;
                        if (dot < 0) {
                            ball.vx = (ball.vx - 2 * dot * nx) * 0.7;
                            ball.vy = (ball.vy - 2 * dot * ny) * 0.7;
                        }
                    }

                    // 3. Score detection (passing downward through hoop opening)
                    if (!ball.scored && ball.vy > 0 && ball.x > rimLeftX + 4 && ball.x < rimRightX - 4 && Math.abs(ball.y - hoopY) < 12) {
                        ball.scored = true;
                        hoopScore++;
                        if (hoopScore > hoopBest) {
                            hoopBest = hoopScore;
                            submitScore("hoop", hoopBest);
                        }
                        document.getElementById("hoopScore").textContent = hoopScore;
                        document.getElementById("hoopBest").textContent = hoopBest;
                    }

                    // 4. Out-of-bounds reset
                    if (ball.y > hCanvas.height + 25 || ball.x > hCanvas.width + 25 || ball.x < -25) {
                        if (!ball.scored) {
                            hoopScore = 0;
                            document.getElementById("hoopScore").textContent = 0;
                        }
                        resetHoop();
                    }
                }

                // Draw Basketball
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

            // --- GAME 2: CLICK THE BOMBS ---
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
                            if (bombLives <= 0) {
                                bombRunning = false;
                                submitScore("bomb", bombScore);
                            }
                        }
                        break;
                    }
                }
            });

            function loopBombs() {
                bCtx.clearRect(0, 0, bCanvas.width, bCanvas.height);
                if (!bombRunning) {
                    bCtx.fillStyle = "#483D8B";
                    bCtx.font = "bold 18px Arial";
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
                            if (bombLives <= 0) {
                                bombRunning = false;
                                submitScore("bomb", bombScore);
                            }
                        }
                    }
                }
                requestAnimationFrame(loopBombs);
            }
            loopBombs();

            // --- GAME 3: PASTEL SNAKE ---
            const sCanvas = document.getElementById("snakeCanvas");
            const sCtx = sCanvas.getContext("2d");
            const grid = 20;
            let snake = [], sDir = { x: 1, y: 0 }, food = { x: 10, y: 7 }, snakeScore = 0, snakeBest = 0, snakeRunning = false;

            function startSnake() {
                snake = [{ x: 6, y: 7 }, { x: 5, y: 7 }, { x: 4, y: 7 }];
                sDir = { x: 1, y: 0 };
                snakeScore = 0;
                snakeRunning = true;
                document.getElementById("snakeScore").textContent = 0;
                placeFood();
            }

            function placeFood() {
                food = {
                    x: Math.floor(Math.random() * (sCanvas.width / grid)),
                    y: Math.floor(Math.random() * (sCanvas.height / grid))
                };
            }

            function setSnakeDir(dx, dy) {
                if (dx !== -sDir.x || dy !== -sDir.y) {
                    sDir = { x: dx, y: dy };
                }
            }

            document.addEventListener("keydown", e => {
                if (e.key === "ArrowUp") setSnakeDir(0, -1);
                if (e.key === "ArrowDown") setSnakeDir(0, 1);
                if (e.key === "ArrowLeft") setSnakeDir(-1, 0);
                if (e.key === "ArrowRight") setSnakeDir(1, 0);
            });

            setInterval(() => {
                sCtx.clearRect(0, 0, sCanvas.width, sCanvas.height);
                if (!snakeRunning) {
                    sCtx.fillStyle = "#483D8B";
                    sCtx.font = "bold 18px Arial";
                    sCtx.textAlign = "center";
                    sCtx.fillText("Press Start Snake to Play!", sCanvas.width / 2, sCanvas.height / 2);
                    return;
                }

                const head = { x: snake[0].x + sDir.x, y: snake[0].y + sDir.y };
                const maxX = sCanvas.width / grid, maxY = sCanvas.height / grid;

                if (head.x < 0 || head.x >= maxX || head.y < 0 || head.y >= maxY || snake.some(s => s.x === head.x && s.y === head.y)) {
                    snakeRunning = false;
                    submitScore("snake", snakeScore);
                    return;
                }

                snake.unshift(head);
                if (head.x === food.x && head.y === food.y) {
                    snakeScore++;
                    if (snakeScore > snakeBest) snakeBest = snakeScore;
                    document.getElementById("snakeScore").textContent = snakeScore;
                    document.getElementById("snakeBest").textContent = snakeBest;
                    placeFood();
                } else {
                    snake.pop();
                }

                sCtx.fillStyle = "#9B4D6A";
                sCtx.beginPath();
                sCtx.arc(food.x * grid + grid / 2, food.y * grid + grid / 2, grid / 2.3, 0, Math.PI * 2);
                sCtx.fill();

                snake.forEach((seg, i) => {
                    sCtx.fillStyle = i === 0 ? "#483D8B" : "#6A5ACD";
                    sCtx.fillRect(seg.x * grid + 1, seg.y * grid + 1, grid - 2, grid - 2);
                });
            }, 130);

            // --- GAME 4: STAR CATCHER ---
            const cCanvas = document.getElementById("catchCanvas");
            const cCtx = cCanvas.getContext("2d");
            let paddleX = 175, items = [], catchScore = 0, catchLives = 3, catchRunning = false, catchSpawn = 0;

            function startCatchGame() {
                items = [];
                catchScore = 0;
                catchLives = 3;
                catchRunning = true;
                document.getElementById("catchScore").textContent = 0;
                document.getElementById("catchLives").textContent = 3;
            }

            cCanvas.addEventListener("pointermove", e => {
                const p = getPos(cCanvas, e);
                paddleX = Math.max(0, Math.min(cCanvas.width - 75, p.x - 37));
            });

            function loopCatch() {
                cCtx.clearRect(0, 0, cCanvas.width, cCanvas.height);
                if (!catchRunning) {
                    cCtx.fillStyle = "#483D8B";
                    cCtx.font = "bold 18px Arial";
                    cCtx.textAlign = "center";
                    cCtx.fillText(catchLives <= 0 ? "Game Over! Caught: " + catchScore : "Press Start Catcher to Play!", cCanvas.width / 2, cCanvas.height / 2);
                    requestAnimationFrame(loopCatch);
                    return;
                }

                catchSpawn++;
                if (catchSpawn > Math.max(18, 42 - catchScore)) {
                    catchSpawn = 0;
                    items.push({
                        x: 20 + Math.random() * (cCanvas.width - 40),
                        y: -15,
                        vy: 2.5 + Math.min(4, catchScore * 0.12),
                        good: Math.random() > 0.25
                    });
                }

                cCtx.fillStyle = "#483D8B";
                cCtx.fillRect(paddleX, cCanvas.height - 22, 75, 12);

                for (let i = items.length - 1; i >= 0; i--) {
                    const it = items[i];
                    it.y += it.vy;

                    cCtx.fillStyle = it.good ? "#6A5ACD" : "#b00020";
                    cCtx.beginPath();
                    cCtx.arc(it.x, it.y, 11, 0, Math.PI * 2);
                    cCtx.fill();

                    if (it.y >= cCanvas.height - 30 && it.y <= cCanvas.height - 10 && it.x >= paddleX - 8 && it.x <= paddleX + 83) {
                        items.splice(i, 1);
                        if (it.good) {
                            catchScore++;
                            document.getElementById("catchScore").textContent = catchScore;
                        } else {
                            catchLives--;
                            document.getElementById("catchLives").textContent = catchLives;
                            if (catchLives <= 0) {
                                catchRunning = false;
                                submitScore("catch", catchScore);
                            }
                        }
                    } else if (it.y > cCanvas.height + 15) {
                        items.splice(i, 1);
                    }
                }
                requestAnimationFrame(loopCatch);
            }
            loopCatch();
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
        cur.execute("SELECT id, sender, text FROM messages WHERE recipient = 'ALL' ORDER BY id ASC")
    else:
        cur.execute("""
            SELECT id, sender, text FROM messages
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


@app.route("/api/delete_message", methods=["POST"])
def api_delete_message():
    if "user" not in session:
        return jsonify({"status": "unauthorized"}), 401
    msg_id = request.get_json().get("id")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM messages WHERE id = %s AND sender = %s", (msg_id, session["user"]))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/clear_chat", methods=["POST"])
def api_clear_chat():
    if "user" not in session:
        return jsonify({"status": "unauthorized"}), 401
    me = session["user"]
    target = request.get_json().get("recipient", "ALL")
    conn = get_db()
    cur = conn.cursor()
    if target == "ALL":
        cur.execute("DELETE FROM messages WHERE recipient = 'ALL'")
    else:
        cur.execute("""
            DELETE FROM messages
            WHERE (sender = %s AND recipient = %s) OR (sender = %s AND recipient = %s)
        """, (me, target, target, me))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/score", methods=["POST"])
def api_score():
    if "user" not in session:
        return jsonify({"status": "unauthorized"}), 401
    data = request.get_json()
    game = data.get("game")
    score = int(data.get("score", 0))
    if game in ("hoop", "bomb", "snake", "catch") and score > 0:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO scores (username, game, best_score)
            VALUES (%s, %s, %s)
            ON CONFLICT (username, game)
            DO UPDATE SET best_score = GREATEST(scores.best_score, EXCLUDED.best_score)
        """, (session["user"], game, score))
        conn.commit()
        cur.close()
        conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/leaderboard")
def api_leaderboard():
    if "user" not in session:
        return jsonify({})
    conn = get_db()
    cur = conn.cursor()
    result = {}
    for game in ("hoop", "bomb", "snake", "catch"):
        cur.execute("""
            SELECT username, best_score FROM scores
            WHERE game = %s
            ORDER BY best_score DESC
            LIMIT 10
        """, (game,))
        result[game] = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(result)


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
