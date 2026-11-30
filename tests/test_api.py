from fastapi.testclient import TestClient
from api import app, get_current_user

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
