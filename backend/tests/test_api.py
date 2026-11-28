from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from lernraum.config import Settings
from lernraum.main import create_app
from lernraum.storage import slugify


def test_health_needs_no_user(tmp_path: Path) -> None:
    client = TestClient(create_app(Settings(_env_file=None, data_dir=tmp_path)))
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_missing_user_header_is_rejected(tmp_path: Path) -> None:
    client = TestClient(create_app(Settings(_env_file=None, data_dir=tmp_path)))
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/subjects").status_code == 401


def test_user_comes_from_forward_auth_header(client: TestClient) -> None:
    assert client.get("/api/me").json() == {"user": "tester", "is_admin": True}
    response = client.get("/api/me", headers={"Remote-User": "student"})
    assert response.json() == {"user": "student", "is_admin": False}


def test_create_and_list_subject(client: TestClient, settings: Settings) -> None:
    response = client.post(
        "/api/subjects",
        json={"name": "  Französisch ", "color": "blue", "course_type": "advanced"},
    )
    assert response.status_code == 201
    subject = response.json()
    assert subject["slug"] == "franzoesisch"
    assert subject["name"] == "Französisch"
    assert subject["material_count"] == 0
    assert subject["exams"] == []

    root = settings.data_dir / "subjects" / "franzoesisch"
    assert {p.name for p in root.iterdir()} == {"specs", "material", "topics", "mock-exams"}

    listed = client.get("/api/subjects").json()
    assert [s["slug"] for s in listed] == ["franzoesisch"]
    assert client.get("/api/subjects/franzoesisch").status_code == 200
    assert client.get("/api/subjects/unknown").status_code == 404


def test_duplicate_and_invalid_subject(client: TestClient) -> None:
    assert client.post("/api/subjects", json={"name": "Mathematik"}).status_code == 201
    assert client.post("/api/subjects", json={"name": "mathematik"}).status_code == 409
    assert client.post("/api/subjects", json={"name": "   "}).status_code == 422
    assert client.post("/api/subjects", json={"name": "???"}).status_code == 422
    assert client.post("/api/subjects", json={"name": "Bio", "color": "red"}).status_code == 422


def test_exams_are_returned_in_date_order(client: TestClient) -> None:
    client.post("/api/subjects", json={"name": "Mathematik"})
    later = (date.today() + timedelta(days=30)).isoformat()
    sooner = (date.today() + timedelta(days=12)).isoformat()
    client.post("/api/subjects/mathematik/exams", json={"title": "Klausur 3", "exam_date": later})
    response = client.post(
        "/api/subjects/mathematik/exams", json={"title": "Klausur 2", "exam_date": sooner}
    )
    assert response.status_code == 201
    assert [e["exam_date"] for e in response.json()["exams"]] == [sooner, later]


def test_material_count_reads_the_disk(client: TestClient, settings: Settings) -> None:
    client.post("/api/subjects", json={"name": "Mathematik"})
    material = settings.data_dir / "subjects" / "mathematik" / "material"
    (material / "2026-11-27_hefteintrag").mkdir()
    (material / "stray-file.txt").write_text("not an upload folder")
    assert client.get("/api/subjects/mathematik").json()["material_count"] == 1


def test_seed_demo_fills_only_an_empty_database(tmp_path: Path) -> None:
    settings = Settings(_env_file=None, data_dir=tmp_path, dev_user="dev", seed_demo=True)
    client = TestClient(create_app(settings))
    assert len(client.get("/api/subjects").json()) == 5
    client.post("/api/subjects", json={"name": "Physik"})
    client = TestClient(create_app(settings))
    assert len(client.get("/api/subjects").json()) == 6


def test_llm_status_defaults_to_fake(client: TestClient) -> None:
    assert client.get("/api/llm/status").json() == {"provider": "fake", "available": True}


def test_frontend_fallback_serves_index(tmp_path: Path) -> None:
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text("<!doctype html><title>Lernraum</title>")
    (static / "assets" / "app.js").write_text("console.log('ok')")
    (tmp_path / "secret.txt").write_text("outside")
    settings = Settings(_env_file=None, data_dir=tmp_path / "data", static_dir=static)
    client = TestClient(create_app(settings))
    assert "Lernraum" in client.get("/").text
    assert "Lernraum" in client.get("/subjects/mathematik").text
    assert client.get("/assets/app.js").text == "console.log('ok')"
    assert client.get("/api/unknown").status_code == 404
    assert "outside" not in client.get("/..%2Fsecret.txt").text


def test_slugify() -> None:
    assert slugify("Gemeinschaftskunde / Wirtschaft") == "gemeinschaftskunde-wirtschaft"
    assert slugify("Öffentliches Recht") == "oeffentliches-recht"
    assert slugify("  Größe ") == "groesse"
