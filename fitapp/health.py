# fitapp/health.py
from math import floor

def bmi(weight_kg, height_cm):
    try:
        h_m = height_cm / 100.0
        return round(weight_kg / (h_m * h_m), 2)
    except Exception:
        return None

def bmr_mifflin(weight_kg, height_cm, age, gender):
    # Mifflin-St Jeor
    try:
        if gender and gender.lower().startswith("f"):
            base = 10 * weight_kg + 6.25 * height_cm - 5 * age - 161
        else:
            base = 10 * weight_kg + 6.25 * height_cm - 5 * age + 5
        return int(base)
    except Exception:
        return None

def tdee_from_bmr(bmr, activity_level):
    # activity_level expected: sedentary, light, moderate, active
    mul = 1.2
    if activity_level == "light":
        mul = 1.375
    elif activity_level == "moderate":
        mul = 1.55
    elif activity_level == "active":
        mul = 1.725
    return int(bmr * mul)

def recommend_calories_and_macros(profile):
    """
    Input: profile object with weight_kg, age, height_cm, gender, activity_level, goal
    Output: dict {calorie_target, carbs_g, protein_g, fat_g}
    """
    w = profile.weight_kg or 0
    h = profile.height_cm or 0
    age = profile.age or 25
    gender = profile.gender or "male"
    goal = (profile.goal or "maintain").lower()
    activity = profile.activity_level or "moderate"

    bmr = bmr_mifflin(w, h, age, gender) or 1500
    tdee = tdee_from_bmr(bmr, activity)

    if goal == "cut":
        target = max(1200, tdee - 300)
    elif goal == "bulk":
        target = tdee + 300
    elif goal == "lean bulk":
        target = tdee + 200
    else:
        target = tdee

    # Macro split by goal (protein priority)
    # protein: 1.6-2.2 g/kg -> choose 1.8
    protein_g = max(60, round(1.8 * (w or 60)))
    # fat: 25% of calories
    fat_cal = 0.25 * target
    fat_g = round(fat_cal / 9)
    # carbs: remaining calories
    remaining = target - (protein_g * 4) - (fat_g * 9)
    carbs_g = max(0, round(remaining / 4))

    return {
        "bmr": bmr,
        "tdee": tdee,
        "calorie_target": int(target),
        "carbs_g": int(carbs_g),
        "protein_g": int(protein_g),
        "fat_g": int(fat_g)
    }

def wellness_score(profile, logs_summary):
    """
    Simple composite wellness score (0-100)
    inputs:
      - profile: Profile object
      - logs_summary: dict with keys: consistency_days, avg_sleep_hours (optional), water_percent (0-1)
    """
    score = 50
    # consistency bonus
    score += min(20, logs_summary.get("consistency_days", 0) * 1.5)
    # hydration
    score += min(15, logs_summary.get("water_percent", 0) * 15)
    # normalized BMI factor (ideal bmi ~ 20-24)
    if profile and profile.height_cm and profile.weight_kg:
        b = bmi(profile.weight_kg, profile.height_cm)
        if b:
            if 18.5 <= b <= 24.9:
                score += 10
            elif 17 <= b < 18.5 or 25 <= b < 27:
                score += 5
    return min(100, round(score, 1))
