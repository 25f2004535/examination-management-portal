"""Admin: courses, exams, rubrics, examiners, students, slots, bookings, search."""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from sqlalchemy import or_
from models import db, User, Course, Exam, Rubric, Slot, Booking, Score
from routes.helpers import role_required, to_date, id_from_text

admin_routes = Blueprint("admin_routes", __name__)


@admin_routes.route("/admin")
@role_required("admin")
def admin_dashboard():
    return render_template(
        "admin/dashboard.html",
        total_courses=Course.query.count(),
        total_exams=Exam.query.count(),
        total_examiners=User.query.filter_by(role="examiner").count(),
        total_students=User.query.filter_by(role="student").count(),
        total_slots=Slot.query.count(),
        total_bookings=Booking.query.count(),
    )


# ---------- Courses ----------
@admin_routes.route("/admin/courses")
@role_required("admin")
def admin_courses():
    courses = Course.query.all()
    return render_template("admin/courses.html", courses=courses)


@admin_routes.route("/admin/courses/add", methods=["GET", "POST"])
@role_required("admin")
def admin_course_add():
    if request.method == "POST":
        code = request.form["code"]
        if Course.query.filter_by(code=code).first():
            flash("A course with this code already exists.", "danger")
            return redirect(url_for("admin_routes.admin_course_add"))

        course = Course(
            code=code,
            name=request.form["name"],
            description=request.form["description"],
            status=request.form["status"],
        )
        db.session.add(course)
        db.session.commit()
        flash("Course added.", "success")
        return redirect(url_for("admin_routes.admin_courses"))

    return render_template("admin/course_form.html")


@admin_routes.route("/admin/courses/edit/<int:course_id>", methods=["GET", "POST"])
@role_required("admin")
def admin_course_edit(course_id):
    course = db.get_or_404(Course, course_id)

    if request.method == "POST":
        code = request.form["code"]
        other = Course.query.filter_by(code=code).first()
        if other and other.id != course.id:
            flash("Another course already uses this code.", "danger")
            return redirect(url_for("admin_routes.admin_course_edit", course_id=course.id))

        course.code = code
        course.name = request.form["name"]
        course.description = request.form["description"]
        course.status = request.form["status"]
        db.session.commit()
        flash("Course updated.", "success")
        return redirect(url_for("admin_routes.admin_courses"))

    return render_template("admin/course_form.html", course=course)


@admin_routes.route("/admin/courses/delete/<int:course_id>", methods=["POST"])
@role_required("admin")
def admin_course_delete(course_id):
    course = db.get_or_404(Course, course_id)

    # do not delete a course that still has exams
    if Exam.query.filter_by(course_id=course.id).first():
        flash("Cannot delete: this course has examinations. Delete them first.", "danger")
        return redirect(url_for("admin_routes.admin_courses"))

    db.session.delete(course)
    db.session.commit()
    flash("Course deleted.", "success")
    return redirect(url_for("admin_routes.admin_courses"))


# ---------- Exams ----------
# Copies the form values into an exam object (used by add and edit)
def fill_exam(exam):
    exam.course_id = int(request.form["course_id"])
    exam.name = request.form["name"]
    exam.exam_type = request.form["exam_type"]
    exam.duration = int(request.form["duration"])
    exam.max_marks = int(request.form["max_marks"])
    exam.slot_create_start = to_date(request.form["slot_create_start"])
    exam.slot_create_end = to_date(request.form["slot_create_end"])
    exam.booking_start = to_date(request.form["booking_start"])
    exam.booking_end = to_date(request.form["booking_end"])
    exam.status = request.form["status"]


# Checks that start dates are not after end dates
def exam_dates_ok(exam):
    if exam.slot_create_start and exam.slot_create_end and exam.slot_create_start > exam.slot_create_end:
        return False
    if exam.booking_start and exam.booking_end and exam.booking_start > exam.booking_end:
        return False
    return True


@admin_routes.route("/admin/exams")
@role_required("admin")
def admin_exams():
    exams = Exam.query.all()
    return render_template("admin/exams.html", exams=exams)


@admin_routes.route("/admin/exams/add", methods=["GET", "POST"])
@role_required("admin")
def admin_exam_add():
    courses = Course.query.all()
    if not courses:
        flash("Please add a course first.", "warning")
        return redirect(url_for("admin_routes.admin_courses"))

    if request.method == "POST":
        exam = Exam()
        fill_exam(exam)
        if not exam_dates_ok(exam):
            flash("Start date cannot be after end date.", "danger")
            return redirect(url_for("admin_routes.admin_exam_add"))
        db.session.add(exam)
        db.session.commit()
        flash("Exam added.", "success")
        return redirect(url_for("admin_routes.admin_exams"))

    return render_template("admin/exam_form.html", courses=courses)


@admin_routes.route("/admin/exams/edit/<int:exam_id>", methods=["GET", "POST"])
@role_required("admin")
def admin_exam_edit(exam_id):
    exam = db.get_or_404(Exam, exam_id)
    courses = Course.query.all()

    if request.method == "POST":
        fill_exam(exam)
        if not exam_dates_ok(exam):
            db.session.rollback()
            flash("Start date cannot be after end date.", "danger")
            return redirect(url_for("admin_routes.admin_exam_edit", exam_id=exam.id))
        db.session.commit()
        flash("Exam updated.", "success")
        return redirect(url_for("admin_routes.admin_exams"))

    return render_template("admin/exam_form.html", exam=exam, courses=courses)


@admin_routes.route("/admin/exams/delete/<int:exam_id>", methods=["POST"])
@role_required("admin")
def admin_exam_delete(exam_id):
    exam = db.get_or_404(Exam, exam_id)

    if Slot.query.filter_by(exam_id=exam.id).first():
        flash("Cannot delete: this exam already has slots.", "danger")
        return redirect(url_for("admin_routes.admin_exams"))

    Rubric.query.filter_by(exam_id=exam.id).delete()   # remove its rubrics first
    db.session.delete(exam)
    db.session.commit()
    flash("Exam deleted.", "success")
    return redirect(url_for("admin_routes.admin_exams"))


# ---------- Rubrics ----------
@admin_routes.route("/admin/rubrics/<int:exam_id>", methods=["GET", "POST"])
@role_required("admin")
def admin_rubrics(exam_id):
    exam = db.get_or_404(Exam, exam_id)

    if request.method == "POST":
        weightage = request.form["weightage"]
        rubric = Rubric(
            exam_id=exam.id,
            criterion=request.form["criterion"],
            max_marks=int(request.form["max_marks"]),
            weightage=int(weightage) if weightage else None,
            description=request.form["description"],
        )
        db.session.add(rubric)
        db.session.commit()
        flash("Rubric added.", "success")
        return redirect(url_for("admin_routes.admin_rubrics", exam_id=exam.id))

    rubrics = Rubric.query.filter_by(exam_id=exam.id).all()
    return render_template("admin/rubrics.html", exam=exam, rubrics=rubrics)


@admin_routes.route("/admin/rubrics/delete/<int:rubric_id>", methods=["POST"])
@role_required("admin")
def admin_rubric_delete(rubric_id):
    rubric = db.get_or_404(Rubric, rubric_id)
    exam_id = rubric.exam_id

    Score.query.filter_by(rubric_id=rubric.id).delete()   # remove marks given for it
    db.session.delete(rubric)
    db.session.commit()
    flash("Rubric deleted.", "success")
    return redirect(url_for("admin_routes.admin_rubrics", exam_id=exam_id))


# ---------- Examiners ----------
@admin_routes.route("/admin/examiners")
@role_required("admin")
def admin_examiners():
    examiners = User.query.filter_by(role="examiner").all()
    return render_template("admin/examiners.html", examiners=examiners)


@admin_routes.route("/admin/examiners/approve/<int:user_id>", methods=["POST"])
@role_required("admin")
def admin_examiner_approve(user_id):
    examiner = db.get_or_404(User, user_id)
    if examiner.role == "examiner":
        examiner.status = "approved"
        db.session.commit()
        flash("Examiner approved.", "success")
    return redirect(url_for("admin_routes.admin_examiners"))


@admin_routes.route("/admin/examiners/deactivate/<int:user_id>", methods=["POST"])
@role_required("admin")
def admin_examiner_deactivate(user_id):
    examiner = db.get_or_404(User, user_id)
    if examiner.role == "examiner":
        examiner.status = "deactivated"
        db.session.commit()
        flash("Examiner deactivated.", "warning")
    return redirect(url_for("admin_routes.admin_examiners"))


# ---------- Students ----------
@admin_routes.route("/admin/students")
@role_required("admin")
def admin_students():
    students = User.query.filter_by(role="student").all()
    return render_template("admin/students.html", students=students)


# ---------- Slots ----------
@admin_routes.route("/admin/slots")
@role_required("admin")
def admin_slots():
    slots = Slot.query.all()
    examiners = User.query.filter_by(role="examiner", status="approved").all()
    return render_template("admin/slots.html", slots=slots, examiners=examiners)


@admin_routes.route("/admin/slots/change_examiner/<int:slot_id>", methods=["POST"])
@role_required("admin")
def admin_change_examiner(slot_id):
    slot = db.get_or_404(Slot, slot_id)
    slot.examiner_id = int(request.form["examiner_id"])
    db.session.commit()
    flash("Examiner changed for this slot.", "success")
    return redirect(url_for("admin_routes.admin_slots"))


# ---------- Bookings ----------
@admin_routes.route("/admin/bookings")
@role_required("admin")
def admin_bookings():
    bookings = Booking.query.order_by(Booking.id.desc()).all()
    all_slots = Slot.query.all()
    return render_template("admin/bookings.html", bookings=bookings, all_slots=all_slots)


@admin_routes.route("/admin/bookings/reschedule/<int:booking_id>", methods=["POST"])
@role_required("admin")
def admin_reschedule(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    new_slot = db.get_or_404(Slot, int(request.form["slot_id"]))
    old_slot = booking.slot

    if new_slot.id == old_slot.id:
        flash("That is already the booked slot.", "info")
        return redirect(url_for("admin_routes.admin_bookings"))

    if new_slot.exam_id != old_slot.exam_id:
        flash("The new slot must be for the same exam.", "danger")
        return redirect(url_for("admin_routes.admin_bookings"))

    if new_slot.status != "Available" or new_slot.available_seats < 1:
        flash("The new slot is full or not available.", "danger")
        return redirect(url_for("admin_routes.admin_bookings"))

    # give the seat back in the old slot
    old_slot.available_seats += 1
    if old_slot.status == "Full":
        old_slot.status = "Available"

    # take a seat in the new slot
    new_slot.available_seats -= 1
    if new_slot.available_seats == 0:
        new_slot.status = "Full"

    booking.slot_id = new_slot.id
    db.session.commit()
    flash("Booking rescheduled.", "success")
    return redirect(url_for("admin_routes.admin_bookings"))


# ---------- Search ----------
@admin_routes.route("/admin/search")
@role_required("admin")
def admin_search():
    q = request.args.get("q", "").strip()
    students, examiners, courses, exams, bookings = [], [], [], [], []

    if q:
        like = "%" + q + "%"
        student_no = id_from_text(q, "STU")     # STU0007 or 7
        course_no = id_from_text(q, "CRS")      # CRS001 or 1
        plain_no = id_from_text(q, "")          # a plain number
        course_of_exam = course_no if q.upper().startswith("CRS") else -1   # CRS001 shows that course's exams

        students = User.query.filter(
            User.role == "student", or_(User.name.ilike(like), User.id == student_no)).all()
        examiners = User.query.filter(
            User.role == "examiner", or_(User.name.ilike(like), User.id == plain_no)).all()
        courses = Course.query.filter(
            or_(Course.name.ilike(like), Course.code.ilike(like), Course.id == course_no)).all()
        exams = Exam.query.filter(
            or_(Exam.name.ilike(like), Exam.id == plain_no, Exam.course_id == course_of_exam)).all()
        bookings = Booking.query.join(User, Booking.student_id == User.id).filter(
            or_(User.name.ilike(like), Booking.id == plain_no, User.id == student_no)).all()

    return render_template("admin/search.html", q=q, students=students, examiners=examiners,
                           courses=courses, exams=exams, bookings=bookings)
