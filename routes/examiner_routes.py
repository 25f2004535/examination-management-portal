"""Examiner: own slots, booked students and evaluation."""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user
from models import db, Exam, Rubric, Slot, Booking, Score
from routes.helpers import role_required, to_date, to_time, slot_creation_open

examiner_routes = Blueprint("examiner_routes", __name__)


@examiner_routes.route("/examiner")
@role_required("examiner")
def examiner_dashboard():
    exams = Exam.query.filter(Exam.status != "Draft").all()
    slots = Slot.query.filter_by(examiner_id=current_user.id).all()
    slot_ids = [s.id for s in slots]

    booked = Booking.query.filter(Booking.slot_id.in_(slot_ids), Booking.status != "Cancelled").all()
    pending = [b for b in booked if b.total_marks is None]

    return render_template("examiner/dashboard.html", exams=exams, slots=slots,
                           booked_count=len(booked), pending_count=len(pending))


@examiner_routes.route("/examiner/slots")
@role_required("examiner")
def examiner_slots():
    slots = Slot.query.filter_by(examiner_id=current_user.id).all()
    return render_template("examiner/slots.html", slots=slots)


@examiner_routes.route("/examiner/slots/add", methods=["GET", "POST"])
@role_required("examiner")
def examiner_slot_add():
    # only exams whose slot creation period is open are shown
    exams = [e for e in Exam.query.all() if slot_creation_open(e)]

    if request.method == "POST":
        exam = db.get_or_404(Exam, int(request.form["exam_id"]))

        if not slot_creation_open(exam):
            flash("Slot creation is not open for this exam.", "danger")
            return redirect(url_for("examiner_routes.examiner_slot_add"))

        start = to_time(request.form["start_time"])
        end = to_time(request.form["end_time"])
        capacity = int(request.form["capacity"])

        if end <= start:
            flash("End time must be after start time.", "danger")
            return redirect(url_for("examiner_routes.examiner_slot_add"))
        if capacity < 1:
            flash("Capacity must be at least 1.", "danger")
            return redirect(url_for("examiner_routes.examiner_slot_add"))

        slot = Slot(
            exam_id=exam.id,
            examiner_id=current_user.id,
            date=to_date(request.form["date"]),
            start_time=start,
            end_time=end,
            capacity=capacity,
            available_seats=capacity,
            status="Available",
        )
        db.session.add(slot)
        db.session.commit()
        flash("Slot created.", "success")
        return redirect(url_for("examiner_routes.examiner_slots"))

    if not exams:
        flash("No exam is open for slot creation right now.", "info")
    return render_template("examiner/slot_form.html", exams=exams)


# A slot can be edited or deleted only before booking starts
def slot_is_editable(slot):
    has_students = Booking.query.filter_by(slot_id=slot.id, status="Booked").first()
    return slot.exam.status == "Slot Creation" and not has_students


@examiner_routes.route("/examiner/slots/edit/<int:slot_id>", methods=["GET", "POST"])
@role_required("examiner")
def examiner_slot_edit(slot_id):
    slot = db.get_or_404(Slot, slot_id)

    if slot.examiner_id != current_user.id:
        flash("This is not your slot.", "danger")
        return redirect(url_for("examiner_routes.examiner_slots"))

    if not slot_is_editable(slot):
        flash("This slot cannot be changed now (booking has started).", "danger")
        return redirect(url_for("examiner_routes.examiner_slots"))

    if request.method == "POST":
        start = to_time(request.form["start_time"])
        end = to_time(request.form["end_time"])
        capacity = int(request.form["capacity"])

        if end <= start or capacity < 1:
            flash("Check the times and the capacity.", "danger")
            return redirect(url_for("examiner_routes.examiner_slot_edit", slot_id=slot.id))

        slot.date = to_date(request.form["date"])
        slot.start_time = start
        slot.end_time = end
        slot.capacity = capacity
        slot.available_seats = capacity     # nobody has booked yet
        db.session.commit()
        flash("Slot updated.", "success")
        return redirect(url_for("examiner_routes.examiner_slots"))

    # on edit the exam cannot be changed, so show only this slot's exam
    return render_template("examiner/slot_form.html", slot=slot, exams=[slot.exam])


@examiner_routes.route("/examiner/slots/delete/<int:slot_id>", methods=["POST"])
@role_required("examiner")
def examiner_slot_delete(slot_id):
    slot = db.get_or_404(Slot, slot_id)

    if slot.examiner_id != current_user.id:
        flash("This is not your slot.", "danger")
        return redirect(url_for("examiner_routes.examiner_slots"))

    if not slot_is_editable(slot):
        flash("This slot cannot be deleted now (booking has started).", "danger")
        return redirect(url_for("examiner_routes.examiner_slots"))

    Booking.query.filter_by(slot_id=slot.id).delete()   # only cancelled bookings can be left
    db.session.delete(slot)
    db.session.commit()
    flash("Slot deleted.", "success")
    return redirect(url_for("examiner_routes.examiner_slots"))


@examiner_routes.route("/examiner/students")
@role_required("examiner")
def examiner_students():
    slot_ids = [s.id for s in Slot.query.filter_by(examiner_id=current_user.id).all()]
    bookings = Booking.query.filter(Booking.slot_id.in_(slot_ids), Booking.status != "Cancelled").all()
    return render_template("examiner/booked_students.html", bookings=bookings)


@examiner_routes.route("/examiner/evaluate/<int:booking_id>", methods=["GET", "POST"])
@role_required("examiner")
def examiner_evaluate(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    # an examiner can evaluate only students booked in HIS OWN slots
    if booking.slot.examiner_id != current_user.id:
        flash("You can evaluate only students booked in your own slots.", "danger")
        return redirect(url_for("examiner_routes.examiner_students"))

    if booking.status == "Cancelled":
        flash("This booking was cancelled.", "danger")
        return redirect(url_for("examiner_routes.examiner_students"))

    rubrics = Rubric.query.filter_by(exam_id=booking.slot.exam_id).all()

    if request.method == "POST":
        if not rubrics:
            flash("Admin has not created rubrics for this exam yet.", "danger")
            return redirect(url_for("examiner_routes.examiner_students"))

        # first read and check all marks
        new_marks = {}
        total = 0
        for r in rubrics:
            marks = int(request.form["marks_" + str(r.id)])
            if marks < 0 or marks > r.max_marks:
                flash("Marks for '" + r.criterion + "' must be between 0 and " + str(r.max_marks), "danger")
                return redirect(url_for("examiner_routes.examiner_evaluate", booking_id=booking.id))
            new_marks[r.id] = marks
            total += marks

        # then save them
        for r in rubrics:
            score = Score.query.filter_by(booking_id=booking.id, rubric_id=r.id).first()
            if score is None:
                db.session.add(Score(booking_id=booking.id, rubric_id=r.id, marks=new_marks[r.id]))
            else:
                score.marks = new_marks[r.id]

        booking.total_marks = total
        booking.remarks = request.form["remarks"]
        booking.published = "published" in request.form    # checkbox
        booking.status = "Completed"
        db.session.commit()
        flash("Marks submitted. Total = " + str(total), "success")
        return redirect(url_for("examiner_routes.examiner_students"))

    scores = {s.rubric_id: s.marks for s in Score.query.filter_by(booking_id=booking.id).all()}
    return render_template("examiner/evaluate.html", booking=booking, rubrics=rubrics, scores=scores)
