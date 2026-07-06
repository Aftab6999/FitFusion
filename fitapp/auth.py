from flask import Blueprint, render_template, request, redirect, url_for, flash
from fitapp import db, bcrypt
from fitapp.models import User, Profile
from flask_login import login_user, logout_user, login_required, current_user

auth_bp = Blueprint("auth", __name__)


# --------------------------
# REGISTER
# --------------------------
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        name = request.form.get("name")

        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("Email already registered.", "danger")
            return redirect(url_for("auth.register"))

        hashed_pw = bcrypt.generate_password_hash(password).decode("utf-8")

        user = User(email=email, password_hash=hashed_pw)
        db.session.add(user)
        db.session.commit()

        # Create default profile
        profile = Profile(user_id=user.id, name=name)
        db.session.add(profile)
        db.session.commit()

        flash("Account created! Please login.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


# --------------------------
# LOGIN
# --------------------------
@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        user = User.query.filter_by(email=email).first()
        if user and bcrypt.check_password_hash(user.password_hash, password):
            login_user(user)
            flash("Logged in successfully!", "success")
            return redirect(url_for("main.dashboard"))
        else:
            flash("Invalid email or password.", "danger")
            return redirect(url_for("auth.login"))

    return render_template("auth/login.html")


# --------------------------
# LOGOUT
# --------------------------
@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out successfully.", "info")
    return redirect(url_for("auth.login"))
