from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy()

from .user import User
from .course import Course
from .exam import Exam
from .rubric import Rubric
from .slot import Slot
from .booking import Booking
from .score import Score
