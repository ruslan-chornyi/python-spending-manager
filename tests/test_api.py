from fastapi.testclient import TestClient
from api import app, get_current_user
from app.storage import create_api_key

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_expenses_without_key():
    response = client.get("/expenses")
    assert response.status_code == 422


def test_expenses_with_wrong_key():
    response = client.get("/expenses", headers={"X-API-Key": "wrong_key"})
    assert response.status_code == 401


def fake_user():
    return 0

def test_expenses_as_user():
    app.dependency_overrides[get_current_user] = fake_user
    response = client.get("/expenses")
    app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json() == []


def test_create_expense_as_user():
    app.dependency_overrides[get_current_user] = fake_user
    response = client.post("/expenses", json={"name": "Coffee", "price": 5, "category": "Drink"})
    app.dependency_overrides.clear()
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Coffee"
    assert data["category"] == "drink"


def test_total_with_expense():
    app.dependency_overrides[get_current_user] = fake_user
    client.post("/expenses", json={"name": "Coffee", "price": 5, "category": "Drink"})
    client.post("/expenses", json={"name": "T-shirt", "price": 20, "category": "cloth"})

    response = client.get("/expenses/total")
    app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json() == {"total": 25}


def test_total_without_expense():
    app.dependency_overrides[get_current_user] = fake_user
    response = client.get("/expenses/total")
    app.dependency_overrides.clear()
    assert response.json() == {"total": 0}


def test_expenses_with_real_key():
    key = create_api_key(42)
    response = client.get("/expenses", headers={"X-API-Key": key})
    assert response.status_code == 200
    assert response.json() == []


def test_delete_own_expense():
    app.dependency_overrides[get_current_user] = fake_user
    created = client.post("/expenses", json={"name": "Coffee", "price": 5, "category": "Drink"})
    expense_id = created.json()["expense_id"]

    response = client.delete(f"/expenses/{expense_id}")
    remaining = client.get("/expenses")
    app.dependency_overrides.clear()

    assert response.status_code == 204
    assert remaining.json() == []


def test_delete_missing_expense():
    app.dependency_overrides[get_current_user] = fake_user
    response = client.delete("/expenses/1")
    app.dependency_overrides.clear()
    assert response.status_code == 404


def other_user():
    return 123


def test_delete_other_user_expense():
    app.dependency_overrides[get_current_user] = fake_user
    created = client.post("/expenses", json={"name": "Coffee", "price": 5, "category": "Drink"})
    expense_id = created.json()["expense_id"]

    app.dependency_overrides[get_current_user] = other_user
    response = client.delete(f"/expenses/{expense_id}")
    app.dependency_overrides.clear()

    assert response.status_code == 404
