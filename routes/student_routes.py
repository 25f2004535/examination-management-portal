"""Student: browse exams, book / cancel slots, results and profile."""
from datetime import date
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user
from models import db, Exam, Slot, Booking
from routes.helpers import role_required, booking_open

student_routes = Blueprint("student_routes", __name__)


@student_routes.route("/student")
@role_required("student")
def student_dashboard():
    exams = Exam.query.filter_by(status="Booking Open").all()
    bookings = Booking.query.filter(
        Booking.student_id == current_user.id, Booking.status != "Cancelled"
    ).order_by(Booking.id.desc()).all()
    results_count = Booking.query.filter_by(student_id=current_user.id, published=True).count()

    return render_template("student/dashboard.html", exams=exams,
                           bookings=bookings, results_count=results_count)


@student_routes.route("/student/exams")
@role_required("student")
def student_exams():
    q = request.args.get("q", "").strip()
    exam_type = request.args.get("type", "")

    query = Exam.query.filter_by(status="Booking Open")
    if q:
        query = query.filter(Exam.name.ilike("%" + q + "%"))
    if exam_type:
        query = query.filter_by(exam_type=exam_type)

    return render_template("student/exams.html", exams=query.all(), q=q, exam_type=exam_type)


@student_routes.route("/student/slots/<int:exam_id>")
@role_required("student")
def student_slots(exam_id):
    exam = db.get_or_404(Exam, exam_id)
    slots = Slot.query.filter_by(exam_id=exam.id).filter(Slot.status != "Cancelled").all()
    return render_template("student/slots.html", exam=exam, slots=slots)


@student_routes.route("/student/book/<int:slot_id>", methods=["POST"])
@role_required("student")
def student_book(slot_id):
    slot = db.get_or_404(Slot, slot_id)
    exam = slot.exam

    # students can book only during the booking period
    if not booking_open(exam):
        flash("Booking is not open for this exam.", "danger")
        return redirect(url_for("student_routes.student_slots", exam_id=exam.id))

    # prevent overbooking
    if slot.status != "Available" or slot.available_seats < 1:
        flash("This slot is full.", "danger")
        return redirect(url_for("student_routes.student_slots", exam_id=exam.id))

    # prevent duplicate booking for the same exam
    already = Booking.query.join(Slot, Booking.slot_id == Slot.id).filter(
        Booking.student_id == current_user.id,
        Slot.exam_id == exam.id,
        Booking.status != "Cancelled",
    ).first()
    if already:
        flash("You have already booked a slot for this exam.", "danger")
        return redirect(url_for("student_routes.student_slots", exam_id=exam.id))

    booking = Booking(student_id=current_user.id, slot_id=slot.id,
                      booking_date=date.today(), status="Booked")
    db.session.add(booking)

    # reduce seats, and close the slot when it is full
    slot.available_seats -= 1
    if slot.available_seats == 0:
        slot.status = "Full"

    db.session.commit()
    flash("Slot booked successfully!", "success")
    return redirect(url_for("student_routes.student_bookings"))


@student_routes.route("/student/bookings")
@role_required("student")
def student_bookings():
    bookings = Booking.query.filter_by(student_id=current_user.id).order_by(Booking.id.desc()).all()
    return render_template("student/my_bookings.html", bookings=bookings)


@student_routes.route("/student/cancel/<int:booking_id>", methods=["POST"])
@role_required("student")
def student_cancel(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.student_id != current_user.id or booking.status != "Booked":
        flash("You cannot cancel this booking.", "danger")
        return redirect(url_for("student_routes.student_bookings"))

    # cancel only before the booking deadline
    exam = booking.slot.exam
    if exam.booking_end and date.today() > exam.booking_end:
        flash("The booking deadline is over. You cannot cancel now.", "danger")
        return redirect(url_for("student_routes.student_bookings"))

    booking.status = "Cancelled"

    # give the seat back
    slot = booking.slot
    slot.available_seats += 1
    if slot.status == "Full":
        slot.status = "Available"

    db.session.commit()
    flash("Booking cancelled.", "info")
    return redirect(url_for("student_routes.student_bookings"))


@student_routes.route("/student/results")
@role_required("student")
def student_results():
    bookings = Booking.query.filter_by(student_id=current_user.id, published=True).all()
    return render_template("student/results.html", bookings=bookings)


@student_routes.route("/student/profile", methods=["GET", "POST"])
@role_required("student")
def student_profile():
    if request.method == "POST":
        current_user.name = request.form["name"]
        current_user.phone = request.form["phone"]
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("student_routes.student_profile"))

    return render_template("student/profile.html")
