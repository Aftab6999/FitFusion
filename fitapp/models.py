# fitapp/models.py
from datetime import datetime, date
from fitapp import db, login_manager
from flask_login import UserMixin

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class User(db.Model, UserMixin):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    profile = db.relationship("Profile", backref="user", uselist=False)
    food_logs = db.relationship("FoodLog", backref="user", lazy="dynamic")
    workout_logs = db.relationship("WorkoutLog", backref="user", lazy="dynamic")
    weight_logs = db.relationship("WeightLog", backref="user", lazy="dynamic")
    water_logs = db.relationship("WaterLog", backref="user", lazy="dynamic")
    badges = db.relationship("Badge", backref="user", lazy="dynamic")


class Profile(db.Model):
    __tablename__ = "profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)

    name = db.Column(db.String(120))
    age = db.Column(db.Integer)
    gender = db.Column(db.String(20))
    height_cm = db.Column(db.Float)
    weight_kg = db.Column(db.Float)
    goal = db.Column(db.String(20))        # cut | bulk | maintain | lean bulk
    activity_level = db.Column(db.String(20))  # sedentary, light, moderate, active
    diet_type = db.Column(db.String(50))  # veg, vegan, non-veg, eggetarian
    allergies = db.Column(db.String(250))
    lifestyle = db.Column(db.String(50))  # student | employee | athlete
    routine = db.Column(db.String(250))
    water_target_ml = db.Column(db.Integer, default=2000)
    wellness_score = db.Column(db.Float, default=0.0)

    # NEW FIELD
    training_level = db.Column(db.String(20))  # beginner, intermediate, pro



class FoodDatabase(db.Model):
    __tablename__ = "food_database"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    calories = db.Column(db.Float, nullable=False)
    carbs = db.Column(db.Float, default=0)
    protein = db.Column(db.Float, default=0)
    fat = db.Column(db.Float, default=0)
    source = db.Column(db.String(100), default="icmr-sample")


class MealPlan(db.Model):
    __tablename__ = "meal_plans"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    diet_type = db.Column(db.String(50))  # veg/vegan/non-veg/eggetarian
    budget_per_day = db.Column(db.Integer)  # in INR
    description = db.Column(db.Text)

class FoodItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    aliases = db.Column(db.String(300))
    calories = db.Column(db.Float)
    protein = db.Column(db.Float)
    carbs = db.Column(db.Float)
    fat = db.Column(db.Float)
    default_grams = db.Column(db.Float)
    category = db.Column(db.String(100))



class FoodLog(db.Model):
    __tablename__ = "food_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    calories = db.Column(db.Float, nullable=False)
    carbs = db.Column(db.Float, default=0)
    protein = db.Column(db.Float, default=0)
    fat = db.Column(db.Float, default=0)
    entry_date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class WorkoutLog(db.Model):
    __tablename__ = "workout_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    type = db.Column(db.String(50))  # strength | cardio | yoga | hiit
    duration_min = db.Column(db.Integer)
    est_calories_burn = db.Column(db.Float)
    equipment = db.Column(db.String(100))  # e.g. "dumbbells, none"
    entry_date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class WeightLog(db.Model):
    __tablename__ = "weight_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    weight_kg = db.Column(db.Float, nullable=False)
    log_date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class WaterLog(db.Model):
    __tablename__ = "water_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    ml = db.Column(db.Integer, nullable=False)
    entry_date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class MoodLog(db.Model):
    __tablename__ = "mood_logs"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    mood = db.Column(db.String(50))  # happy, neutral, sad, stressed
    note = db.Column(db.String(250))
    entry_date = db.Column(db.Date, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Badge(db.Model):
    __tablename__ = "badges"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    badge_key = db.Column(db.String(100))
    awarded_at = db.Column(db.DateTime, default=datetime.utcnow)
