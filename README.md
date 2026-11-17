# examination-management-portal
this is mad-1 project that will submitted till 17th oct.

# Examination Management Portal (EMP)

A multi-user web app (Admin, Examiner, Student) to manage courses, examinations,
rubrics, exam slots, slot bookings and results. MAD-1 project.

## Tech stack
- Flask (back-end) with Flask-Login for sessions and roles
- Jinja2, HTML, CSS and Bootstrap 5 (front-end, no JavaScript for core features)
- SQLite (database, created automatically on first run)

## Project structure
```
app.py              app setup, blueprints, creates tables and the Admin
models/             one file per database table (User, Course, Exam, Rubric, Slot, Booking, Score)
routes/             auth_routes, admin_routes, examiner_routes, student_routes, helpers
templates/          Jinja2 templates (admin/, examiner/, student/ and base.html)
static/             style.css and images
requirements.txt    pinned packages
```

## How to run
```
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python3 app.py
```
Open http://127.0.0.1:5000

## Default Admin login
- Email: `admin@emp.com`
- Password: `admin123`

The Admin is predefined (no registration). Students register and can log in directly.
Examiners register and must be approved by the Admin before they can log in.

## IDs shown on the site
- **Student ID**: `STU0001`, `STU0002`, ... generated automatically for every student.
  Shown on the student dashboard, profile, admin student list, bookings and examiner screens.
- **Course ID**: `CRS001`, `CRS002`, ... generated automatically for every course.
  Shown in the course list, exam list, exam form, bookings and student pages.
- The Admin search accepts names, `STU0001`, `CRS001` or plain numbers.

## Features
- Admin: courses, exams, rubrics, approve or deactivate examiners, view students, change a slot's examiner, reschedule bookings, search
- Examiner: create, edit and delete own slots (during the slot creation period), see booked students, evaluate by rubric and publish results
- Student: browse and search exams, book a slot during the booking period (no overbooking, no duplicate booking), cancel before the deadline, view results, edit profile

## Milestones (17 Sep 2026 to 17 Nov 2026)

| Date | Milestone | Status |
|---|---|---|
| 17 Sep | Project start: read the problem statement, study the wireframe, plan roles and features | Done |
| 17 Sep - 27 Sep | Database design: ER diagram and all tables (User, Course, Exam, Rubric, Slot, Booking, Score) | Done |
| 27 Sep | **Database completed** | Done |
| 28 Sep - 1 Nov | Front end: all Jinja2 + Bootstrap pages for Admin, Examiner and Student | Done |
| 1 Nov | **Front end completed** | Done |
| 2 Nov - 5 Nov | Back end: Flask routes, login and roles, slot booking rules, evaluation | Done |
| 5 Nov | **Back end completed** | Done |
| 6 Nov - 17 Nov | Testing, bug fixing, project report, presentation video and final submission | Done |

### Summary
- **27 Sep**: the complete database was finished (7 tables with their relations).
- **1 Nov**: the complete front end was finished (all pages for the three roles).
- **5 Nov**: the complete back end was finished (authentication, Admin, Examiner and Student functions, booking rules).
- **17 Nov**: final testing and submission.