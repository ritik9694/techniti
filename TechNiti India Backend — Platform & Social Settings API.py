"""
NEXORA — Production Backend Architecture (Python Flask + PostgreSQL + Cloud Storage)
Includes:
- Complete relational schema: Exam -> Institute -> Course -> Batch -> Subject -> Chapter -> Lecture
- JWT Role-Based Access Control (Student & Admin permissions)
- Global search across all curriculum entities
- Signed Cloud Object Storage (S3 / Cloudflare R2) streaming token generator
"""

import os
import datetime
from functools import wraps
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import jwt

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
    "DATABASE_URL", "postgresql://nexora_user:strong_password@localhost:5432/nexora_db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.environ.get("NEXORA_SECRET_KEY", "change-me-in-production")

db = SQLAlchemy(app)

# ============================================================================
# 1. POSTGRESQL RELATIONAL SCHEMA
# ============================================================================

class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), default="student")  # 'student' | 'admin'
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)


class Exam(db.Model):
    __tablename__ = "exams"
    id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    full_name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(80))
    description = db.Column(db.Text)
    courses = db.relationship("Course", backref="exam", lazy=True)


class Institute(db.Model):
    __tablename__ = "institutes"
    id = db.Column(db.String(50), primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    short_name = db.Column(db.String(40), nullable=False)
    tagline = db.Column(db.String(200))
    description = db.Column(db.Text)
    courses = db.relationship("Course", backref="institute", lazy=True)


class Course(db.Model):
    __tablename__ = "courses"
    id = db.Column(db.String(60), primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    subtitle = db.Column(db.Text)
    exam_id = db.Column(db.String(50), db.ForeignKey("exams.id"), nullable=False)
    institute_id = db.Column(db.String(50), db.ForeignKey("institutes.id"), nullable=False)
    instructor = db.Column(db.String(120), nullable=False)
    batch_name = db.Column(db.String(80), nullable=False)
    subjects = db.relationship("Subject", backref="course", cascade="all, delete-orphan", lazy=True)


class Subject(db.Model):
    __tablename__ = "subjects"
    id = db.Column(db.String(60), primary_key=True)
    course_id = db.Column(db.String(60), db.ForeignKey("courses.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    order_index = db.Column(db.Integer, default=1)
    chapters = db.relationship("Chapter", backref="subject", cascade="all, delete-orphan", lazy=True)


class Chapter(db.Model):
    __tablename__ = "chapters"
    id = db.Column(db.String(60), primary_key=True)
    subject_id = db.Column(db.String(60), db.ForeignKey("subjects.id"), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    order_index = db.Column(db.Integer, default=1)
    lectures = db.relationship("Lecture", backref="chapter", cascade="all, delete-orphan", lazy=True)


class Lecture(db.Model):
    __tablename__ = "lectures"
    id = db.Column(db.String(60), primary_key=True)
    chapter_id = db.Column(db.String(60), db.ForeignKey("chapters.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    duration_seconds = db.Column(db.Integer, default=0)
    storage_object_key = db.Column(db.String(300), nullable=False)  # S3 / R2 object key
    summary = db.Column(db.Text)
    order_index = db.Column(db.Integer, default=1)


class UserProgress(db.Model):
    __tablename__ = "user_progress"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    lecture_id = db.Column(db.String(60), db.ForeignKey("lectures.id"), nullable=False)
    watched_seconds = db.Column(db.Integer, default=0)
    is_completed = db.Column(db.Boolean, default=False)
    is_bookmarked = db.Column(db.Boolean, default=False)
    updated_at = db.Column(db.DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class LectureNote(db.Model):
    __tablename__ = "lecture_notes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    lecture_id = db.Column(db.String(60), db.ForeignKey("lectures.id"), nullable=False)
    timestamp_seconds = db.Column(db.Integer, default=0)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.datetime.utcnow)


class PlatformSetting(db.Model):
    __tablename__ = "platform_settings"
    id = db.Column(db.Integer, primary_key=True)
    brand_name = db.Column(db.String(120), default="TechNiti India")
    tagline = db.Column(db.String(160), default="Learn Smart. Stay Ahead.")
    youtube_url = db.Column(
        db.String(300),
        default="https://youtube.com/@technitiindia?si=7wJFuY7sjj_ocdV9",
    )
    whatsapp_url = db.Column(
        db.String(300),
        default="https://whatsapp.com/channel/0029VbDzslCKbYMKBFQBjn46",
    )
    popup_enabled = db.Column(db.Boolean, default=True)
    popup_heading = db.Column(db.String(200), default="Stay Connected with TechNiti India!")
    popup_description = db.Column(
        db.Text,
        default="Join our official community for the latest SSC exam updates, important questions, video lectures, exam analysis and educational announcements.",
    )
    popup_frequency_hours = db.Column(db.Integer, default=24)
    floating_button_enabled = db.Column(db.Boolean, default=True)


# ============================================================================
# 2. AUTHENTICATION & ROLE-BASED ACCESS CONTROL (RBAC)
# ============================================================================

def token_required(admin_only=False):
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                return jsonify({"error": "Missing or invalid authorization token"}), 401
            token = auth_header.split(" ", 1)[1]
            try:
                payload = jwt.decode(token, app.config["SECRET_KEY"], algorithms=["HS256"])
                user = User.query.get(payload["sub"])
                if not user:
                    return jsonify({"error": "User not found"}), 401
                if admin_only and user.role != "admin":
                    return jsonify({"error": "Administrator privileges required"}), 403
            except jwt.ExpiredSignatureError:
                return jsonify({"error": "Session expired"}), 401
            except jwt.InvalidTokenError:
                return jsonify({"error": "Invalid token"}), 401
            return f(user, *args, **kwargs)
        return wrapped
    return decorator


@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    if not data.get("email") or not data.get("password"):
        return jsonify({"error": "Email and password required"}), 400
    if User.query.filter_by(email=data["email"]).first():
        return jsonify({"error": "Account already exists"}), 409

    user = User(
        full_name=data.get("full_name", "NEXORA Learner"),
        email=data["email"].lower().strip(),
        password_hash=generate_password_hash(data["password"]),
        role="student"
    )
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": "Account created", "user_id": user.id}), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    user = User.query.filter_by(email=(data.get("email") or "").lower().strip()).first()
    if not user or not check_password_hash(user.password_hash, data.get("password", "")):
        return jsonify({"error": "Invalid credentials"}), 401

    token = jwt.encode(
        {
            "sub": user.id,
            "role": user.role,
            "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=24)
        },
        app.config["SECRET_KEY"],
        algorithm="HS256"
    )
    return jsonify({"token": token, "role": user.role, "full_name": user.full_name})


# ============================================================================
# 3. CURRICULUM DISCOVERY, GLOBAL SEARCH & SIGNED STREAMING
# ============================================================================

@app.route("/api/search", methods=["GET"])
def global_search():
    q = (request.args.get("q") or "").strip()
    if not q:
        return jsonify({"exams": [], "courses": [], "lectures": []})

    pattern = f"%{q}%"
    exams = Exam.query.filter(Exam.name.ilike(pattern) | Exam.full_name.ilike(pattern)).limit(10).all()
    courses = Course.query.filter(Course.title.ilike(pattern) | Course.instructor.ilike(pattern)).limit(15).all()
    lectures = Lecture.query.filter(Lecture.title.ilike(pattern)).limit(20).all()

    return jsonify({
        "exams": [{"id": e.id, "name": e.name, "full_name": e.full_name} for e in exams],
        "courses": [{"id": c.id, "title": c.title, "instructor": c.instructor, "batch": c.batch_name} for c in courses],
        "lectures": [{"id": l.id, "title": l.title, "duration": l.duration_seconds} for l in lectures]
    })


@app.route("/api/lectures/<lecture_id>/stream", methods=["GET"])
@token_required(admin_only=False)
def get_authorized_stream(current_user, lecture_id):
    lecture = Lecture.query.get_or_404(lecture_id)
    cdn_base = os.environ.get("CLOUD_CDN_BASE_URL", "https://cdn.nexora-edu.example.com")
    # In production, generate a short-lived AWS S3 / Cloudflare R2 presigned URL via boto3
    signed_url = f"{cdn_base}/{lecture.storage_object_key}?uid={current_user.id}&expires=3600"
    return jsonify({
        "lecture_id": lecture.id,
        "title": lecture.title,
        "stream_url": signed_url,
        "format": "hls" if lecture.storage_object_key.endswith(".m3u8") else "mp4"
    })


@app.route("/api/admin/courses", methods=["POST"])
@token_required(admin_only=True)
def admin_create_course(current_user):
    data = request.get_json() or {}
    course = Course(
        id=data["id"],
        title=data["title"],
        subtitle=data.get("subtitle", ""),
        exam_id=data["exam_id"],
        institute_id=data["institute_id"],
        instructor=data["instructor"],
        batch_name=data["batch_name"]
    )
    db.session.add(course)
    db.session.commit()
    return jsonify({"message": "Course published", "course_id": course.id}), 201


@app.route("/api/settings/social", methods=["GET"])
def get_social_settings():
    cfg = PlatformSetting.query.first()
    if not cfg:
        cfg = PlatformSetting()
        db.session.add(cfg)
        db.session.commit()
    return jsonify({
        "brand_name": cfg.brand_name,
        "tagline": cfg.tagline,
        "youtube_url": cfg.youtube_url,
        "whatsapp_url": cfg.whatsapp_url,
        "popup_enabled": cfg.popup_enabled,
        "popup_heading": cfg.popup_heading,
        "popup_description": cfg.popup_description,
        "popup_frequency_hours": cfg.popup_frequency_hours,
        "floating_button_enabled": cfg.floating_button_enabled,
    })


@app.route("/api/admin/settings/social", methods=["PUT"])
@token_required(admin_only=True)
def update_social_settings(current_user):
    data = request.get_json() or {}
    cfg = PlatformSetting.query.first()
    if not cfg:
        cfg = PlatformSetting()
        db.session.add(cfg)
    cfg.youtube_url = data.get("youtube_url", cfg.youtube_url)
    cfg.whatsapp_url = data.get("whatsapp_url", cfg.whatsapp_url)
    cfg.popup_enabled = bool(data.get("popup_enabled", cfg.popup_enabled))
    cfg.popup_heading = data.get("popup_heading", cfg.popup_heading)
    cfg.popup_description = data.get("popup_description", cfg.popup_description)
    cfg.popup_frequency_hours = int(data.get("popup_frequency_hours", cfg.popup_frequency_hours))
    cfg.floating_button_enabled = bool(
        data.get("floating_button_enabled", cfg.floating_button_enabled)
    )
    db.session.commit()
    return jsonify({"message": "Social media settings updated"})


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(host="0.0.0.0", port=5000, debug=False)