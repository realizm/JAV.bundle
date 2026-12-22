from datetime import datetime
from types import SimpleNamespace

from fastapi.testclient import TestClient

from jav_provider import app as provider_app
from jav_provider.config import ConfigManager
from jav_provider.version import VERSION
from agents.types import Metadata


client = TestClient(provider_app.app)


def test_provider_descriptor_exists_and_config_endpoints_are_removed():
    root = client.get("/")
    assert root.status_code == 200
    assert "MediaProvider" in root.json()
    assert client.get("/config").status_code == 404
    assert client.post("/config", json={"proxy": "http://proxy"}).status_code == 404


def test_config_reads_environment(monkeypatch):
    monkeypatch.setenv("PROXY", "http://127.0.0.1:7890")
    monkeypatch.setenv("DMM_ENABLED", "false")
    monkeypatch.setenv("JAV_PROXY", "http://legacy-proxy")
    monkeypatch.setenv("JAV_DMM_ENABLED", "true")
    config = ConfigManager()
    assert config.get("proxy") == "http://127.0.0.1:7890"
    assert config.get("dmm_enabled") is False


def test_root_declares_metadata_provider_features():
    response = client.get("/")
    assert response.status_code == 200
    provider = response.json()["MediaProvider"]
    assert provider["title"] == "JAV Metadata Provider"
    assert provider["version"] == str(VERSION)
    assert provider["identifier"].startswith("tv.plex.agents.custom.")
    assert provider["Types"] == [{
        "type": 1,
        "Scheme": [{"scheme": provider["identifier"]}],
    }]
    assert provider["Feature"] == [
        {"type": "metadata", "key": "/metadata"},
        {"type": "match", "key": "/match"},
    ]


def test_individual_provider_route_and_identifier(monkeypatch):
    class FakeService:
        def match(self, name, filename, directory, lang):
            return [SimpleNamespace(
                id="JBD-226|DMM.mono_dvd_jbd226",
                title="JBD-226 Test Title",
                year="2018",
                thumb=None,
            )]

        def metadata(self, metadata_id, lang):
            metadata = Metadata()
            metadata.title = "JBD-226 Test Title"
            metadata.release_date = datetime(2018, 6, 7)
            return metadata

    monkeypatch.setitem(
        provider_app.source_services, "dmm", FakeService())
    descriptor_response = client.get("/dmm")
    assert descriptor_response.status_code == 200
    descriptor = descriptor_response.json()["MediaProvider"]
    assert descriptor["identifier"] == provider_app.PROVIDER_ID + ".dmm"
    assert descriptor["title"] == "DMM Metadata Provider"
    assert descriptor["version"] == str(VERSION)
    assert descriptor["Feature"] == [
        {"type": "metadata", "key": "/metadata"},
        {"type": "match", "key": "/match"},
    ]

    response = client.post(
        "/dmm/match",
        json={"name": "JBD-226", "filename": "JBD-226.mp4"},
    )
    assert response.status_code == 200
    container = response.json()["MediaContainer"]
    item = container["Metadata"][0]
    assert container["identifier"] == descriptor["identifier"]
    assert item["guid"].startswith(descriptor["identifier"] + "://movie/")
    assert item["key"].startswith("/metadata/")

    duplicated_path_response = client.post(
        "/dmm/dmm/match",
        json={"name": "JBD-226", "filename": "JBD-226.mp4"},
    )
    assert duplicated_path_response.status_code == 404


def test_individual_provider_ignores_source_enabled_environment(monkeypatch):
    from jav_provider.service import ProviderService

    monkeypatch.setenv("DMM_ENABLED", "false")
    integrated = ProviderService()
    individual = ProviderService(individual_agent="DMM")

    assert "DMM" not in [agent.name for agent in integrated.agents]
    assert [agent.name for agent in individual.agents] == ["DMM"]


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
