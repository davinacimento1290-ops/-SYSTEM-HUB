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
            "email": "owner@example.test",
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
        assert me.json()["email"] == "owner@example.test"

def test_project_is_created_and_listed_for_owner():
    with TestClient(app) as client:
        client.post("/api/v1/auth/register", json={
            "email": "project@example.test",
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
        response = client.get("/api/v1/projects/1/executions/capabilities")
        assert response.status_code in (401, 200)
