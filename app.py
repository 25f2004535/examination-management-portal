from flask import Flask, redirect, url_for
from flask_login import LoginManager, current_user
from werkzeug.security import generate_password_hash

from models import db, User
from routes.auth_routes import auth_routes
from routes.admin_routes import admin_routes
from routes.examiner_routes import examiner_routes
from routes.student_routes import student_routes

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///emp.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.secret_key = "emp-secret-key"
db.init_app(app)

app.register_blueprint(auth_routes)
app.register_blueprint(admin_routes)
app.register_blueprint(examiner_routes)
app.register_blueprint(student_routes)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "auth_routes.login"


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# The Admin is predefined (no registration). Created once if missing.
def create_admin():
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


@app.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("auth_routes.dashboard"))
    return redirect(url_for("auth_routes.login"))


# Tables and the Admin are created programmatically, nothing is done by hand
with app.app_context():
    db.create_all()
    create_admin()

if __name__ == "__main__":
    app.run(debug=True)
