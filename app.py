from flask import Flask, request, session, redirect, url_for, render_template_string, jsonify
import os
import hashlib
from datetime import datetime, timezone, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "super_secret_session_key_change_me")
MASTER_INVITE_PASSWORD = "secret123"
DATABASE_URL = os.environ.get("DATABASE_URL")

AVATARS = [
    "🐱", "🐶", "🐰", "🦊",
    "🐻", "🐼", "🐨", "🐸",
    "🦄", "🐧", "🐤", "🦋",
    "🌸", "⭐", "🍓", "🎮"
]

# All wardrobe items are free. Only these server-approved values are saved.
AVATAR_STYLES = {
    "avatar_background": {
        "sky": {"label": "Sky blue"},
        "blush": {"label": "Strawberry pink"},
        "lilac": {"label": "Lilac"},
        "mint": {"label": "Mint green"},
        "peach": {"label": "Peach"},
        "stars": {"label": "Starry lavender"},
    },
    "avatar_hair": {
        "natural": {"label": "Natural"},
        "fringe": {"label": "Chocolate fringe"},
        "swirl": {"label": "Pink swoop"},
        "buns": {"label": "Lavender space buns"},
        "curls": {"label": "Caramel curls"},
    },
    "avatar_outfit": {
        "none": {"label": "No outfit", "icon": ""},
        "tee": {"label": "Blue T-shirt", "icon": "👕"},
        "hoodie": {"label": "Cozy jacket", "icon": "🧥"},
        "dress": {"label": "Party dress", "icon": "👗"},
        "scarf": {"label": "Winter scarf", "icon": "🧣"},
        "bowtie": {"label": "Bow tie", "icon": "🎀"},
    },
    "avatar_accessory": {
        "none": {"label": "No accessory", "icon": ""},
        "ribbon": {"label": "Ribbon", "icon": "🎀"},
        "crown": {"label": "Crown", "icon": "👑"},
        "flower": {"label": "Flower", "icon": "🌸"},
        "stars": {"label": "Sparkles", "icon": "✨"},
        "glasses": {"label": "Glasses", "icon": "🕶️"},
        "cap": {"label": "Cap", "icon": "🧢"},
    },
}
AVATAR_DEFAULTS = {
    "avatar_background": "sky", "avatar_hair": "natural",
    "avatar_outfit": "none", "avatar_accessory": "none",
}

_db_initialized = False


def get_db():
    global _db_initialized
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL environment variable is not set.")
    conn = psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)
    if not _db_initialized:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                avatar TEXT NOT NULL DEFAULT '🐱',
                bio TEXT NOT NULL DEFAULT ''
            );
        """)
        cur.execute("""
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS avatar TEXT NOT NULL DEFAULT '🐱';
        """)
        cur.execute("""
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS bio TEXT NOT NULL DEFAULT '';
        """)
        cur.execute("""
            ALTER TABLE users
            ADD COLUMN IF NOT EXISTS avatar_background TEXT NOT NULL DEFAULT 'sky',
            ADD COLUMN IF NOT EXISTS avatar_hair TEXT NOT NULL DEFAULT 'natural',
            ADD COLUMN IF NOT EXISTS avatar_outfit TEXT NOT NULL DEFAULT 'none',
            ADD COLUMN IF NOT EXISTS avatar_accessory TEXT NOT NULL DEFAULT 'none';
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS chat_streak_days (
                user_a TEXT NOT NULL REFERENCES users(username) ON DELETE CASCADE,
                user_b TEXT NOT NULL REFERENCES users(username) ON DELETE CASCADE,
                chat_day DATE NOT NULL,
                a_sent BOOLEAN NOT NULL DEFAULT FALSE,
                b_sent BOOLEAN NOT NULL DEFAULT FALSE,
                PRIMARY KEY (user_a, user_b, chat_day)
            );
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS chat_streak_days_user_b_idx
            ON chat_streak_days (user_b, chat_day);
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
            CREATE TABLE IF NOT EXISTS chat_notifications (
                username TEXT NOT NULL REFERENCES users(username) ON DELETE CASCADE,
                message_id INTEGER NOT NULL REFERENCES messages(id) ON DELETE CASCADE,
                PRIMARY KEY (username, message_id)
            );
        """)
        cur.execute("""
            CREATE INDEX IF NOT EXISTS chat_notifications_message_idx
            ON chat_notifications (message_id);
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
        _db_initialized = True
    return conn


if DATABASE_URL:
    try:
        conn = get_db()
        conn.close()
    except Exception:
        pass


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
        .pw-wrap { position: relative; margin: 8px 0; }
        .pw-wrap input { margin: 0; padding-right: 64px; }
        .pw-toggle { position: absolute; right: 6px; top: 50%; transform: translateY(-50%); width: auto; margin: 0; padding: 5px 10px; font-size: 12px; background-color: #D6E6F2; color: #483D8B; border: 1px solid #6A5ACD; border-radius: 5px; }
        .pw-toggle:hover { background-color: #6A5ACD; color: white; }
        .btn-danger { background-color: #9B4D6A; width: auto; padding: 6px 12px; font-size: 12px; margin-top: 0; }
        .btn-danger:hover { background-color: #7A3852; }
        .chat-box { background-color: #F7FBFC; height: 300px; overflow-y: auto; padding: 15px; border-radius: 8px; margin: 12px 0; }
        .msg { margin-bottom: 10px; line-height: 1.4; display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
        .msg-text { word-break: break-word; }
        .del-msg-btn { background: transparent; color: #9B4D6A; border: none; width: auto; padding: 0 4px; margin: 0; font-size: 13px; cursor: pointer; font-weight: bold; }
        .del-msg-btn:hover { background: transparent; color: #483D8B; }
        .sender { font-weight: bold; color: #6A5ACD; }
        .error { color: #b00020; text-align: center; font-weight: bold; }
        .success { color: #1b6b3a; text-align: center; font-weight: bold; font-size: 14px; }
        .link { text-align: center; margin-top: 15px; font-size: 14px; }
        a { color: #483D8B; text-decoration: none; font-weight: bold; }
        .top-bar { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
        .chat-notify-count { display: inline-block; min-width: 16px; padding: 2px 5px; margin-left: 2px; border-radius: 999px; background: #9B4D6A; color: white; font-size: 11px; line-height: 1.15; vertical-align: middle; }
        .chat-notify-count[hidden], .notification-panel[hidden] { display: none; }
        .notification-toggle { display: flex; justify-content: space-between; align-items: center; gap: 8px; background: #F7FBFC; color: #483D8B; border: 1px solid #D6E6F2; text-align: left; margin: 0 0 10px; padding: 10px 12px; }
        .notification-toggle:hover { background: #EEE5FA; color: #483D8B; }
        .notification-toggle.has-unread { background: #FDE8F2; border-color: #D99AB8; }
        .notification-summary { font-size: 12px; font-weight: normal; text-align: right; }
        .notification-panel { background: #F7FBFC; border: 1px solid #D6E6F2; border-radius: 9px; padding: 10px; margin: 0 0 12px; }
        .notification-panel p { margin: 4px; font-size: 13px; overflow-wrap: anywhere; }
        .notification-item { display: flex; justify-content: space-between; align-items: center; gap: 8px; background: #D6E6F2; color: #483D8B; text-align: left; margin: 4px 0; }
        .notification-item:hover { background: #6A5ACD; color: white; }
        .notification-item span:first-child { overflow-wrap: anywhere; min-width: 0; }
        .notification-item .chat-notify-count { flex-shrink: 0; }
        .chat-controls { display: flex; justify-content: space-between; align-items: center; margin-top: 6px; }
        .badge { background-color: #6A5ACD; color: white; padding: 5px 12px; border-radius: 12px; font-size: 13px; font-weight: bold; }
        .nav-tabs { display: flex; gap: 6px; margin-bottom: 15px; }
        .tab-btn { flex: 1; padding: 9px 6px; background-color: #D6E6F2; color: #483D8B; border: 2px solid #6A5ACD; border-radius: 8px; font-weight: bold; cursor: pointer; margin-top: 0; font-size: 12px; }
        .tab-btn.active { background-color: #6A5ACD; color: white; }
        .game-selector { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px; }
        .game-card, .profile-card { background-color: #F7FBFC; border-radius: 10px; padding: 14px; text-align: center; }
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
        .avatar-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin: 10px 0; }
        .avatar-opt { background-color: #D6E6F2; color: #483D8B; border: 2px solid transparent; border-radius: 10px; font-size: 24px; padding: 8px; margin: 0; cursor: pointer; }
        .avatar-opt:hover { background-color: #B9D7EA; }
        .avatar-opt.selected { border-color: #6A5ACD; background-color: #F7FBFC; box-shadow: 0 0 0 2px #6A5ACD; }
        .bio-label { display: block; text-align: left; font-weight: bold; margin: 18px 0 6px; font-size: 14px; }
        .bio-input { resize: vertical; min-height: 100px; width: 100%; padding: 10px; border: 1px solid #B9D7EA; box-sizing: border-box; border-radius: 8px; background: #fff; font: inherit; color: #483D8B; }
        .bio-count { text-align: right; font-size: 12px; margin: 4px 0; color: #645794; }
        .bio-preview { text-align: left; white-space: pre-wrap; overflow-wrap: anywhere; background: #D6E6F2; border-radius: 8px; padding: 12px; font-size: 14px; margin: 8px 0 0; }
        .member-profile { margin-top: 12px; }
        .profile-preview { display: flex; justify-content: center; align-items: center; width: 100px; height: 100px; margin: 0 auto 10px; font-size: 54px; }
        .avatar-art { --avatar-size: 32px; width: var(--avatar-size); height: var(--avatar-size); display: inline-block; vertical-align: middle; position: relative; border-radius: 50%; border: 1.5px solid #8B75CD; box-sizing: border-box; overflow: hidden; background: #D6E6F2; flex-shrink: 0; line-height: 1; }
        .avatar-art.large { --avatar-size: 96px; border-width: 3px; box-shadow: 0 3px 8px #6A5ACD22; }
        .avatar-art.avatar-bg-sky { background: #D6E6F2; }
        .avatar-art.avatar-bg-blush { background: #F7CDE1; }
        .avatar-art.avatar-bg-lilac { background: #DBCEF8; }
        .avatar-art.avatar-bg-mint { background: #C5EEDC; }
        .avatar-art.avatar-bg-peach { background: #FFDEC4; }
        .avatar-art.avatar-bg-stars { background: radial-gradient(circle at 20% 28%, #FFFBE3 0 5%, transparent 6%), radial-gradient(circle at 84% 20%, #FFFBE3 0 5%, transparent 6%), radial-gradient(circle at 76% 74%, #FFFFFF 0 5%, transparent 6%), #C8B9EF; }
        .avatar-face { position: absolute; top: 17%; left: 50%; transform: translateX(-50%); font-size: calc(var(--avatar-size) * 0.57); line-height: 1; }
        .avatar-hair { position: absolute; z-index: 1; top: 13%; left: 50%; transform: translateX(-50%); width: 40%; height: 15%; pointer-events: none; }
        .avatar-hair-fringe { background: #845844; border-radius: 65% 58% 55% 22%; transform: translateX(-50%) rotate(-12deg); }
        .avatar-hair-swirl { background: #F29FC4; height: 19%; width: 32%; top: 10%; border-radius: 95% 15% 75% 22%; transform: translateX(-50%) rotate(-24deg); box-shadow: inset 0 2px #FFD2E7; }
        .avatar-hair-buns { width: 51%; height: 22%; top: 7%; background: radial-gradient(circle at 18% 55%, #A78BDD 0 29%, transparent 31%), radial-gradient(circle at 82% 55%, #A78BDD 0 29%, transparent 31%); }
        .avatar-hair-curls { width: 46%; height: 21%; top: 10%; background: radial-gradient(circle at 17% 64%, #C78C53 0 21%, transparent 23%), radial-gradient(circle at 37% 45%, #C78C53 0 25%, transparent 27%), radial-gradient(circle at 65% 45%, #C78C53 0 25%, transparent 27%), radial-gradient(circle at 85% 64%, #C78C53 0 21%, transparent 23%); }
        .avatar-outfit { position: absolute; bottom: 1%; left: 50%; transform: translateX(-50%); font-size: calc(var(--avatar-size) * 0.30); line-height: 1; z-index: 2; }
        .avatar-accessory { position: absolute; top: 3%; right: 3%; font-size: calc(var(--avatar-size) * 0.30); line-height: 1; z-index: 3; }
        .avatar-accessory-crown, .avatar-accessory-cap { right: auto; left: 50%; transform: translateX(-50%); top: 1%; }
        .avatar-accessory-glasses { right: auto; left: 50%; transform: translateX(-50%); top: 40%; font-size: calc(var(--avatar-size) * 0.38); }
        .wardrobe-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; text-align: left; margin: 12px 0; }
        .wardrobe-field { display: block; min-width: 0; font-size: 13px; font-weight: bold; color: #483D8B; }
        .wardrobe-field select { background: #D6E6F2; border: 1px solid #B9D7EA; margin: 4px 0 0; font-size: 13px; }
        .wardrobe-heading { margin: 15px 0 5px; font-size: 15px; }
        .streak-card { display: flex; align-items: center; justify-content: space-between; gap: 8px; border: 1px solid #F3CED8; background: #FDE8F2; color: #75446D; padding: 9px 10px; border-radius: 8px; font-size: 13px; }
        .streak-card[hidden] { display: none; }
        .streak-info { display: block; font-size: 11px; font-weight: normal; margin-top: 3px; }
        .streak-days { text-align: right; white-space: nowrap; font-size: 13px; font-weight: bold; }
        @media (max-width: 350px) { .wardrobe-grid { grid-template-columns: 1fr; } }
        button:disabled { opacity: 0.65; cursor: default; }
    </style>
</head>
<body>
<div class="container">
    {% if error %}<p class="error">{{ error }}</p>{% endif %}

    {% if page == 'login' %}
        <h2>Welcome Back</h2>
        <form method="POST" action="/login">
            <input type="text" name="username" placeholder="Username" required>
            <div class="pw-wrap">
                <input type="password" id="loginPw" name="password" placeholder="Your Password" required>
                <button type="button" class="pw-toggle" onclick="togglePw('loginPw', this)">Show</button>
            </div>
            <button type="submit">Log In</button>
        </form>
        <div class="link"><a href="/register">Have an Invite Code? Create Account</a></div>

    {% elif page == 'register' %}
        <h2>Create Account</h2>
        <form method="POST" action="/register">
            <div class="pw-wrap">
                <input type="password" id="regInvite" name="invite" placeholder="Secret Invite Password" required>
                <button type="button" class="pw-toggle" onclick="togglePw('regInvite', this)">Show</button>
            </div>
            <input type="text" name="username" placeholder="Choose Username" required>
            <div class="pw-wrap">
                <input type="password" id="regPw" name="password" placeholder="Create Password" required>
                <button type="button" class="pw-toggle" onclick="togglePw('regPw', this)">Show</button>
            </div>
            <p style="font-size: 13px; font-weight: bold; margin: 10px 0 4px 0; text-align: center;">Pick Your Starting Avatar:</p>
            <input type="hidden" name="avatar" id="regAvatarInput" value="🐱">
            <div class="avatar-grid">
                {% for av in avatars %}
                    <button type="button" class="avatar-opt {% if loop.first %}selected{% endif %}" onclick="pickRegAvatar('{{ av }}', this)">{{ av }}</button>
                {% endfor %}
            </div>
            <button type="submit">Register</button>
        </form>
        <div class="link"><a href="/">Back to Login</a></div>

    {% elif page == 'chat' %}
        <div class="top-bar">
            <span class="badge" id="topUserBadge">{{ avatar }} {{ user }}</span>
            <a href="/logout">Log Out</a>
        </div>

        <div class="nav-tabs">
            <button type="button" class="tab-btn active" id="tabChat" onclick="switchPage('chat')">Chat <span class="chat-notify-count" id="chatNotifyCount" hidden></span></button>
            <button type="button" class="tab-btn" id="tabGames" onclick="switchPage('games')">Games</button>
            <button type="button" class="tab-btn" id="tabBoard" onclick="switchPage('board')">Leaderboard</button>
            <button type="button" class="tab-btn" id="tabProfile" onclick="switchPage('profile')">Profile</button>
        </div>

        <!-- Mini notifications stay visible on every app tab. -->
        <button type="button" class="notification-toggle" id="notificationToggle" aria-expanded="false" aria-controls="notificationPanel" onclick="toggleNotifications()">
            <span>🔔 Notifications</span>
            <span class="notification-summary" id="notificationSummary" aria-live="polite">Checking...</span>
        </button>
        <div class="notification-panel" id="notificationPanel" hidden>
            <p id="notificationEmpty">You're all caught up!</p>
            <div id="notificationList"></div>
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
                    {% if u.username != user %}
                        <option value="{{ u.username }}">{{ u.avatar }} {{ u.username }} (Direct Message)</option>
                    {% endif %}
                {% endfor %}
            </select>

            <div id="chatStreakCard" class="streak-card" hidden>
                <div><strong>🔥 Friendship streak</strong>
                    <span class="streak-info" id="streakProgress">Both friends send a DM on the same UTC day.</span>
                </div>
                <span class="streak-days" id="streakDays" aria-live="polite">0 days</span>
            </div>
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
                <button type="button" class="tab-btn" id="btnFlappy" onclick="selectGame('flappy')">Pastel Flappy Bird</button>
                <button type="button" class="tab-btn" id="btnCandy" onclick="selectGame('candy')">🍬 Candy Shooting</button>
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

            <!-- GAME 5: PASTEL FLAPPY BIRD -->
            <div id="gameFlappy" class="game-card" style="display: none;">
                <div class="score-bar">
                    <span>Score: <span id="flappyScore">0</span></span>
                    <span>Best: <span id="flappyBest">0</span></span>
                </div>
                <p style="font-size: 13px; margin: 4px 0;">Click, tap, or press Spacebar to flap through the pastel pipes!</p>
                <canvas id="flappyCanvas" width="420" height="300"></canvas>
                <button type="button" onclick="startFlappy()">Start / Restart Flappy</button>
            </div>
            <!-- GAME 6: CANDY SHOOTING -->
            <div id="gameCandy" class="game-card" style="display: none;">
                <div class="score-bar">
                    <span>Score: <span id="candyScore">0</span></span>
                    <span>Best: <span id="candyBest">{{ candy_best }}</span></span>
                    <span>Time: <span id="candyTime">30</span>s</span>
                </div>
                <p style="font-size: 13px; margin: 4px 0;">Tap or click to launch sugar stars at drifting sweets! Golden candies earn extra points. You have 30 seconds!</p>
                <canvas id="candyCanvas" width="420" height="300" aria-label="Candy shooting game"></canvas>
                <button type="button" onclick="startCandy()">Start / Restart Candy Shooting</button>
                <p id="candyStatus" role="status" style="font-size: 13px; margin: 8px 0 0;"></p>
            </div>
        </div>

        <!-- PAGE 3: LEADERBOARD -->
        <div id="pageBoard" style="display: none;">
            <h3>Arcade High Scores</h3>
            <div id="leaderboardContainer"></div>
            <button type="button" onclick="fetchLeaderboard()">Refresh Leaderboard</button>
        </div>

        <!-- PAGE 4: PROFILE -->
        <div id="pageProfile" style="display: none;">
            <div class="profile-card">
                <h3>Your Profile</h3>
                <div class="profile-preview" id="profileAvatarPreview">{{ avatar }}</div>
                <p style="font-weight: bold; font-size: 16px; margin: 4px 0 12px 0;">{{ user }}</p>
                <p style="font-size: 13px; margin: 0 0 8px 0;">Choose an avatar for chat & leaderboards:</p>
                <div class="avatar-grid" id="profileAvatarGrid">
                    {% for av in avatars %}
                        <button type="button" class="avatar-opt {% if av == avatar %}selected{% endif %}" onclick="selectProfileAvatar('{{ av }}', this)">{{ av }}</button>
                    {% endfor %}
                </div>
                <h4 class="wardrobe-heading">✨ Avatar Wardrobe</h4>
                <p style="font-size: 13px; margin: 4px 0;">Mix and match your hairstyle, outfit, accessories and background.</p>
                <div class="wardrobe-grid" id="wardrobeGrid">
                    {% for field, label in [('avatar_background', 'Background'), ('avatar_hair', 'Hairstyle'), ('avatar_outfit', 'Outfit'), ('avatar_accessory', 'Accessory')] %}
                    <label class="wardrobe-field" for="style-{{ field }}">{{ label }}
                        <select name="{{ field }}" id="style-{{ field }}" onchange="selectAvatarStyle(this)">
                            {% for value, item in avatar_styles[field].items() %}
                                <option value="{{ value }}" {% if avatar_look[field] == value %}selected{% endif %}>{{ item.label }}</option>
                            {% endfor %}
                        </select>
                    </label>
                    {% endfor %}
                </div>
                <button type="button" id="saveAvatarButton" onclick="saveAvatar()">Save Avatar & Style</button>
                <p class="success" id="avatarStatus" style="margin-top: 8px;"></p>
                <div class="bio-preview" id="yourBioPreview" {% if not bio %}style="display: none;"{% endif %}>{{ bio }}</div>
                <label class="bio-label" for="bioInput">Your Bio</label>
                <textarea class="bio-input" id="bioInput" maxlength="200" rows="4" placeholder="Tell your friends a little about yourself...">{{ bio }}</textarea>
                <div class="bio-count"><span id="bioCount">0</span>/200 characters</div>
                <button type="button" id="saveBioButton" onclick="saveBio()">Save Bio</button>
                <p id="bioStatus" class="success" role="status" style="margin-top: 8px;"></p>
            </div>
            <div class="profile-card member-profile">
                <h3>Friends' Profiles</h3>
                <label for="memberProfileSelect" style="font-size: 13px;">Choose a member to view their avatar and bio:</label>
                <select id="memberProfileSelect" onchange="showMemberProfile()">
                    <option value="">Select a member</option>
                </select>
                <div id="memberProfileDetails" style="display: none;">
                    <div class="profile-preview" id="memberAvatar"></div>
                    <p id="memberName" style="font-weight: bold;"></p>
                    <div class="bio-preview" id="memberBio"></div>
                </div>
                <p id="memberProfileStatus" role="status" style="font-size: 13px;"></p>
            </div>
        </div>
    {% endif %}

    <script>
        function togglePw(inputId, btn) {
            const inp = document.getElementById(inputId);
            if (!inp) return;
            if (inp.type === "password") {
                inp.type = "text";
                btn.textContent = "Hide";
            } else {
                inp.type = "password";
                btn.textContent = "Show";
            }
        }

        function pickRegAvatar(av, btn) {
            document.getElementById("regAvatarInput").value = av;
            document.querySelectorAll(".avatar-opt").forEach(b => b.classList.remove("selected"));
            btn.classList.add("selected");
        }
    </script>

    {% if page == 'chat' %}
        <script>
            const currentUser = {{ user | tojson }};
            let currentAvatar = {{ avatar | tojson }};
            let selectedProfileAvatar = currentAvatar;
            const avatarCatalog = {{ avatar_styles | tojson }};
            const avatarDefaults = {{ avatar_defaults | tojson }};
            const avatarFaces = {{ avatars | tojson }};
            let currentAvatarLook = {{ avatar_look | tojson }};
            let selectedAvatarLook = {...currentAvatarLook};
            let streaksByFriend = new Map();
            let memberProfiles = [];
            let activePage = "chat";
            let activeGame = "hoop";
            let currentRecipient = "ALL";
            let lastMsgSignature = null;
            let chatMembers = {{ all_users | tojson }};
            let unreadChats = [];
            let unreadByChat = new Map();
            let lastReadThrough = new Map();
            let recipientOptionsSignature = "";
            let notificationListSignature = "";
            let chatRefreshRunning = false, chatRefreshAgain = false;
            const appTitle = document.title;

            function switchPage(page) {
                if (page !== "games" && candyRunning) endCandy("Round ended");
                activePage = page;
                document.getElementById("pageChat").style.display = page === "chat" ? "block" : "none";
                document.getElementById("pageGames").style.display = page === "games" ? "block" : "none";
                document.getElementById("pageBoard").style.display = page === "board" ? "block" : "none";
                document.getElementById("pageProfile").style.display = page === "profile" ? "block" : "none";
                document.getElementById("tabChat").classList.toggle("active", page === "chat");
                document.getElementById("tabGames").classList.toggle("active", page === "games");
                document.getElementById("tabBoard").classList.toggle("active", page === "board");
                document.getElementById("tabProfile").classList.toggle("active", page === "profile");
                if (page === "chat") refreshChatState();
                if (page === "board") fetchLeaderboard();
                if (page === "profile") fetchMemberProfiles();
            }

            // The avatar is built from fixed, server-approved style names.
            function avatarStyle(person, field) {
                const value = person[field];
                return typeof value === "string" && Object.prototype.hasOwnProperty.call(avatarCatalog[field], value)
                    ? value : avatarDefaults[field];
            }

            function avatarMarkup(person, large = false) {
                const face = avatarFaces.includes(person.avatar) ? person.avatar : "🐱";
                const bg = avatarStyle(person, "avatar_background");
                const hair = avatarStyle(person, "avatar_hair");
                const outfit = avatarStyle(person, "avatar_outfit");
                const accessory = avatarStyle(person, "avatar_accessory");
                const outfitIcon = avatarCatalog.avatar_outfit[outfit].icon;
                const accessoryIcon = avatarCatalog.avatar_accessory[accessory].icon;
                return `<span aria-hidden="true" class="avatar-art ${large ? 'large' : ''} avatar-bg-${bg}"><span class="avatar-face">${escapeHtml(face)}</span>${hair === 'natural' ? '' : `<span class="avatar-hair avatar-hair-${hair}"></span>`}${outfitIcon ? `<span class="avatar-outfit">${escapeHtml(outfitIcon)}</span>` : ''}${accessoryIcon ? `<span class="avatar-accessory avatar-accessory-${accessory}">${escapeHtml(accessoryIcon)}</span>` : ''}</span>`;
            }

            function renderProfileAvatar() {
                document.getElementById("profileAvatarPreview").innerHTML =
                    avatarMarkup({avatar: selectedProfileAvatar, ...selectedAvatarLook}, true);
            }

            function renderTopAvatar() {
                document.getElementById("topUserBadge").innerHTML =
                    avatarMarkup({avatar: currentAvatar, ...currentAvatarLook}) + " " + escapeHtml(currentUser);
            }

            function selectProfileAvatar(av, btn) {
                if (!avatarFaces.includes(av)) return;
                selectedProfileAvatar = av;
                renderProfileAvatar();
                document.querySelectorAll("#profileAvatarGrid .avatar-opt").forEach(b => b.classList.remove("selected"));
                btn.classList.add("selected");
                document.getElementById("avatarStatus").textContent = "";
            }

            function selectAvatarStyle(select) {
                if (!Object.prototype.hasOwnProperty.call(avatarCatalog, select.name)) return;
                if (!Object.prototype.hasOwnProperty.call(avatarCatalog[select.name], select.value)) return;
                selectedAvatarLook[select.name] = select.value;
                renderProfileAvatar();
                document.getElementById("avatarStatus").textContent = "";
            }

            async function saveAvatar() {
                const status = document.getElementById("avatarStatus");
                const button = document.getElementById("saveAvatarButton");
                button.disabled = true;
                status.className = "success";
                status.textContent = "Saving...";
                const submitted = {avatar: selectedProfileAvatar, ...selectedAvatarLook};
                try {
                    const res = await fetch("/api/avatar", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify(submitted)
                    });
                    if (!res.ok) throw new Error("Unable to save avatar");
                    const data = await res.json();
                    currentAvatar = data.avatar;
                    currentAvatarLook = Object.fromEntries(Object.keys(avatarDefaults).map(field => [field, avatarStyle(data, field)]));
                    renderTopAvatar();
                    status.textContent = "Avatar & style saved!";
                    lastMsgSignature = null;
                    refreshChatState();
                    fetchUsers();
                } catch (err) {
                    status.className = "error";
                    status.textContent = "Couldn't save your avatar. Please try again.";
                } finally {
                    button.disabled = false;
                }
            }

            const bioInput = document.getElementById("bioInput");
            function updateBioCount() {
                document.getElementById("bioCount").textContent = bioInput.value.length;
            }
            bioInput.addEventListener("input", updateBioCount);
            updateBioCount();

            async function saveBio() {
                const status = document.getElementById("bioStatus");
                const button = document.getElementById("saveBioButton");
                const submittedBio = bioInput.value;
                button.disabled = true;
                status.className = "success";
                status.textContent = "Saving...";
                try {
                    const res = await fetch("/api/bio", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ bio: submittedBio })
                    });
                    if (!res.ok) throw new Error("Unable to save bio");
                    const data = await res.json();
                    if (bioInput.value === submittedBio) {
                        bioInput.value = data.bio;
                        updateBioCount();
                    }
                    const preview = document.getElementById("yourBioPreview");
                    preview.textContent = data.bio;
                    preview.style.display = data.bio ? "block" : "none";
                    status.textContent = "Bio saved!";
                } catch (err) {
                    status.className = "error";
                    status.textContent = "Couldn't save your bio. Please try again.";
                } finally {
                    button.disabled = false;
                }
            }

            async function fetchMemberProfiles() {
                const status = document.getElementById("memberProfileStatus");
                const select = document.getElementById("memberProfileSelect");
                try {
                    const res = await fetch("/api/users");
                    if (!res.ok) throw new Error("Unable to load profiles");
                    memberProfiles = (await res.json()).filter(u => u.username !== currentUser);
                    const selected = select.value;
                    select.replaceChildren(new Option("Select a member", ""));
                    memberProfiles.forEach(u => {
                        select.add(new Option(u.avatar + " " + u.username, u.username));
                    });
                    if (memberProfiles.some(u => u.username === selected)) select.value = selected;
                    status.textContent = memberProfiles.length ? "" : "No other members yet.";
                    showMemberProfile();
                } catch (err) {
                    document.getElementById("memberProfileDetails").style.display = "none";
                    status.textContent = "Couldn't load profiles. Open the Profile tab again to retry.";
                }
            }

            function showMemberProfile() {
                const selected = document.getElementById("memberProfileSelect").value;
                const member = memberProfiles.find(u => u.username === selected);
                const details = document.getElementById("memberProfileDetails");
                details.style.display = member ? "block" : "none";
                if (!member) return;
                document.getElementById("memberAvatar").innerHTML = avatarMarkup(member, true);
                document.getElementById("memberName").textContent = member.username;
                document.getElementById("memberBio").textContent = member.bio || "No bio yet.";
            }

            function selectGame(game) {
                if (game !== "candy" && candyRunning) endCandy("Round ended");
                activeGame = game;
                ["hoop", "bomb", "snake", "catch", "flappy", "candy"].forEach(g => {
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
                await candyPendingSave;
                const res = await fetch("/api/leaderboard");
                const data = await res.json();
                const container = document.getElementById("leaderboardContainer");
                const titles = {
                    hoop: "🏀 Hoop Shooting",
                    bomb: "💣 Click the Bombs",
                    snake: "🐍 Pastel Snake",
                    catch: "⭐ Star Catcher",
                    flappy: "🐦 Pastel Flappy Bird",
                    candy: "🍬 Candy Shooting"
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
                            html += `<div class="lb-row"><span><span class="lb-rank">#${idx + 1}</span> ${avatarMarkup(entry)} ${escapeHtml(entry.username)}</span><strong>${entry.best_score}</strong></div>`;
                        });
                    }
                    card.innerHTML = html;
                    container.appendChild(card);
                });
            }

            // --- CHAT NOTIFICATIONS ---
            function toggleNotifications(force) {
                const panel = document.getElementById("notificationPanel");
                const open = typeof force === "boolean" ? force : panel.hidden;
                panel.hidden = !open;
                document.getElementById("notificationToggle").setAttribute("aria-expanded", String(open));
                if (open) refreshChatState();
            }

            function openNotificationChat(conversation) {
                setChatRecipient(conversation);
                toggleNotifications(false);
                switchPage("chat");
            }

            function renderRecipientOptions() {
                const select = document.getElementById("recipientSelect");
                const group = "Everyone (Group Chat)";
                const options = [["ALL", group]];
                chatMembers.forEach(u => {
                    if (u.username !== currentUser && u.username !== "ALL") {
                        options.push([u.username, (u.avatar || "🐱") + " " + u.username + " (Direct Message)"]);
                    }
                });
                // New members can message us before the next user-list refresh.
                const known = new Set(options.map(o => o[0]));
                [...unreadChats.map(n => n.conversation), currentRecipient].forEach(name => {
                    if (!known.has(name)) {
                        options.push([name, name + " (Direct Message)"]);
                        known.add(name);
                    }
                });
                const labels = options.map(([name, label]) => {
                    const count = unreadByChat.get(name) || 0;
                    const streak = streaksByFriend.get(name);
                    const streakLabel = streak && streak.days > 0 ? " · 🔥 " + streak.days + (streak.days === 1 ? " day" : " days") : "";
                    return [name, label + streakLabel + (count ? " · " + count + " unread" : "")];
                });
                const sig = JSON.stringify(labels);
                if (sig !== recipientOptionsSignature) {
                    select.replaceChildren(...labels.map(([value, label]) => new Option(label, value)));
                    recipientOptionsSignature = sig;
                }
                if (select.value !== currentRecipient) select.value = currentRecipient;
            }

            function renderNotifications() {
                const total = unreadChats.reduce((sum, item) => sum + item.count, 0);
                const badge = document.getElementById("chatNotifyCount");
                const summary = document.getElementById("notificationSummary");
                const message = total ? total + " unread message" + (total === 1 ? "" : "s") : "All caught up!";
                badge.hidden = total === 0;
                badge.textContent = total > 99 ? "99+" : String(total);
                document.getElementById("notificationToggle").classList.toggle("has-unread", total > 0);
                if (summary.textContent !== message) summary.textContent = message;
                document.title = total ? "(" + total + ") " + appTitle : appTitle;

                const list = document.getElementById("notificationList");
                const signature = JSON.stringify(unreadChats);
                if (signature !== notificationListSignature) {
                    list.replaceChildren();
                    unreadChats.forEach(n => {
                        const button = document.createElement("button");
                        button.type = "button";
                        button.className = "notification-item";
                        const label = document.createElement("span");
                        label.textContent = n.conversation === "ALL" ? "💬 Group chat" : "💌 " + n.conversation;
                        const count = document.createElement("span");
                        count.className = "chat-notify-count";
                        count.textContent = String(n.count) + " unread";
                        button.appendChild(label);
                        button.appendChild(count);
                        button.addEventListener("click", () => openNotificationChat(n.conversation));
                        list.appendChild(button);
                    });
                    notificationListSignature = signature;
                }
                document.getElementById("notificationEmpty").hidden = total > 0;
                renderRecipientOptions();
            }

            async function fetchNotifications() {
                const res = await fetch("/api/chat/notifications", { cache: "no-store" });
                if (!res.ok) throw new Error("Unable to load notifications");
                const data = await res.json();
                unreadChats = data.map(n => ({conversation: n.conversation, count: Number(n.count)}));
                unreadByChat = new Map(unreadChats.map(n => [n.conversation, n.count]));
                renderNotifications();
            }

            function renderStreak() {
                const card = document.getElementById("chatStreakCard");
                card.hidden = currentRecipient === "ALL" || currentRecipient === currentUser;
                if (card.hidden) return;
                const streak = streaksByFriend.get(currentRecipient);
                const days = streak ? streak.days : 0;
                const sent = streak ? Number(streak.you_sent_today) + Number(streak.friend_sent_today) : 0;
                const dayLabel = days + (days === 1 ? " day" : " days");
                const progress = sent === 2 ? "Both friends chatted today!" : sent + "/2 friends chatted today. Both send a DM on the same UTC day.";
                if (document.getElementById("streakDays").textContent !== dayLabel)
                    document.getElementById("streakDays").textContent = dayLabel;
                if (document.getElementById("streakProgress").textContent !== progress)
                    document.getElementById("streakProgress").textContent = progress;
            }

            async function fetchStreaks() {
                try {
                    const res = await fetch("/api/chat/streaks", {cache: "no-store"});
                    if (!res.ok) return;
                    const data = await res.json();
                    streaksByFriend = new Map(data.map(item => [item.friend, item]));
                    renderRecipientOptions();
                    renderStreak();
                } catch (err) {
                    // Keep the last confirmed streaks until the next successful refresh.
                }
            }

            function isChatVisible() {
                return activePage === "chat" && !document.hidden && document.hasFocus();
            }

            async function markChatRead(conversation, throughId) {
                try {
                    const res = await fetch("/api/chat/read", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ conversation: conversation, through_id: throughId })
                    });
                    if (res.ok) lastReadThrough.set(conversation, throughId);
                } catch (err) {
                    // Retry next time this conversation is checked.
                }
            }

            async function refreshChatState() {
                if (chatRefreshRunning) {
                    chatRefreshAgain = true;
                    return;
                }
                chatRefreshRunning = true;
                try {
                    if (isChatVisible()) {
                        try { await fetchMessages(); } catch (err) { /* retry on next poll */ }
                    }
                    if (isChatVisible()) await fetchStreaks();
                    try {
                        await fetchNotifications();
                    } catch (err) {
                        document.getElementById("notificationSummary").textContent = "Reconnecting...";
                    }
                } finally {
                    chatRefreshRunning = false;
                    if (chatRefreshAgain) {
                        chatRefreshAgain = false;
                        refreshChatState();
                    }
                }
            }

            // --- CHAT & DELETE FUNCTIONS ---
            function setChatRecipient(recipient) {
                if (currentRecipient !== recipient) {
                    currentRecipient = recipient;
                    lastMsgSignature = null;
                    document.getElementById("chatBox").textContent = "Loading messages...";
                }
                renderRecipientOptions();
                renderStreak();
            }

            function changeChat() {
                setChatRecipient(document.getElementById("recipientSelect").value);
                refreshChatState();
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
                refreshChatState();
            }

            async function deleteOneMessage(id) {
                await fetch("/api/delete_message", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ id: id })
                });
                refreshChatState();
            }

            async function clearCurrentChat() {
                const label = currentRecipient === "ALL" ? "the entire Group Chat" : "your chat with " + currentRecipient;
                if (!confirm("Delete all messages in " + label + "?")) return;
                await fetch("/api/clear_chat", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ recipient: currentRecipient })
                });
                lastMsgSignature = null;
                refreshChatState();
            }

            async function fetchMessages() {
                if (!isChatVisible()) return;
                const target = currentRecipient;
                const res = await fetch("/api/messages?with=" + encodeURIComponent(target), { cache: "no-store" });
                if (!res.ok) throw new Error("Unable to load messages");
                const messages = await res.json();
                // A slow response must never replace a different conversation or mark it read.
                if (!isChatVisible() || target !== currentRecipient) return;
                const sig = JSON.stringify(messages.map(m => [m.id, m.avatar, ...Object.keys(avatarDefaults).map(field => m[field])]));
                if (sig !== lastMsgSignature) {
                    lastMsgSignature = sig;
                    const chatBox = document.getElementById("chatBox");
                    chatBox.innerHTML = "";
                    messages.forEach(m => {
                        const div = document.createElement("div");
                        div.className = "msg";
                        const delBtn = m.sender === currentUser
                            ? `<button type="button" class="del-msg-btn" title="Delete message" onclick="deleteOneMessage(${m.id})">✕</button>`
                            : "";
                        div.innerHTML = `<div class="msg-text"><span class="sender">${avatarMarkup(m)} ${escapeHtml(m.sender)}:</span> ${escapeHtml(m.text)}</div>${delBtn}`;
                        chatBox.appendChild(div);
                    });
                    chatBox.scrollTop = chatBox.scrollHeight;
                }
                // Only clear notifications through the newest message actually loaded.
                // Newer arrivals and other conversations remain unread.
                const newest = messages.length ? messages[messages.length - 1].id : 0;
                if (newest && (lastReadThrough.get(target) !== newest || unreadByChat.has(target))) {
                    await markChatRead(target, newest);
                }
            }

            async function fetchUsers() {
                try {
                    const res = await fetch("/api/users", { cache: "no-store" });
                    if (!res.ok) return;
                    chatMembers = await res.json();
                    renderRecipientOptions();
                } catch (err) {
                    // Keep the existing member list until the next successful refresh.
                }
            }

            function escapeHtml(text) {
                const div = document.createElement("div");
                div.textContent = text;
                return div.innerHTML;
            }

            renderProfileAvatar();
            renderTopAvatar();
            renderRecipientOptions();
            renderStreak();
            refreshChatState();
            setInterval(refreshChatState, 2000);
            setInterval(fetchUsers, 5000);
            document.addEventListener("visibilitychange", () => {
                if (!document.hidden) refreshChatState();
            });
            window.addEventListener("focus", refreshChatState);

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

                hoopX += hoopDir;
                if (hoopX > 335 || hoopX < 190) hoopDir *= -1;

                const bbX = hoopX + 30;
                const bbY = hoopY - 62;
                const bbW = 12;
                const bbH = 76;

                hCtx.fillStyle = "#F7FBFC";
                hCtx.fillRect(bbX, bbY, bbW, bbH);
                hCtx.strokeStyle = "#483D8B";
                hCtx.lineWidth = 3;
                hCtx.strokeRect(bbX, bbY, bbW, bbH);
                hCtx.fillStyle = "#6A5ACD";
                hCtx.fillRect(bbX, hoopY - 26, 4, 24);

                const rimLeftX = hoopX - 28;
                const rimRightX = hoopX + 30;
                hCtx.strokeStyle = "#6A5ACD";
                hCtx.lineWidth = 5;
                hCtx.beginPath();
                hCtx.moveTo(rimLeftX, hoopY);
                hCtx.lineTo(rimRightX, hoopY);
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

                    const closestX = Math.max(bbX, Math.min(ball.x, bbX + bbW));
                    const closestY = Math.max(bbY, Math.min(ball.y, bbY + bbH));
                    const dx = ball.x - closestX;
                    const dy = ball.y - closestY;
                    const dist = Math.hypot(dx, dy);

                    if (dist < ball.r) {
                        const overlap = ball.r - dist;
                        if (Math.abs(dx) > Math.abs(dy)) {
                            const sign = dx >= 0 ? 1 : -1;
                            ball.x += sign * overlap;
                            ball.vx = -ball.vx * 0.65 + (sign * hoopDir * 0.4);
                        } else {
                            const sign = dy >= 0 ? 1 : -1;
                            ball.y += sign * overlap;
                            ball.vy = -ball.vy * 0.65;
                        }
                    }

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

                    if (ball.y > hCanvas.height + 25 || ball.x > hCanvas.width + 25 || ball.x < -25) {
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
                        bCtx.fillStyle = "#6A5ACD";
                        bCtx.beginPath();
                        bCtx.arc(t.x, t.y, t.r, 0, Math.PI * 2);
                        bCtx.fill();
                        bCtx.fillStyle = "#F7FBFC";
                        bCtx.font = "bold 10px Arial";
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
            let snake = [], snakeDir = { x: 1, y: 0 }, nextDir = { x: 1, y: 0 };
            let food = { x: 10, y: 7 }, snakeScore = 0, snakeBest = 0, snakeRunning = false, snakeInterval = null;

            function startSnake() {
                snake = [{ x: 8, y: 7 }, { x: 7, y: 7 }, { x: 6, y: 7 }];
                snakeDir = { x: 1, y: 0 };
                nextDir = { x: 1, y: 0 };
                snakeScore = 0;
                snakeRunning = true;
                document.getElementById("snakeScore").textContent = 0;
                placeFood();
                if (snakeInterval) clearInterval(snakeInterval);
                snakeInterval = setInterval(stepSnake, 130);
            }

            function placeFood() {
                food = {
                    x: Math.floor(Math.random() * (sCanvas.width / grid)),
                    y: Math.floor(Math.random() * (sCanvas.height / grid))
                };
            }

            function setSnakeDir(dx, dy) {
                if (dx !== -snakeDir.x && dy !== -snakeDir.y) {
                    nextDir = { x: dx, y: dy };
                }
            }

            window.addEventListener("keydown", e => {
                if (activePage !== "games" || activeGame !== "snake" || e.target.matches("input, textarea, select, [contenteditable]")) return;
                if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"].includes(e.key)) e.preventDefault();
                if (e.key === "ArrowUp") setSnakeDir(0, -1);
                if (e.key === "ArrowDown") setSnakeDir(0, 1);
                if (e.key === "ArrowLeft") setSnakeDir(-1, 0);
                if (e.key === "ArrowRight") setSnakeDir(1, 0);
            });

            function stepSnake() {
                if (!snakeRunning) return;
                snakeDir = nextDir;
                const head = { x: snake[0].x + snakeDir.x, y: snake[0].y + snakeDir.y };

                const maxX = sCanvas.width / grid;
                const maxY = sCanvas.height / grid;

                if (head.x < 0 || head.x >= maxX || head.y < 0 || head.y >= maxY || snake.some(s => s.x === head.x && s.y === head.y)) {
                    snakeRunning = false;
                    clearInterval(snakeInterval);
                    submitScore("snake", snakeBest);
                    drawSnake("Game Over! Score: " + snakeScore);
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
                drawSnake();
            }

            function drawSnake(msg) {
                sCtx.clearRect(0, 0, sCanvas.width, sCanvas.height);
                sCtx.fillStyle = "#9B4D6A";
                sCtx.beginPath();
                sCtx.arc(food.x * grid + grid / 2, food.y * grid + grid / 2, grid / 2 - 2, 0, Math.PI * 2);
                sCtx.fill();

                snake.forEach((part, idx) => {
                    sCtx.fillStyle = idx === 0 ? "#483D8B" : "#6A5ACD";
                    sCtx.fillRect(part.x * grid + 1, part.y * grid + 1, grid - 2, grid - 2);
                });

                if (msg) {
                    sCtx.fillStyle = "#483D8B";
                    sCtx.font = "bold 18px Arial";
                    sCtx.textAlign = "center";
                    sCtx.fillText(msg, sCanvas.width / 2, sCanvas.height / 2);
                }
            }
            drawSnake("Press Start to Play!");

            // --- GAME 4: STAR CATCHER ---
            const cCanvas = document.getElementById("catchCanvas");
            const cCtx = cCanvas.getContext("2d");
            let catcher = { x: 180, y: 270, w: 64, h: 14 };
            let drops = [], catchScore = 0, catchLives = 3, catchRunning = false, dropTimer = 0;

            function startCatchGame() {
                drops = [];
                catchScore = 0;
                catchLives = 3;
                catchRunning = true;
                document.getElementById("catchScore").textContent = 0;
                document.getElementById("catchLives").textContent = 3;
            }

            cCanvas.addEventListener("pointermove", e => {
                const p = getPos(cCanvas, e);
                catcher.x = Math.max(0, Math.min(cCanvas.width - catcher.w, p.x - catcher.w / 2));
            });

            function loopCatch() {
                cCtx.clearRect(0, 0, cCanvas.width, cCanvas.height);
                if (!catchRunning) {
                    cCtx.fillStyle = "#483D8B";
                    cCtx.font = "bold 18px Arial";
                    cCtx.textAlign = "center";
                    cCtx.fillText(catchLives <= 0 ? "Game Over! Caught: " + catchScore : "Press Start to Play!", cCanvas.width / 2, cCanvas.height / 2);
                    requestAnimationFrame(loopCatch);
                    return;
                }

                cCtx.fillStyle = "#483D8B";
                cCtx.fillRect(catcher.x, catcher.y, catcher.w, catcher.h);

                dropTimer++;
                if (dropTimer > Math.max(20, 50 - catchScore)) {
                    dropTimer = 0;
                    drops.push({
                        x: 20 + Math.random() * (cCanvas.width - 40),
                        y: -15,
                        r: 12,
                        vy: 2.5 + Math.random() * 2 + (catchScore * 0.05),
                        isHazard: Math.random() < 0.28
                    });
                }

                for (let i = drops.length - 1; i >= 0; i--) {
                    const d = drops[i];
                    d.y += d.vy;

                    cCtx.fillStyle = d.isHazard ? "#b00020" : "#6A5ACD";
                    cCtx.beginPath();
                    cCtx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
                    cCtx.fill();

                    if (d.y + d.r >= catcher.y && d.y - d.r <= catcher.y + catcher.h && d.x >= catcher.x && d.x <= catcher.x + catcher.w) {
                        drops.splice(i, 1);
                        if (d.isHazard) {
                            catchLives--;
                            document.getElementById("catchLives").textContent = catchLives;
                            if (catchLives <= 0) {
                                catchRunning = false;
                                submitScore("catch", catchScore);
                            }
                        } else {
                            catchScore++;
                            document.getElementById("catchScore").textContent = catchScore;
                        }
                        continue;
                    }

                    if (d.y > cCanvas.height + 15) {
                        drops.splice(i, 1);
                        if (!d.isHazard) {
                            catchLives--;
                            document.getElementById("catchLives").textContent = catchLives;
                            if (catchLives <= 0) {
                                catchRunning = false;
                                submitScore("catch", catchScore);
                            }
                        }
                    }
                }
                requestAnimationFrame(loopCatch);
            }
            loopCatch();

            // --- GAME 5: PASTEL FLAPPY BIRD ---
            const fCanvas = document.getElementById("flappyCanvas");
            const fCtx = fCanvas.getContext("2d");
            let bird = { x: 90, y: 140, r: 12, vy: 0 };
            let pipes = [], flappyScore = 0, flappyBest = 0, flappyRunning = false, flappyOver = false, pipeTimer = 0;

            function startFlappy() {
                bird = { x: 90, y: 140, r: 12, vy: 0 };
                pipes = [];
                flappyScore = 0;
                flappyRunning = true;
                flappyOver = false;
                pipeTimer = 95;
                document.getElementById("flappyScore").textContent = 0;
            }

            function flapBird() {
                if (document.getElementById("gameFlappy").style.display === "none") return;
                if (!flappyRunning) {
                    startFlappy();
                }
                bird.vy = -5.6;
            }

            fCanvas.addEventListener("pointerdown", e => {
                e.preventDefault();
                flapBird();
            });

            window.addEventListener("keydown", e => {
                if (e.code === "Space" && activePage === "games" && activeGame === "flappy" && !e.target.matches("input, textarea, select, button, [contenteditable]")) {
                    e.preventDefault();
                    flapBird();
                }
            });

            function endFlappy() {
                flappyRunning = false;
                flappyOver = true;
                submitScore("flappy", flappyBest);
            }

            function loopFlappy() {
                fCtx.clearRect(0, 0, fCanvas.width, fCanvas.height);

                if (!flappyRunning) {
                    fCtx.fillStyle = "#483D8B";
                    fCtx.font = "bold 18px Arial";
                    fCtx.textAlign = "center";
                    const msg = flappyOver ? "Bonk! Game Over! Score: " + flappyScore : "Click or Press Space to Flap!";
                    fCtx.fillText(msg, fCanvas.width / 2, fCanvas.height / 2);
                    requestAnimationFrame(loopFlappy);
                    return;
                }

                bird.vy += 0.28;
                bird.y += bird.vy;

                pipeTimer++;
                if (pipeTimer > 110) {
                    pipeTimer = 0;
                    const gap = 96;
                    const minTop = 35;
                    const maxTop = fCanvas.height - gap - 35;
                    const topH = minTop + Math.random() * (maxTop - minTop);
                    pipes.push({ x: fCanvas.width, w: 46, topH: topH, gap: gap, passed: false });
                }

                for (let i = pipes.length - 1; i >= 0; i--) {
                    const p = pipes[i];
                    p.x -= 2.4;

                    const bottomY = p.topH + p.gap;
                    const bottomH = fCanvas.height - bottomY;

                    fCtx.fillStyle = "#6A5ACD";
                    fCtx.fillRect(p.x, 0, p.w, p.topH);
                    fCtx.fillRect(p.x, bottomY, p.w, bottomH);

                    fCtx.strokeStyle = "#483D8B";
                    fCtx.lineWidth = 2;
                    fCtx.strokeRect(p.x, 0, p.w, p.topH);
                    fCtx.strokeRect(p.x, bottomY, p.w, bottomH);

                    fCtx.fillStyle = "#483D8B";
                    fCtx.fillRect(p.x - 3, p.topH - 12, p.w + 6, 12);
                    fCtx.fillRect(p.x - 3, bottomY, p.w + 6, 12);

                    if (!p.passed && p.x + p.w < bird.x) {
                        p.passed = true;
                        flappyScore++;
                        if (flappyScore > flappyBest) {
                            flappyBest = flappyScore;
                        }
                        document.getElementById("flappyScore").textContent = flappyScore;
                        document.getElementById("flappyBest").textContent = flappyBest;
                    }

                    const inX = bird.x + bird.r - 2 > p.x && bird.x - bird.r + 2 < p.x + p.w;
                    const hitTop = bird.y - bird.r + 2 < p.topH;
                    const hitBottom = bird.y + bird.r - 2 > bottomY;
                    if (inX && (hitTop || hitBottom)) {
                        endFlappy();
                    }

                    if (p.x + p.w < -10) pipes.splice(i, 1);
                }

                if (bird.y + bird.r >= fCanvas.height || bird.y - bird.r <= 0) {
                    endFlappy();
                }

                fCtx.fillStyle = "#9B4D6A";
                fCtx.beginPath();
                fCtx.arc(bird.x, bird.y, bird.r, 0, Math.PI * 2);
                fCtx.fill();
                fCtx.strokeStyle = "#F7FBFC";
                fCtx.lineWidth = 2;
                fCtx.stroke();

                fCtx.fillStyle = "#F7FBFC";
                fCtx.beginPath();
                fCtx.arc(bird.x + 4, bird.y - 3, 3.5, 0, Math.PI * 2);
                fCtx.fill();
                fCtx.fillStyle = "#483D8B";
                fCtx.beginPath();
                fCtx.arc(bird.x + 5, bird.y - 3, 1.5, 0, Math.PI * 2);
                fCtx.fill();

                fCtx.fillStyle = "#F7FBFC";
                fCtx.beginPath();
                fCtx.moveTo(bird.x + bird.r, bird.y - 2);
                fCtx.lineTo(bird.x + bird.r + 7, bird.y + 1);
                fCtx.lineTo(bird.x + bird.r, bird.y + 4);
                fCtx.closePath();
                fCtx.fill();

                requestAnimationFrame(loopFlappy);
            }
            loopFlappy();

            // --- GAME 6: CANDY SHOOTING ---
            const candyCanvas = document.getElementById("candyCanvas");
            const candyCtx = candyCanvas.getContext("2d");
            const candyW = candyCanvas.width, candyH = candyCanvas.height;
            const candyLaunch = { x: candyW / 2, y: candyH - 22 };
            const sweets = ["🍬", "🍭", "🍫", "🧁"];
            let candyScore = 0, candyBest = {{ candy_best | tojson }};
            let candyRunning = false, candyFinished = false;
            let candyTargets = [], candyShots = [], candyPops = [];
            let candyStart = 0, candyLastFrame = 0, candyLastShot = 0, candySpawn = 0;
            let candyRaf = null, candyRound = 0;
            let candyPendingSave = Promise.resolve();

            function spawnCandy() {
                const golden = Math.random() < 0.18;
                candyTargets.push({
                    x: 25 + Math.random() * (candyW - 50),
                    y: -20, r: 17,
                    speed: 35 + Math.random() * 40 + Math.min(candyScore, 70) * 0.45,
                    dx: (Math.random() - 0.5) * 42,
                    icon: golden ? "⭐" : sweets[Math.floor(Math.random() * sweets.length)],
                    points: golden ? 3 : 1
                });
            }

            function startCandy() {
                if (candyRunning) endCandy("Round restarted");
                candyRound++;
                candyScore = 0;
                candyTargets = [];
                candyShots = [];
                candyPops = [];
                candyStart = performance.now();
                candyLastFrame = candyStart;
                candyLastShot = -Infinity;
                candySpawn = 0;
                candyRunning = true;
                candyFinished = false;
                document.getElementById("candyScore").textContent = 0;
                document.getElementById("candyTime").textContent = 30;
                document.getElementById("candyStatus").textContent = "Pop as many sweets as you can!";
                spawnCandy();
                candyRaf = requestAnimationFrame(loopCandy);
            }

            candyCanvas.addEventListener("pointerdown", e => {
                if (!candyRunning || activePage !== "games" || activeGame !== "candy") return;
                if (e.pointerType === "mouse" && e.button !== 0) return;
                e.preventDefault();
                const now = performance.now();
                if (now - candyLastShot < 110) return;
                const p = getPos(candyCanvas, e);
                const dx = p.x - candyLaunch.x, dy = p.y - candyLaunch.y;
                if (dy >= -8) return;
                const distance = Math.hypot(dx, dy);
                candyLastShot = now;
                candyShots.push({ x: candyLaunch.x, y: candyLaunch.y,
                    vx: dx / distance * 510, vy: dy / distance * 510 });
            });

            async function saveCandyScore(round, score) {
                if (score <= 0) return;
                try {
                    const res = await fetch("/api/score", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ game: "candy", score: score })
                    });
                    if (!res.ok) throw new Error("Score not saved");
                    if (round === candyRound && !candyRunning)
                        document.getElementById("candyStatus").textContent += " Score saved!";
                } catch (err) {
                    if (round === candyRound && !candyRunning)
                        document.getElementById("candyStatus").textContent += " Score couldn't be saved.";
                }
            }

            function endCandy(reason) {
                if (!candyRunning) return;
                candyRunning = false;
                candyFinished = true;
                if (candyRaf !== null) cancelAnimationFrame(candyRaf);
                candyRaf = null;
                document.getElementById("candyStatus").textContent = reason + " — Score: " + candyScore + ".";
                drawCandy();
                const round = candyRound, score = candyBest;
                candyPendingSave = candyPendingSave.then(() => saveCandyScore(round, score));
            }

            function drawCandy() {
                const ctx = candyCtx;
                ctx.clearRect(0, 0, candyW, candyH);
                const sky = ctx.createLinearGradient(0, 0, 0, candyH);
                sky.addColorStop(0, "#FDECF5");
                sky.addColorStop(1, "#D6E6F2");
                ctx.fillStyle = sky;
                ctx.fillRect(0, 0, candyW, candyH);
                ctx.fillStyle = "rgba(255,255,255,0.65)";
                for (let x = 18; x < candyW; x += 38) {
                    for (let y = 16; y < candyH - 35; y += 38) {
                        ctx.beginPath();
                        ctx.arc(x, y, 2, 0, Math.PI * 2);
                        ctx.fill();
                    }
                }
                ctx.fillStyle = "#C7B4F7";
                ctx.fillRect(0, candyH - 12, candyW, 12);
                ctx.beginPath();
                ctx.arc(candyLaunch.x, candyLaunch.y + 3, 21, 0, Math.PI * 2);
                ctx.fill();
                ctx.textAlign = "center";
                ctx.textBaseline = "middle";
                ctx.font = "25px Arial";
                ctx.fillText("✨", candyLaunch.x, candyLaunch.y + 3);

                if (candyRunning) {
                    candyTargets.forEach(t => {
                        ctx.beginPath();
                        ctx.arc(t.x, t.y, t.r + 2, 0, Math.PI * 2);
                        ctx.fillStyle = t.points === 3 ? "#FFE6A5" : "#FFF8FB";
                        ctx.fill();
                        ctx.strokeStyle = t.points === 3 ? "#D5A245" : "#DABCEB";
                        ctx.lineWidth = 2;
                        ctx.stroke();
                        ctx.font = "25px Arial";
                        ctx.fillText(t.icon, t.x, t.y + 1);
                    });
                    candyShots.forEach(s => {
                        ctx.font = "16px Arial";
                        ctx.fillText("✦", s.x, s.y);
                    });
                    candyPops.forEach(p => {
                        ctx.save();
                        ctx.globalAlpha = Math.min(1, p.life / 0.3);
                        ctx.fillStyle = "#8255B0";
                        ctx.font = "bold 18px Arial";
                        ctx.fillText("+" + p.points + " ✨", p.x, p.y);
                        ctx.restore();
                    });
                } else {
                    ctx.fillStyle = "#FFFFFF";
                    ctx.fillRect(35, 83, candyW - 70, 111);
                    ctx.fillStyle = "#6A5ACD";
                    ctx.font = "bold 23px Arial";
                    ctx.fillText(candyFinished ? "Sweet round!" : "Candy Shooting", candyW / 2, 115);
                    ctx.font = "16px Arial";
                    ctx.fillText(candyFinished ? "Score: " + candyScore : "Pop candy with sugar stars!", candyW / 2, 146);
                    ctx.font = "13px Arial";
                    ctx.fillText("Press Start to play", candyW / 2, 171);
                }
            }

            function loopCandy(now) {
                if (!candyRunning) return;
                const remaining = Math.max(0, 30 - (now - candyStart) / 1000);
                document.getElementById("candyTime").textContent = Math.ceil(remaining);
                if (remaining <= 0) {
                    endCandy("Time's up!");
                    return;
                }
                const dt = Math.min(0.05, Math.max(0, (now - candyLastFrame) / 1000));
                candyLastFrame = now;
                candySpawn += dt;
                if (candySpawn >= Math.max(0.30, 0.62 - candyScore * 0.003)) {
                    candySpawn = 0;
                    spawnCandy();
                }
                candyTargets.forEach(t => {
                    t.y += t.speed * dt;
                    t.x += t.dx * dt;
                    if (t.x < t.r || t.x > candyW - t.r) {
                        t.x = Math.max(t.r, Math.min(candyW - t.r, t.x));
                        t.dx *= -1;
                    }
                });
                candyTargets = candyTargets.filter(t => t.y < candyH + t.r);

                for (let i = candyShots.length - 1; i >= 0; i--) {
                    const shot = candyShots[i];
                    shot.x += shot.vx * dt;
                    shot.y += shot.vy * dt;
                    const hit = candyTargets.findIndex(t => Math.hypot(t.x - shot.x, t.y - shot.y) < t.r + 7);
                    if (hit !== -1) {
                        const t = candyTargets.splice(hit, 1)[0];
                        candyShots.splice(i, 1);
                        candyPops.push({ x: t.x, y: t.y, points: t.points, life: 0.7 });
                        candyScore += t.points;
                        candyBest = Math.max(candyBest, candyScore);
                        document.getElementById("candyScore").textContent = candyScore;
                        document.getElementById("candyBest").textContent = candyBest;
                    } else if (shot.x < -10 || shot.x > candyW + 10 || shot.y < -10) {
                        candyShots.splice(i, 1);
                    }
                }
                candyPops.forEach(p => { p.life -= dt; p.y -= 30 * dt; });
                candyPops = candyPops.filter(p => p.life > 0);
                drawCandy();
                candyRaf = requestAnimationFrame(loopCandy);
            }
            drawCandy();
        </script>
    {% endif %}
</div>
</body>
</html>
"""


# --- FLASK ROUTES ---

@app.route("/")
def index():
    if "user" not in session:
        return render_template_string(HTML_TEMPLATE, page="login")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT username, avatar, bio, avatar_background, avatar_hair,
               avatar_outfit, avatar_accessory
        FROM users ORDER BY username ASC;
    """)
    all_users = cur.fetchall()
    me = next((u for u in all_users if u["username"] == session["user"]), None)
    my_avatar = me["avatar"] if me else "🐱"
    my_bio = me["bio"] if me else ""
    my_look = {field: me[field] if me else default for field, default in AVATAR_DEFAULTS.items()}
    cur.execute("SELECT best_score FROM scores WHERE username = %s AND game = 'candy';", (session["user"],))
    candy_row = cur.fetchone()
    candy_best = candy_row["best_score"] if candy_row else 0
    cur.close()
    conn.close()
    return render_template_string(
        HTML_TEMPLATE,
        page="chat",
        user=session["user"],
        avatar=my_avatar,
        bio=my_bio,
        avatar_look=my_look,
        avatar_styles=AVATAR_STYLES,
        avatar_defaults=AVATAR_DEFAULTS,
        candy_best=candy_best,
        all_users=all_users,
        avatars=AVATARS,
    )


@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE username = %s;", (username,))
    user = cur.fetchone()
    cur.close()
    conn.close()

    if user and user["password_hash"] == hash_password(password):
        session["user"] = username
        return redirect(url_for("index"))
    return render_template_string(HTML_TEMPLATE, page="login", error="Invalid username or password.")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template_string(HTML_TEMPLATE, page="register", avatars=AVATARS)

    invite = request.form.get("invite", "")
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    avatar = request.form.get("avatar", "🐱")
    if avatar not in AVATARS:
        avatar = "🐱"

    if invite != MASTER_INVITE_PASSWORD:
        return render_template_string(HTML_TEMPLATE, page="register", error="Invalid secret invite password.", avatars=AVATARS)
    if not username or not password:
        return render_template_string(HTML_TEMPLATE, page="register", error="Username and password are required.", avatars=AVATARS)

    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (username, password_hash, avatar) VALUES (%s, %s, %s);",
            (username, hash_password(password), avatar),
        )
        conn.commit()
    except psycopg2.IntegrityError:
        conn.rollback()
        cur.close()
        conn.close()
        return render_template_string(HTML_TEMPLATE, page="register", error="Username already taken.", avatars=AVATARS)

    cur.close()
    conn.close()
    session["user"] = username
    return redirect(url_for("index"))


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index"))


@app.route("/api/avatar", methods=["POST"])
def api_avatar():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request"}), 400
    avatar = data.get("avatar")
    if avatar not in AVATARS:
        return jsonify({"error": "Invalid avatar"}), 400
    styles = {}
    for field, options in AVATAR_STYLES.items():
        if field in data:
            value = data[field]
            if not isinstance(value, str) or value not in options:
                return jsonify({"error": "Invalid avatar style"}), 400
            styles[field] = value

    conn = get_db()
    cur = conn.cursor()
    # Omitted fields keep their saved values for older clients.
    cur.execute("""
        UPDATE users SET avatar = %s,
            avatar_background = COALESCE(%s, avatar_background),
            avatar_hair = COALESCE(%s, avatar_hair),
            avatar_outfit = COALESCE(%s, avatar_outfit),
            avatar_accessory = COALESCE(%s, avatar_accessory)
        WHERE username = %s
        RETURNING avatar, avatar_background, avatar_hair, avatar_outfit, avatar_accessory;
    """, (avatar, styles.get("avatar_background"), styles.get("avatar_hair"),
          styles.get("avatar_outfit"), styles.get("avatar_accessory"), session["user"]))
    saved = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()
    if not saved:
        return jsonify({"error": "Account not found"}), 404
    return jsonify({"status": "ok", **saved})


@app.route("/api/bio", methods=["POST"])
def api_bio():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("bio"), str):
        return jsonify({"error": "Bio must be text"}), 400
    bio = data["bio"].strip()
    if len(bio) > 200 or "\x00" in bio:
        return jsonify({"error": "Bio must be 200 characters or fewer and contain valid text"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE users SET bio = %s WHERE username = %s;", (bio, session["user"]))
    updated = cur.rowcount
    conn.commit()
    cur.close()
    conn.close()
    if not updated:
        return jsonify({"error": "Account not found"}), 404
    return jsonify({"status": "ok", "bio": bio})


@app.route("/api/users")
def api_users():
    if "user" not in session:
        return jsonify([]), 401
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT username, avatar, bio, avatar_background, avatar_hair,
               avatar_outfit, avatar_accessory
        FROM users ORDER BY username ASC;
    """)
    users = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(users)


@app.route("/api/messages")
def api_messages():
    if "user" not in session:
        return jsonify([]), 401
    me = session["user"]
    target = request.args.get("with", "ALL")

    conn = get_db()
    cur = conn.cursor()
    if target == "ALL":
        cur.execute("""
            SELECT m.id, m.sender, m.text, COALESCE(u.avatar, '🐱') AS avatar,
                   u.avatar_background, u.avatar_hair, u.avatar_outfit, u.avatar_accessory
            FROM messages m
            LEFT JOIN users u ON m.sender = u.username
            WHERE m.recipient = 'ALL'
            ORDER BY m.id DESC LIMIT 100;
        """)
    else:
        cur.execute("""
            SELECT m.id, m.sender, m.text, COALESCE(u.avatar, '🐱') AS avatar,
                   u.avatar_background, u.avatar_hair, u.avatar_outfit, u.avatar_accessory
            FROM messages m
            LEFT JOIN users u ON m.sender = u.username
            WHERE (m.sender = %s AND m.recipient = %s) OR (m.sender = %s AND m.recipient = %s)
            ORDER BY m.id DESC LIMIT 100;
        """, (me, target, target, me))
    # Select the newest 100, then present them from oldest to newest.
    msgs = list(reversed(cur.fetchall()))
    cur.close()
    conn.close()
    return jsonify(msgs)


@app.route("/api/chat/notifications")
def api_chat_notifications():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    me = session["user"]
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT CASE WHEN m.recipient = 'ALL' THEN 'ALL' ELSE m.sender END AS conversation,
               COUNT(*) AS count
        FROM chat_notifications n
        JOIN messages m ON m.id = n.message_id
        WHERE n.username = %s
          AND m.sender <> %s
          AND (m.recipient = 'ALL' OR m.recipient = %s)
        GROUP BY 1
        ORDER BY MAX(m.id) DESC;
    """, (me, me, me))
    result = cur.fetchall()
    cur.close()
    conn.close()
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/api/chat/read", methods=["POST"])
def api_chat_read():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request"}), 400
    conversation = data.get("conversation")
    through_id = data.get("through_id")
    if (not isinstance(conversation, str) or not conversation or "\x00" in conversation
            or type(through_id) is not int or not 1 <= through_id <= 2147483647):
        return jsonify({"error": "Invalid conversation or message ID"}), 400
    me = session["user"]
    conn = get_db()
    cur = conn.cursor()
    if conversation == "ALL":
        cur.execute("""
            DELETE FROM chat_notifications n
            USING messages m
            WHERE n.message_id = m.id AND n.username = %s
              AND m.id <= %s AND m.recipient = 'ALL';
        """, (me, through_id))
    else:
        cur.execute("""
            DELETE FROM chat_notifications n
            USING messages m
            WHERE n.message_id = m.id AND n.username = %s
              AND m.id <= %s AND m.recipient = %s AND m.sender = %s;
        """, (me, through_id, me, conversation))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"status": "ok"})


def utc_chat_day():
    return datetime.now(timezone.utc).date()


def record_chat_day(cur, sender, recipient):
    # Group messages and self-messages never count as a friendship streak.
    if sender == recipient or recipient == "ALL" or sender == "ALL":
        return
    user_a, user_b = sorted((sender, recipient))
    day = utc_chat_day()
    # An atomic upsert lets simultaneous messages from both friends count
    # without overwriting each other's activity. No message content is stored here.
    cur.execute("""
        INSERT INTO chat_streak_days (user_a, user_b, chat_day, a_sent, b_sent)
        SELECT %s, %s, %s, %s, %s FROM users WHERE username = %s
        ON CONFLICT (user_a, user_b, chat_day) DO UPDATE SET
            a_sent = chat_streak_days.a_sent OR EXCLUDED.a_sent,
            b_sent = chat_streak_days.b_sent OR EXCLUDED.b_sent;
    """, (user_a, user_b, day, sender == user_a, sender == user_b, recipient))


def summarize_chat_streaks(rows, me, today):
    friends = {}
    for row in rows:
        other = row["user_b"] if row["user_a"] == me else row["user_a"]
        info = friends.setdefault(other, {"complete": set(), "you_sent_today": False,
                                          "friend_sent_today": False})
        day = row["chat_day"]
        if row["a_sent"] and row["b_sent"]:
            info["complete"].add(day)
        if day == today:
            you_are_a = row["user_a"] == me
            info["you_sent_today"] = bool(row["a_sent"] if you_are_a else row["b_sent"])
            info["friend_sent_today"] = bool(row["b_sent"] if you_are_a else row["a_sent"])
    result = []
    for friend, info in friends.items():
        complete = info["complete"]
        # Yesterday's streak remains active until the current UTC day ends.
        day = today if today in complete else today - timedelta(days=1)
        days = 0
        while day in complete:
            days += 1
            day -= timedelta(days=1)
        result.append({"friend": friend, "days": days,
                       "you_sent_today": info["you_sent_today"],
                       "friend_sent_today": info["friend_sent_today"]})
    return result


@app.route("/api/chat/streaks")
def api_chat_streaks():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    me = session["user"]
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT user_a, user_b, chat_day, a_sent, b_sent
        FROM chat_streak_days
        WHERE user_a = %s OR user_b = %s;
    """, (me, me))
    result = summarize_chat_streaks(cur.fetchall(), me, utc_chat_day())
    cur.close()
    conn.close()
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.route("/api/send", methods=["POST"])
def api_send():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request"}), 400
    recipient = data.get("recipient", "ALL")
    text = data.get("text", "")
    if not isinstance(recipient, str) or not recipient or "\x00" in recipient:
        return jsonify({"error": "Invalid recipient"}), 400
    if not isinstance(text, str) or not text.strip() or "\x00" in text:
        return jsonify({"error": "Empty or invalid message"}), 400
    me = session["user"]

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO messages (sender, recipient, text)
        VALUES (%s, %s, %s) RETURNING id;
    """, (me, recipient, text.strip()))
    message_id = cur.fetchone()["id"]

    # A message and its unread notifications are committed together.
    # Group messages notify every existing member except the sender;
    # direct messages notify only the chosen recipient.
    cur.execute("""
        INSERT INTO chat_notifications (username, message_id)
        SELECT username, %s FROM users
        WHERE username <> %s AND (%s = 'ALL' OR username = %s)
        ON CONFLICT (username, message_id) DO NOTHING;
    """, (message_id, me, recipient, recipient))
    record_chat_day(cur, me, recipient)
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/delete_message", methods=["POST"])
def api_delete_message():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    msg_id = request.get_json().get("id")
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM messages WHERE id = %s AND sender = %s;", (msg_id, session["user"]))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/clear_chat", methods=["POST"])
def api_clear_chat():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    me = session["user"]
    target = request.get_json().get("recipient", "ALL")
    conn = get_db()
    cur = conn.cursor()
    if target == "ALL":
        cur.execute("DELETE FROM messages WHERE recipient = 'ALL';")
    else:
        cur.execute("DELETE FROM messages WHERE (sender = %s AND recipient = %s) OR (sender = %s AND recipient = %s);", (me, target, target, me))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/score", methods=["POST"])
def api_score():
    if "user" not in session:
        return jsonify({"error": "Unauthorized"}), 401
    data = request.get_json()
    game = data.get("game")
    score = int(data.get("score", 0))
    if game not in ("hoop", "bomb", "snake", "catch", "flappy", "candy"):
        return jsonify({"error": "Invalid game"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO scores (username, game, best_score)
        VALUES (%s, %s, %s)
        ON CONFLICT (username, game)
        DO UPDATE SET best_score = GREATEST(scores.best_score, EXCLUDED.best_score);
    """, (session["user"], game, score))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"status": "ok"})


@app.route("/api/leaderboard")
def api_leaderboard():
    if "user" not in session:
        return jsonify({}), 401
    conn = get_db()
    cur = conn.cursor()
    board = {}
    for game in ("hoop", "bomb", "snake", "catch", "flappy", "candy"):
        cur.execute("""
            SELECT s.username, s.best_score, COALESCE(u.avatar, '🐱') AS avatar,
                   u.avatar_background, u.avatar_hair, u.avatar_outfit, u.avatar_accessory
            FROM scores s
            LEFT JOIN users u ON s.username = u.username
            WHERE s.game = %s
            ORDER BY s.best_score DESC LIMIT 5;
        """, (game,))
        board[game] = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify(board)


if __name__ == "__main__":
    app.run(debug=True)