from thai_bot.drive_client import FakeDrive, ensure_year_month, file_exists, upload_bytes


def test_ensure_year_month_creates_nested_folders():
    drive = FakeDrive(root_id="root")
    folder = ensure_year_month(drive, "root", 2025, 11)
    assert drive.folder_name(folder) == "11"
    assert drive.folder_name(drive.parent_id(folder)) == "2025"


def test_upload_skips_when_file_exists():
    drive = FakeDrive(root_id="root")
    month = ensure_year_month(drive, "root", 2025, 11)
    first = upload_bytes(drive, month, "Thainara 2025-11.pdf", b"%PDF-1", "application/pdf")
    second = upload_bytes(drive, month, "Thainara 2025-11.pdf", b"%PDF-2", "application/pdf")
    assert first is not None
    assert second is None
    assert file_exists(drive, month, "Thainara 2025-11.pdf")
    assert drive.file_bytes(month, "Thainara 2025-11.pdf") == b"%PDF-1"
