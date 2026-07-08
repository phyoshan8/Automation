from pathlib import Path

from src.config import Settings
from src.sync_supabase_to_sheets import sync_all_orders


class FakeStorage:
    def list_all_orders(self):
        return [
            {"ID": "C-0001", "Customer Name": "Aye"},
            {"ID": "C-0002", "Customer Name": "Hla"},
        ]


class FakeExporter:
    def __init__(self):
        self.setup_called = False
        self.rows = []

    def setup(self):
        self.setup_called = True

    def export_order(self, row):
        self.rows.append(row)


def _settings() -> Settings:
    return Settings(
        telegram_bot_token="token",
        storage_backend="supabase",
        google_sheet_id="sheet-id",
        google_service_account_file=Path("service.json"),
        google_sheet_tab="Orders",
        timezone="Asia/Yangon",
        supabase_url="https://example.supabase.co",
        supabase_service_role_key="service-role",
        google_sheets_export_enabled=True,
    )


def test_sync_all_orders_exports_every_supabase_row():
    exporter = FakeExporter()

    count = sync_all_orders(_settings(), storage=FakeStorage(), exporter=exporter)

    assert count == 2
    assert exporter.setup_called is True
    assert [row["ID"] for row in exporter.rows] == ["C-0001", "C-0002"]
