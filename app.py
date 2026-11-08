from datetime import date, datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import or_

from extensions import db
from models import User, Course, Exam, Rubric, Slot, Booking, Score

# ---------- App setup ----------
app = Flask(__name__)
app.config.from_object("config")
db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# =====================================================
#  SMALL HELPERS (used by many routes below)
# =====================================================

# Put @role_required("admin") above a route so only that role can open it
def role_required(role):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for("login"))
            if current_user.role != role:
                flash("You are not allowed to open that page.", "danger")
                return redirect(url_for("dashboard"))
            return func(*args, **kwargs)
        return wrapper
    return decorator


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


# =====================================================
#  HOME, REGISTER, LOGIN, LOGOUT
# =====================================================
@app.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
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
            return redirect(url_for("register"))

        if User.query.filter_by(email=email).first():
            flash("This email is already registered.", "danger")
            return redirect(url_for("register"))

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
            flash("Registered successfully! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        user = User.query.filter_by(email=email).first()

        if user is None or not check_password_hash(user.password, password):
            flash("Wrong email or password.", "danger")
            return redirect(url_for("login"))

        if user.status == "pending":
            flash("Your account is waiting for Admin approval.", "warning")
            return redirect(url_for("login"))

        if user.status == "deactivated":
            flash("Your account has been deactivated.", "danger")
            return redirect(url_for("login"))

        login_user(user)
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


# Sends each role to its own dashboard
@app.route("/dashboard")
@login_required
def dashboard():
    if current_user.role == "admin":
        return redirect(url_for("admin_dashboard"))
    elif current_user.role == "examiner":
        return redirect(url_for("examiner_dashboard"))
    else:
        return redirect(url_for("student_dashboard"))


# =====================================================
#  ADMIN ROUTES
# =====================================================
@app.route("/admin")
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
@app.route("/admin/courses")
@role_required("admin")
def admin_courses():
    courses = Course.query.all()
    return render_template("admin/courses.html", courses=courses)


@app.route("/admin/courses/add", methods=["GET", "POST"])
@role_required("admin")
def admin_course_add():
    if request.method == "POST":
        code = request.form["code"]
        if Course.query.filter_by(code=code).first():
            flash("A course with this code already exists.", "danger")
            return redirect(url_for("admin_course_add"))

        course = Course(
            code=code,
            name=request.form["name"],
            description=request.form["description"],
            status=request.form["status"],
        )
        db.session.add(course)
        db.session.commit()
        flash("Course added.", "success")
        return redirect(url_for("admin_courses"))

    return render_template("admin/course_form.html")


@app.route("/admin/courses/edit/<int:course_id>", methods=["GET", "POST"])
@role_required("admin")
def admin_course_edit(course_id):
    course = db.get_or_404(Course, course_id)

    if request.method == "POST":
        code = request.form["code"]
        other = Course.query.filter_by(code=code).first()
        if other and other.id != course.id:
            flash("Another course already uses this code.", "danger")
            return redirect(url_for("admin_course_edit", course_id=course.id))

        course.code = code
        course.name = request.form["name"]
        course.description = request.form["description"]
        course.status = request.form["status"]
        db.session.commit()
        flash("Course updated.", "success")
        return redirect(url_for("admin_courses"))

    return render_template("admin/course_form.html", course=course)


@app.route("/admin/courses/delete/<int:course_id>", methods=["POST"])
@role_required("admin")
def admin_course_delete(course_id):
    course = db.get_or_404(Course, course_id)

    # do not delete a course that still has exams
    if Exam.query.filter_by(course_id=course.id).first():
        flash("Cannot delete: this course has examinations. Delete them first.", "danger")
        return redirect(url_for("admin_courses"))

    db.session.delete(course)
    db.session.commit()
    flash("Course deleted.", "success")
    return redirect(url_for("admin_courses"))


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


@app.route("/admin/exams")
@role_required("admin")
def admin_exams():
    exams = Exam.query.all()
    return render_template("admin/exams.html", exams=exams)


@app.route("/admin/exams/add", methods=["GET", "POST"])
@role_required("admin")
def admin_exam_add():
    courses = Course.query.all()
    if not courses:
        flash("Please add a course first.", "warning")
        return redirect(url_for("admin_courses"))

    if request.method == "POST":
        exam = Exam()
        fill_exam(exam)
        if not exam_dates_ok(exam):
            flash("Start date cannot be after end date.", "danger")
            return redirect(url_for("admin_exam_add"))
        db.session.add(exam)
        db.session.commit()
        flash("Exam added.", "success")
        return redirect(url_for("admin_exams"))

    return render_template("admin/exam_form.html", courses=courses)


@app.route("/admin/exams/edit/<int:exam_id>", methods=["GET", "POST"])
@role_required("admin")
def admin_exam_edit(exam_id):
    exam = db.get_or_404(Exam, exam_id)
    courses = Course.query.all()

    if request.method == "POST":
        fill_exam(exam)
        if not exam_dates_ok(exam):
            db.session.rollback()
            flash("Start date cannot be after end date.", "danger")
            return redirect(url_for("admin_exam_edit", exam_id=exam.id))
        db.session.commit()
        flash("Exam updated.", "success")
        return redirect(url_for("admin_exams"))

    return render_template("admin/exam_form.html", exam=exam, courses=courses)


@app.route("/admin/exams/delete/<int:exam_id>", methods=["POST"])
@role_required("admin")
def admin_exam_delete(exam_id):
    exam = db.get_or_404(Exam, exam_id)

    if Slot.query.filter_by(exam_id=exam.id).first():
        flash("Cannot delete: this exam already has slots.", "danger")
        return redirect(url_for("admin_exams"))

    Rubric.query.filter_by(exam_id=exam.id).delete()   # remove its rubrics first
    db.session.delete(exam)
    db.session.commit()
    flash("Exam deleted.", "success")
    return redirect(url_for("admin_exams"))


# ---------- Rubrics ----------
@app.route("/admin/rubrics/<int:exam_id>", methods=["GET", "POST"])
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
        return redirect(url_for("admin_rubrics", exam_id=exam.id))

    rubrics = Rubric.query.filter_by(exam_id=exam.id).all()
    return render_template("admin/rubrics.html", exam=exam, rubrics=rubrics)


@app.route("/admin/rubrics/delete/<int:rubric_id>", methods=["POST"])
@role_required("admin")
def admin_rubric_delete(rubric_id):
    rubric = db.get_or_404(Rubric, rubric_id)
    exam_id = rubric.exam_id

    Score.query.filter_by(rubric_id=rubric.id).delete()   # remove marks given for it
    db.session.delete(rubric)
    db.session.commit()
    flash("Rubric deleted.", "success")
    return redirect(url_for("admin_rubrics", exam_id=exam_id))


# ---------- Examiners ----------
@app.route("/admin/examiners")
@role_required("admin")
def admin_examiners():
    examiners = User.query.filter_by(role="examiner").all()
    return render_template("admin/examiners.html", examiners=examiners)


@app.route("/admin/examiners/approve/<int:user_id>", methods=["POST"])
@role_required("admin")
def admin_examiner_approve(user_id):
    examiner = db.get_or_404(User, user_id)
    if examiner.role == "examiner":
        examiner.status = "approved"
        db.session.commit()
        flash("Examiner approved.", "success")
    return redirect(url_for("admin_examiners"))


@app.route("/admin/examiners/deactivate/<int:user_id>", methods=["POST"])
@role_required("admin")
def admin_examiner_deactivate(user_id):
    examiner = db.get_or_404(User, user_id)
    if examiner.role == "examiner":
        examiner.status = "deactivated"
        db.session.commit()
        flash("Examiner deactivated.", "warning")
    return redirect(url_for("admin_examiners"))


# ---------- Students ----------
@app.route("/admin/students")
@role_required("admin")
def admin_students():
    students = User.query.filter_by(role="student").all()
    return render_template("admin/students.html", students=students)


# ---------- Slots ----------
@app.route("/admin/slots")
@role_required("admin")
def admin_slots():
    slots = Slot.query.all()
    examiners = User.query.filter_by(role="examiner", status="approved").all()
    return render_template("admin/slots.html", slots=slots, examiners=examiners)


@app.route("/admin/slots/change_examiner/<int:slot_id>", methods=["POST"])
@role_required("admin")
def admin_change_examiner(slot_id):
    slot = db.get_or_404(Slot, slot_id)
    slot.examiner_id = int(request.form["examiner_id"])
    db.session.commit()
    flash("Examiner changed for this slot.", "success")
    return redirect(url_for("admin_slots"))


# ---------- Bookings ----------
@app.route("/admin/bookings")
@role_required("admin")
def admin_bookings():
    bookings = Booking.query.order_by(Booking.id.desc()).all()
    all_slots = Slot.query.all()
    return render_template("admin/bookings.html", bookings=bookings, all_slots=all_slots)


@app.route("/admin/bookings/reschedule/<int:booking_id>", methods=["POST"])
@role_required("admin")
def admin_reschedule(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    new_slot = db.get_or_404(Slot, int(request.form["slot_id"]))
    old_slot = booking.slot

    if new_slot.id == old_slot.id:
        flash("That is already the booked slot.", "info")
        return redirect(url_for("admin_bookings"))

    if new_slot.exam_id != old_slot.exam_id:
        flash("The new slot must be for the same exam.", "danger")
        return redirect(url_for("admin_bookings"))

    if new_slot.status != "Available" or new_slot.available_seats < 1:
        flash("The new slot is full or not available.", "danger")
        return redirect(url_for("admin_bookings"))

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
    return redirect(url_for("admin_bookings"))


# ---------- Search ----------
@app.route("/admin/search")
@role_required("admin")
def admin_search():
    q = request.args.get("q", "").strip()
    students, examiners, exams, bookings = [], [], [], []

    if q:
        q_id = int(q) if q.isdigit() else -1    # if the text is a number, also search by ID
        like = "%" + q + "%"

        students = User.query.filter(
            User.role == "student", or_(User.name.ilike(like), User.id == q_id)).all()
        examiners = User.query.filter(
            User.role == "examiner", or_(User.name.ilike(like), User.id == q_id)).all()
        exams = Exam.query.filter(
            or_(Exam.name.ilike(like), Exam.id == q_id)).all()
        bookings = Booking.query.join(User, Booking.student_id == User.id).filter(
            or_(User.name.ilike(like), Booking.id == q_id)).all()

    return render_template("admin/search.html", q=q, students=students,
                           examiners=examiners, exams=exams, bookings=bookings)


# =====================================================
#  EXAMINER ROUTES
# =====================================================
@app.route("/examiner")
@role_required("examiner")
def examiner_dashboard():
    exams = Exam.query.filter(Exam.status != "Draft").all()
    slots = Slot.query.filter_by(examiner_id=current_user.id).all()
    slot_ids = [s.id for s in slots]

    booked = Booking.query.filter(Booking.slot_id.in_(slot_ids), Booking.status != "Cancelled").all()
    pending = [b for b in booked if b.total_marks is None]

    return render_template("examiner/dashboard.html", exams=exams, slots=slots,
                           booked_count=len(booked), pending_count=len(pending))


@app.route("/examiner/slots")
@role_required("examiner")
def examiner_slots():
    slots = Slot.query.filter_by(examiner_id=current_user.id).all()
    return render_template("examiner/slots.html", slots=slots)


@app.route("/examiner/slots/add", methods=["GET", "POST"])
@role_required("examiner")
def examiner_slot_add():
    # only exams whose slot creation period is open are shown
    exams = [e for e in Exam.query.all() if slot_creation_open(e)]

    if request.method == "POST":
        exam = db.get_or_404(Exam, int(request.form["exam_id"]))

        if not slot_creation_open(exam):
            flash("Slot creation is not open for this exam.", "danger")
            return redirect(url_for("examiner_slot_add"))

        start = to_time(request.form["start_time"])
        end = to_time(request.form["end_time"])
        capacity = int(request.form["capacity"])

        if end <= start:
            flash("End time must be after start time.", "danger")
            return redirect(url_for("examiner_slot_add"))
        if capacity < 1:
            flash("Capacity must be at least 1.", "danger")
            return redirect(url_for("examiner_slot_add"))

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
        return redirect(url_for("examiner_slots"))

    if not exams:
        flash("No exam is open for slot creation right now.", "info")
    return render_template("examiner/slot_form.html", exams=exams)


# A slot can be edited or deleted only before booking starts
def slot_is_editable(slot):
    has_students = Booking.query.filter_by(slot_id=slot.id, status="Booked").first()
    return slot.exam.status == "Slot Creation" and not has_students


@app.route("/examiner/slots/edit/<int:slot_id>", methods=["GET", "POST"])
@role_required("examiner")
def examiner_slot_edit(slot_id):
    slot = db.get_or_404(Slot, slot_id)

    if slot.examiner_id != current_user.id:
        flash("This is not your slot.", "danger")
        return redirect(url_for("examiner_slots"))

    if not slot_is_editable(slot):
        flash("This slot cannot be changed now (booking has started).", "danger")
        return redirect(url_for("examiner_slots"))

    if request.method == "POST":
        start = to_time(request.form["start_time"])
        end = to_time(request.form["end_time"])
        capacity = int(request.form["capacity"])

        if end <= start or capacity < 1:
            flash("Check the times and the capacity.", "danger")
            return redirect(url_for("examiner_slot_edit", slot_id=slot.id))

        slot.date = to_date(request.form["date"])
        slot.start_time = start
        slot.end_time = end
        slot.capacity = capacity
        slot.available_seats = capacity     # nobody has booked yet
        db.session.commit()
        flash("Slot updated.", "success")
        return redirect(url_for("examiner_slots"))

    # on edit the exam cannot be changed, so show only this slot's exam
    return render_template("examiner/slot_form.html", slot=slot, exams=[slot.exam])


@app.route("/examiner/slots/delete/<int:slot_id>", methods=["POST"])
@role_required("examiner")
def examiner_slot_delete(slot_id):
    slot = db.get_or_404(Slot, slot_id)

    if slot.examiner_id != current_user.id:
        flash("This is not your slot.", "danger")
        return redirect(url_for("examiner_slots"))

    if not slot_is_editable(slot):
        flash("This slot cannot be deleted now (booking has started).", "danger")
        return redirect(url_for("examiner_slots"))

    Booking.query.filter_by(slot_id=slot.id).delete()   # only cancelled bookings can be left
    db.session.delete(slot)
    db.session.commit()
    flash("Slot deleted.", "success")
    return redirect(url_for("examiner_slots"))


@app.route("/examiner/students")
@role_required("examiner")
def examiner_students():
    slot_ids = [s.id for s in Slot.query.filter_by(examiner_id=current_user.id).all()]
    bookings = Booking.query.filter(Booking.slot_id.in_(slot_ids), Booking.status != "Cancelled").all()
    return render_template("examiner/booked_students.html", bookings=bookings)


@app.route("/examiner/evaluate/<int:booking_id>", methods=["GET", "POST"])
@role_required("examiner")
def examiner_evaluate(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    # an examiner can evaluate only students booked in HIS OWN slots
    if booking.slot.examiner_id != current_user.id:
        flash("You can evaluate only students booked in your own slots.", "danger")
        return redirect(url_for("examiner_students"))

    if booking.status == "Cancelled":
        flash("This booking was cancelled.", "danger")
        return redirect(url_for("examiner_students"))

    rubrics = Rubric.query.filter_by(exam_id=booking.slot.exam_id).all()

    if request.method == "POST":
        if not rubrics:
            flash("Admin has not created rubrics for this exam yet.", "danger")
            return redirect(url_for("examiner_students"))

        # first read and check all marks
        new_marks = {}
        total = 0
        for r in rubrics:
            marks = int(request.form["marks_" + str(r.id)])
            if marks < 0 or marks > r.max_marks:
                flash("Marks for '" + r.criterion + "' must be between 0 and " + str(r.max_marks), "danger")
                return redirect(url_for("examiner_evaluate", booking_id=booking.id))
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
        return redirect(url_for("examiner_students"))

    scores = {s.rubric_id: s.marks for s in Score.query.filter_by(booking_id=booking.id).all()}
    return render_template("examiner/evaluate.html", booking=booking, rubrics=rubrics, scores=scores)


# =====================================================
#  STUDENT ROUTES
# =====================================================
@app.route("/student")
@role_required("student")
def student_dashboard():
    exams = Exam.query.filter_by(status="Booking Open").all()
    bookings = Booking.query.filter(
        Booking.student_id == current_user.id, Booking.status != "Cancelled"
    ).order_by(Booking.id.desc()).all()
    results_count = Booking.query.filter_by(student_id=current_user.id, published=True).count()

    return render_template("student/dashboard.html", exams=exams,
                           bookings=bookings, results_count=results_count)


@app.route("/student/exams")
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


@app.route("/student/slots/<int:exam_id>")
@role_required("student")
def student_slots(exam_id):
    exam = db.get_or_404(Exam, exam_id)
    slots = Slot.query.filter_by(exam_id=exam.id).filter(Slot.status != "Cancelled").all()
    return render_template("student/slots.html", exam=exam, slots=slots)


@app.route("/student/book/<int:slot_id>", methods=["POST"])
@role_required("student")
def student_book(slot_id):
    slot = db.get_or_404(Slot, slot_id)
    exam = slot.exam

    # students can book only during the booking period
    if not booking_open(exam):
        flash("Booking is not open for this exam.", "danger")
        return redirect(url_for("student_slots", exam_id=exam.id))

    # prevent overbooking
    if slot.status != "Available" or slot.available_seats < 1:
        flash("This slot is full.", "danger")
        return redirect(url_for("student_slots", exam_id=exam.id))

    # prevent duplicate booking for the same exam
    already = Booking.query.join(Slot, Booking.slot_id == Slot.id).filter(
        Booking.student_id == current_user.id,
        Slot.exam_id == exam.id,
        Booking.status != "Cancelled",
    ).first()
    if already:
        flash("You have already booked a slot for this exam.", "danger")
        return redirect(url_for("student_slots", exam_id=exam.id))

    booking = Booking(student_id=current_user.id, slot_id=slot.id,
                      booking_date=date.today(), status="Booked")
    db.session.add(booking)

    # reduce seats, and close the slot when it is full
    slot.available_seats -= 1
    if slot.available_seats == 0:
        slot.status = "Full"

    db.session.commit()
    flash("Slot booked successfully!", "success")
    return redirect(url_for("student_bookings"))


@app.route("/student/bookings")
@role_required("student")
def student_bookings():
    bookings = Booking.query.filter_by(student_id=current_user.id).order_by(Booking.id.desc()).all()
    return render_template("student/my_bookings.html", bookings=bookings)


@app.route("/student/cancel/<int:booking_id>", methods=["POST"])
@role_required("student")
def student_cancel(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.student_id != current_user.id or booking.status != "Booked":
        flash("You cannot cancel this booking.", "danger")
        return redirect(url_for("student_bookings"))

    # cancel only before the booking deadline
    exam = booking.slot.exam
    if exam.booking_end and date.today() > exam.booking_end:
        flash("The booking deadline is over. You cannot cancel now.", "danger")
        return redirect(url_for("student_bookings"))

    booking.status = "Cancelled"

    # give the seat back
    slot = booking.slot
    slot.available_seats += 1
    if slot.status == "Full":
        slot.status = "Available"

    db.session.commit()
    flash("Booking cancelled.", "info")
    return redirect(url_for("student_bookings"))


@app.route("/student/results")
@role_required("student")
def student_results():
    bookings = Booking.query.filter_by(student_id=current_user.id, published=True).all()
    return render_template("student/results.html", bookings=bookings)


@app.route("/student/profile", methods=["GET", "POST"])
@role_required("student")
def student_profile():
    if request.method == "POST":
        current_user.name = request.form["name"]
        current_user.phone = request.form["phone"]
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("student_profile"))

    return render_template("student/profile.html")


# ---------- Run the app ----------
if __name__ == "__main__":
    app.run(debug=True)