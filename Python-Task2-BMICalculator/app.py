import sqlite3
from datetime import datetime

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
DB = "bmi_data.db"


def run(sql, params=()):
    """Run one SQL command and return the rows."""
    with sqlite3.connect(DB) as conn:
        return conn.execute(sql, params).fetchall()


run("""CREATE TABLE IF NOT EXISTS records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT, weight REAL, height REAL,
    bmi REAL, category TEXT, recorded_at TEXT)""")


def get_category(bmi):
    if bmi < 18.5:
        return "Underweight"
    if bmi < 25:
        return "Normal"
    if bmi < 30:
        return "Overweight"
    return "Obese"


# ---------- page ----------
@app.route("/")
def home():
    return render_template("index.html")


# ---------- data for the page ----------
@app.route("/api/calculate", methods=["POST"])
def calculate():
    data = request.get_json()
    name = data.get("name", "").strip()

    try:
        weight = float(data["weight"])
        height = float(data["height"])
        if not (2 <= weight <= 500 and 0.5 <= height <= 3):
            raise ValueError
    except (ValueError, KeyError, TypeError):
        return jsonify(error="Enter weight in kg (e.g. 68) and height in meters (e.g. 1.72)."), 400

    bmi = round(weight / height ** 2, 2)
    category = get_category(bmi)
    position = (min(max(bmi, 15), 40) - 15) / 25 * 100      # marker spot on the bar

    if data.get("save"):
        if not name:
            return jsonify(error="Enter a user name to save."), 400
        run("INSERT INTO records VALUES (NULL, ?, ?, ?, ?, ?, ?)",
            (name, weight, height, bmi, category, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

    return jsonify(bmi=bmi, category=category, position=position)


@app.route("/api/history")
def history():
    name = request.args.get("name", "").strip()
    rows = run("SELECT recorded_at, weight, height, bmi, category FROM records "
               "WHERE username = ? COLLATE NOCASE ORDER BY recorded_at LIMIT 50", (name,))
    records = [{"date": r[0], "weight": r[1], "height": r[2], "bmi": r[3], "category": r[4]}
               for r in rows]
    change = round(rows[-1][3] - rows[0][3], 2) if len(rows) > 1 else None
    return jsonify(rows=records, change=change)


@app.route("/api/users")
def users():
    return jsonify([r[0] for r in run("SELECT DISTINCT username COLLATE NOCASE FROM records")])


if __name__ == "__main__":
    app.run(debug=True)
