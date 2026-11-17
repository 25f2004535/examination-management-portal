from . import db


class Course(db.Model):
    __tablename__ = "course"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)   # e.g. CS101 (typed by admin)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default="Active")            # Active / Inactive

    # Course ID shown on the site, e.g. CRS001 (built from the primary key)
    @property
    def course_id(self):
        return f"CRS{self.id:03d}"
