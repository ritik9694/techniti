"""
TechNiti India — Production Python Flask + PostgreSQL Backend
Features:
- Complete relational schema: Exam -> Institute -> Course -> Subject -> Chapter -> Lecture
- JWT Authentication & Role-Based Access Control ('student' & 'admin')
- Automatic database table creation & initial seeding (Exams, Institutes, Courses, Social Settings, Default Admin)
- Full CRUD API for Admin Studio + User Progress, Bookmarks & Timestamped Notes sync
- Configurable Community Popup Settings (48-hour default frequency)
"""

import os
import datetime
from functools import wraps
from dotenv import load_dotenv
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import jwt

load_dotenv()

app = Flask(__name__)

# Normalize Render/Heroku postgres:// URI if provided
raw_db_url = os.environ.get("DATABASE_URL", "sqlite:///techniti_local.db")
if raw_db_url.startswith("postgres://"):
    raw_db_url = raw_db_url.replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = raw_db_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "techniti-india-dev-secret-2026")

cors_origins = os.environ.get("CORS_ORIGINS", "*")
CORS(app, resources={r"/api/*": {"origins": cors_origins}})

db = SQLAlchemy(app)

# ============================================================================
# 1. RELATIONAL DATABASE MODELS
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
    id = db.Column(db.String(60), primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    full_name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(80), default="Central Govt")
    description = db.Column(db.Text)
    course_count = db.Column(db.Integer, default=10)
    aspirants = db.Column(db.String(40), default="50K+")
    courses = db.relationship("Course", backref="exam", lazy=True)


class Institute(db.Model):
    __tablename__ = "institutes"
    id = db.Column(db.String(60), primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    short_name = db.Column(db.String(40), nullable=False)
    tagline = db.Column(db.String(200))
    description = db.Column(db.Text)
    location = db.Column(db.String(100), default="Online")
    rating = db.Column(db.Float, default=4.9)
    students = db.Column(db.String(40), default="50,000")
    accent = db.Column(db.String(80), default="from-blue-600 to-cyan-500")
    courses = db.relationship("Course", backref="institute", lazy=True)


class Course(db.Model):
    __tablename__ = "courses"
    id = db.Column(db.String(80), primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    subtitle = db.Column(db.Text)
    exam_id = db.Column(db.String(60), db.ForeignKey("exams.id"), nullable=False)
    institute_id = db.Column(db.String(60), db.ForeignKey("institutes.id"), nullable=False)
    instructor = db.Column(db.String(120), nullable=False)
    batch_name = db.Column(db.String(80), nullable=False)
    level = db.Column(db.String(80), default="Foundation to Advanced")
    rating = db.Column(db.Float, default=4.9)
    enrolled = db.Column(db.String(40), default="10,000")
    total_duration = db.Column(db.String(40), default="120 hrs")
    featured = db.Column(db.Boolean, default=True)
    trending = db.Column(db.Boolean, default=True)
    gradient = db.Column(db.String(120), default="from-blue-600/30 via-indigo-900/40 to-slate-950")
    subjects = db.relationship("Subject", backref="course", cascade="all, delete-orphan", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "subtitle": self.subtitle,
            "examId": self.exam_id,
            "instituteId": self.institute_id,
            "instructor": self.instructor,
            "batchName": self.batch_name,
            "level": self.level,
            "rating": self.rating,
            "enrolled": self.enrolled,
            "totalDuration": self.total_duration,
            "featured": self.featured,
            "trending": self.trending,
            "gradient": self.gradient,
            "subjects": [s.to_dict() for s in sorted(self.subjects, key=lambda x: x.order_index)],
        }


class Subject(db.Model):
    __tablename__ = "subjects"
    id = db.Column(db.String(80), primary_key=True)
    course_id = db.Column(db.String(80), db.ForeignKey("courses.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    order_index = db.Column(db.Integer, default=1)
    chapters = db.relationship("Chapter", backref="subject", cascade="all, delete-orphan", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "chapters": [c.to_dict() for c in sorted(self.chapters, key=lambda x: x.order_index)],
        }


class Chapter(db.Model):
    __tablename__ = "chapters"
    id = db.Column(db.String(80), primary_key=True)
    subject_id = db.Column(db.String(80), db.ForeignKey("subjects.id"), nullable=False)
    title = db.Column(db.String(180), nullable=False)
    order_index = db.Column(db.Integer, default=1)
    lectures = db.relationship("Lecture", backref="chapter", cascade="all, delete-orphan", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "lectures": [l.to_dict() for l in sorted(self.lectures, key=lambda x: x.order_index)],
        }


class Lecture(db.Model):
    __tablename__ = "lectures"
    id = db.Column(db.String(80), primary_key=True)
    chapter_id = db.Column(db.String(80), db.ForeignKey("chapters.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    duration = db.Column(db.String(20), default="40:00")
    duration_seconds = db.Column(db.Integer, default=2400)
    video_url = db.Column(db.String(400), nullable=False)
    instructor = db.Column(db.String(120), default="TechNiti Faculty")
    added_at = db.Column(db.String(40), default="Recently added")
    summary = db.Column(db.Text)
    order_index = db.Column(db.Integer, default=1)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "duration": self.duration,
            "durationSec": self.duration_seconds,
            "videoUrl": self.video_url,
            "instructor": self.instructor,
            "addedAt": self.added_at,
            "summary": self.summary or "",
        }


class UserProgress(db.Model):
    __tablename__ = "user_progress"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    lecture_id = db.Column(db.String(80), nullable=False)
    watched_seconds = db.Column(db.Integer, default=0)
    is_completed = db.Column(db.Boolean, default=False)
    is_bookmarked = db.Column(db.Boolean, default=False)
    updated_at = db.Column(db.DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)


class LectureNote(db.Model):
    __tablename__ = "lecture_notes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    lecture_id = db.Column(db.String(80), nullable=False)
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
    popup_frequency_hours = db.Column(db.Integer, default=48)
    floating_button_enabled = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            "brand_name": self.brand_name,
            "tagline": self.tagline,
            "youtube_url": self.youtube_url,
            "whatsapp_url": self.whatsapp_url,
            "popup_enabled": self.popup_enabled,
            "popup_heading": self.popup_heading,
            "popup_description": self.popup_description,
            "popup_frequency_hours": self.popup_frequency_hours,
            "floating_button_enabled": self.floating_button_enabled,
        }


# ============================================================================
# 2. JWT AUTHENTICATION & ROLE-BASED ACCESS CONTROL (RBAC)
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
                user = db.session.get(User, int(payload["sub"]))
                if not user:
                    return jsonify({"error": "User not found"}), 401
                if admin_only and user.role != "admin":
                    return jsonify({"error": "Administrator privileges required"}), 403
            except jwt.ExpiredSignatureError:
                return jsonify({"error": "Session expired"}), 401
            except Exception:
                return jsonify({"error": "Invalid token"}), 401
            return f(user, *args, **kwargs)

        return wrapped

    return decorator


# ============================================================================
# 3. INITIAL DATABASE SEEDING
# ============================================================================


def seed_initial_data():
    if not db.session.get(PlatformSetting, 1):
        db.session.add(PlatformSetting(id=1, popup_frequency_hours=48))

    admin_email = os.environ.get("ADMIN_EMAIL", "admin@technitiindia.in").lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "Admin@2026")
    if not User.query.filter_by(email=admin_email).first():
        db.session.add(
            User(
                full_name="TechNiti Super Admin",
                email=admin_email,
                password_hash=generate_password_hash(admin_password),
                role="admin",
            )
        )

    if Exam.query.count() == 0:
        exams_seed = [
            Exam(id="ssc-cgl", name="SSC CGL", full_name="Combined Graduate Level", category="Central Govt",
                 description="Tier-I & Tier-II Quantitative Aptitude, Reasoning, English & General Awareness mastery.",
                 course_count=18, aspirants="142K+"),
            Exam(id="upsc-cse", name="UPSC CSE", full_name="Civil Services Examination", category="All India Services",
                 description="Comprehensive Prelims GS, CSAT, Mains Answer Writing & Ethics foundation.",
                 course_count=24, aspirants="98K+"),
            Exam(id="bpsc", name="BPSC CCE", full_name="Bihar Public Service Commission", category="State PCS",
                 description="Bihar Special GK, Integrated Prelims-cum-Mains & Current Affairs synthesis.",
                 course_count=14, aspirants="84K+"),
            Exam(id="ssc-chsl", name="SSC CHSL", full_name="Combined Higher Secondary Level", category="Central Govt",
                 description="Speed-focused arithmetic, grammar rules & high-yield static GK capsules.",
                 course_count=12, aspirants="110K+"),
            Exam(id="rrb-ntpc", name="Railway NTPC", full_name="Non-Technical Popular Categories", category="Indian Railways",
                 description="CBT-1 & CBT-2 General Science, Mathematics & Railway-centric GK.",
                 course_count=16, aspirants="195K+"),
            Exam(id="banking", name="Banking (IBPS/SBI)", full_name="PO & Clerk Examinations", category="Banking & Insurance",
                 description="High-level DI, Seating Arrangement puzzles, Financial Awareness & RC.",
                 course_count=15, aspirants="125K+"),
        ]
        db.session.add_all(exams_seed)

    if Institute.query.count() == 0:
        inst_seed = [
            Institute(id="inst-quantum", name="Quantum Quantitative & Reasoning Lab", short_name="QUANTUM LAB",
                      tagline="Algorithmic Speed for SSC & Banking",
                      description="Pioneers of visual mathematics, option-elimination techniques, and zero-formula logical reasoning.",
                      location="Jaipur & Online", rating=4.9, students="112,000", accent="from-blue-600 to-cyan-500"),
            Institute(id="inst-apex", name="Apex Civil & Administrative Academy", short_name="APEX IAS",
                      tagline="Precision Mentorship for UPSC & State PCS",
                      description="Renowned for analytical GS frameworks and conceptual clarity in Polity & Economy.",
                      location="New Delhi & Online", rating=4.9, students="68,400", accent="from-violet-600 to-indigo-600"),
            Institute(id="inst-magadh", name="Magadh Pinnacle State Services", short_name="MAGADH PINNACLE",
                      tagline="Eastern India’s Premier BPSC & BSSC Hub",
                      description="Deeply researched Bihar History, Geography, Economic Survey & bilingual GS modules.",
                      location="Patna & Online", rating=4.8, students="94,200", accent="from-cyan-600 to-teal-500"),
        ]
        db.session.add_all(inst_seed)

    if Course.query.count() == 0:
        c1 = Course(
            id="crs-cgl-zenith",
            title="SSC CGL 2026 Zenith Masterclass: Tier I + Tier II",
            subtitle="Complete Quantitative Aptitude, Advanced Geometry, Reasoning & English Comprehension",
            exam_id="ssc-cgl",
            institute_id="inst-quantum",
            instructor="Er. Siddharth Verma",
            batch_name="ZENITH-2026 ALPHA",
            level="Foundation to Advanced",
            rating=4.9,
            enrolled="34,820",
            total_duration="186 hrs",
            featured=True,
            trending=True,
        )
        s1 = Subject(id="sub-adv-math", course=c1, name="Advanced Mathematics", order_index=1)
        ch1 = Chapter(id="ch-geom", subject=s1, title="01. Euclidean Geometry & Circle Theorems", order_index=1)
        l1 = Lecture(
            id="lec-101",
            chapter=ch1,
            title="Similarity of Triangles & Mass Point Geometry",
            duration="42:18",
            duration_seconds=2538,
            video_url="https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
            instructor="Er. Siddharth Verma",
            added_at="2 days ago",
            summary="Master triangle similarity ratios, Ceva’s theorem, and rapid centroid shortcuts.",
            order_index=1,
        )
        db.session.add_all([c1, s1, ch1, l1])

    db.session.commit()


# ============================================================================
# 4. PUBLIC & AUTHENTICATED API ROUTES
# ============================================================================


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "TechNiti India API", "timestamp": datetime.datetime.utcnow().isoformat()})


@app.route("/api/bootstrap", methods=["GET"])
def bootstrap():
    cfg = db.session.get(PlatformSetting, 1)
    exams = [
        {
            "id": e.id,
            "name": e.name,
            "fullName": e.full_name,
            "category": e.category,
            "description": e.description,
            "courseCount": e.course_count,
            "aspirants": e.aspirants,
        }
        for e in Exam.query.all()
    ]
    institutes = [
        {
            "id": i.id,
            "name": i.name,
            "shortName": i.short_name,
            "tagline": i.tagline,
            "description": i.description,
            "location": i.location,
            "rating": i.rating,
            "students": i.students,
            "accent": i.accent,
            "teachers": [],
        }
        for i in Institute.query.all()
    ]
    courses = [c.to_dict() for c in Course.query.all()]
    return jsonify(
        {
            "exams": exams,
            "institutes": institutes,
            "courses": courses,
            "social_settings": cfg.to_dict() if cfg else {},
        }
    )


@app.route("/api/auth/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    email = (data.get("email") or "").lower().strip()
    password = data.get("password") or ""
    if not email or not password:
        return jsonify({"error": "Email and password required"}), 400
    if User.query.filter_by(email=email).first():
        return jsonify({"error": "Account already exists"}), 409

    user = User(
        full_name=data.get("full_name") or "TechNiti Aspirant",
        email=email,
        password_hash=generate_password_hash(password),
        role="student",
    )
    db.session.add(user)
    db.session.commit()
    return jsonify({"message": "Account created", "user_id": user.id}), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    email = (data.get("email") or "").lower().strip()
    password = data.get("password") or ""
    user = User.query.filter_by(email=email).first()
    if not user or not check_password_hash(user.password_hash, password):
        return jsonify({"error": "Invalid email or password"}), 401

    token = jwt.encode(
        {
            "sub": str(user.id),
            "role": user.role,
            "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=48),
        },
        app.config["SECRET_KEY"],
        algorithm="HS256",
    )
    return jsonify({"token": token, "email": user.email, "role": user.role, "full_name": user.full_name})


@app.route("/api/settings/social", methods=["GET"])
def get_social_settings():
    cfg = db.session.get(PlatformSetting, 1)
    if not cfg:
        cfg = PlatformSetting(id=1, popup_frequency_hours=48)
        db.session.add(cfg)
        db.session.commit()
    return jsonify(cfg.to_dict())


@app.route("/api/admin/settings/social", methods=["PUT"])
@token_required(admin_only=True)
def update_social_settings(current_user):
    data = request.get_json() or {}
    cfg = db.session.get(PlatformSetting, 1)
    if not cfg:
        cfg = PlatformSetting(id=1)
        db.session.add(cfg)

    cfg.youtube_url = data.get("youtube_url", cfg.youtube_url)
    cfg.whatsapp_url = data.get("whatsapp_url", cfg.whatsapp_url)
    cfg.popup_enabled = bool(data.get("popup_enabled", cfg.popup_enabled))
    cfg.popup_heading = data.get("popup_heading", cfg.popup_heading)
    cfg.popup_description = data.get("popup_description", cfg.popup_description)
    cfg.popup_frequency_hours = int(data.get("popup_frequency_hours", cfg.popup_frequency_hours))
    cfg.floating_button_enabled = bool(data.get("floating_button_enabled", cfg.floating_button_enabled))
    db.session.commit()
    return jsonify({"message": "Social settings updated", "settings": cfg.to_dict()})


@app.route("/api/admin/courses", methods=["POST"])
@token_required(admin_only=True)
def admin_create_course(current_user):
    data = request.get_json() or {}
    if not data.get("title") or not data.get("instructor"):
        return jsonify({"error": "Title and instructor required"}), 400

    course_id = data.get("id") or f"crs-{int(datetime.datetime.utcnow().timestamp())}"
    exam_id = data.get("exam_id") or "ssc-cgl"
    inst_id = data.get("institute_id") or "inst-quantum"

    course = Course(
        id=course_id,
        title=data["title"],
        subtitle=data.get("subtitle", ""),
        exam_id=exam_id,
        institute_id=inst_id,
        instructor=data["instructor"],
        batch_name=data.get("batch_name", "TECHNITI-2026"),
        level=data.get("level", "Foundation to Advanced"),
    )
    sub = Subject(id=f"sub-{course_id}", course=course, name="Foundation Module", order_index=1)
    chap = Chapter(id=f"ch-{course_id}", subject=sub, title="01. Orientation & Strategy Blueprint", order_index=1)
    lec = Lecture(
        id=f"lec-{course_id}",
        chapter=chap,
        title="Complete Syllabus Breakdown & High-Weightage Topics",
        duration="28:15",
        duration_seconds=1695,
        video_url="https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
        instructor=data["instructor"],
        summary="Strategic roadmap and chapter-wise weightage analysis.",
        order_index=1,
    )
    db.session.add_all([course, sub, chap, lec])
    db.session.commit()
    return jsonify({"message": "Course published", "course": course.to_dict()}), 201


@app.route("/api/admin/courses/<course_id>", methods=["DELETE"])
@token_required(admin_only=True)
def admin_delete_course(current_user, course_id):
    course = db.session.get(Course, course_id)
    if not course:
        return jsonify({"error": "Course not found"}), 404
    db.session.delete(course)
    db.session.commit()
    return jsonify({"message": "Course deleted"})


@app.route("/api/admin/courses/<course_id>/lectures", methods=["POST"])
@token_required(admin_only=True)
def admin_add_lecture(current_user, course_id):
    course = db.session.get(Course, course_id)
    if not course:
        return jsonify({"error": "Course not found"}), 404
    data = request.get_json() or {}
    if not data.get("title") or not data.get("video_url"):
        return jsonify({"error": "Title and video_url required"}), 400

    subject = course.subjects[0] if course.subjects else Subject(id=f"sub-{course_id}", course=course, name="Core Module")
    chapter = subject.chapters[0] if subject.chapters else Chapter(id=f"ch-{course_id}", subject=subject, title="01. Core Lectures")

    lec = Lecture(
        id=data.get("id") or f"lec-{int(datetime.datetime.utcnow().timestamp())}",
        chapter=chapter,
        title=data["title"],
        duration=data.get("duration", "35:00"),
        duration_seconds=int(data.get("duration_seconds", 2100)),
        video_url=data["video_url"],
        instructor=course.instructor,
        summary=data.get("summary", ""),
        order_index=len(chapter.lectures) + 1,
    )
    db.session.add(lec)
    db.session.commit()
    return jsonify({"message": "Lecture added", "lecture": lec.to_dict()}), 201


@app.route("/api/admin/exams", methods=["POST"])
@token_required(admin_only=True)
def admin_create_exam(current_user):
    data = request.get_json() or {}
    if not data.get("name"):
        return jsonify({"error": "Exam name required"}), 400
    exam = Exam(
        id=data.get("id") or data["name"].lower().replace(" ", "-"),
        name=data["name"],
        full_name=data.get("full_name") or data["name"],
        category=data.get("category", "Central Govt"),
        description=data.get("description", ""),
    )
    db.session.add(exam)
    db.session.commit()
    return jsonify({"message": "Exam added", "id": exam.id}), 201


@app.route("/api/user/progress", methods=["POST"])
@token_required(admin_only=False)
def sync_progress(current_user):
    data = request.get_json() or {}
    lecture_id = data.get("lecture_id")
    if not lecture_id:
        return jsonify({"error": "lecture_id required"}), 400

    record = UserProgress.query.filter_by(user_id=current_user.id, lecture_id=lecture_id).first()
    if not record:
        record = UserProgress(user_id=current_user.id, lecture_id=lecture_id)
        db.session.add(record)

    if "is_completed" in data:
        record.is_completed = bool(data["is_completed"])
    if "is_bookmarked" in data:
        record.is_bookmarked = bool(data["is_bookmarked"])
    if "watched_seconds" in data:
        record.watched_seconds = int(data["watched_seconds"])

    db.session.commit()
    return jsonify({"message": "Progress synced"})


@app.route("/api/user/notes", methods=["POST"])
@token_required(admin_only=False)
def create_note(current_user):
    data = request.get_json() or {}
    if not data.get("lecture_id") or not data.get("content"):
        return jsonify({"error": "lecture_id and content required"}), 400
    note = LectureNote(
        user_id=current_user.id,
        lecture_id=data["lecture_id"],
        timestamp_seconds=int(data.get("timestamp_seconds", 0)),
        content=data["content"],
    )
    db.session.add(note)
    db.session.commit()
    return jsonify({"message": "Note saved", "id": note.id}), 201


with app.app_context():
    db.create_all()
    seed_initial_data()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)