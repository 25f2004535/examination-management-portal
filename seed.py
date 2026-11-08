from flask import Flask
from werkzeug.security import generate_password_hash
from extensions import db
from models import User

app = Flask(__name__)
app.config.from_object("config")
db.init_app(app)

with app.app_context():
    db.create_all()   # creates all tables from models.py

    # create the Admin only if it doesn't exist
    if not User.query.filter_by(role="admin").first():
        admin = User(
            name="Admin",
            email="admin@emp.com",
            password=generate_password_hash("admin123"),
            role="admin",
            status="approved",
        )
        db.session.add(admin)
        db.session.commit()

    print("Database created!")