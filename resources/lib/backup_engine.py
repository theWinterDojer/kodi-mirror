import json
import os
import zipfile
from datetime import datetime

from resources.lib.constants import ADDON_ID, ARCHIVE_MANIFEST_NAME, ARCHIVE_ROOTS


ARCHIVE_COMPRESSION_LEVEL = 6
ARCHIVE_FILENAME_PREFIX = "KodiBackup"
EXCLUDED_BACKUP_PATHS = {
    "userdata": (os.path.join("addon_data", ADDON_ID),),
    "addons": (),
}


class BackupArchiveError(RuntimeError):
    pass


def _is_excluded_backup_path(root_name, relative_path):
    normalized_path = os.path.normpath(relative_path or "")
    if normalized_path in ("", "."):
        return False

    for excluded_prefix in EXCLUDED_BACKUP_PATHS.get(root_name, ()):
        normalized_prefix = os.path.normpath(excluded_prefix)
        if normalized_path == normalized_prefix:
            return True
        if normalized_path.startswith(normalized_prefix + os.sep):
            return True
    return False


def iter_backup_entries(root_name, source_root):
    def raise_walk_error(exc):
        raise BackupArchiveError(f"Could not read source path: {exc}") from exc

    for current_root, dirnames, filenames in os.walk(source_root, onerror=raise_walk_error):
        relative_root = os.path.relpath(current_root, source_root)
        if relative_root == ".":
            relative_root = ""

        dirnames[:] = [
            dirname
            for dirname in dirnames
            if not _is_excluded_backup_path(
                root_name,
                os.path.join(relative_root, dirname) if relative_root else dirname,
            )
        ]
        filenames.sort()
        for filename in filenames:
            relative_path = os.path.join(relative_root, filename) if relative_root else filename
            if _is_excluded_backup_path(root_name, relative_path):
                continue
            source_path = os.path.join(current_root, filename)
            archive_path = f"{root_name}/{relative_path.replace(os.sep, '/')}"
            try:
                file_size = os.path.getsize(source_path)
            except OSError as exc:
                raise BackupArchiveError(
                    f"Could not read source file for backup: {source_path} ({exc})"
                )

            yield {"source_path": source_path, "archive_path": archive_path, "size": file_size}


def collect_backup_entries(runtime_paths):
    entries = [
        entry
        for root in ARCHIVE_ROOTS
        for entry in iter_backup_entries(root, runtime_paths[root])
    ]
    return {
        "entries": entries,
        "file_count": len(entries),
        "source_bytes": sum(entry["size"] for entry in entries),
    }


def _format_backup_filename(created_timestamp):
    normalized = created_timestamp.replace("Z", "+00:00")
    try:
        created_at = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise BackupArchiveError(f"Could not parse backup timestamp: {created_timestamp} ({exc})")

    return f"{ARCHIVE_FILENAME_PREFIX}-{created_at.strftime('%Y%m%d-%H%M%S')}.zip"


def create_backup_archive(destination_path, collected_entries, manifest):
    archive_name = _format_backup_filename(manifest["created_timestamp"])
    archive_path = os.path.join(destination_path, archive_name)

    created = False
    complete = False
    try:
        with open(archive_path, "xb") as output:
            created = True
            with zipfile.ZipFile(
                output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=ARCHIVE_COMPRESSION_LEVEL
            ) as archive:
                for entry in collected_entries["entries"]:
                    archive.write(entry["source_path"], entry["archive_path"])
                members = archive.infolist()
                final_manifest = dict(
                    manifest,
                    file_count=len(members),
                    uncompressed_byte_size=sum(member.file_size for member in members),
                )
                archive.writestr(ARCHIVE_MANIFEST_NAME, json.dumps(final_manifest, indent=2, sort_keys=True))
        complete = True
    except FileExistsError as exc:
        raise BackupArchiveError(f"Backup archive already exists: {archive_path}") from exc
    except (OSError, ValueError, zipfile.BadZipFile, zipfile.LargeZipFile) as exc:
        raise BackupArchiveError(f"Could not create backup archive: {archive_path} ({exc})") from exc
    finally:
        if created and not complete:
            try:
                os.remove(archive_path)
            except OSError as exc:
                raise BackupArchiveError(f"Could not remove incomplete backup: {archive_path} ({exc})") from exc

    return archive_path, final_manifest
