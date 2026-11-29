import os
import shutil

from resources.lib.backup_engine import BackupArchiveError, iter_backup_entries
from resources.lib.destination import DestinationError, validate_backup_destination


FREE_SPACE_BUFFER_BYTES = 64 * 1024 * 1024


class BackupPreflightError(RuntimeError):
    pass


def _require_readable_directory(path, label):
    if not os.path.isdir(path):
        raise BackupPreflightError(f"Required {label} path is missing: {path}")
    if not os.access(path, os.R_OK | os.X_OK):
        raise BackupPreflightError(f"Required {label} path is not readable: {path}")
    return path


def run_backup_preflight(
    runtime_paths,
    destination_state,
    disk_usage=shutil.disk_usage,
    safety_buffer_bytes=FREE_SPACE_BUFFER_BYTES,
):
    if not destination_state["is_ready"]:
        raise BackupPreflightError(destination_state["error"])

    try:
        destination_path = validate_backup_destination(destination_state["path"])
    except DestinationError as exc:
        raise BackupPreflightError(str(exc))

    userdata_path = _require_readable_directory(runtime_paths["userdata"], "userdata")
    addons_path = _require_readable_directory(runtime_paths["addons"], "addons")

    destination = os.path.realpath(destination_path)
    source_bytes = 0
    file_count = 0
    for root, path in (("userdata", userdata_path), ("addons", addons_path)):
        resolved = os.path.realpath(path)
        try:
            common = os.path.commonpath([resolved, destination])
        except ValueError:
            common = None  # Separate Windows volumes.
        if common is not None and os.path.normcase(common) == os.path.normcase(resolved):
            raise BackupPreflightError(f"Choose a backup destination outside {path}: {destination_path}")
        try:
            for entry in iter_backup_entries(root, path):
                source_bytes += entry["size"]
                file_count += 1
        except BackupArchiveError as exc:
            raise BackupPreflightError(str(exc)) from exc
    required_bytes = source_bytes + safety_buffer_bytes

    try:
        free_bytes = disk_usage(destination_path).free
    except OSError as exc:
        raise BackupPreflightError(
            f"Could not read destination free space: {destination_path} ({exc})"
        )

    if free_bytes < required_bytes:
        raise BackupPreflightError(
            f"Not enough free space at backup destination: {destination_path}"
        )

    return {
        "destination_path": destination_path,
        "file_count": file_count,
        "free_bytes": free_bytes,
        "required_bytes": required_bytes,
        "source_bytes": source_bytes,
    }
