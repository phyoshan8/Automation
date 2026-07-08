from pathlib import Path

from src.config import Settings
from src.storage_factory import build_storage


class DummySupabaseStorage:
    def __init__(self, settings):
        self.settings = settings


class DummyExporter:
    def __init__(self, settings):
        self.settings = settings


class DummySheetsStorage:
    def __init__(self, settings):
        self.settings = settings


def test_build_storage_returns_sheets_backend_for_sheets_settings(monkeypatch, tmp_path):
    monkeypatch.setattr("src.storage_factory.GoogleSheetsStorage", DummySheetsStorage)
    settings = Settings(
        telegram_bot_token="token",
        storage_backend="sheets",
        google_sheet_id="sheet-id",
        google_service_account_file=tmp_path / "service.json",
        google_sheet_tab="Orders",
        timezone="Asia/Yangon",
    )

    storage = build_storage(settings)

    assert isinstance(storage, DummySheetsStorage)


def test_build_storage_returns_supabase_backend_for_supabase_settings(monkeypatch):
    monkeypatch.setattr("src.storage_factory.SupabaseStorage", DummySupabaseStorage)
    settings = Settings(
        telegram_bot_token="token",
        storage_backend="supabase",
        google_sheet_id="",
        google_service_account_file=Path(),
        google_sheet_tab="Orders",
        timezone="Asia/Yangon",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-role",
    )

    storage = build_storage(settings)

    assert isinstance(storage, DummySupabaseStorage)


def test_build_storage_wraps_supabase_with_mirror_when_export_enabled(monkeypatch, tmp_path):
    monkeypatch.setattr("src.storage_factory.SupabaseStorage", DummySupabaseStorage)
    monkeypatch.setattr("src.storage_factory.GoogleSheetsExporter", DummyExporter)
    service_file = tmp_path / "service.json"
    service_file.write_text("{}")
    settings = Settings(
        telegram_bot_token="token",
        storage_backend="supabase",
        google_sheet_id="sheet-id",
        google_service_account_file=service_file,
        google_sheet_tab="Orders",
        timezone="Asia/Yangon",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-role",
        google_sheets_export_enabled=True,
    )

    storage = build_storage(settings)

    assert storage.__class__.__name__ == "MirroredStorage"
    assert isinstance(storage.primary, DummySupabaseStorage)
    assert isinstance(storage.mirror, DummyExporter)
