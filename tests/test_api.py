from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from app.database import Base, get_db
from app.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def override_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()

def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    app.dependency_overrides[get_db] = override_db

def teardown_function():
    app.dependency_overrides.clear()

def test_registration_login_and_current_account():
    with TestClient(app) as client:
        created = client.post("/api/v1/auth/register", json={
            "email": "owner@example.com",
            "username": "owner",
            "password": "correct-horse-battery-12"
        })
        assert created.status_code == 201
        assert created.json()["role"] == "admin"
        login = client.post("/api/v1/auth/login", data={
            "username": "owner",
            "password": "correct-horse-battery-12"
        })
        assert login.status_code == 200
        token = login.json()["access_token"]
        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == "owner@example.com"

def test_project_is_created_and_listed_for_owner():
    with TestClient(app) as client:
        client.post("/api/v1/auth/register", json={
            "email": "project@example.com",
            "username": "project-owner",
            "password": "another-secure-password-12"
        })
        login = client.post("/api/v1/auth/login", data={
            "username": "project-owner",
            "password": "another-secure-password-12"
        })
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        created = client.post("/api/v1/projects", headers=headers, json={
            "name": "Projeto de teste",
            "description": "Teste de integração"
        })
        assert created.status_code == 201
        assert created.json()["slug"] == "projeto-de-teste"
        listed = client.get("/api/v1/projects", headers=headers)
        assert listed.status_code == 200
        assert len(listed.json()) == 1

def test_execution_is_denied_by_default():
    with TestClient(app) as client:
        client.post("/api/v1/auth/register", json={
            "email": "runner@example.com",
            "username": "runner-owner",
            "password": "secure-runner-password-12"
        })
        login = client.post("/api/v1/auth/login", data={
            "username": "runner-owner",
            "password": "secure-runner-password-12"
        })
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        project = client.post("/api/v1/projects", headers=headers, json={"name": "Runner gate"})
        project_id = project.json()["id"]
        caps = client.get(f"/api/v1/projects/{project_id}/executions/capabilities", headers=headers)
        assert caps.status_code == 200
        assert caps.json()["enabled"] is False
        blocked = client.post(f"/api/v1/projects/{project_id}/executions", headers=headers,
                              json={"job_type": "run", "payload": {"command": "echo blocked"}})
        assert blocked.status_code == 503


def test_account_storage_quota_blocks_upload_over_limit():
    from app.config import settings
    original_quota = settings.account_storage_quota_bytes
    settings.account_storage_quota_bytes = 5
    try:
        with TestClient(app) as client:
            client.post("/api/v1/auth/register", json={
                "email": "quota@example.com",
                "username": "quota-owner",
                "password": "secure-quota-password-12"
            })
            login = client.post("/api/v1/auth/login", data={
                "username": "quota-owner",
                "password": "secure-quota-password-12"
            })
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            project = client.post("/api/v1/projects", headers=headers, json={"name": "Quota test"})
            project_id = project.json()["id"]
            usage = client.get("/api/v1/account/storage", headers=headers)
            assert usage.status_code == 200
            assert usage.json()["quota_bytes"] == 5
            rejected = client.post(
                f"/api/v1/projects/{project_id}/files",
                headers=headers,
                files={"upload": ("too-large.txt", b"123456", "text/plain")},
            )
            assert rejected.status_code == 413
            assert rejected.json()["detail"]["code"] == "storage_quota_exceeded"
    finally:
        settings.account_storage_quota_bytes = original_quota
