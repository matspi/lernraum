"""End-to-end flow through every feature with the fake model connection."""

import io
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from lernraum import jobs
from lernraum.config import Settings
from lernraum.main import create_app
from lernraum.processing import _gives_answer_away


def png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buffer, "PNG")
    return buffer.getvalue()


def text_pdf(text: str) -> bytes:
    """A one-page PDF with a text layer, built by hand."""
    stream = f"BT /F1 10 Tf 20 800 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(out.tell())
        out.write(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        out.write(f"{offset:010d} 00000 n \n".encode())
    out.write(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return out.getvalue()


def run(settings: Settings) -> None:
    jobs.run_pending(settings)


def test_full_flow(client: TestClient, settings: Settings) -> None:
    exam_day = (date.today() + timedelta(days=12)).isoformat()
    client.post("/api/subjects", json={"name": "Mathematik", "course_type": "basic"})
    subject = client.post(
        "/api/subjects/mathematik/exams", json={"title": "Klausur Nr. 2", "exam_date": exam_day}
    ).json()
    exam_id = subject["exams"][0]["id"]

    # Material: upload, read, assign, check an uncertain reading.
    response = client.post(
        "/api/subjects/mathematik/materials",
        files=[
            ("upload", ("seite1.png", png_bytes(), "image/png")),
            ("upload", ("seite2.png", png_bytes(), "image/png")),
        ],
        data={"kind": "other"},
    )
    assert response.status_code == 201, response.text
    material = response.json()
    assert material["status"] == "queued"
    run(settings)
    material = client.get(f"/api/materials/{material['id']}").json()
    assert material["status"] == "ready"
    assert material["title"] == "Hefteintrag Kettenregel"
    assert material["kind"] == "notes"
    assert material["page_count"] == 2
    assert material["files"] == ["01.png", "02.png"]
    assert [t["title"] for t in material["topics"]] == ["Produkt- und Kettenregel"]
    assert material["uncertain"][0]["read"] == "0,35"
    material = client.post(f"/api/materials/{material['id']}/readings/0", json={"value": "0,35"}).json()
    assert material["uncertain"] == []
    assert "Wachstumskonstante k = 0,35" in material["text"]
    assert client.get(f"/api/materials/{material['id']}/files/01.png").status_code == 200
    assert client.get(f"/api/materials/{material['id']}/files/../x").status_code == 404

    # Specs: a PDF with a text layer is read without a model, topics are derived.
    spec_text = "Leitidee Funktionaler Zusammenhang " * 12
    response = client.post(
        "/api/subjects/mathematik/specs",
        data={"title": "Bildungsplan Mathematik"},
        files={"upload": ("bp.pdf", text_pdf(spec_text), "application/pdf")},
    )
    assert response.status_code == 201, response.text
    run(settings)
    specs = client.get("/api/subjects/mathematik/specs").json()
    assert specs[0]["status"] == "ready", specs
    topics = {t["title"]: t for t in client.get("/api/subjects/mathematik/topics").json()}
    assert set(topics) == {
        "Produkt- und Kettenregel",
        "Extrem- und Wendepunkte",
        "Wachstumsvorgänge modellieren",
    }
    chain = topics["Produkt- und Kettenregel"]
    assert chain["in_specs"] and chain["material_count"] == 1 and chain["status"] == "new"
    assert topics["Wachstumsvorgänge modellieren"]["status"] == "open"

    # Exam topics.
    assert client.put(f"/api/exams/{exam_id}/topics", json={"topic_ids": [chain["id"]]}).json() == [
        chain["id"]
    ]

    # Topic text is written on first open; a question about a passage gets an answer.
    topic = client.get(f"/api/topics/{chain['id']}").json()
    assert topic["text_status"] == "queued"
    run(settings)
    topic = client.get(f"/api/topics/{chain['id']}").json()
    assert topic["text_status"] == "ready" and "## Kettenregel" in topic["text"]
    assert (topic["position"], topic["total"]) == (1, 1)
    note = client.post(
        f"/api/topics/{chain['id']}/notes",
        json={"quote": "Die innere Funktion", "question": "Warum?", "block_index": 2},
    ).json()
    assert note["answer"]
    assert client.post(f"/api/notes/{note['id']}/flashcard").json() == {"created": True}
    assert client.post(f"/api/notes/{note['id']}/flashcard").json() == {"created": False}

    # Multiple choice quiz.
    quiz = client.post(f"/api/topics/{chain['id']}/quizzes", json={"kind": "choice"}).json()
    assert quiz["status"] == "preparing"
    run(settings)
    quiz = client.get(f"/api/quizzes/{quiz['id']}").json()
    assert quiz["status"] == "active" and len(quiz["items"]) == 10
    assert quiz["items"][0]["correct_index"] is None  # not revealed before answering
    right = [_fake_right_option(item) for item in quiz["items"][:2]]
    first = client.post(f"/api/quizzes/{quiz['id']}/items/1/answer", json={"choice": right[0]}).json()
    assert first["result"] == "correct" and first["correct_index"] == right[0]
    wrong = (right[1] + 1) % 4
    second = client.post(f"/api/quizzes/{quiz['id']}/items/2/answer", json={"choice": wrong}).json()
    assert second["result"] == "wrong" and second["misconception"]
    again = client.post(f"/api/quizzes/{quiz['id']}/items/2/answer", json={"choice": right[1]})
    assert again.status_code == 409
    assert client.post(f"/api/quizzes/{quiz['id']}/items/2/explain").json()["answer"]
    quiz = client.post(f"/api/quizzes/{quiz['id']}/items/2/similar").json()
    assert len(quiz["items"]) == 11
    for item in quiz["items"][2:]:
        choice = _fake_right_option(item)
        client.post(f"/api/quizzes/{quiz['id']}/items/{item['position']}/answer", json={"choice": choice})
    assert client.get(f"/api/quizzes/{quiz['id']}").json()["status"] == "done"
    status = {t["title"]: t for t in client.get("/api/subjects/mathematik/topics").json()}
    assert status["Produkt- und Kettenregel"]["status"] == "solid"
    assert status["Produkt- und Kettenregel"]["last_answered"] == 11
    recent = client.get("/api/subjects/mathematik/quizzes").json()
    assert recent[0]["answered"] == 11

    # Free text quiz with feedback and a second revision.
    text_quiz = client.post(f"/api/topics/{chain['id']}/quizzes", json={"kind": "text"}).json()
    run(settings)
    text_quiz = client.get(f"/api/quizzes/{text_quiz['id']}").json()
    assert len(text_quiz["items"]) == 3
    # The criteria would give the solution away, so they only appear with the feedback.
    assert "criteria" not in text_quiz["items"][0] and not text_quiz["items"][0]["criteria_feedback"]
    item = client.post(
        f"/api/quizzes/{text_quiz['id']}/items/1/answer", json={"text": "Die Kettenregel ..."}
    ).json()
    assert item["revision"] == 1 and item["result"] == "partial"
    assert [c["status"] for c in item["criteria_feedback"]] == ["solid", "unsure"]
    item = client.post(
        f"/api/quizzes/{text_quiz['id']}/items/1/answer", json={"text": "Zweite Fassung"}
    ).json()
    assert item["revision"] == 2

    # Flashcards: one from the note, one from the wrong answer, both due tomorrow.
    summary = client.get("/api/subjects/mathematik/flashcards/summary").json()
    assert summary["total"] == 2 and summary["due"] == 0
    assert date.today().isoformat() in summary["practiced_days"]
    card = summary["latest"]
    reviewed = client.post(f"/api/flashcards/{card['id']}/review", json={"rating": "unsure"}).json()
    assert reviewed["due_date"] == (date.today() + timedelta(days=3)).isoformat()

    # Mock exam: generated, solution hidden until a submission arrives, then corrected.
    mock = client.post("/api/subjects/mathematik/mock-exams", json={"duration_minutes": 45}).json()
    run(settings)
    detail = client.get(f"/api/mock-exams/{mock['id']}").json()
    assert detail["status"] == "ready" and "Aufgabe 1" in detail["tasks"]
    assert detail["solution"] == ""
    response = client.post(
        f"/api/mock-exams/{mock['id']}/submission",
        files=[("upload", ("loesung.jpg", png_bytes(), "image/jpeg"))],
    )
    assert response.status_code == 200, response.text
    run(settings)
    detail = client.get(f"/api/mock-exams/{mock['id']}").json()
    assert detail["status"] == "corrected"
    assert detail["solution"] and detail["correction"] and detail["submission_files"] == 1

    # Overview numbers.
    overview = client.get("/api/subjects/mathematik").json()
    assert overview["material_count"] == 1 and overview["topic_count"] == 3

    # Deleting material removes its folder.
    folder = settings.data_dir / "subjects" / "mathematik" / "material" / str(material["id"])
    assert folder.is_dir()
    assert client.delete(f"/api/materials/{material['id']}").status_code == 204
    assert not folder.exists()


def test_uploads_are_validated(client: TestClient) -> None:
    client.post("/api/subjects", json={"name": "Deutsch"})
    response = client.post(
        "/api/subjects/deutsch/materials", files=[("upload", ("x.exe", b"MZ", "application/x"))]
    )
    assert response.status_code == 415
    response = client.post(
        "/api/subjects/deutsch/materials",
        files=[
            ("upload", ("a.pdf", b"%PDF-", "application/pdf")),
            ("upload", ("b.pdf", b"%PDF-", "application/pdf")),
        ],
    )
    assert response.status_code == 422
    assert client.get("/api/subjects/deutsch/materials").json() == []


def test_failed_reading_is_reported(client: TestClient, settings: Settings) -> None:
    client.post("/api/subjects", json={"name": "Biologie"})
    response = client.post(
        "/api/subjects/biologie/materials",
        files=[("upload", ("kaputt.png", b"not an image", "image/png"))],
    )
    material = response.json()
    run(settings)
    material = client.get(f"/api/materials/{material['id']}").json()
    assert material["status"] == "failed" and "Cannot read image" in material["error"]


def test_spec_links_are_admin_only(client: TestClient) -> None:
    client.post("/api/subjects", json={"name": "Englisch"})
    response = client.post(
        "/api/subjects/englisch/specs",
        data={"title": "BP", "url": "https://example.org/bp.pdf"},
        headers={"Remote-User": "student"},
    )
    assert response.status_code == 403


def test_other_users_do_not_see_my_quizzes(client: TestClient, settings: Settings) -> None:
    client.post("/api/subjects", json={"name": "Geschichte"})
    topic = client.post("/api/subjects/geschichte/topics", json={"title": "Weimarer Republik"}).json()
    quiz = client.post(f"/api/topics/{topic['id']}/quizzes", json={"kind": "choice"}).json()
    assert client.get(f"/api/quizzes/{quiz['id']}", headers={"Remote-User": "other"}).status_code == 404


def test_starting_a_waiting_quiz_again_reuses_it(client: TestClient, settings: Settings) -> None:
    client.post("/api/subjects", json={"name": "Geschichte"})
    topic = client.post("/api/subjects/geschichte/topics", json={"title": "Weimarer Republik"}).json()
    first = client.post(f"/api/topics/{topic['id']}/quizzes", json={"kind": "choice"}).json()
    again = client.post(f"/api/topics/{topic['id']}/quizzes", json={"kind": "choice"}).json()
    text = client.post(f"/api/topics/{topic['id']}/quizzes", json={"kind": "text"}).json()
    assert again["id"] == first["id"] and text["id"] != first["id"]
    run(settings)
    assert client.get(f"/api/quizzes/{first['id']}").json()["status"] == "active"
    later = client.post(f"/api/topics/{topic['id']}/quizzes", json={"kind": "choice"}).json()
    assert later["id"] != first["id"]


def test_only_the_trusted_proxy_gets_through(tmp_path: Path) -> None:
    settings = Settings(
        _env_file=None,
        data_dir=tmp_path / "data",
        run_worker=False,
        trusted_proxies="10.0.0.5, 192.168.8.0/24",
    )
    app = create_app(settings)
    header = {"Remote-User": "tochter"}
    outsider = TestClient(app, client=("10.0.0.6", 40000))
    assert outsider.get("/api/me", headers=header).status_code == 403
    assert outsider.get("/api/health").status_code == 200
    assert TestClient(app, client=("10.0.0.5", 40000)).get("/api/me", headers=header).status_code == 200
    assert TestClient(app, client=("192.168.8.20", 40000)).get("/api/me", headers=header).status_code == 200


def test_empty_variables_count_as_unset(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("LERNRAUM_LLM_PROVIDER", "")
    monkeypatch.setenv("LERNRAUM_CLAUDE_CLI_MODEL", "")
    settings = Settings(_env_file=None, data_dir=tmp_path)
    assert settings.llm_provider == "fake" and settings.claude_cli_model is None


def _fake_right_option(item: dict) -> int:
    """The fake provider asks for the derivative of x^(n+1); the options are shuffled."""
    number = int(re.search(r"Platzhalterfrage (\d+)", item["prompt"]).group(1))
    return item["options"].index(f"$f'(x) = {number + 1}x^{number}$")


def test_options_that_give_the_answer_away_are_dropped() -> None:
    def options(right: str, *wrong: str) -> list[dict]:
        return [{"text": right, "correct": True}] + [{"text": text, "correct": False} for text in wrong]

    assert _gives_answer_away(
        options(
            "Weil die Sprintgeschwindigkeit beim Absprung in Weite umgesetzt wird", "Kraft", "Mut", "Glück"
        )
    )
    assert _gives_answer_away(options("$v = s/t$", "Weg mal Zeit", "Zeit durch Weg", "Weg plus Zeit"))
    assert not _gives_answer_away(options("$v = s/t$", "$v = s \\cdot t$", "$v = t/s$", "$v = s + t$"))
    assert not _gives_answer_away(
        options("Im Zytoplasma", "In den Mitochondrien", "Im Zellkern", "Am Ribosom")
    )


def test_flashcard_from_a_marked_passage(client: TestClient) -> None:
    client.post("/api/subjects", json={"name": "Biologie"})
    topic = client.post("/api/subjects/biologie/topics", json={"title": "Zellatmung"}).json()
    draft = client.post(
        f"/api/topics/{topic['id']}/flashcard-draft", json={"quote": "Glykolyse im Zytoplasma"}
    ).json()
    assert draft["front"] and draft["back"]
    # The draft is only a proposal; the learner saves what she has edited.
    assert client.get("/api/subjects/biologie/flashcards/summary").json()["total"] == 0
    created = client.post(
        f"/api/topics/{topic['id']}/flashcards",
        json={"front": "Wo läuft die Glykolyse ab?", "back": draft["back"]},
    )
    assert created.status_code == 201
    summary = client.get("/api/subjects/biologie/flashcards/summary").json()
    assert summary["total"] == 1 and summary["latest"]["origin"] == "manual"
    assert summary["latest"]["front"] == "Wo läuft die Glykolyse ab?"
    empty = client.post(f"/api/topics/{topic['id']}/flashcards", json={"front": " ", "back": "x"})
    assert empty.status_code == 422


def test_subject_colors(client: TestClient) -> None:
    assert (
        client.post("/api/subjects", json={"name": "Chemie", "color": "#3A7BD5"}).json()["color"] == "#3a7bd5"
    )
    assert client.patch("/api/subjects/chemie", json={"color": "green"}).json()["color"] == "green"
    assert client.patch("/api/subjects/chemie", json={"color": "#12345"}).status_code == 422
    assert client.patch("/api/subjects/chemie", json={"color": "red"}).status_code == 422


def test_llm_settings(client: TestClient, settings: Settings) -> None:
    body = client.get("/api/settings/llm").json()
    assert body["default_provider"] == "fake"
    assert {p["name"] for p in body["providers"]} == {"fake", "claude_cli", "anthropic", "openai_compatible"}
    body = client.put(
        "/api/settings/llm",
        json={"default_provider": "fake", "task_providers": {"ingest_material": "anthropic"}},
    ).json()
    assert body["effective"]["ingest_material"] == "anthropic"
    assert body["effective"]["explain"] == "fake"
    assert client.put("/api/settings/llm", json={"default_provider": "nope"}).status_code == 422

    test = client.post("/api/settings/llm/test", json={"provider": "fake"}).json()
    assert test["ok"] is True and test["answer"] == "OK"
    test = client.post("/api/settings/llm/test", json={"provider": "anthropic"}).json()
    assert test["ok"] is False and "API_KEY" in test["error"]

    body = client.get("/api/settings/llm").json()
    assert body["calls_this_week"] == 2 and body["failures"][0]["provider"] == "anthropic"
    assert client.get("/api/settings/llm", headers={"Remote-User": "student"}).status_code == 403


def test_model_failure_becomes_502(client: TestClient) -> None:
    client.put("/api/settings/llm", json={"default_provider": "openai_compatible"})
    client.post("/api/subjects", json={"name": "Physik"})
    response = client.post("/api/subjects/physik/ask", json={"question": "Was ist Energie?"})
    assert response.status_code == 502
    assert "Model request failed" in response.json()["detail"]
