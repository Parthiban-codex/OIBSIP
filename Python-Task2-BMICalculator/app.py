import sqlite3
from datetime import datetime

from flask import Flask, render_template, request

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


@app.route("/", methods=["GET", "POST"])
def index():
    name = request.values.get("name", "").strip()
    action = request.form.get("action")
    result = error = message = None

    # 1. Calculate (and maybe save)
    if action in ("calculate", "save"):
        try:
            weight = float(request.form["weight"])
            height = float(request.form["height"])
            if not (2 <= weight <= 500 and 0.5 <= height <= 3):
                raise ValueError
            bmi = round(weight / height ** 2, 2)
            category = get_category(bmi)
            position = (min(max(bmi, 15), 40) - 15) / 25 * 100   # marker spot on the bar
            result = {"bmi": bmi, "category": category, "position": position}

            if action == "save":
                if name:
                    run("INSERT INTO records VALUES (NULL, ?, ?, ?, ?, ?, ?)",
                        (name, weight, height, bmi, category,
                         datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                    message = f"Saved for {name}"
                else:
                    error = "Enter a user name to save."
        except ValueError:
            error = "Enter weight in kg (e.g. 68) and height in meters (e.g. 1.72)."

    # 2. History for the typed name
    history = []
    if name:
        history = run("SELECT recorded_at, weight, height, bmi, category FROM records "
                      "WHERE username = ? COLLATE NOCASE ORDER BY recorded_at DESC LIMIT 50",
                      (name,))

    users = [row[0] for row in run("SELECT DISTINCT username FROM records")]
    dates = [row[0][:10] for row in reversed(history)]
    values = [row[3] for row in reversed(history)]
    change = round(values[-1] - values[0], 2) if len(values) > 1 else None

    return render_template("index.html", name=name, action=action, form=request.form, result=result,
                           error=error, message=message, users=users, history=history,
                           dates=dates, values=values, change=change)


if __name__ == "__main__":
    app.run(debug=True)
