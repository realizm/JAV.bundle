from datetime import datetime
from types import SimpleNamespace

from fastapi.testclient import TestClient

from jav_provider import app as provider_app
from jav_provider.config import ConfigManager
from agents.types import Metadata


client = TestClient(provider_app.app)


def test_provider_descriptor_exists_and_config_endpoints_are_removed():
    root = client.get("/")
    assert root.status_code == 200
    assert "MediaProvider" in root.json()
    assert client.get("/config").status_code == 404
    assert client.post("/config", json={"proxy": "http://proxy"}).status_code == 404


def test_config_reads_environment(monkeypatch):
    monkeypatch.setenv("JAV_PROXY", "http://127.0.0.1:7890")
    monkeypatch.setenv("JAV_DMM_ENABLED", "false")
    config = ConfigManager()
    assert config.get("proxy") == "http://127.0.0.1:7890"
    assert config.get("dmm_enabled") is False


def test_root_declares_metadata_provider_features():
    response = client.get("/")
    assert response.status_code == 200
    provider = response.json()["MediaProvider"]
    assert provider["title"] == "JAV Metadata Provider"
    assert provider["identifier"].startswith("tv.plex.agents.custom.")
    assert provider["Types"] == [{
        "type": 1,
        "Scheme": [{"scheme": provider["identifier"]}],
    }]
    assert provider["Feature"] == [
        {"type": "metadata", "key": "/metadata"},
        {"type": "match", "key": "/match"},
    ]


def test_match_returns_plex_metadata_shape(monkeypatch):
    class FakeService:
        def match(self, name, filename, directory, lang):
            return [SimpleNamespace(
                id="JBD-226|DMM.mono_dvd_jbd226",
                title="JBD-226 Test Title",
                year="2018",
                thumb="https://example.com/poster.jpg",
            )]

        def metadata(self, metadata_id, lang):
            metadata = Metadata()
            metadata.title = "JBD-226 Test Title"
            metadata.release_date = datetime(2018, 6, 7)
            return metadata

    monkeypatch.setattr(provider_app, "service", FakeService())
    response = client.post("/match", json={
        "name": "JBD-226",
        "filename": "JBD-226.mp4",
        "lang": "ja",
    })
    assert response.status_code == 200
    container = response.json()["MediaContainer"]
    assert container["identifier"] == provider_app.PROVIDER_ID
    assert container["size"] == 1
    item = container["Metadata"][0]
    assert item["type"] == "movie"
    assert item["title"] == "JBD-226 Test Title"
    assert item["guid"].startswith(provider_app.PROVIDER_ID + "://movie/")
    assert item["originallyAvailableAt"] == "2018-06-07"


def test_metadata_unknown_rating_key():
    response = client.get("/metadata/unknown|agent.id")
    assert response.status_code == 404
