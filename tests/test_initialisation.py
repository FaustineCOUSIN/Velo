import json
from types import SimpleNamespace

import pytest

from velo import initialisation


@pytest.fixture
def references(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    names = ("station_information", "system_information", "vehicle_types")
    urls = {name: f"https://exemple.test/{name}.json" for name in names}
    feeds = [{"name": name, "url": url} for name, url in urls.items()]
    index = SimpleNamespace(
        status_code=200,
        content=json.dumps({"data": {"en": {"feeds": feeds}}}).encode("utf-8"),
    )
    payloads = {url: f'{{"feed": "{name}"}}'.encode() for name, url in urls.items()}

    def mock_get(url):
        if url == "https://media.ilevia.fr/opendata/gbfs.json":
            return index
        return SimpleNamespace(status_code=200, content=payloads[url])

    monkeypatch.setattr(initialisation.requests, "get", mock_get)
    return {f"{name}.json": payloads[url] for name, url in urls.items()}


def test_init_creates_configuration_and_references(tmp_path, references):
    initialisation.init()

    assert (tmp_path / ".config" / "config.yaml").is_file()
    for filename, payload in references.items():
        assert (tmp_path / "dataVLille" / filename).read_bytes() == payload


def test_download_writes_to_requested_directory(tmp_path, references):
    initialisation.init()
    destination = tmp_path / "destination"
    destination.mkdir()

    initialisation.telechargerFichier(destination)

    for filename, payload in references.items():
        assert (destination / filename).read_bytes() == payload
