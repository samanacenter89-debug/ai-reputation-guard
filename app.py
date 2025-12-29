from flask import Flask, render_template, request, redirect, session, url_for, abort, jsonify 
from pymongo import MongoClient
from datetime import datetime, timedelta
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
from bson import ObjectId
import logging
import os

# ======================================================
#  LOAD ENV
# ======================================================
load_dotenv()

# ======================================================
#  OPENAI CLIENT 
# ======================================================
from openai import OpenAI
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# ======================================================
#  IMPORT RISK ENGINE
# ======================================================
from utils.risk_engine import calculate_risk_score

# ======================================================
#  FLASK CONFIG
# ======================================================
app = Flask(__name__)
app.secret_key = os.environ.get("APP_SECRET", "CHANGE_THIS_SECRET")

app.config.update(
    SESSION_PERMANENT=False,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=6),
)

# ======================================================
#  DATABASE
# ======================================================
MONGO_URI = os.environ.get("MONGO_URI")
client_db = MongoClient(MONGO_URI)
db = client_db["ai_reputation_guard"]

business_users = db["business_users"]
reviews_col = db["reviews"]
leads_col = db["leads"]
feedback_col = db["feedback"]
logins_col = db["logins"]

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "supioklfnfn")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "ch34ndjdgc")


# ======================================================
#  HELPERS
# ======================================================
def make_business_id(name):
    return "".join(c for c in name.lower() if c.isalnum())

def serialize(obj):
    d = obj.copy()
    if "_id" in d:
        d["_id"] = str(d["_id"])
    if "created_at" in d and d["created_at"]:
        try:
            d["created_at"] = d["created_at"].strftime("%d %b %Y %I:%M %p")
        except:
            d["created_at"] = str(d["created_at"])
    else:
        d["created_at"] = "—"
    return d


def calculate_trust_score(reviews):
    if not reviews:
        return {"avg": 0, "count": 0}
    total = sum(int(r.get("rating", 5)) for r in reviews)
    count = len(reviews)
    return {"avg": round(total / count, 1), "count": count}


# ======================================================
#  MIDDLEWARE
# ======================================================
def business_login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("business_id"):
            return redirect(url_for("business_login_page"))
        return f(*args, **kwargs)
    return wrapper

def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login_page"))
        return f(*args, **kwargs)
    return wrapper


# ======================================================
#  ROUTES
# ======================================================
@app.route("/")
def index():
    return render_template("index.html")


# ======================= SIGNUP =======================
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "GET":
        return render_template("signup.html")

    email = request.form["email"].strip()
    password = request.form["password"]
    business_name = request.form["business_name"]

    if business_users.find_one({"email": email}):
        abort(400, "Email already exists")

    business_id = make_business_id(business_name)

    business_users.insert_one({
        "business_id": business_id,
        "business_name": business_name,
        "email": email,
        "password": generate_password_hash(password),
        "created_at": datetime.utcnow(),
    })

    session.clear()
    session["business_id"] = business_id

    return redirect(url_for("dashboard"))


# =================== LOGIN ====================
@app.route("/business/login", methods=["GET", "POST"])
def business_login_page():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = business_users.find_one({"email": email})
        if not user or not check_password_hash(user["password"], password):
            return render_template("business_login.html", error="Invalid credentials")

        logins_col.insert_one({
            "business_id": user["business_id"],
            "email": email,
            "login_time": datetime.utcnow()
        })

        session.clear()
        session["business_id"] = user["business_id"]
        return redirect(url_for("dashboard"))

    return render_template("business_login.html")


@app.route("/business/logout")
def business_logout():
    session.clear()
    return redirect(url_for("business_login_page"))


# ======================= DASHBOARD =====================
@app.route("/dashboard")
@business_login_required
def dashboard():
    business_id = session["business_id"]
    business = business_users.find_one({"business_id": business_id})

    reviews = list(reviews_col.find({"business_id": business_id}))

    # Auto-add missing risk
    for r in reviews:
        if "risk" not in r:
            risk = calculate_risk_score(r.get("content", ""), r.get("rating", 5))
            reviews_col.update_one({"_id": r["_id"]}, {"$set": {"risk": risk}})
            r["risk"] = risk

    leads = list(leads_col.find({"business_id": business_id}).sort("created_at", -1))

    total_reviews = len(reviews)
    total_leads = len(leads)

    avg_rating = round(
        sum(int(r["rating"]) for r in reviews) / total_reviews, 1
    ) if total_reviews else 0

    trust = calculate_trust_score(reviews)

    return render_template(
        "business_dashboard.html",
        business=serialize(business),
        reviews=[serialize(r) for r in reviews],
        leads=[serialize(l) for l in leads],
        total_reviews=total_reviews,
        total_leads=total_leads,
        avg_rating=avg_rating,
        trust=trust,
    )


# ======================================================
#  1️⃣ ANALYZE REVIEW
# ======================================================
@app.route("/analyze-review", methods=["POST"])
@business_login_required
def analyze_review():
    data = request.get_json()
    text = data.get("text", "").strip()
    rating = int(data.get("rating", 5))

    if not text:
        return jsonify({"error": "Review text missing"}), 400

    risk = calculate_risk_score(text, rating)

    # Monetary impact demo
    impact = 5000 if risk["risk_level"] == "high" else 1800 if risk["risk_level"] == "medium" else 0

    # AI reply also generated here (optional)
    prompt = f"""
You are a professional business owner.
Write a polite, trustworthy reply.

Rating: {rating}
Review: {text}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}]
    )
    ai_reply = response.choices[0].message.content.strip()

    return jsonify({
        "risk": risk,
        "impact": impact,
        "ai_reply": ai_reply
    })


# ======================================================
#  2️⃣ AI REPLY (for your JS)
# ======================================================
@app.route("/ai-reply", methods=["POST"])
@business_login_required
def ai_reply_new():
    data = request.get_json()
    text = data.get("text", "").strip()

    if not text:
        return jsonify({"error": "Review text missing"}), 400

    prompt = f"""
You are a professional business owner.
Write a polite, trustworthy reply:
{text}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}]
    )
    reply = response.choices[0].message.content.strip()

    return jsonify({"reply": reply})


# ======================================================
#  3️⃣ SAVE REVIEW (matches JS saveReview())
# ======================================================
@app.route("/save-review", methods=["POST"])
@business_login_required
def save_review():
    data = request.get_json()

    entry = {
        "business_id": session["business_id"],
        "content": data.get("content", "").strip(),
        "rating": int(data.get("rating", 5)),
        "risk": data.get("risk"),
        "ai_reply": data.get("ai_reply", ""),
        "replied": bool(data.get("ai_reply")),
        "created_at": datetime.utcnow(),
    }

    reviews_col.insert_one(entry)
    return jsonify({"success": True})


# ======================================================
#  FEEDBACK
# ======================================================
@app.route("/add-feedback", methods=["POST"])
@business_login_required
def add_feedback():
    data = request.get_json()

    feedback_col.insert_one({
        "business_id": session["business_id"],
        "name": data.get("name"),
        "phone": data.get("phone"),
        "message": data.get("message"),
        "created_at": datetime.utcnow()
    })
    return jsonify({"success": True})


# ======================================================
#  PUBLIC REVIEW LINK
# ======================================================
@app.route("/r/<business_id>", methods=["GET", "POST"])
def public_review(business_id):
    business = business_users.find_one({"business_id": business_id})
    if not business:
        abort(404)

    if request.method == "GET":
        return render_template("public_review.html", business=business)

    content = request.form.get("content")
    rating = int(request.form.get("rating"))

    risk = calculate_risk_score(content, rating)

    reviews_col.insert_one({
        "business_id": business_id,
        "content": content,
        "rating": rating,
        "risk": risk,
        "created_at": datetime.utcnow(),
    })

    return render_template("thank_you.html", business=business)


# ======================================================
#  PUBLIC LEADS
# ======================================================
@app.route("/l/<business_id>", methods=["GET", "POST"])
def public_lead(business_id):
    business = business_users.find_one({"business_id": business_id})
    if not business:
        abort(404)

    if request.method == "GET":
        return render_template("public_lead.html", business=business)

    leads_col.insert_one({
        "business_id": business_id,
        "email": request.form["email"],
        "message": request.form.get("message", ""),
        "created_at": datetime.utcnow(),
    })

    return render_template("thank_you.html", business=business)


# ======================================================
#  ADMIN PANEL
# ======================================================
@app.route("/admin")
def admin_login_page():
    return render_template("admin_login.html")


@app.route("/admin/login", methods=["POST"])
def admin_login():
    if request.form["email"] == ADMIN_USERNAME and request.form["password"] == ADMIN_PASSWORD:
        session["admin_logged_in"] = True
        return redirect(url_for("admin_dashboard"))
    abort(401)


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    businesses = list(business_users.find())
    reviews = list(reviews_col.find())
    leads = list(leads_col.find())
    feedback = list(feedback_col.find())
    logins = list(logins_col.find())

    return render_template(
        "admin_dashboard.html",
        businesses=[serialize(b) for b in businesses],
        reviews=[serialize(r) for r in reviews],
        leads=[serialize(l) for l in leads],
        feedback=[serialize(f) for f in feedback],
        logins=[serialize(l) for l in logins]
    )


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login_page"))


# ======================================================
#  EXTRA AI ROUTES
# ======================================================
@app.route("/ai/reply-temp", methods=["POST"])
@business_login_required
def ai_reply_temp():
    data = request.get_json()
    text = data.get("text", "").strip()
    rating = int(data.get("rating", 5))

    if not text:
        return jsonify({"error": "Review text missing"}), 400

    prompt = f"""
You are a professional business owner.
Write a polite, calm, trustworthy reply:
Rating: {rating}
Review: {text}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}]
    )
    reply = response.choices[0].message.content.strip()

    return jsonify({"reply": reply})


@app.route("/save-manual-review", methods=["POST"])
@business_login_required
def save_manual_review():
    data = request.get_json()

    entry = {
        "business_id": session["business_id"],
        "content": data.get("content", "").strip(),
        "rating": int(data.get("rating", 5)),
        "risk": data.get("risk"),
        "ai_reply": data.get("ai_reply", ""),
        "replied": bool(data.get("ai_reply")),
        "created_at": datetime.utcnow(),
    }

    reviews_col.insert_one(entry)
    return jsonify({"success": True})


# ======================================================
#  PRODUCTION MODE
# ======================================================
# ❗IMPORTANT: NO app.run() HERE
# Gunicorn on Render will run:  gunicorn app:app


