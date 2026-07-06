# fitapp/main.py
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from fitapp import db
from fitapp.models import (
    FoodLog, WorkoutLog, WeightLog, Profile, WaterLog, MoodLog, FoodDatabase, FoodItem
)
from fitapp.health import recommend_calories_and_macros, wellness_score
from datetime import date, timedelta
from sqlalchemy import func
import json
import re

#email
import smtplib
from email.mime.text import MIMEText 
import smtplib
from email.mime.text import MIMEText

#csv expport
import csv
from flask import make_response
from io import StringIO 

#weekly pdf export  
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from flask import send_file
import tempfile 

#badges 
from fitapp.badges import check_and_award_all, get_user_badges


from fitapp import recommendation

main_bp = Blueprint("main", __name__)


# --------------------------
# DASHBOARD
# --------------------------
@main_bp.route("/")
@login_required
def dashboard():
    profile_obj = current_user.profile
    today = date.today()

    # today's logs
    food_today = FoodLog.query.filter_by(user_id=current_user.id, entry_date=today).all()
    workout_today = WorkoutLog.query.filter_by(user_id=current_user.id, entry_date=today).all()
    water_today = db.session.query(func.sum(WaterLog.ml)).filter(
        WaterLog.user_id == current_user.id,
        WaterLog.entry_date == today
    ).scalar() or 0

    total_intake = sum((f.calories or 0) for f in food_today)
    total_burn = sum((w.est_calories_burn or 0) for w in workout_today)

    total_carbs = sum((f.carbs or 0) for f in food_today)
    total_protein = sum((f.protein or 0) for f in food_today)
    total_fat = sum((f.fat or 0) for f in food_today)

    weight_logs = WeightLog.query.filter_by(user_id=current_user.id).order_by(WeightLog.log_date.asc()).all()

    # Meal rotation suggestion (last logged food)
    last_food_entry = FoodLog.query.filter_by(user_id=current_user.id).order_by(FoodLog.created_at.desc()).first()
    meal_rotation = recommendation.smart_rotation_suggestion(last_food_entry.name.lower()) if last_food_entry else []

    # health engine
    health = recommend_calories_and_macros(profile_obj)

    # apply macro adjustments based on training level
    training_level = getattr(profile_obj, "training_level", None) or "beginner"
    health = recommendation.macro_adjustment(health, training_level)

    workout_plan_summary = recommendation.workout_suggestion(profile_obj.goal, profile_obj.training_level)
    meal_plan_summary = recommendation.meal_suggestion(profile_obj.goal, profile_obj.diet_type)

    # wellness score
    start = today - timedelta(days=7)
    consistency = db.session.query(func.count(func.distinct(FoodLog.entry_date))).filter(
        FoodLog.user_id == current_user.id,
        FoodLog.entry_date >= start
    ).scalar() or 0

    logs_summary = {
        "consistency_days": consistency,
        "water_percent": min(1.0, water_today / (profile_obj.water_target_ml or 2000))
    }
    w_score = wellness_score(profile_obj, logs_summary)

    # pass serializable profile summary (avoid sending SQLAlchemy object to template)
    profile = {
        "name": getattr(profile_obj, "name", ""),
        "goal": getattr(profile_obj, "goal", "maintain"),
        "training_level": getattr(profile_obj, "training_level", "beginner"),
        "diet_type": getattr(profile_obj, "diet_type", "veg"),
        "water_target_ml": getattr(profile_obj, "water_target_ml", 2000),
        "height_cm": getattr(profile_obj, "height_cm", None),
        "weight_kg": getattr(profile_obj, "weight_kg", None)
    }

    return render_template(
        "dashboard.html",
        total_intake=total_intake,
        total_burn=total_burn,
        total_carbs=total_carbs,
        total_protein=total_protein,
        total_fat=total_fat,
        weight_logs=weight_logs,
        food_today=food_today,
        workout_today=workout_today,
        health=health,
        workout_plan=workout_plan_summary,
        meal_plan=meal_plan_summary,
        water_today=water_today,
        wellness_score=w_score,
        meal_rotation=meal_rotation,
        profile=profile
    )


# --------------------------
# PROFILE
# --------------------------
@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    profile = current_user.profile
    if request.method == "POST":
        profile.name = request.form.get("name")
        profile.age = int(request.form.get("age") or 0)
        profile.gender = request.form.get("gender")
        profile.height_cm = float(request.form.get("height") or 0)
        profile.weight_kg = float(request.form.get("weight") or 0)
        profile.goal = request.form.get("goal")
        profile.activity_level = request.form.get("activity_level")
        profile.diet_type = request.form.get("diet_type")
        profile.allergies = request.form.get("allergies")
        profile.lifestyle = request.form.get("lifestyle")
        profile.routine = request.form.get("routine")
        profile.water_target_ml = int(request.form.get("water_target_ml") or 2000)
        profile.training_level = request.form.get("training_level") or profile.training_level

        db.session.commit()
        # award badges if any rule satisfied
        try:
            check_and_award_all(current_user)
        except Exception:
            pass                 
        flash("Profile updated!", "success")
        return redirect(url_for("main.profile"))

    return render_template("profile.html", profile=profile)


# --------------------------
# FOOD LOG
# --------------------------
@main_bp.route("/food", methods=["GET", "POST"])
@login_required
def food_log():
    if request.method == "POST":
        # user posts the human-friendly name in 'name' and numeric fields are already filled by client
        name = request.form.get("name")
        try:
            calories = float(request.form.get("calories") or 0)
            carbs = float(request.form.get("carbs") or 0)
            protein = float(request.form.get("protein") or 0)
            fat = float(request.form.get("fat") or 0)
        except Exception:
            calories = carbs = protein = fat = 0.0

        entry = FoodLog(
            user_id=current_user.id,
            name=name,
            calories=calories,
            carbs=carbs,
            protein=protein,
            fat=fat,
            entry_date=date.today()
        )
        db.session.add(entry)
        db.session.commit()
        # award badges if any rule satisfied
        try:
            check_and_award_all(current_user)
        except Exception:
            pass 
        flash("Food added!", "success")
        return redirect(url_for("main.food_log"))

    items = FoodLog.query.filter_by(user_id=current_user.id).order_by(FoodLog.created_at.desc()).all()
    return render_template("food_log.html", items=items)


# --------------------------
# WORKOUT LOG
# --------------------------
@main_bp.route("/workout", methods=["GET", "POST"])
@login_required
def workout_log():
    import json
    from fitapp import recommendation

    profile = current_user.profile

    if request.method == "POST":
        type_ = request.form.get("type")
        duration = int(request.form.get("duration") or 0)

        cal_map = {"cardio": 10, "strength": 8, "yoga": 4, "hiit": 12}
        est = cal_map.get(type_, 6) * duration

        pre_notes = request.form.get("pre_notes", "")
        post_notes = request.form.get("post_notes", "")
        details_raw = request.form.get("details", "")

        try:
            details = json.loads(details_raw) if details_raw else {}
        except:
            details = {}

        details["pre"] = pre_notes
        details["post"] = post_notes

        entry = WorkoutLog(
            user_id=current_user.id,
            type=type_,
            duration_min=duration,
            est_calories_burn=est,
            equipment=json.dumps(details),
            entry_date=date.today()
        )
        db.session.add(entry)
        db.session.commit()
        # award badges if any rule satisfied
        try:
            check_and_award_all(current_user)
        except Exception:
            pass 

        flash("Workout logged!", "success")
        return redirect(url_for("main.workout_log"))

    logs = WorkoutLog.query.filter_by(
        user_id=current_user.id
    ).order_by(WorkoutLog.created_at.desc()).all()

    profile_goal = profile.goal or "maintain"
    profile_level = profile.training_level or "beginner"

    # FIXED — use only primitive dict (safe for JS)
    profile_dict = {
        "goal": profile_goal,
        "training_level": profile_level,
        "lifestyle": profile.lifestyle or "home"
    }

    suggested_plan = recommendation.build_plan(
        goal=profile_goal,
        level=profile_level,
        mode="home",
        wtype="strength",
        muscle_group="full",
        seed=1
    )

    return render_template(
        "workout_log.html",
        logs=logs,
        profile=profile_dict,
        profile_goal=profile_goal,
        profile_level=profile_level,
        suggested_plan=suggested_plan
    )


# --------------------------
# WEIGHT LOG
# --------------------------
@main_bp.route("/weight", methods=["GET", "POST"])
@login_required
def weight_log():
    if request.method == "POST":
        entry = WeightLog(
            user_id=current_user.id,
            weight_kg=float(request.form.get("weight")),
            log_date=date.today()
        )
        db.session.add(entry)
        db.session.commit()
        # award badges if any rule satisfied
        try:
            check_and_award_all(current_user)
        except Exception:
            pass 
        flash("Weight added!", "success")
        return redirect(url_for("main.weight_log"))

    logs = WeightLog.query.filter_by(user_id=current_user.id).order_by(WeightLog.log_date.desc()).all()
    return render_template("weight_log.html", logs=logs)


# --------------------------
# AUTO NUTRITION LOOKUP API
# --------------------------
@main_bp.route("/api/nutrition")
@login_required
def api_nutrition():
    # simplified nutrition lookup by exact FoodDatabase name
    q = (request.args.get("query") or "").strip().lower()
    if not q:
        return jsonify({"found": False})

    item = FoodDatabase.query.filter(FoodDatabase.name.ilike(f"%{q}%")).first()
    if not item:
        return jsonify({"found": False})

    return jsonify({
        "found": True,
        "name": item.name,
        "calories": item.calories,
        "carbs": item.carbs,
        "protein": item.protein,
        "fat": item.fat
    })


@main_bp.route("/api/suggest_food")
@login_required
def suggest_food():
    q = (request.args.get("q") or "").strip().lower()
    if not q:
        return jsonify([])

    foods = FoodItem.query.filter(
        (FoodItem.name.ilike(f"%{q}%")) |
        (FoodItem.aliases.ilike(f"%{q}%"))
    ).limit(12).all()

    return jsonify([f.name for f in foods])


@main_bp.route("/api/food/lookup")
@login_required
def food_lookup():
    """
    Accepts queries like:
      - "60g paneer"
      - "2 eggs"
      - "1 chapati"
      - "150 g rice"
    Returns nutrition scaled appropriately using FoodItem.default_grams or count semantics.
    """
    query = (request.args.get("query") or "").strip().lower()
    if not query:
        return jsonify({"name": "", "calories": 0, "protein": 0, "carbs": 0, "fat": 0})

    # use regex to find quantity + unit
    m = re.search(r"(\d+(\.\d+)?)\s*(g|gram|grams|kg|kilogram|ml|l|pcs|pc|piece|pieces|x)?", query)
    qty = None
    unit = None
    if m:
        try:
            qty = float(m.group(1))
        except:
            qty = None
        unit = (m.group(3) or "").lower()

    # remove qty part from name
    clean = re.sub(r"(\d+(\.\d+)?)\s*(g|gram|grams|kg|kilogram|ml|l|pcs|pc|piece|pieces|x)?", "", query).strip()
    if not clean:
        clean = query  # fallback

    # Try flexible matching on FoodItem
    item = None
    item = FoodItem.query.filter(FoodItem.name.ilike(clean)).first()
    if not item:
        item = FoodItem.query.filter(FoodItem.name.ilike(f"{clean}%")).first()
    if not item:
        item = FoodItem.query.filter(FoodItem.name.ilike(f"%{clean}%")).first()
    if not item:
        item = FoodItem.query.filter(FoodItem.aliases.ilike(f"%{clean}%")).first()

    # fallback try splitting words
    if not item:
        for word in clean.split():
            item = FoodItem.query.filter(
                (FoodItem.name.ilike(f"%{word}%")) | (FoodItem.aliases.ilike(f"%{word}%"))
            ).first()
            if item:
                break

    if not item:
        return jsonify({"name": clean, "calories": 0, "protein": 0, "carbs": 0, "fat": 0})

    base_grams = float(item.default_grams or 100)

    # detect count-based items heuristically
    COUNT_KEYWORDS = ["egg", "chapati", "roti", "idli", "dosa", "piece", "pcs", "slice"]
    is_count = any(k in (item.name or "").lower() or k in (item.aliases or "").lower() for k in COUNT_KEYWORDS)
    if unit in ("pcs", "pc", "piece", "pieces", "x"):
        is_count = True

    # determine factor
    if qty is None:
        if is_count:
            qty = 1.0
            factor = qty
        else:
            qty = base_grams
            factor = 1.0
    else:
        if is_count:
            factor = qty
        else:
            grams = qty
            if unit in ("kg", "kilogram"):
                grams = grams * 1000.0
            if unit in ("l", "litre"):
                grams = grams * 1000.0
            factor = grams / base_grams if base_grams else 1.0

    try:
        calories = round(float(item.calories) * factor, 2)
    except:
        calories = 0.0
    try:
        protein = round(float(item.protein) * factor, 2)
    except:
        protein = 0.0
    try:
        carbs = round(float(item.carbs) * factor, 2)
    except:
        carbs = 0.0
    try:
        fat = round(float(item.fat) * factor, 2)
    except:
        fat = 0.0

    return jsonify({
        "name": item.name,
        "calories": calories,
        "protein": protein,
        "carbs": carbs,
        "fat": fat
    })


# --------------------------
# API: dynamic workout suggestion endpoint (single final implementation)
# --------------------------
@main_bp.route("/api/workout/suggest", methods=["GET"])
@login_required
def api_workout_suggest():
    from fitapp import recommendation

    goal = request.args.get("goal", "maintain")
    level = request.args.get("level", "beginner")
    mode = request.args.get("mode", "home")
    wtype = request.args.get("type", "strength")
    muscle_group = request.args.get("muscle_group", "full")
    seed = request.args.get("seed", None)

    try:
        seed = int(seed) if seed else None
    except:
        seed = None

    try:
        plan = recommendation.build_plan(
            goal=goal,
            level=level,
            mode=mode,
            wtype=wtype,
            muscle_group=muscle_group,
            seed=seed
        )
        return jsonify(plan)
    except Exception as e:
        return jsonify({
            "level": level,
            "type": wtype,
            "estimated_minutes": 20,
            "exercises": [
                {"name": "Jumping jacks", "sets": 3, "reps": "30s", "weight_pct": 0.0, "notes": "Warm-up"}
            ]
        })


@main_bp.route("/api/dashboard/weekly_stats")
@login_required
def weekly_stats():
    today = date.today()
    week_start = today - timedelta(days=6)

    # ---- FOOD ----
    food_logs = FoodLog.query.filter(
        FoodLog.user_id == current_user.id,
        FoodLog.entry_date >= week_start
    ).all()

    daily_food = {}
    for log in food_logs:
        d = log.entry_date.strftime("%Y-%m-%d")
        daily_food.setdefault(d, {"cal": 0, "protein": 0, "carbs": 0, "fat": 0})
        daily_food[d]["cal"] += log.calories or 0
        daily_food[d]["protein"] += log.protein or 0
        daily_food[d]["carbs"] += log.carbs or 0
        daily_food[d]["fat"] += log.fat or 0

    # ---- WORKOUT ----
    workout_logs = WorkoutLog.query.filter(
        WorkoutLog.user_id == current_user.id,
        WorkoutLog.entry_date >= week_start
    ).all()

    daily_workout = {}
    for log in workout_logs:
        d = log.entry_date.strftime("%Y-%m-%d")
        daily_workout.setdefault(d, {"burn": 0, "duration": 0})
        daily_workout[d]["burn"] += log.est_calories_burn or 0
        daily_workout[d]["duration"] += log.duration_min or 0

    # ---- WEIGHT ----
    weight_logs = WeightLog.query.filter(
        WeightLog.user_id == current_user.id,
        WeightLog.log_date >= week_start
    ).all()

    weight_trend = [
        {"date": w.log_date.strftime("%Y-%m-%d"), "weight": w.weight_kg}
        for w in weight_logs
    ]

    return jsonify({
        "food": daily_food,
        "workout": daily_workout,
        "weight": weight_trend
    })

#csv export
@main_bp.route("/export/food.csv")
@login_required
def export_food_csv():
    foods = FoodLog.query.filter_by(user_id=current_user.id).order_by(FoodLog.entry_date.asc()).all()

    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(["Date", "Name", "Calories", "Carbs", "Protein", "Fat"])
    for f in foods:
        cw.writerow([f.entry_date, f.name, f.calories, f.carbs, f.protein, f.fat])

    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=food_log.csv"
    output.headers["Content-type"] = "text/csv"
    return output


@main_bp.route("/export/workout.csv")
@login_required
def export_workout_csv():
    workouts = WorkoutLog.query.filter_by(user_id=current_user.id).order_by(WorkoutLog.entry_date.asc()).all()

    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(["Date", "Type", "Duration", "Calories Burned"])
    for w in workouts:
        cw.writerow([w.entry_date, w.type, w.duration_min, w.est_calories_burn])

    output = make_response(si.getvalue())
    output.headers["Content-Disposition"] = "attachment; filename=workout_log.csv"
    output.headers["Content-type"] = "text/csv"
    return output


#weekly report pdf
@main_bp.route("/export/weekly.pdf")
@login_required
def export_weekly_pdf():
    today = date.today()
    start = today - timedelta(days=7)

    foods = FoodLog.query.filter(
        FoodLog.user_id == current_user.id,
        FoodLog.entry_date >= start
    ).all()

    workouts = WorkoutLog.query.filter(
        WorkoutLog.user_id == current_user.id,
        WorkoutLog.entry_date >= start
    ).all()

    weights = WeightLog.query.filter(
        WeightLog.user_id == current_user.id,
        WeightLog.log_date >= start
    ).all()

    total_cal = sum(f.calories for f in foods)
    total_burn = sum(w.est_calories_burn for w in workouts)

    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("<b>FitFusion – Weekly Summary</b>", styles["Title"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph(f"Date Range: {start} to {today}", styles["Normal"]))
    story.append(Paragraph(f"Total Calories Consumed: {total_cal}", styles["Normal"]))
    story.append(Paragraph(f"Total Calories Burned: {total_burn}", styles["Normal"]))
    story.append(Spacer(1, 12))

    story.append(Paragraph("<b>Weight Trend:</b>", styles["Heading2"]))
    for w in weights:
        story.append(Paragraph(f"{w.log_date}: {w.weight_kg} kg", styles["Normal"]))

    story.append(Spacer(1, 12))
    story.append(Paragraph("<b>Motivation:</b>", styles["Heading2"]))
    story.append(Paragraph("Small progress every day leads to big results.", styles["Normal"]))

    # Save PDF temporarily
    temp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    doc = SimpleDocTemplate(temp.name, pagesize=letter)
    doc.build(story)

    return send_file(temp.name, as_attachment=True, download_name="weekly_report.pdf")




def send_email(to, subject, body):
    SMTP_USER = "aftabahmed8328@gmail.com"      # same email you registered with
    SMTP_PASS = "tdrsttmyrmdicxgj"

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = to

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)

    print("✅ REAL EMAIL SENT TO:", to)



@main_bp.route("/reminder/water")
@login_required
def reminder_water():
    send_email(
        current_user.email,
        "💧 Hydration Reminder - FitFusion",
        "Drink at least 2–3 litres today.\n\n"
        "Hydration improves metabolism, energy levels, and workout recovery.\n\n"
        "💡 Tip: Keep a water bottle near you."
    )
    return jsonify({"status": "reminder sent"})

@main_bp.route("/reminder/daily")
@login_required
def reminder_daily():
    send_email(
        current_user.email,
        "🔥 Daily Fitness Reminder - FitFusion",
        "✅ Nutrition: Hit your protein & calorie goals\n"
        "✅ Workout: Even 20 minutes counts\n"
        "✅ Hydration: Stay consistent\n\n"
        "💬 Quote: Discipline beats motivation."
    )
    return jsonify({"status": "daily reminder sent"})


@main_bp.route("/reminder/meal")
@login_required
def reminder_meal():
    send_email(current_user.email, "Meal Reminder 🍱",
               "Don't skip meals today. Protein goal: hit it!")
    return jsonify({"ok": True})


#badges
@main_bp.route("/badges")
@login_required
def badges():
    """Show user's badges."""
    badges = get_user_badges(current_user)
    return render_template("badges.html", badges=badges)


# --------------------------
# small admin helper: seed food DB via admin route (optional)
# --------------------------
@main_bp.route("/admin/seed_food", methods=["POST"])
@login_required
def admin_seed_food():
    if not current_user.is_admin:
        return jsonify({"ok": False, "msg": "unauthorized"}), 403

    # Expect CSV upload / or call script separately. This route is kept minimal.
    return jsonify({"ok": True, "msg": "call fitapp.scripts.load_icmr.py from CLI for bulk import"}), 200
