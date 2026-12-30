import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import get_db
from app.models.user import User, ApprovalStatus


@pytest.fixture
def test_environment():
    # Create an isolated in-memory SQLite database.
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    User.__table__.create(bind=test_engine)

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.pop(get_db, None)
    User.__table__.drop(bind=test_engine)
    test_engine.dispose()


def test_candidate_registration_and_login(test_environment):
    client, _ = test_environment

    registration = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Candidate",
            "email": "candidate@example.com",
            "password": "CandidatePass123!",
            "role": "candidate"
        }
    )

    assert registration.status_code == 201
    assert registration.json()["approval_status"] == "approved"

    login = client.post(
        "/api/auth/login",
        json={
            "email": "candidate@example.com",
            "password": "CandidatePass123!"
        }
    )

    assert login.status_code == 200
    assert "access_token" in login.json()


def test_pending_recruiter_cannot_login(test_environment):
    client, _ = test_environment

    registration = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Recruiter",
            "email": "pending@example.com",
            "password": "RecruiterPass123!",
            "role": "recruiter"
        }
    )

    assert registration.status_code == 201
    assert registration.json()["approval_status"] == "pending"

    login = client.post(
        "/api/auth/login",
        json={
            "email": "pending@example.com",
            "password": "RecruiterPass123!"
        }
    )

    assert login.status_code == 403
    assert login.json()["detail"] == (
        "Your recruiter account is pending admin approval"
    )


def test_approved_recruiter_can_login_and_rejected_cannot(
    test_environment
):
    client, TestingSessionLocal = test_environment

    client.post(
        "/api/auth/register",
        json={
            "full_name": "Approval Test Recruiter",
            "email": "approval@example.com",
            "password": "RecruiterPass123!",
            "role": "recruiter"
        }
    )

    # Simulate an administrator approving the recruiter.
    with TestingSessionLocal() as db:
        recruiter = db.query(User).filter(
            User.email == "approval@example.com"
        ).first()

        recruiter.approval_status = ApprovalStatus.APPROVED.value
        db.commit()

    approved_login = client.post(
        "/api/auth/login",
        json={
            "email": "approval@example.com",
            "password": "RecruiterPass123!"
        }
    )

    assert approved_login.status_code == 200
    assert "access_token" in approved_login.json()

    # Simulate an administrator rejecting the recruiter.
    with TestingSessionLocal() as db:
        recruiter = db.query(User).filter(
            User.email == "approval@example.com"
        ).first()

        recruiter.approval_status = ApprovalStatus.REJECTED.value
        db.commit()

    rejected_login = client.post(
        "/api/auth/login",
        json={
            "email": "approval@example.com",
            "password": "RecruiterPass123!"
        }
    )

    assert rejected_login.status_code == 403
    assert rejected_login.json()["detail"] == (
        "Your recruiter account has been rejected"
    )


def test_public_registration_cannot_create_admin(test_environment):
    client, _ = test_environment

    response = client.post(
        "/api/auth/register",
        json={
            "full_name": "Unauthorized Admin",
            "email": "fakeadmin@example.com",
            "password": "AdminPass123!",
            "role": "admin"
        }
    )

    assert response.status_code == 422
