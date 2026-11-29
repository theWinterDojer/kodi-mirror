import os
import shutil
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET


REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)


from tools.build_addon_zip import build_addon_zip


def main():
    output_dir = tempfile.mkdtemp(prefix="kodimirror-package-")
    try:
        archive_path = build_addon_zip(output_dir)
        assert os.path.isfile(archive_path)

        with zipfile.ZipFile(archive_path, "r") as archive:
            metadata = ET.fromstring(archive.read("script.kodi.mirror/addon.xml"))
            assert os.path.basename(archive_path) == f"script.kodi.mirror-{metadata.attrib['version']}.zip"
            names = set(archive.namelist())
            root_entries = {name.split("/", 1)[0] for name in names}
            assert root_entries == {"script.kodi.mirror"}
            assert "script.kodi.mirror/addon.xml" in names
            assert "script.kodi.mirror/addon.py" in names
            assert "script.kodi.mirror/resources/lib/app.py" in names
            assert (
                "script.kodi.mirror/resources/skins/default/1080i/script-kodi-mirror-main.xml"
                in names
            )
            assert "docs/progress.md" not in names
            assert "tests/manual_package_build_check.py" not in names
            assert "addon_repo.xml" not in names

        print("package build ok")
    finally:
        shutil.rmtree(output_dir)


if __name__ == "__main__":
    main()
