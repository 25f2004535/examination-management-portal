"""Register, login, logout and the role based dashboard redirect."""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User

auth_routes = Blueprint("auth_routes", __name__)


@auth_routes.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]
        role = request.form["role"]
        phone = request.form.get("phone")
        department = request.form.get("department")

        if role not in ["student", "examiner"]:
            flash("Invalid role.", "danger")
            return redirect(url_for("auth_routes.register"))

        if User.query.filter_by(email=email).first():
            flash("This email is already registered.", "danger")
            return redirect(url_for("auth_routes.register"))

        # examiner must wait for admin approval, student is approved directly
        if role == "examiner":
            status = "pending"
        else:
            status = "approved"

        user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role=role,
            status=status,
            phone=phone,
            department=department,
        )
        db.session.add(user)
        db.session.commit()

        if role == "examiner":
            flash("Registered! Please wait for Admin approval before logging in.", "info")
        else:
            flash("Registered successfully! Your Student ID is " + user.student_id + ". Please log in.", "success")
        return redirect(url_for("auth_routes.login"))

    return render_template("register.html")


@auth_routes.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()

        if user is None or not check_password_hash(user.password, password):
            flash("Wrong email or password.", "danger")
            return redirect(url_for("auth_routes.login"))

        if user.status == "pending":
            flash("Your account is waiting for Admin approval.", "warning")
            return redirect(url_for("auth_routes.login"))

        if user.status == "deactivated":
            flash("Your account has been deactivated.", "danger")
            return redirect(url_for("auth_routes.login"))

        login_user(user)
        return redirect(url_for("auth_routes.dashboard"))

    return render_template("login.html")


@auth_routes.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth_routes.login"))


# Sends each role to its own dashboard
@auth_routes.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "admin":
        return redirect(url_for("admin_routes.admin_dashboard"))
    elif current_user.role == "examiner":
        return redirect(url_for("examiner_routes.examiner_dashboard"))
    else:
        return redirect(url_for("student_routes.student_dashboard"))
