from . import db


class Exam(db.Model):
    __tablename__ = "exam"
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
