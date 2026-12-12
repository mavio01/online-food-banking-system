from flask import Flask, render_template
from db import get_connection
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")

@app.route("/")
def login():
    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")

@app.route("/users")
def users():
    return render_template("users.html")

@app.route("/food-banks")
def food_banks():
    return render_template("food_banks.html")

@app.route("/categories")
def categories():
    return render_template("categories.html")

@app.route("/donations")
def donations():
    return render_template("donations.html")

@app.route("/inventory")
def inventory():
    return render_template("inventory.html")

@app.route("/requests")
def requests():
    return render_template("requests.html")

@app.route("/distributions")
def distributions():
    return render_template("distributions.html")

@app.route("/reports")
def reports():
    return render_template("reports.html")

if __name__ == "__main__":
    app.run(debug=True)