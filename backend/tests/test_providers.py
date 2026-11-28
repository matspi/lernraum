import io
from pathlib import Path

import pytest
from PIL import Image

from lernraum import files
from lernraum.llm import LlmError, LlmRequest, Task
from lernraum.llm.anthropic_api import AnthropicProvider
from lernraum.llm.openai_compatible import OpenAiCompatibleProvider
from lernraum.llm.service import extract_json


def _image(path: Path) -> Path:
    Image.new("RGB", (10, 10), "white").save(path, "JPEG")
    return path


def test_anthropic_body_carries_images_and_system(tmp_path: Path) -> None:
    provider = AnthropicProvider(api_key="k", model="m")
    request = LlmRequest(
        task=Task.INGEST_MATERIAL, system="sys", prompt="Lies.", files=(_image(tmp_path / "01.jpg"),)
    )
    body = provider.build_body(request)
    assert body["system"] == "sys" and body["model"] == "m"
    content = body["messages"][0]["content"]
    assert content[0]["type"] == "image" and content[0]["source"]["media_type"] == "image/jpeg"
    assert content[-1] == {"type": "text", "text": "Lies."}
    assert AnthropicProvider.parse_response({"content": [{"type": "text", "text": "A"}]}) == "A"
    with pytest.raises(LlmError):
        AnthropicProvider.parse_response({"content": []})


def test_anthropic_without_key_is_unavailable() -> None:
    provider = AnthropicProvider(api_key=None, model="m")
    assert provider.is_available() is False
    with pytest.raises(LlmError, match="API_KEY"):
        provider.complete(LlmRequest(task=Task.EXPLAIN, system="s", prompt="p"))


def test_openai_body_uses_data_urls(tmp_path: Path) -> None:
    provider = OpenAiCompatibleProvider(base_url="http://x/v1", api_key=None, model="m")
    request = LlmRequest(
        task=Task.INGEST_MATERIAL, system="sys", prompt="Lies.", files=(_image(tmp_path / "01.jpg"),)
    )
    body = provider.build_body(request)
    assert body["messages"][0] == {"role": "system", "content": "sys"}
    parts = body["messages"][1]["content"]
    assert parts[0]["text"] == "Lies."
    assert parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    text_only = provider.build_body(LlmRequest(task=Task.EXPLAIN, system="s", prompt="Hallo"))
    assert text_only["messages"][1]["content"] == "Hallo"
    reply = {"choices": [{"message": {"content": "B"}}]}
    assert OpenAiCompatibleProvider.parse_response(reply) == "B"


def test_extract_json_tolerates_fences_and_prose() -> None:
    assert extract_json('Hier:\n```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Antwort {"b": [1, 2]} fertig') == {"b": [1, 2]}
    with pytest.raises(LlmError):
        extract_json("keine Daten")


def test_uncertain_readings() -> None:
    text = "k = [[unsicher: 0,35 | 0,85]] und [[unsicher: a|b]]"
    readings = files.uncertain_readings(text)
    assert [(r["read"], r["alternative"]) for r in readings] == [("0,35", "0,85"), ("a", "b")]
    assert files.resolve_uncertain_reading(text, 1, "a") == "k = [[unsicher: 0,35 | 0,85]] und a"


def test_images_are_rotated_and_scaled(tmp_path: Path) -> None:
    original = tmp_path / "original" / "01.png"
    original.parent.mkdir()
    buffer = io.BytesIO()
    Image.new("RGB", (4000, 1000), "white").save(buffer, "PNG")
    original.write_bytes(buffer.getvalue())
    [prepared] = files.prepare_for_model([original], tmp_path / "model")
    with Image.open(prepared) as image:
        assert image.format == "JPEG" and max(image.size) == files.MODEL_IMAGE_EDGE
