import pytest
from fastapi.testclient import TestClient

import app as studio
from src.domain import Content, default_brief


@pytest.fixture
def client(tmp_path):
    return TestClient(
        studio.create_app(tmp_path / "studio.sqlite", tmp_path / "missing.gguf")
    )


def make_asset(client):
    response = client.post(
        "/api/assets", json={"brief": default_brief().as_dict(), "provider": "template"}
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_dashboard_filter_and_csv(client):
    assert "184.316" in client.get("/").text
    assert "Conversões por dia" in client.get("/").text
    page = client.get(
        "/", params=[("filtered", "true"), ("channel", "Instagram"), ("variant", "A")]
    )
    assert page.status_code == 200
    response = client.get(
        "/api/analytics.csv",
        params=[("filtered", "true"), ("channel", "Instagram"), ("variant", "A")],
    )
    assert response.status_code == 200 and len(response.text.splitlines()) == 31
    assert all("Instagram,A" in line for line in response.text.splitlines()[1:])
    assert "Selecione pelo menos" in client.get("/?filtered=true").text
    assert client.get("/api/analytics.csv?filtered=true").status_code == 400
    assert len(client.get("/api/analytics.csv").text.splitlines()) == 181


def test_full_review_flow(client):
    assert "Criar campanha" in client.get("/create").text
    assert "Crie uma campanha" in client.get("/review").text
    ident = make_asset(client)
    assert "Rascunho salvo" in client.get(f"/review/{ident}").text
    assert len(client.get("/api/assets").json()) == 1
    for fmt in ["png", "svg", "json"]:
        assert client.get(f"/api/assets/{ident}/{fmt}").status_code == 409
    route = f"/api/assets/{ident}/review"
    assert (
        client.post(
            route,
            json={"decision": "APPROVED", "rationale": "teste", "confirmed": False},
        ).status_code
        == 422
    )
    assert (
        client.post(
            route, json={"decision": "APPROVED", "rationale": "", "confirmed": True}
        ).status_code
        == 409
    )
    ok = client.post(
        route,
        json={
            "decision": "APPROVED",
            "rationale": "Oferta e CTA conferidos.",
            "confirmed": True,
        },
    )
    assert ok.status_code == 200 and ok.json()["status"] == "APPROVED"
    assert "Baixar PNG" in client.get(f"/review/{ident}").text
    assert client.get(f"/api/assets/{ident}/png").content[:8] == b"\x89PNG\r\n\x1a\n"
    assert client.get(f"/api/assets/{ident}/svg").text.startswith("<svg")
    assert client.get(f"/api/assets/{ident}/json").json()["status"] == "APPROVED"
    assert (
        client.post(
            route, json={"decision": "REJECTED", "rationale": "teste"}
        ).status_code
        == 409
    )
    assert client.get("/review/missing").status_code == 404


def test_rejection_and_blocked_state(client, monkeypatch):
    class Provider:
        name = "local_llm"
        model = "fake-local-contract"

        def generate(self, brief):
            return Content("Trilha Dados", "Emprego garantido.", brief.cta, "arte")

    monkeypatch.setattr(studio, "local_provider", lambda _: Provider())
    res = client.post(
        "/api/assets",
        json={"brief": default_brief().as_dict(), "provider": "local_llm"},
    )
    assert res.status_code == 201 and res.json()["status"] == "BLOCKED"
    ident = res.json()["id"]
    assert "Não exportável" in client.get(f"/review/{ident}").text
    assert (
        client.post(
            f"/api/assets/{ident}/review",
            json={"decision": "APPROVED", "rationale": "teste", "confirmed": True},
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/assets/{ident}/review",
            json={"decision": "REJECTED", "rationale": "promessa bloqueada"},
        ).json()["status"]
        == "REJECTED"
    )
    assert client.get(f"/api/assets/{ident}/json").status_code == 409


def test_llm_missing_no_silent_fallback(client):
    response = client.post(
        "/api/assets",
        json={"brief": default_brief().as_dict(), "provider": "local_llm"},
    )
    assert response.status_code == 503
    assert not client.get("/api/assets").json()


def test_invalid_generation_response(client, monkeypatch):
    class Provider:
        def generate(self, brief):
            raise ValueError("invalid candidate")

    monkeypatch.setattr(studio, "local_provider", lambda _: Provider())
    assert (
        client.post(
            "/api/assets",
            json={"brief": default_brief().as_dict(), "provider": "local_llm"},
        ).status_code
        == 422
    )


def test_bad_brief_and_other_pages(client):
    bad = default_brief().as_dict() | {"product": ""}
    assert client.post("/api/assets", json={"brief": bad}).status_code == 422
    assert "Lift relativo" in client.get("/ab").text
    assert "inferência histórica" in client.get("/evidence").text
    assert client.get("/certificate").content[:8] == b"\x89PNG\r\n\x1a\n"


def test_format_helpers():
    assert all(x(None) == "—" for x in [studio.pct, studio.money, studio.roas])
    assert studio.number(1111) == "1.111"


def test_strict_budget_and_consent(client):
    brief = default_brief().as_dict()
    assert (
        client.post(
            "/api/assets", json={"brief": brief | {"budget_cents": True}}
        ).status_code
        == 422
    )
    ident = make_asset(client)
    body = {"decision": "APPROVED", "rationale": "teste", "confirmed": "true"}
    assert client.post(f"/api/assets/{ident}/review", json=body).status_code == 422
    assert client.get(f"/api/assets/{ident}/png").status_code == 409
