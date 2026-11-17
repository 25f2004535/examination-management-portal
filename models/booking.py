from . import db


class Booking(db.Model):
    __tablename__ = "booking"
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
