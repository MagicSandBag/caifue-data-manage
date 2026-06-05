import argparse
import os
import shutil
import tempfile
from datetime import datetime
from pathlib import Path

import httpx


DEFAULT_SPACE_URL = "https://hanskk-caishang.hf.space"


def _headers(token: str) -> dict[str, str]:
    return {"X-Admin-Token": token}


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _check_response(response: httpx.Response) -> None:
    if response.is_success:
        return
    try:
        detail = response.json()
    except Exception:
        detail = response.text
    raise RuntimeError(f"HTTP {response.status_code}: {detail}")


def download(space_url: str, token: str, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        db_response = client.get(f"{space_url.rstrip('/')}/api/admin/backup/db", headers=_headers(token))
        _check_response(db_response)
        db_path = output_dir / f"caishang-{_timestamp()}.db"
        db_path.write_bytes(db_response.content)
        print(f"saved database: {db_path}")

        uploads_response = client.get(f"{space_url.rstrip('/')}/api/admin/backup/uploads", headers=_headers(token))
        _check_response(uploads_response)
        uploads_path = output_dir / f"caishang-uploads-{_timestamp()}.zip"
        uploads_path.write_bytes(uploads_response.content)
        print(f"saved uploads: {uploads_path}")


def upload(space_url: str, token: str, db_path: Path, uploads_dir: Path | None) -> None:
    if not db_path.exists():
        raise FileNotFoundError(f"database not found: {db_path}")

    with httpx.Client(timeout=180.0, follow_redirects=True) as client:
        with db_path.open("rb") as file_obj:
            response = client.post(
                f"{space_url.rstrip('/')}/api/admin/restore/db",
                headers=_headers(token),
                files={"file": (db_path.name, file_obj, "application/vnd.sqlite3")},
            )
        _check_response(response)
        print(response.json())

        if uploads_dir and uploads_dir.exists():
            with tempfile.TemporaryDirectory() as tmp:
                archive_base = Path(tmp) / "uploads"
                archive_path = Path(shutil.make_archive(str(archive_base), "zip", uploads_dir))
                with archive_path.open("rb") as file_obj:
                    response = client.post(
                        f"{space_url.rstrip('/')}/api/admin/restore/uploads",
                        headers=_headers(token),
                        files={"file": (archive_path.name, file_obj, "application/zip")},
                    )
            _check_response(response)
            print(response.json())


def main() -> None:
    parser = argparse.ArgumentParser(description="Sync Caishang Space SQLite data and uploads.")
    parser.add_argument("mode", choices=["download", "upload"])
    parser.add_argument("--space-url", default=os.getenv("CAISHANG_SPACE_URL", DEFAULT_SPACE_URL))
    parser.add_argument("--token", default=os.getenv("CAISHANG_ADMIN_TOKEN"), required=not os.getenv("CAISHANG_ADMIN_TOKEN"))
    parser.add_argument("--db", type=Path, default=Path("data/caishang.db"))
    parser.add_argument("--uploads", type=Path, default=Path("uploads"))
    parser.add_argument("--output-dir", type=Path, default=Path("space-backups"))
    args = parser.parse_args()

    if args.mode == "download":
        download(args.space_url, args.token, args.output_dir)
    else:
        upload(args.space_url, args.token, args.db, args.uploads)


if __name__ == "__main__":
    main()
