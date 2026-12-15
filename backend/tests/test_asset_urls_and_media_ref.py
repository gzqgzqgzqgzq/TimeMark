import importlib
import sys
import types

import pytest


@pytest.fixture()
def media_modules(monkeypatch):
    fake_oss = types.ModuleType("app.core.storage.oss_client")
    fake_oss.parse_oss_uri = lambda uri: ("bucket-a", uri.split("/", 3)[-1])
    fake_oss.sign_get_url = lambda **kwargs: f"signed://{kwargs['bucket']}/{kwargs['key']}?exp={kwargs['expires']}"

    fake_config = types.ModuleType("app.core.config")
    fake_config.settings = types.SimpleNamespace(oss_signed_url_ttl_s=600)

    fake_models = types.ModuleType("app.core.storage.models")
    fake_models.AssetRow = object

    monkeypatch.setitem(sys.modules, "app.core.storage.oss_client", fake_oss)
    monkeypatch.setitem(sys.modules, "app.core.config", fake_config)
    monkeypatch.setitem(sys.modules, "app.core.storage.models", fake_models)

    sys.modules.pop("app.core.storage.media_ref", None)
    sys.modules.pop("app.core.storage.asset_urls", None)

    media_ref = importlib.import_module("app.core.storage.media_ref")
    asset_urls = importlib.import_module("app.core.storage.asset_urls")
    return media_ref, asset_urls


class DummyAsset:
    def __init__(self, **kwargs):
        self.id = kwargs.get("id", "asset_1")
        self.path = kwargs.get("path")
        self.storage_backend = kwargs.get("storage_backend")
        self.oss_bucket = kwargs.get("oss_bucket")
        self.oss_key = kwargs.get("oss_key")
        self.oss_version_id = kwargs.get("oss_version_id")


def test_resolve_media_ref_to_url(media_modules):
    media_ref, _ = media_modules
    assert media_ref.resolve_media_ref_to_url("https://example.com/a.jpg") == "https://example.com/a.jpg"
    assert media_ref.resolve_media_ref_to_url("oss://bucket-a/path/to/file.jpg", expires_s=120).startswith("signed://bucket-a/path/to/file.jpg?exp=120")
    assert media_ref.resolve_media_ref_to_url("local-file.jpg") is None


def test_asset_best_url_prefers_signed_oss_url_from_path(media_modules):
    _, asset_urls = media_modules
    asset = DummyAsset(path="oss://bucket-a/path/to/file.jpg")
    url = asset_urls.asset_best_url(asset)
    assert url == "signed://bucket-a/path/to/file.jpg?exp=600"


def test_asset_best_url_uses_backend_route_for_local_assets(media_modules):
    _, asset_urls = media_modules
    asset = DummyAsset(id="asset_local", path="/tmp/a.jpg", storage_backend="local")
    assert asset_urls.asset_best_url(asset, backend_prefix="/v1") == "/v1/assets/asset_local"


def test_oss_mapping_supports_explicit_bucket_and_key_fields(media_modules):
    _, asset_urls = media_modules
    asset = DummyAsset(storage_backend="oss", oss_bucket="bucket-a", oss_key="x/y.jpg", oss_version_id="v1")
    assert asset_urls._oss_mapping(asset) == ("bucket-a", "x/y.jpg", "v1")
