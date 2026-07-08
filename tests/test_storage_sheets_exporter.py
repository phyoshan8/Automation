from pathlib import Path

from src.config import Settings
from src.storage_sheets import GoogleSheetsExporter, HEADERS


class FakeWorksheet:
    def __init__(self, existing_rows=None):
        self.rows = [HEADERS.copy(), *(existing_rows or [])]
        self.updated = []
        self.appended = []

    def get_all_values(self):
        return [row.copy() for row in self.rows]

    def update(self, cell_range, values):
        self.updated.append((cell_range, values))

    def append_row(self, values, value_input_option=None):
        self.appended.append((values, value_input_option))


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


def _row(order_id: str, customer_name: str) -> dict[str, str]:
    row = {header: "" for header in HEADERS}
    row["ID"] = order_id
    row["Customer Name"] = customer_name
    return row


def test_export_order_appends_new_row():
    worksheet = FakeWorksheet()
    exporter = GoogleSheetsExporter(_settings(), worksheet=worksheet)

    exporter.export_order(_row("C-0001", "Aye"))

    assert worksheet.appended == [([_row("C-0001", "Aye").get(header, "") for header in HEADERS], "USER_ENTERED")]
    assert worksheet.updated == []


def test_export_order_updates_existing_row_by_id():
    existing = [_row("C-0001", "Old").get(header, "") for header in HEADERS]
    worksheet = FakeWorksheet(existing_rows=[existing])
    exporter = GoogleSheetsExporter(_settings(), worksheet=worksheet)

    exporter.export_order(_row("C-0001", "New"))

    assert worksheet.updated == [(
        "A2:P2",
        [[_row("C-0001", "New").get(header, "") for header in HEADERS]],
    )]
    assert worksheet.appended == []
