# gym-route-ovl 1.5.0-alpha.3-dev

Unreleased branch `experiment/lead-ocr` adds optional local opponent-name recognition and highlights matching guide instructions. See README.txt for setup. The build procedure below includes the new leadscan module. Test actual English battle labels in both positions, partial crops, switches, pause, rescan, independent panels and changed display layouts before promoting this branch.

## Previous build 1.5.0-alpha.2

Private experimental candidate on `experiment/two-columns`. Keep the previous application folder and back up your profile before trying this build. Public stable release remains on hold pending the manual checks below.

## Changes since 1.5.0-alpha.1

- 6 Pillars and both 7 Hells variants remain available offline, alongside Starry Dance and Prehistoric 5. The bundled fixture counts are 31, 28, 31, 28 and 34 in README route order. A published route can change length.
- Startup checks gym identity, region, text, opening moves, team and flags. Missing star and optional flags default to false, an absent note to empty text and absent prerequisites to an empty list. A note starting with Optional also marks an optional fight. Empty Prehistoric leads are intentional. Stars are guide markers.
- Starry Dance tries the current cache, previous valid backup, legacy cache and snapshot in order. Other damaged routes are isolated. Restore the named files from this ZIP if a guide is unavailable.
- A refresh follows each saved gym by name, including individual Striaton leaders. Removing a saved gym or dropping more than a quarter of the route requires review. Cancel defers the entire change. An unsupported document layout leaves the last usable copy in place. A future sync can retry.
- Settings fields recover independently. Only one running instance can lock the profile. A saved city box without a matching display name, size, scale and origin needs reselection. Pause before covering the label or moving the game.
- Two matching readings confirm a location. A manual jump suppresses the previously seen city. If it was unknown, the next confirmed label becomes the baseline. A different confirmed city resumes navigation. Pause and resume to read the current city again.
- Folded panels show tracking and a Show notes action when there are details. Space or Enter activates a focused button. Use J for Jump, arrows for navigation and Space on a panel to fold. The frame refits when the work area changes. The existing artwork, separate headers and motion preferences remain.

## Build and verification

Run from the source root. The private Windows build uses the existing runtime archive at `../outputs/StarryRoute-1.3-Windows.zip`. Its required SHA-256 is `41fe88d83e2489f7116c6c052fb4fa19aabf964574b36043d287c29f077d7a66`. Supply another local path with `--runtime` if needed. No runtime is downloaded. Use `package_release.py` for this version so the state module, guide data and notices are included.

With dependencies installed, one command runs the isolated offline suite.

```powershell
python -B checks.py
```

For the existing local Windows workspace, run the following in a fresh PowerShell session. Stop on any failure.

```powershell
$python = (Resolve-Path '..\work\portable-dual\gym-route-ovl\Runtime\python.exe').Path
foreach ($scale in '1','1.25','1.5','2') {
    $env:QT_SCALE_FACTOR = $scale
    & $python -B checks.py
    if ($LASTEXITCODE) { throw "Checks failed at $scale" }
}
Remove-Item Env:QT_SCALE_FACTOR
& $python -B package_release.py --out dist --smoke
if ($LASTEXITCODE) { throw "Packaging or smoke check failed" }
Get-FileHash -Algorithm SHA256 dist\*.zip
Get-Content dist\SHA256SUMS.txt
```

Compare both hashes with the manifest. Rebuild into a second empty directory on the same toolchain to compare results. The packer fixes member order, timestamps, modes and text line endings. It verifies all members after compression. It copies only Runtime from the pinned input. The Linux ZIP uses its own shell launcher and installs dependencies separately.

The Windows smoke test extracts to a temporary path with spaces and runs packaged `launch.py` twice with the packaged console interpreter. The test substitutes offline operation, an invisible window, isolated profiles and synthetic input. It exercises all five routes and verifies two independent positions after process restart. It does not exercise the shell association or pythonw launcher. The source checks also block real networking, screen capture and global shortcut registration.

## Dependency inventory

- Windows x64 CPython 3.12.10, standard library including unittest and zipfile, build zlib 1.3.1.
- PySide6 Essentials, Qt and Shiboken 6.8.3, Pillow 13.0.0, tesserocr 2.13.0 with Tesseract 5.5.4 and Leptonica 1.87.0. The English model is in `tessdata/eng.traineddata`.
- See `requirements.txt`, `licenses/NOTICE.txt`, the accompanying license files and Windows Runtime notices. See README.txt for the guide authors, source links, PDF, Linux prerequisites and privacy details. Signing, redistribution permissions and game-policy approval have not been verified.

## Manual acceptance checks still required

Record OS build, display arrangement, scale, result and any failure for each check. Use a disposable user profile and only select a game label you intend to capture.

1. On Windows 10 and 11 x64, extract into a fresh path with spaces. Disconnect the network and double-click gym-route-ovl.cmd. Verify setup, both panels, save, exit and Resume. Open a second copy and confirm a useful lock message without changing the first run.
2. On physical displays at 100%, 125%, 150% and 200%, drag to each edge and between monitors with different scales. Change the taskbar area and disconnect a display. Verify visible controls, scrolling, warnings and focus. Confirm a changed capture display requires reselection.
3. In windowed and borderless modes, try real English and supported German labels. Check short and long names, blank screens and unrelated text. Confirm two consistent readings, manual override and the next distinct city. Switch to full screen and back. Check topmost behavior and manual fallback when capture is blocked.
4. Track two visible games at once with different routes, then the same route. Move only one character at a time. Test Pause, Clear, setup, fold, hide and restore. Verify no cross-panel moves, no reads while paused and independent positions after exit. Move the overlay over the selection to check the obstruction warning.
5. Check Ctrl+Alt+Left, Right and Space on the left and add Shift for the right. Reserve one binding in another app and verify the unavailable shortcut is reported and local navigation still works. Release the binding, restart, and repeat. Check reduced motion and keyboard-only menu navigation.
6. With Blackthorn saved and a different right-hand fight, refresh the published guide and interrupt the connection mid-transfer. Verify the saved cache and both positions after reopening offline. Reconnect and verify a valid refresh, current layout and guide links. Do not edit the public guide for this check.
7. For experimental Linux, install from the Linux ZIP on a clean X11 desktop. Check startup, OCR, positioning, persistence and manual controls. Record Wayland limitations separately.

## Rollback

Close both panels and keep a copy of the current profile for recovery. Start the previous build from its original folder after restoring the matching pre-upgrade copy of `~/.gym-route-ovl` (Windows `%USERPROFILE%\.gym-route-ovl`). Preserve the legacy `~/.starryroute` folder. Keep profiles for each build separate if the older build lacks a route. Verify the saved fights and reselect screen areas before enabling tracking.
