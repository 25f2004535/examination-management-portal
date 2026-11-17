"""Small helpers shared by the route files."""
from datetime import date, datetime
from functools import wraps
from flask import redirect, url_for, flash
from flask_login import current_user


# Put @role_required("admin") above a route so only that role can open it
def role_required(role):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("auth_routes.login"))
            if current_user.role != role:
                flash("You are not allowed to open that page.", "danger")
                return redirect(url_for("auth_routes.dashboard"))
            return func(*args, **kwargs)
        return wrapper
    return decorator


# Turns a search text into a number for ID search. Accepts "7", "STU0007" or "CRS001".
def id_from_text(text, prefix):
    text = text.strip().upper()
    if text.isdigit():
        return int(text)
    if text.startswith(prefix) and text[len(prefix):].isdigit():
        return int(text[len(prefix):])
    return -1


# Turns "2026-11-08" (text from the form) into a date. Empty text gives None.
def to_date(text):
    if text:
        return datetime.strptime(text, "%Y-%m-%d").date()
    return None


# Turns "14:30" (text from the form) into a time
def to_time(text):
    return datetime.strptime(text, "%H:%M").time()


# Can examiners create slots for this exam right now?
def slot_creation_open(exam):
    today = date.today()
    if exam.status != "Slot Creation":
        return False
    if exam.slot_create_start and today < exam.slot_create_start:
        return False
    if exam.slot_create_end and today > exam.slot_create_end:
        return False
    return True


# Can students book slots for this exam right now?
def booking_open(exam):
    today = date.today()
    if exam.status != "Booking Open":
        return False
    if exam.booking_start and today < exam.booking_start:
        return False
    if exam.booking_end and today > exam.booking_end:
        return False
    return True
