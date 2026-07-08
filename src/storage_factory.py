from __future__ import annotations

from .config import Settings
from .storage import Storage
from .storage_mirror import MirroredStorage
from .storage_sheets import GoogleSheetsExporter, GoogleSheetsStorage
from .storage_supabase import SupabaseStorage


def build_storage(settings: Settings) -> Storage:
    if settings.storage_backend == "sheets":
        return GoogleSheetsStorage(settings)
    if settings.storage_backend == "supabase":
        primary = SupabaseStorage(settings)
        if settings.google_sheets_export_enabled:
            return MirroredStorage(primary=primary, mirror=GoogleSheetsExporter(settings))
        return primary

    raise RuntimeError(f"Unsupported storage backend: {settings.storage_backend}")
