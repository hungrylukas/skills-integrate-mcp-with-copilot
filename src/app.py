"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
import os
from pathlib import Path
from sqlalchemy import Column, ForeignKey, Integer, String, UniqueConstraint, create_engine
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=os.path.join(Path(__file__).parent,
          "static")), name="static")

# Initial seed data used to populate the database once.
INITIAL_ACTIVITIES = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./activities.db")

engine_kwargs = {}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, **engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
Base = declarative_base()


class Activity(Base):
    __tablename__ = "activities"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False, unique=True, index=True)
    description = Column(String, nullable=False)
    schedule = Column(String, nullable=False)
    max_participants = Column(Integer, nullable=False)
    signups = relationship("Signup", back_populates="activity",
                           cascade="all, delete-orphan")


class Participant(Base):
    __tablename__ = "participants"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, nullable=False, unique=True, index=True)
    signups = relationship("Signup", back_populates="participant",
                           cascade="all, delete-orphan")


class Signup(Base):
    __tablename__ = "signups"
    __table_args__ = (
        UniqueConstraint("activity_id", "participant_id", name="uq_activity_participant"),
    )

    id = Column(Integer, primary_key=True, index=True)
    activity_id = Column(Integer, ForeignKey("activities.id", ondelete="CASCADE"), nullable=False)
    participant_id = Column(Integer, ForeignKey("participants.id", ondelete="CASCADE"), nullable=False)

    activity = relationship("Activity", back_populates="signups")
    participant = relationship("Participant", back_populates="signups")


def initialize_database() -> None:
    Base.metadata.create_all(bind=engine)

    with SessionLocal() as db:
        has_activities = db.query(Activity).first() is not None
        if has_activities:
            return

        for name, details in INITIAL_ACTIVITIES.items():
            activity = Activity(
                name=name,
                description=details["description"],
                schedule=details["schedule"],
                max_participants=details["max_participants"],
            )
            db.add(activity)
            db.flush()

            for email in details["participants"]:
                participant = db.query(Participant).filter(Participant.email == email).first()
                if participant is None:
                    participant = Participant(email=email)
                    db.add(participant)
                    db.flush()

                db.add(Signup(activity_id=activity.id, participant_id=participant.id))

        db.commit()


@app.on_event("startup")
def startup() -> None:
    initialize_database()


def get_db() -> Session:
    return SessionLocal()


def load_activity(db: Session, activity_name: str) -> Activity | None:
    return db.query(Activity).filter(Activity.name == activity_name).first()


def build_activities_response(db: Session) -> dict:
    response = {}
    activities = db.query(Activity).order_by(Activity.name.asc()).all()

    for activity in activities:
        participants = sorted(signup.participant.email for signup in activity.signups)
        response[activity.name] = {
            "description": activity.description,
            "schedule": activity.schedule,
            "max_participants": activity.max_participants,
            "participants": participants,
        }

    return response


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    db = get_db()
    try:
        return build_activities_response(db)
    finally:
        db.close()


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(activity_name: str, email: str):
    """Sign up a student for an activity"""
    db = get_db()
    try:
        activity = load_activity(db, activity_name)

        if activity is None:
            raise HTTPException(status_code=404, detail="Activity not found")

        participant = db.query(Participant).filter(Participant.email == email).first()
        if participant is None:
            participant = Participant(email=email)
            db.add(participant)
            db.flush()

        existing_signup = db.query(Signup).filter(
            Signup.activity_id == activity.id,
            Signup.participant_id == participant.id,
        ).first()
        if existing_signup is not None:
            raise HTTPException(status_code=400, detail="Student is already signed up")

        signed_up_count = db.query(Signup).filter(Signup.activity_id == activity.id).count()
        if signed_up_count >= activity.max_participants:
            raise HTTPException(status_code=400, detail="Activity is full")

        db.add(Signup(activity_id=activity.id, participant_id=participant.id))
        db.commit()

        return {"message": f"Signed up {email} for {activity_name}"}
    finally:
        db.close()


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(activity_name: str, email: str):
    """Unregister a student from an activity"""
    db = get_db()
    try:
        activity = load_activity(db, activity_name)

        if activity is None:
            raise HTTPException(status_code=404, detail="Activity not found")

        participant = db.query(Participant).filter(Participant.email == email).first()
        if participant is None:
            raise HTTPException(status_code=400, detail="Student is not signed up for this activity")

        signup = db.query(Signup).filter(
            Signup.activity_id == activity.id,
            Signup.participant_id == participant.id,
        ).first()
        if signup is None:
            raise HTTPException(status_code=400, detail="Student is not signed up for this activity")

        db.delete(signup)
        db.commit()

        return {"message": f"Unregistered {email} from {activity_name}"}
    finally:
        db.close()
