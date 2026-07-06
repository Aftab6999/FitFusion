# fitapp/scripts/load_icmr.py
import csv
import os
from fitapp import db
from fitapp.models import FoodItem

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Correct path to your CSV inside the data folder
CSV_PATH = os.path.join(BASE_DIR, "..", "data", "food_icmr_full.csv")

def _to_float(value, fallback=0.0):
    try:
        if value is None:
            return fallback
        v = str(value).strip()
        if v == "":
            return fallback
        return float(v)
    except Exception:
        return fallback

def _to_int(value, fallback=100):
    try:
        if value is None:
            return fallback
        v = str(value).strip()
        if v == "":
            return fallback
        return int(float(v))
    except Exception:
        return fallback

def load_food_data():
    print("📥 Loading Indian Food Dataset...")

    if not os.path.exists(CSV_PATH):
        print("❌ CSV File NOT FOUND at:", CSV_PATH)
        return

    with open(CSV_PATH, "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        count = 0
        for row in reader:
            # safe reads with defaults
            name = (row.get("name") or "").strip()
            if not name:
                continue

            calories = _to_float(row.get("calories"), 0.0)
            carbs = _to_float(row.get("carbs"), 0.0)
            protein = _to_float(row.get("protein"), 0.0)
            fat = _to_float(row.get("fat"), 0.0)
            default_grams = _to_int(row.get("default_grams"), 100)
            aliases = row.get("aliases") or ""

            # if item already exists, skip or update — here we skip duplicates by name
            existing = FoodItem.query.filter(FoodItem.name.ilike(name)).first()
            if existing:
                # update numeric fields if missing (safe)
                existing.calories = calories or existing.calories
                existing.carbs = carbs or existing.carbs
                existing.protein = protein or existing.protein
                existing.fat = fat or existing.fat
                existing.default_grams = default_grams or existing.default_grams
            else:
                food = FoodItem(
                    name=name,
                    calories=calories,
                    carbs=carbs,
                    protein=protein,
                    fat=fat,
                    default_grams=default_grams,
                    aliases=aliases
                )
                db.session.add(food)

            count += 1

        db.session.commit()

    print(f"✅ Successfully Imported/Updated {count} Foods!")


if __name__ == "__main__":
    from fitapp import create_app
    app = create_app()
    with app.app_context():
        load_food_data()
