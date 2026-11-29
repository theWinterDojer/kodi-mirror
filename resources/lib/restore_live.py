import ntpath
import os
import posixpath
import shutil
import stat
import tempfile
import zipfile
import zlib

from resources.lib.constants import ADDON_ID, ARCHIVE_MANIFEST_NAME


REQUIRED_ARCHIVE_ROOTS = ("userdata", "addons")
EXCLUDED_RESTORE_PATHS = {
    "addons": (ADDON_ID,),
    "userdata": (os.path.join("addon_data", ADDON_ID),),
}
SKIPPED_SAMPLE_LIMIT = 10


class RestoreLiveError(RuntimeError):
    pass


LIVE_RESTORE_SKIP_EXCEPTIONS = (
    OSError,
    EOFError,
    NotImplementedError,
    zipfile.BadZipFile,
    zlib.error,
)


def _filesystem_path(path, platform_name=None):
    if platform_name is None:
        platform_name = os.name
    if platform_name != "nt":
        return os.path.normpath(path)

    absolute_path = ntpath.abspath(ntpath.normpath(path))
    if absolute_path.startswith("\\\\?\\"):
        return absolute_path
    if absolute_path.startswith("\\\\"):
        return "\\\\?\\UNC\\" + absolute_path[2:]
    return "\\\\?\\" + absolute_path


def _normalize_archive_member(name):
    normalized = (name or "").replace("\\", "/")
    if not normalized:
        raise RestoreLiveError("Backup archive contains an empty entry name.")

    if normalized.startswith("/"):
        raise RestoreLiveError(f"Backup archive entry is not safe to restore: {name}")

    for segment in normalized.split("/"):
        if segment in (".", "..") or (os.name == "nt" and ":" in segment):
            raise RestoreLiveError(f"Backup archive entry is not safe to restore: {name}")

    first_segment = normalized.split("/", 1)[0]
    if ":" in first_segment:
        raise RestoreLiveError(f"Backup archive entry is not safe to restore: {name}")

    normalized = posixpath.normpath(normalized)
    if normalized in ("", "."):
        return ""

    if normalized == ".." or normalized.startswith("../") or "/../" in normalized:
        raise RestoreLiveError(f"Backup archive entry is not safe to restore: {name}")

    return normalized


def _is_excluded_restore_path(root_name, relative_path):
    normalized_path = os.path.normcase(os.path.normpath(relative_path or ""))
    if normalized_path in ("", "."):
        return False

    for excluded_prefix in EXCLUDED_RESTORE_PATHS.get(root_name, ()):
        normalized_prefix = os.path.normcase(os.path.normpath(excluded_prefix))
        if normalized_path == normalized_prefix:
            return True
        if normalized_path.startswith(normalized_prefix + os.sep):
            return True
    return False


def _record_skip(summary, archive_path, target_path, reason):
    summary["skipped_file_count"] += 1
    if len(summary["skipped_entries"]) < SKIPPED_SAMPLE_LIMIT:
        summary["skipped_entries"].append(
            {
                "archive_path": archive_path,
                "target_path": target_path,
                "reason": str(reason),
            }
        )


def _check_destination(root, relative_path):
    current = root
    for part in relative_path.split(os.sep):
        current = os.path.join(current, part)
        try:
            info = os.lstat(_filesystem_path(current))
        except FileNotFoundError:
            break
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise OSError(f"Linked restore path: {current}")


def _copy_archive_member(source_handle, destination_path):
    destination_path = _filesystem_path(destination_path)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=os.path.dirname(destination_path), delete=False) as handle:
            temporary_path = handle.name
            shutil.copyfileobj(source_handle, handle, length=1024 * 1024)
        if os.name != "nt" and os.path.isfile(destination_path):
            shutil.copymode(destination_path, temporary_path)
        os.replace(temporary_path, destination_path)
        temporary_path = None
    finally:
        if temporary_path is not None:
            os.remove(temporary_path)


def apply_live_restore(runtime_paths, preflight, progress_callback=None):
    archive_path = preflight["archive_path"]
    target_root_paths = preflight["target_root_paths"]
    summary = {
        "restored_file_count": 0,
        "skipped_file_count": 0,
        "skipped_entries": [],
    }

    try:
        with zipfile.ZipFile(archive_path, "r") as archive:
            archive_infos = archive.infolist()
            members = []
            for archive_info in archive_infos:
                name = _normalize_archive_member(archive_info.filename)
                root_name, _, remainder = name.partition("/")
                if name == ARCHIVE_MANIFEST_NAME:
                    continue
                if root_name not in REQUIRED_ARCHIVE_ROOTS or (not remainder and not archive_info.is_dir()):
                    raise RestoreLiveError(f"Unsupported restore entry: {name}")
                if remainder:
                    members.append((archive_info, name, root_name, os.path.normpath(remainder)))

            total_entries = len(members)
            for entry_index, (archive_info, normalized_name, root_name, relative_path) in enumerate(members, 1):
                if progress_callback is not None:
                    progress_callback(entry_index, total_entries, archive_info.filename)
                if _is_excluded_restore_path(root_name, relative_path):
                    continue

                target_root = target_root_paths[root_name]
                destination_path = os.path.join(target_root, relative_path)
                if os.path.commonpath([target_root, destination_path]) != target_root:
                    raise RestoreLiveError(
                        f"Backup archive entry is not safe to restore: {normalized_name}"
                    )

                try:
                    _check_destination(target_root, relative_path)
                    if archive_info.is_dir():
                        os.makedirs(_filesystem_path(destination_path), exist_ok=True)
                        continue
                    if os.path.isdir(_filesystem_path(destination_path)):
                        raise IsADirectoryError(f"Existing directory: {destination_path}")
                    os.makedirs(_filesystem_path(os.path.dirname(destination_path)), exist_ok=True)
                    with archive.open(archive_info, "r") as source_handle:
                        _copy_archive_member(source_handle, destination_path)
                except LIVE_RESTORE_SKIP_EXCEPTIONS as exc:
                    _record_skip(summary, normalized_name, destination_path, exc)
                    continue

                summary["restored_file_count"] += 1
    except FileNotFoundError:
        raise RestoreLiveError(f"Backup archive does not exist: {archive_path}")
    except PermissionError:
        raise RestoreLiveError(f"Backup archive is not readable: {archive_path}")
    except zipfile.BadZipFile as exc:
        raise RestoreLiveError(f"Backup archive is not a valid ZIP file: {archive_path} ({exc})")
    except OSError as exc:
        raise RestoreLiveError(f"Backup archive could not be restored: {archive_path} ({exc})")

    return summary
