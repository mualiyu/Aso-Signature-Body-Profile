"""Formula estimator + /v1/estimate contract tests (no secrets required)."""

from fastapi.testclient import TestClient

from app.main import app
from app.estimators.formula import FormulaEstimator
from app.schemas import BodyInputs, FieldDef

client = TestClient(app)


def _male_fields():
    return [
        FieldDef(slug="shoulder", label="Shoulder", group="upper_body"),
        FieldDef(slug="chest", label="Chest", group="upper_body"),
        FieldDef(slug="waist", label="Waist", group="upper_body"),
        FieldDef(slug="trouser_length", label="Trouser Length", group="lower_body"),
    ]


def test_formula_returns_all_requested_fields():
    est = FormulaEstimator()
    result = est.estimate(
        gender="male",
        unit="cm",
        inputs=BodyInputs(height=178, weight=76, age=30),
        fields=_male_fields(),
    )

    assert set(result.keys()) == {"shoulder", "chest", "waist", "trouser_length"}
    for mv in result.values():
        assert mv.value > 0
        assert mv.source == "formula"
        assert 0 < mv.confidence <= 1


def test_formula_scales_with_weight():
    est = FormulaEstimator()
    fields = [FieldDef(slug="chest", label="Chest", group="upper_body")]

    light = est.estimate("male", "cm", BodyInputs(height=178, weight=60, age=30), fields)
    heavy = est.estimate("male", "cm", BodyInputs(height=178, weight=100, age=30), fields)

    assert heavy["chest"].value > light["chest"].value


def test_unit_conversion_inches_smaller_number():
    est = FormulaEstimator()
    fields = [FieldDef(slug="chest", label="Chest", group="upper_body")]

    cm = est.estimate("male", "cm", BodyInputs(height=178, weight=76, age=30), fields)
    inch = est.estimate(
        "male", "inches", BodyInputs(height=70, weight=168, age=30), fields
    )

    # Same body, inches value should be roughly cm / 2.54.
    assert inch["chest"].value < cm["chest"].value


def test_estimate_endpoint_formula_path():
    response = client.post(
        "/v1/estimate",
        json={
            "gender": "female",
            "unit": "inches",
            "method": "formula",
            "inputs": {"height": 65, "weight": 140, "age": 28},
            "fields": [
                {"slug": "bust", "label": "Bust", "group": "upper_body"},
                {"slug": "hip", "label": "Hip", "group": "lower_body"},
            ],
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["method_used"] == "formula"
    assert "bust" in body["measurements"]
    assert body["measurements"]["bust"]["value"] > 0


def test_estimate_requires_fields():
    response = client.post(
        "/v1/estimate",
        json={
            "gender": "male",
            "unit": "cm",
            "method": "formula",
            "inputs": {"height": 178, "weight": 76, "age": 30},
            "fields": [],
        },
    )

    assert response.status_code == 422


def test_health_reports_estimators():
    response = client.get("/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["estimators"]["formula"] is True


def test_security_headers_present():
    response = client.get("/v1/health")
    assert "frame-ancestors" in response.headers.get("content-security-policy", "")
    assert response.headers.get("x-content-type-options") == "nosniff"
