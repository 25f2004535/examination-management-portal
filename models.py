from flask_login import UserMixin
from extensions import db


# One table for all three roles. The "role" column says who the user is.
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)       # admin / examiner / student
    status = db.Column(db.String(20), default="approved")  # examiner starts as "pending"
    phone = db.Column(db.String(20))
    department = db.Column(db.String(100))                 # used for examiners


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default="Active")    # Active / Inactive


class Exam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    exam_type = db.Column(db.String(30))                   # Viva / Practical / Project Demo / Assessment
    duration = db.Column(db.Integer)                       # in minutes
    max_marks = db.Column(db.Integer)
    slot_create_start = db.Column(db.Date)
    slot_create_end = db.Column(db.Date)
    booking_start = db.Column(db.Date)
    booking_end = db.Column(db.Date)
    status = db.Column(db.String(20), default="Draft")     # Draft / Slot Creation / Booking Open / Closed / Completed

    course = db.relationship("Course")


class Rubric(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exam.id"), nullable=False)
    criterion = db.Column(db.String(100), nullable=False)
    max_marks = db.Column(db.Integer, nullable=False)
    weightage = db.Column(db.Integer)
    description = db.Column(db.Text)


class Slot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey("exam.id"), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default="Available")  # Available / Full / Cancelled / Completed

    exam = db.relationship("Exam")
    examiner = db.relationship("User")


class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey("slot.id"), nullable=False)
    booking_date = db.Column(db.Date)
    status = db.Column(db.String(20), default="Booked")     # Booked / Cancelled / Completed

    # filled by the examiner after evaluation
    total_marks = db.Column(db.Integer)
    remarks = db.Column(db.Text)
    published = db.Column(db.Boolean, default=False)         # True when result is visible to student

    student = db.relationship("User")
    slot = db.relationship("Slot")


# Marks given to a student for each rubric criterion
class Score(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey("booking.id"), nullable=False)
    rubric_id = db.Column(db.Integer, db.ForeignKey("rubric.id"), nullable=False)
    marks = db.Column(db.Integer, nullable=False)

    rubric = db.relationship("Rubric")