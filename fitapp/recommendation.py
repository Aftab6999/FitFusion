# fitapp/recommendation.py
# Enhanced recommendation engine: dynamic workout generation for strength/cardio/yoga
# Upgraded: supports deterministic randomization via `seed` to enable "Refresh" cycling.
from typing import List, Dict, Optional
import random
import math

def _safe_lower(val, default=""):
    try:
        return (val or "").lower()
    except Exception:
        return default

# Keep older functions (compatibility)
def workout_suggestion(goal, level):
    goal = _safe_lower(goal, "maintain")
    level = _safe_lower(level, "beginner")
    if level == "beginner":
        if goal == "cut":
            return "10 min HIIT + 20 min walk + light full-body exercises"
        elif goal == "bulk":
            return "Full-body strength (3x/week) + progressive overload"
        else:
            return "Light strength + 20 min cardio"
    if level == "intermediate":
        if goal == "cut":
            return "HIIT (20 mins) + Push/Pull split + daily steps goal"
        elif goal == "bulk":
            return "Push-Pull-Legs (4-5 days) + heavy compounds"
        else:
            return "Moderate strength + cardio mix (3–4 days)"
    if level == "pro":
        if goal == "cut":
            return "RPE-based HIIT + high-intensity strength + supersets"
        elif goal == "bulk":
            return "Hypertrophy: 5-day split + progressive overload + calorie surplus"
        else:
            return "Strength/Hypertrophy hybrid + conditioning"
    return "Regular exercise recommended."

def meal_suggestion(goal, diet_type):
    goal = _safe_lower(goal, "maintain")
    diet_type = _safe_lower(diet_type, "veg")
    base = {
        "veg": "Paneer, dal, roti, vegetables, oats, curd, nuts",
        "vegan": "Tofu, legumes, seeds, sprouts, brown rice, almond milk",
        "non-veg": "Chicken breast, eggs, rice bowl, curd, fruits",
        "eggetarian": "Eggs, oats, rice, dal, salad, peanuts"
    }
    base_text = base.get(diet_type, base["veg"])
    if goal == "cut":
        return "Low-oil meals, high protein, avoid sugar. " + base_text
    if goal == "bulk":
        return "Add calorie-dense foods: rice, bananas, nuts, healthy fats. " + base_text
    if goal == "lean bulk":
        return "High protein, moderate carbs, low sugar. " + base_text
    return base_text

def macro_adjustment(macros, level):
    level = _safe_lower(level, "beginner")
    try:
        cal = int(macros.get("calorie_target", 0))
    except Exception:
        cal = 0
    if level == "beginner":
        cal_adj = 0
    elif level == "intermediate":
        cal_adj = 100
    elif level == "pro":
        cal_adj = 200
    else:
        cal_adj = 0
    macros["calorie_target"] = int(max(0, cal + cal_adj))
    return macros

def smart_rotation_suggestion(last_food):
    common_switch = {
        "chicken": ["fish", "egg", "paneer"],
        "paneer": ["tofu", "egg", "dal"],
        "fish": ["chicken", "egg"],
        "rice": ["roti", "dosa", "upma"],
        "roti": ["rice", "idli", "dosa"],
        "idli": ["dosa", "upma"],
    }
    for key in common_switch:
        if key in (last_food or ""):
            return common_switch[key]
    return ["Try a different protein today!", "Add more veggies", "Try whole grains"]

# -----------------------
# Detailed exercise database (gym + home)
# Keep lists lean but realistic — expand later if needed
# -----------------------

_EXERCISES = {
    "chest": {
        "gym": [
            {"name": "Barbell Bench Press", "type": "compound"},
            {"name": "Incline Dumbbell Press", "type": "compound"},
            {"name": "Cable Fly (Low to High)", "type": "isolation"},
            {"name": "Chest Dips", "type": "compound"}
        ],
        "home": [
            {"name": "Weighted Pushups", "type": "compound"},
            {"name": "Incline Pushups", "type": "compound"},
            {"name": "Decline Pushups (feet-elevated)", "type": "compound"},
            {"name": "Bench Dips", "type": "compound"}
        ]
    },
    "back": {
        "gym": [
            {"name": "Barbell Row", "type": "compound"},
            {"name": "Lat Pulldown", "type": "compound"},
            {"name": "Seated Cable Row", "type": "compound"},
            {"name": "Face Pulls", "type": "isolation"}
        ],
        "home": [
            {"name": "Pull-ups / Assisted Pull-ups", "type": "compound"},
            {"name": "Inverted Row", "type": "compound"},
            {"name": "Resistance Band Row", "type": "compound"},
            {"name": "Supermans", "type": "isolation"}
        ]
    },
    "legs": {
        "gym": [
            {"name": "Barbell Squat", "type": "compound"},
            {"name": "Romanian Deadlift", "type": "compound"},
            {"name": "Leg Press", "type": "compound"},
            {"name": "Leg Curl", "type": "isolation"}
        ],
        "home": [
            {"name": "Goblet Squat (db/kettlebell)", "type": "compound"},
            {"name": "Walking Lunges", "type": "compound"},
            {"name": "Single-leg RDL (bodyweight/db)", "type": "compound"},
            {"name": "Step-ups", "type": "compound"}
        ]
    },
    "shoulders": {
        "gym": [
            {"name": "Overhead Barbell Press", "type": "compound"},
            {"name": "Dumbbell Lateral Raise", "type": "isolation"},
            {"name": "Face Pulls", "type": "isolation"},
            {"name": "Rear Delt Fly", "type": "isolation"}
        ],
        "home": [
            {"name": "Pike Pushups", "type": "compound"},
            {"name": "Dumbbell Lateral Raise", "type": "isolation"},
            {"name": "Band Face Pulls", "type": "isolation"},
            {"name": "Handstand/Wall Walk (progression)", "type": "compound"}
        ]
    },
    "arms": {
        "gym": [
            {"name": "Barbell Curls", "type": "isolation"},
            {"name": "Triceps Rope Pushdown", "type": "isolation"},
            {"name": "Hammer Curls", "type": "isolation"},
            {"name": "Skull Crushers", "type": "isolation"}
        ],
        "home": [
            {"name": "Resistance Band Curls", "type": "isolation"},
            {"name": "Diamond Pushups (triceps)", "type": "isolation"},
            {"name": "Chair Dips", "type": "compound"},
            {"name": "Towel Rows", "type": "compound"}
        ]
    },
    "core": {
        "gym": [
            {"name": "Cable Pallof Press", "type": "anti-rotation"},
            {"name": "Hanging Leg Raise", "type": "compound"},
            {"name": "Plank", "type": "isometric"},
            {"name": "Russian Twist (weighted)", "type": "rotational"}
        ],
        "home": [
            {"name": "Plank Variations", "type": "isometric"},
            {"name": "Bird Dog", "type": "stability"},
            {"name": "Russian Twist (bodyweight)", "type": "rotational"},
            {"name": "Leg Raises", "type": "compound"}
        ]
    }
}

_YOGA_MODES = {
    "breathing": [
        {"name": "Anulom Vilom (alternate nostril breathing)"},
        {"name": "Bhramari (humming bee breath)"},
        {"name": "Kapalbhati (breath of fire)"}
    ],
    "mobility": [
        {"name": "Cat-Cow Flow"},
        {"name": "World's Greatest Stretch"},
        {"name": "Sun Salutations (Surya Namaskar) - gentle"}
    ],
    "flexibility": [
        {"name": "Seated Forward Fold"},
        {"name": "Pigeon Pose"},
        {"name": "Hamstring Stretch"}
    ]
}

_CARDIO_TEMPLATES = {
    "cut": [
        {"name": "Treadmill Intervals (HIIT)", "duration_min": 20},
        {"name": "Cycling Sprints", "duration_min": 20},
        {"name": "Rowing Intervals", "duration_min": 15}
    ],
    "bulk": [
        {"name": "Low-intensity steady state (LISS) - brisk walk", "duration_min": 30},
        {"name": "Rowing moderate pace", "duration_min": 20},
        {"name": "Elliptical easy pace", "duration_min": 20}
    ],
    "maintain": [
        {"name": "Mixed Intervals: jog + brisk walk", "duration_min": 25},
        {"name": "Outdoor cycling", "duration_min": 30},
        {"name": "Stair climb intervals", "duration_min": 20}
    ]
}

def _pick_exercises_for_group(group: str, mode: str, count: int = 4, rnd: Optional[random.Random]=None):
    group = (group or "full").lower()
    mode = (mode or "home").lower()
    rnd = rnd or random
    chosen = []
    if group in _EXERCISES:
        pool = list(_EXERCISES[group].get(mode, [])[:])  # copy
        # fallback to opposite mode if empty
        if not pool:
            pool = list(_EXERCISES[group].get("gym", []) + _EXERCISES[group].get("home", []))
        # If pool smaller than needed, allow repeats but prefer unique sampling
        if len(pool) >= count:
            # deterministic sampling using rnd
            chosen = rnd.sample(pool, count)
        else:
            # shuffle and take up to count (allow cycles)
            for i in range(count):
                if pool:
                    chosen.append(pool[(i) % len(pool)])
    else:
        # fallback: mix of major groups
        pool = []
        for g in ["chest", "back", "legs", "shoulders"]:
            pool.extend(_EXERCISES[g].get(mode, [])[:1])
        if len(pool) >= count:
            chosen = rnd.sample(pool, count)
        else:
            chosen = pool[:count]
    return chosen

def _jitter_weight_pct(base_pct: float, rnd: random.Random, variation: float = 0.12):
    # jitter base by +/- variation fraction, keep in 0..1
    jitter = (rnd.random() - 0.5) * 2 * variation
    val = base_pct + jitter
    return max(0.0, min(0.95, val))

def _pick_cardio_for_goal(goal: str, rnd: random.Random, count: int = 2):
    goal = _safe_lower(goal, "maintain")
    pool = list(_CARDIO_TEMPLATES.get(goal, _CARDIO_TEMPLATES["maintain"]))
    if len(pool) <= count:
        return pool[:count]
    return rnd.sample(pool, count)

def build_plan(goal="maintain", level="beginner", mode="home", wtype="strength", muscle_group=None, seed: Optional[int]=None):
    """
    Return plan dict:
    {
      goal, level, mode, type, estimated_minutes, exercises: [{name, sets, reps, notes, weight_pct}, ...]
    }
    seed (optional) makes outputs deterministic and enables "Refresh" cycling in client.
    """
    goal = _safe_lower(goal, "maintain")
    level = _safe_lower(level, "beginner")
    mode = _safe_lower(mode, "home")
    wtype = _safe_lower(wtype, "strength")
    mg = _safe_lower(muscle_group, "") if muscle_group else ""

    # deterministic random generator
    if seed is None:
        rnd = random.Random()
    else:
        rnd = random.Random(int(seed))

    # level multipliers
    lvl_map = {
        "beginner": {"sets": 3, "reps_strength": "8-12", "weight_pct": 0.40, "minutes": 30},
        "intermediate": {"sets": 4, "reps_strength": "8-12", "weight_pct": 0.60, "minutes": 40},
        "pro": {"sets": 5, "reps_strength": "6-8", "weight_pct": 0.75, "minutes": 55}
    }
    lm = lvl_map.get(level, lvl_map["beginner"])

    # small goal-based time adjustment
    goal_min_adjust = {"cut": -5, "bulk": +5, "maintain": 0}
    minutes_base = max(15, lm["minutes"] + goal_min_adjust.get(goal, 0))

    plan = {
        "goal": goal,
        "level": level,
        "mode": mode,
        "type": wtype,
        "estimated_minutes": minutes_base,
        "seed": seed,
        "exercises": []
    }

    if wtype == "strength":
        # muscle group preference — if none, use full-body sample from multiple groups
        group = mg if mg else "full"
        if group == "full":
            # mix from multiple groups to create a full-body plan
            pool_groups = ["chest", "back", "legs", "shoulders", "core"]
            # pick up to 5 groups deterministically
            chosen_groups = pool_groups[:]
            rnd.shuffle(chosen_groups)
            chosen_groups = chosen_groups[:5]
            exercises_raw = []
            for g in chosen_groups:
                exercises_raw.extend(_pick_exercises_for_group(g, mode, count=1, rnd=rnd))
        else:
            exercises_raw = _pick_exercises_for_group(group, mode, count=5, rnd=rnd)

        # Limit to 5 exercises, but ensure variety
        if len(exercises_raw) > 5:
            exercises_raw = exercises_raw[:5]

        for ex in exercises_raw:
            weight_pct = _jitter_weight_pct(lm["weight_pct"], rnd, variation=0.12)
            # slightly adjust reps by randomness for variety
            reps = lm["reps_strength"]
            # create a readable reps string if numeric given earlier
            plan["exercises"].append({
                "name": ex["name"],
                "sets": lm["sets"],
                "reps": reps,
                "weight_pct": round(weight_pct, 2),
                "notes": ex.get("type", "")
            })

        # adjust estimated minutes based on number of exercises
        plan["estimated_minutes"] = max(20, int(minutes_base * (len(plan["exercises"]) / 5.0)))

    elif wtype == "yoga":
        # muscle_group acts as yoga_mode (breathing/mobility/flexibility)
        yoga_mode = mg if mg in _YOGA_MODES else "mobility"
        yoga_pool = list(_YOGA_MODES.get(yoga_mode, _YOGA_MODES["mobility"]))
        # shuffle deterministically and pick up to 4
        rnd.shuffle(yoga_pool)
        chosen = yoga_pool[:min(4, len(yoga_pool))]
        for y in chosen:
            plan["exercises"].append({
                "name": y["name"],
                "sets": 1,
                "reps": 1,
                "weight_pct": None,
                "notes": f"Yoga - {yoga_mode}"
            })
        plan["estimated_minutes"] = 15 if level == "beginner" else 25

    elif wtype in ("cardio", "hiit"):
        # cardio tailored by goal and randomized order
        cardio_list = _pick_cardio_for_goal(goal, rnd, count=3)
        # sample 2 entries deterministically
        chosen = cardio_list[:2] if len(cardio_list) >= 2 else cardio_list
        for c in chosen:
            plan["exercises"].append({
                "name": c["name"],
                "sets": 1,
                "reps": 1,
                "weight_pct": None,
                "notes": f"Cardio - suggested duration {c['duration_min']} min"
            })
        plan["estimated_minutes"] = sum(c["duration_min"] for c in chosen)

    else:
        # fallback: a quick mixed routine
        pool_guess = []
        for g in ["chest", "back", "legs", "core"]:
            pool_guess.extend(_EXERCISES[g].get(mode, [])[:1])
        rnd.shuffle(pool_guess)
        chosen = pool_guess[:4]
        for ex in chosen:
            plan["exercises"].append({
                "name": ex["name"],
                "sets": lm["sets"],
                "reps": lm["reps_strength"],
                "weight_pct": lm["weight_pct"],
                "notes": "General"
            })
        plan["estimated_minutes"] = minutes_base

    # Small variation based on goal: e.g., if 'bulk' encourage compound ordering first
    if goal == "bulk" and plan["exercises"]:
        # move compound (if labeled) earlier
        comps = [e for e in plan["exercises"] if "compound" in (e.get("notes") or "").lower()]
        non_comps = [e for e in plan["exercises"] if e not in comps]
        plan["exercises"] = comps + non_comps

    return plan
