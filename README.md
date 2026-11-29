# Kodi Mirror

Kodi Mirror is a Kodi-native backup and restore addon optimized for D-pad controls. It creates a ZIP backup of the active Kodi `userdata/` and `addons/` roots, and it can apply that backup back into the active Kodi environment with clear warning and skip reporting.

## What It Does

- Backup of the active `userdata/` and `addons/` roots
- Optional cleanup of the approved cache and package paths before backup
- ZIP archive output with `backup_manifest.json`
- Platform-aware default backup folder with browse override and saved last valid destination
- Best-effort live restore with overwrite-only behavior while Kodi Mirror is running
- Warning-only restore for platform-family or Kodi-major mismatch

## Install

1. Get the addon installer, `script.kodi.mirror-<version>.zip`, from [GitHub Releases](https://github.com/theWinterDojer/kodi-mirror/releases/latest). To install the code in your checkout, run `python3 tools/build_addon_zip.py` from the repo root and use the ZIP it writes to `dist/`.
2. Copy the ZIP to a folder Kodi can browse on the device, such as **Download**. Leave it zipped.
3. In Kodi, open **Settings → Add-ons → Install from zip file** and select the installer. If Kodi prompts you, enable **Unknown sources** in its add-on settings and repeat this step.
4. Open **Add-ons → Program add-ons → Kodi Mirror**.

## Backup

1. Open Kodi Mirror.
2. Review the backup folder shown on the main screen.
3. Use `Settings` if you want to switch to another destination. Choose a folder outside Kodi’s `userdata/` and `addons/` folders. Kodi Mirror remembers the last valid folder you choose.
4. Start `Backup`, review the cleanup selection, and confirm.
5. Kodi Mirror writes `KodiBackup-YYYYMMDD-HHMMSS.zip` to the selected folder. If that filename already exists, backup stops and preserves the existing ZIP.

Default backup folder:

- Android / Fire TV: `/storage/emulated/0/Backup`
- Windows: `%USERPROFILE%\Backup`
- Linux: `$HOME/Backup`
- macOS: `$HOME/Backup`

Android note:

If you do not see your backup `.zip` file or backup folder on an Android device, enable Kodi file access in Android Settings > Apps > Kodi > Permissions > Files and Media and set it to `Allow management of all files`.

## Restore

1. Open Kodi Mirror.
2. Choose `Restore` and select a Kodi Mirror backup zip.
3. If Kodi Mirror detects a platform-family or Kodi-major mismatch, it shows a warning and lets you continue.
4. Restore runs live against the active `userdata/` and `addons/` roots.
5. Kodi Mirror reports restored and skipped files when the restore completes.

### Move a Kodi setup from Android to a Fire TV Stick

1. Install Kodi Mirror on both devices. On Android, run **Backup** and note the ZIP path shown when it finishes.
2. Copy that `KodiBackup-…zip` file to a folder Kodi can browse on the Fire TV Stick.
3. On the stick, open **Kodi Mirror → Restore**, select the transferred backup, and confirm. Review the restored and skipped file counts.
4. Restart Kodi and check an addon and a media source you use. If a source points to storage on the Android device, update its path to a location the stick can access.

## Notes

- Restore requires a Kodi Mirror backup zip that includes `backup_manifest.json`.
- Kodi Mirror replaces each live file after its backup copy has been read and written successfully. A failed copy preserves the existing file. Locked or unwritable paths, linked paths beneath the restore roots, and file/directory conflicts are skipped and reported.
- Restore does not delete files that are absent from the backup zip.
- Cross-platform restore is allowed, but some platform-specific addons may not work after restore.
- Kodi Mirror excludes its own addon folder and addon-data folder from live restore so it does not overwrite itself during the running operation.
