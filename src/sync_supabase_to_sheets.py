from __future__ import annotations

from .config import load_settings
from .storage_sheets import GoogleSheetsExporter
from .storage_supabase import SupabaseStorage


def sync_all_orders(settings, storage: SupabaseStorage | None = None, exporter: GoogleSheetsExporter | None = None) -> int:
    storage = storage or SupabaseStorage(settings)
    exporter = exporter or GoogleSheetsExporter(settings)
    exporter.setup()
    rows = storage.list_all_orders()
    for row in rows:
        exporter.export_order(row)
    return len(rows)


def main() -> None:
    settings = load_settings()
    if settings.storage_backend != "supabase":
        raise RuntimeError("sync_supabase_to_sheets requires STORAGE_BACKEND=supabase")
    count = sync_all_orders(settings)
    print(f"Exported {count} orders to Google Sheets")


if __name__ == "__main__":
    main()
