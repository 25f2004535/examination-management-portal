from flask_login import UserMixin
from . import db


# One table for all three roles. The "role" column says who the user is.
class User(db.Model, UserMixin):
    __tablename__ = "user"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)          # admin / examiner / student
    status = db.Column(db.String(20), default="approved")    # examiner starts as "pending"
    phone = db.Column(db.String(20))
    department = db.Column(db.String(100))                   # used for examiners

    # Student ID shown on the site, e.g. STU0007 (built from the primary key,
    # so it is always unique and never needs to be stored separately)
    @property
    def student_id(self):
        if self.role == "student":
            return f"STU{self.id:04d}"
        return None
