import ntpath
from unittest.mock import patch
import os
import sys


REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from resources.lib.restore_live import _filesystem_path, _is_excluded_restore_path


def main():
    normal_path = os.path.join("tmp", "restore", "target")
    assert _filesystem_path(normal_path, platform_name="posix") == os.path.normpath(normal_path)

    windows_path = r"C:\Kodi\addons\plugin.video.example\addon.dll"
    assert _filesystem_path(windows_path, platform_name="nt") == (
        r"\\?\C:\Kodi\addons\plugin.video.example\addon.dll"
    )

    with patch("resources.lib.restore_live.os.path", ntpath), patch("resources.lib.restore_live.os.sep", chr(92)):
        assert _is_excluded_restore_path("addons", "SCRIPT.KODI.MIRROR/addon.xml")
        assert _is_excluded_restore_path("userdata", "Addon_Data/SCRIPT.KODI.MIRROR/state.json")

    print("restore live windows path ok")


if __name__ == "__main__":
    main()
