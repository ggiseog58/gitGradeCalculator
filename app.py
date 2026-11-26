import logging
import os
import sqlite3
from flask import Flask, jsonify, render_template, request
from scraper import get_grades

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "app.db"))

app = Flask(__name__, static_url_path="", static_folder=".", template_folder=".")


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "CREATE TABLE IF NOT EXISTS stats (id INTEGER PRIMARY KEY, count INTEGER NOT NULL)"
        )
        cursor.execute("SELECT count FROM stats WHERE id = 1")
        if cursor.fetchone() is None:
            cursor.execute("INSERT INTO stats (id, count) VALUES (1, 0)")
        conn.commit()


def get_user_count():
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT count FROM stats WHERE id = 1")
            row = cursor.fetchone()
            return row[0] if row else 0
    except sqlite3.Error:
        return 0


def increment_user_count():
    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE stats SET count = count + 1 WHERE id = 1")
            conn.commit()
    except sqlite3.Error:
        pass


init_db()

logging.getLogger("werkzeug").setLevel(logging.ERROR)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/api/stats", methods=["GET"])
def stats_api():
    return jsonify({"count": get_user_count()})


@app.route("/api/scrape", methods=["POST"])
def scrape_api():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"success": False, "error": "올바른 요청 형식이 아닙니다."}), 400

    user_id = (data.get("user_id") or "").strip()
    user_pw = data.get("user_pw") or ""

    if not user_id or not user_pw:
        return jsonify({"success": False, "error": "아이디와 비밀번호를 입력해주세요."}), 400

    result = get_grades(user_id, user_pw)
    if result.get("success"):
        increment_user_count()

    return jsonify(result)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
