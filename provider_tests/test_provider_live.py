import json
import os
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_LIVE_HTTP_TESTS") != "1",
    reason="Set RUN_LIVE_HTTP_TESTS=1 to run live HTTP integration tests",
)


def _load_test_environment():
    env_file = Path(__file__).resolve().parents[1] / ".env.test"
    if not env_file.is_file():
        raise FileNotFoundError("Live HTTP tests require the repository .env.test")

    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if value[:1] == value[-1:] and value.startswith(("'", '"')):
            value = value[1:-1]
        os.environ[key] = value


def test_live_match_and_metadata(monkeypatch):
    _load_test_environment()

    from jav_provider import app as provider_app
    from jav_provider.config import ConfigManager
    from jav_provider.service import ProviderService

    monkeypatch.setattr(
        provider_app,
        "service",
        ProviderService(ConfigManager()),
    )
    client = TestClient(provider_app.app)

    match_path = "/match"
    match_payload = {
        "name": "JBD-226",
        "filename": "JBD-226.mp4",
        "lang": "ja",
    }
    print("LIVE request: POST {}".format(match_path))
    print(json.dumps(match_payload, ensure_ascii=False, indent=2))
    match_response = client.post(match_path, json=match_payload)
    assert match_response.status_code == 200
    match_body = match_response.json()
    print("LIVE /match response:")
    print(json.dumps(match_body, ensure_ascii=False, indent=2))
    results = match_body["MediaContainer"]["Metadata"]
    match = next(iter(results), None)
    assert match is not None, "Live metadata search returned no matches"

    metadata_path = "/metadata/{}?lang=ja".format(
        quote(match["ratingKey"], safe=""))
    print("LIVE request: GET {}".format(metadata_path))
    metadata_response = client.get(metadata_path)
    assert metadata_response.status_code == 200
    metadata_body = metadata_response.json()
    print("LIVE /metadata response:")
    print(json.dumps(metadata_body, ensure_ascii=False, indent=2))
    metadata = metadata_body["MediaContainer"]["Metadata"][0]
    assert metadata["title"]
    assert metadata["originallyAvailableAt"]
