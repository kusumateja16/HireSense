import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database import get_db
from app.models.user import User, UserRole, ApprovalStatus
from app.models.approval_history import RecruiterApprovalHistory
from app.core.security import hash_password, create_access_token


TEST_PASSWORD = "HireSenseTest123!"


@pytest.fixture
def admin_test_environment():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    User.__table__.create(bind=engine)
    RecruiterApprovalHistory.__table__.create(bind=engine)

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client, TestingSessionLocal
    finally:
        app.dependency_overrides.pop(get_db, None)
        RecruiterApprovalHistory.__table__.drop(bind=engine)
        User.__table__.drop(bind=engine)
        engine.dispose()


def create_test_user(db, email, role, approval_status):
    user = User(
        full_name="Test User",
        email=email,
        hashed_password=hash_password(TEST_PASSWORD),
        role=role,
        approval_status=approval_status
    )

    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_token(user):
    return create_access_token({
        "sub": str(user.id),
        "role": user.role.value
    })


def test_admin_can_list_pending_recruiters(admin_test_environment):
    client, TestingSessionLocal = admin_test_environment

    with TestingSessionLocal() as db:
        admin = create_test_user(
            db, "admin@example.com",
            UserRole.ADMIN, ApprovalStatus.APPROVED.value
        )

        pending = create_test_user(
            db, "pending@example.com",
            UserRole.RECRUITER, ApprovalStatus.PENDING.value
        )

        create_test_user(
            db, "approved@example.com",
            UserRole.RECRUITER, ApprovalStatus.APPROVED.value
        )

        token = create_token(admin)
        pending_id = pending.id

    response = client.get(
        "/api/admin/recruiters",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["page"] == 1
    assert data["page_size"] == 10
    assert len(data["items"]) == 1
    assert data["items"][0]["id"] == pending_id
    assert data["items"][0]["approval_status"] == "pending"


def test_admin_can_approve_and_reject_recruiters(
    admin_test_environment
):
    client, TestingSessionLocal = admin_test_environment

    with TestingSessionLocal() as db:
        admin = create_test_user(
            db, "admin@example.com",
            UserRole.ADMIN, ApprovalStatus.APPROVED.value
        )

        approved = create_test_user(
            db, "approved@example.com",
            UserRole.RECRUITER, ApprovalStatus.PENDING.value
        )

        rejected = create_test_user(
            db, "rejected@example.com",
            UserRole.RECRUITER, ApprovalStatus.PENDING.value
        )

        token = create_token(admin)
        approved_id = approved.id
        rejected_id = rejected.id

    headers = {"Authorization": f"Bearer {token}"}

    approve_response = client.patch(
        f"/api/admin/recruiters/{approved_id}/approval",
        json={"approval_status": "approved"},
        headers=headers
    )

    assert approve_response.status_code == 200
    assert approve_response.json()["approval_status"] == "approved"

    reject_response = client.patch(
        f"/api/admin/recruiters/{rejected_id}/approval",
        json={"approval_status": "rejected"},
        headers=headers
    )

    assert reject_response.status_code == 200
    assert reject_response.json()["approval_status"] == "rejected"

    approved_login = client.post(
        "/api/auth/login",
        json={
            "email": "approved@example.com",
            "password": TEST_PASSWORD
        }
    )
    assert approved_login.status_code == 200

    rejected_login = client.post(
        "/api/auth/login",
        json={
            "email": "rejected@example.com",
            "password": TEST_PASSWORD
        }
    )
    assert rejected_login.status_code == 403


def test_non_admin_users_cannot_access_admin_apis(
    admin_test_environment
):
    client, TestingSessionLocal = admin_test_environment

    with TestingSessionLocal() as db:
        candidate = create_test_user(
            db, "candidate@example.com",
            UserRole.CANDIDATE, ApprovalStatus.APPROVED.value
        )

        recruiter = create_test_user(
            db, "recruiter@example.com",
            UserRole.RECRUITER, ApprovalStatus.APPROVED.value
        )

        candidate_token = create_token(candidate)
        recruiter_token = create_token(recruiter)
        recruiter_id = recruiter.id

    # Unauthenticated requests must be rejected.
    response = client.get("/api/admin/recruiters")
    assert response.status_code == 401

    # Candidates and recruiters must receive 403.
    for token in [candidate_token, recruiter_token]:
        headers = {"Authorization": f"Bearer {token}"}

        list_response = client.get(
            "/api/admin/recruiters",
            headers=headers
        )

        update_response = client.patch(
            f"/api/admin/recruiters/{recruiter_id}/approval",
            json={"approval_status": "approved"},
            headers=headers
        )

        assert list_response.status_code == 403
        assert update_response.status_code == 403


def test_admin_cannot_approve_candidate_account(
    admin_test_environment
):
    client, TestingSessionLocal = admin_test_environment

    with TestingSessionLocal() as db:
        admin = create_test_user(
            db, "admin@example.com",
            UserRole.ADMIN, ApprovalStatus.APPROVED.value
        )

        candidate = create_test_user(
            db, "candidate@example.com",
            UserRole.CANDIDATE, ApprovalStatus.APPROVED.value
        )

        token = create_token(admin)
        candidate_id = candidate.id

    response = client.patch(
        f"/api/admin/recruiters/{candidate_id}/approval",
        json={"approval_status": "rejected"},
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404


def test_recruiter_approval_history_is_recorded(
    admin_test_environment
):
    client, TestingSessionLocal = admin_test_environment

    with TestingSessionLocal() as db:
        admin = create_test_user(
            db,
            "history-admin@example.com",
            UserRole.ADMIN,
            ApprovalStatus.APPROVED.value
        )

        recruiter = create_test_user(
            db,
            "history-recruiter@example.com",
            UserRole.RECRUITER,
            ApprovalStatus.PENDING.value
        )

        admin_id = admin.id
        recruiter_id = recruiter.id
        token = create_token(admin)

    headers = {"Authorization": f"Bearer {token}"}

    # First decision: approve the recruiter.
    approval_response = client.patch(
        f"/api/admin/recruiters/{recruiter_id}/approval",
        json={"approval_status": "approved"},
        headers=headers
    )

    assert approval_response.status_code == 200

    history_response = client.get(
        f"/api/admin/recruiters/{recruiter_id}/history",
        headers=headers
    )

    assert history_response.status_code == 200

    history = history_response.json()

    assert len(history) == 1
    assert history[0]["admin_id"] == admin_id
    assert history[0]["admin_name"] == "Test User"
    assert history[0]["admin_email"] == "history-admin@example.com"
    assert history[0]["previous_status"] == "pending"
    assert history[0]["new_status"] == "approved"
    assert history[0]["created_at"] is not None

    # Repeating the same decision must not create another record.
    repeated_response = client.patch(
        f"/api/admin/recruiters/{recruiter_id}/approval",
        json={"approval_status": "approved"},
        headers=headers
    )

    assert repeated_response.status_code == 200

    repeated_history = client.get(
        f"/api/admin/recruiters/{recruiter_id}/history",
        headers=headers
    )

    assert len(repeated_history.json()) == 1

    # A later decision to reject must create a second record.
    rejection_response = client.patch(
        f"/api/admin/recruiters/{recruiter_id}/approval",
        json={"approval_status": "rejected"},
        headers=headers
    )

    assert rejection_response.status_code == 200

    final_history = client.get(
        f"/api/admin/recruiters/{recruiter_id}/history",
        headers=headers
    )

    assert final_history.status_code == 200
    assert len(final_history.json()) == 2
    assert final_history.json()[0]["previous_status"] == "approved"
    assert final_history.json()[0]["new_status"] == "rejected"
    assert final_history.json()[1]["previous_status"] == "pending"
    assert final_history.json()[1]["new_status"] == "approved"


def test_admin_can_search_recruiters_by_email(
    admin_test_environment
):
    client, TestingSessionLocal = admin_test_environment

    with TestingSessionLocal() as db:
        admin = create_test_user(
            db, "search-admin@example.com",
            UserRole.ADMIN, ApprovalStatus.APPROVED.value
        )

        create_test_user(
            db, "alpha@example.com",
            UserRole.RECRUITER, ApprovalStatus.PENDING.value
        )

        create_test_user(
            db, "beta@example.com",
            UserRole.RECRUITER, ApprovalStatus.PENDING.value
        )

        token = create_token(admin)

    response = client.get(
        "/api/admin/recruiters",
        params={"search": "alpha"},
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["email"] == "alpha@example.com"


def test_admin_can_paginate_recruiters(
    admin_test_environment
):
    client, TestingSessionLocal = admin_test_environment

    with TestingSessionLocal() as db:
        admin = create_test_user(
            db, "pagination-admin@example.com",
            UserRole.ADMIN, ApprovalStatus.APPROVED.value
        )

        for email in [
            "page-one@example.com",
            "page-two@example.com",
            "page-three@example.com"
        ]:
            create_test_user(
                db, email,
                UserRole.RECRUITER,
                ApprovalStatus.PENDING.value
            )

        token = create_token(admin)

    headers = {"Authorization": f"Bearer {token}"}

    page_one = client.get(
        "/api/admin/recruiters",
        params={"page": 1, "page_size": 2},
        headers=headers
    )

    page_two = client.get(
        "/api/admin/recruiters",
        params={"page": 2, "page_size": 2},
        headers=headers
    )

    assert page_one.status_code == 200
    assert page_two.status_code == 200

    first_data = page_one.json()
    second_data = page_two.json()

    assert first_data["total"] == 3
    assert first_data["total_pages"] == 2
    assert len(first_data["items"]) == 2

    assert second_data["page"] == 2
    assert len(second_data["items"]) == 1

    first_ids = {item["id"] for item in first_data["items"]}
    second_ids = {item["id"] for item in second_data["items"]}

    assert first_ids.isdisjoint(second_ids)


def test_admin_can_filter_approved_recruiters(
    admin_test_environment
):
    client, TestingSessionLocal = admin_test_environment

    with TestingSessionLocal() as db:
        admin = create_test_user(
            db, "filter-admin@example.com",
            UserRole.ADMIN, ApprovalStatus.APPROVED.value
        )

        create_test_user(
            db, "pending-filter@example.com",
            UserRole.RECRUITER, ApprovalStatus.PENDING.value
        )

        create_test_user(
            db, "approved-filter@example.com",
            UserRole.RECRUITER, ApprovalStatus.APPROVED.value
        )

        token = create_token(admin)

    response = client.get(
        "/api/admin/recruiters",
        params={"approval_status": "approved"},
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["email"] == "approved-filter@example.com"


def test_admin_recruiter_pagination_rejects_invalid_parameters(
    admin_test_environment
):
    client, TestingSessionLocal = admin_test_environment

    with TestingSessionLocal() as db:
        admin = create_test_user(
            db, "validation-admin@example.com",
            UserRole.ADMIN, ApprovalStatus.APPROVED.value
        )
        token = create_token(admin)

    response = client.get(
        "/api/admin/recruiters",
        params={"page": 0, "page_size": 101},
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 422
