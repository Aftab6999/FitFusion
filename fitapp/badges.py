# fitapp/badges.py
from datetime import datetime, timedelta
from sqlalchemy import func
from flask import current_app
from fitapp import db
from fitapp.models import Badge, FoodLog, WorkoutLog, WaterLog, WeightLog

# CENTRALIZED BADGE DEFINITIONS (key => human-readable)
BADGE_DEFS = {
    "first_food": {"title": "First Bite", "desc": "Logged your first meal! 🎉"},
    "first_workout": {"title": "First Sweat", "desc": "Logged your first workout! 💪"},
    "3_day_streak": {"title": "3-Day Streak", "desc": "Logged activity 3 days in a row 🔥"},
    "7_day_streak": {"title": "7-Day Streak", "desc": "Consistent for 7 days — keep it up! 🏅"},
    "hydration_7": {"title": "Hydration Hero", "desc": "Met water goal 7 days in a row 💧"},
    "weight_progress": {"title": "Weight Progress", "desc": "Notable change in weight — great progress 📉"},
    "protein_player": {"title": "Protein Player", "desc": "Protein target averaged this week 🥚"},
    # Add more keys as you like
}

def award_badge(user, badge_key):
    """Award a badge if the user doesn't already have it."""
    if not badge_key or badge_key not in BADGE_DEFS:
        return False

    # Already exists?
    exists = Badge.query.filter_by(user_id=user.id, badge_key=badge_key).first()
    if exists:
        return False

    b = Badge(user_id=user.id, badge_key=badge_key, awarded_at=datetime.utcnow())
    db.session.add(b)
    db.session.commit()
    current_app.logger.info(f"Awarded badge {badge_key} to user {user.id}")
    return True

def get_user_badges(user):
    """Return list of badge dicts for display."""
    rows = Badge.query.filter_by(user_id=user.id).order_by(Badge.awarded_at.desc()).all()
    out = []
    for r in rows:
        info = BADGE_DEFS.get(r.badge_key, {"title": r.badge_key, "desc": ""})
        out.append({
            "key": r.badge_key,
            "title": info.get("title"),
            "desc": info.get("desc"),
            "awarded_at": r.awarded_at.isoformat()
        })
    return out

# -----------------------
# Business rules: check conditions and award badges.
# Call check_and_award_all(user) after relevant events.
# -----------------------
def check_and_award_all(user):
    """Run all checks and award eligible badges (idempotent)."""
    try:
        check_first_food(user)
        check_first_workout(user)
        check_streaks(user)
        check_hydration(user)
        check_weight_progress(user)
        check_protein_week(user)
    except Exception as e:
        current_app.logger.exception("Badge check error: %s", e)

def check_first_food(user):
    c = FoodLog.query.filter_by(user_id=user.id).count()
    if c >= 1:
        award_badge(user, "first_food")

def check_first_workout(user):
    c = WorkoutLog.query.filter_by(user_id=user.id).count()
    if c >= 1:
        award_badge(user, "first_workout")

def check_streaks(user):
    """Check 3-day and 7-day consecutive activity streaks (food or workout)."""
    today = datetime.utcnow().date()
    def has_activity_on(day):
        d = day
        f = db.session.query(FoodLog).filter(FoodLog.user_id==user.id, FoodLog.entry_date==d).count()
        w = db.session.query(WorkoutLog).filter(WorkoutLog.user_id==user.id, WorkoutLog.entry_date==d).count()
        return (f + w) > 0

    # check 3-day consecutive including today
    streak = 0
    for i in range(0, 7):  # check up to 7 days back for streak detection
        d = today - timedelta(days=i)
        if has_activity_on(d):
            streak += 1
        else:
            break
    if streak >= 3:
        award_badge(user, "3_day_streak")
    if streak >= 7:
        award_badge(user, "7_day_streak")

def check_hydration(user):
    """If water target met for last 7 days (exists water log with ml >= profile target)."""
    # profile target may be None — be conservative
    # We'll treat 'met' as water log with ml >= 1500 (safe default) if profile not accessible.
    try:
        target = user.profile.water_target_ml or 1500
    except Exception:
        target = 1500

    today = datetime.utcnow().date()
    met_days = 0
    for i in range(0, 7):
        d = today - timedelta(days=i)
        s = db.session.query(func.sum(WaterLog.ml)).filter(WaterLog.user_id==user.id, WaterLog.entry_date==d).scalar() or 0
        if s >= target:
            met_days += 1
        else:
            break
    if met_days >= 7:
        award_badge(user, "hydration_7")

def check_weight_progress(user):
    """Simple heuristic: if earliest weight and latest weight exist and changed by >=1kg."""
    rows = WeightLog.query.filter_by(user_id=user.id).order_by(WeightLog.log_date.asc()).all()
    if len(rows) >= 2:
        start = rows[0].weight_kg or 0
        latest = rows[-1].weight_kg or 0
        if abs(latest - start) >= 1.0:
            award_badge(user, "weight_progress")

def check_protein_week(user):
    """If average protein over last 7 days > 50g (example threshold)."""
    today = datetime.utcnow().date()
    tot_protein = 0.0
    days = 7
    for i in range(days):
        d = today - timedelta(days=i)
        s = db.session.query(func.sum(FoodLog.protein)).filter(FoodLog.user_id==user.id, FoodLog.entry_date==d).scalar() or 0
        tot_protein += float(s)
    avg = tot_protein / days
    if avg >= 50.0:
        award_badge(user, "protein_player")
