# gym-route-ovl

gym-route-ovl is an always-on-top gym rerun guide for PokeMMO. It reads a selected city label on your screen and shows the current fight, opening moves, conditional plays, and upcoming cities. You can also navigate the entire route manually.

## Opponent lead OCR (experimental branch)

![Independent matches for Pelipper and Torkoal with Houndoom](docs/opponent-leads.png)

On `experiment/lead-ocr`, open **••• → Opponent leads** during a battle. Select one opponent's English name and level per rectangle. Select both slots for doubles. Each panel saves its own selections. Opponent tracking is off until you select a box and works with manual gym navigation.

Two consistent readings highlight the matching guide instruction with a check mark. The first confirmed result stays in place through switches. **Rescan** retries the current matchup. Folded mode shows the matched instruction below the opening. Use **Show notes** for the full sequence. Only explicit name and level conditions are supported. Verify the opening manually when labels are missing, ambiguous or already replaced.

**Pause city and opponent tracking separately** before switching tasks. Both use fixed screen areas that can include other windows. Use **Clear both selections** in the opponent menu to forget the two battle boxes. Images and recognized text stay in memory. The feature never sends game input.

## Two columns (experimental)

![Independent Starry Dance and Prehistoric 5 runs](docs/two-columns.png)

1. Open the **•••** menu and turn on **Two columns (experimental)**.
2. Click the route name in each header. Use the same route twice, mix routes, or pick a different **7 Hells** variant on each side.
3. Start or resume each run. Click **Select city label** on each side and draw a box around the corresponding game’s city name. Keep both labels visible and clear of both panels.

Each side saves its own route, progress, OCR box, tracking preference, preview count and port settings. Drag either header to move the shared frame. Opacity applies to both sides. Collapse either run independently to reveal the game beneath it. Click **×** to hide that panel or use **Close both panels** to exit.

Menus fade in and the second route slides a few pixels into place. **••• → Animations** defaults to your system preference. Choose **On** or **Off** to override it for both panels.

Arrow keys move through the focused panel. Press **J** to open Jump. Space folds the panel when focus is on the panel itself. On a focused button, Space and Enter activate it. On Windows, use Ctrl + Alt with the keys below for the left panel, and add Shift for the right. Each menu lists the global shortcuts Windows allowed the app to register.

## Get started

For opponent OCR, [run this branch from source](#run-from-source). The [two-column prerelease](https://github.com/PilotHaribo/gym-route-ovl/releases/tag/v1.5.0-alpha.2) predates opponent detection. The [stable release](https://github.com/PilotHaribo/gym-route-ovl/releases/latest) has a separate download.

- **Windows 10 or 11, x64** — Extract the full Windows ZIP and double-click `gym-route-ovl.cmd`. The portable build includes Python and the OCR engine.
- **Linux, experimental** — Extract the Linux ZIP and run `sh start-linux.sh` from its folder. Use Python 3.12 with venv and an X11 desktop. The first launch downloads dependencies. Wayland may restrict screen capture and overlay placement.

1. Pick **Starry Dance**, **Prehistoric 5**, **6 Pillars**, or a variant under **7 Hells** from the route menu. Check the starting items and press **Start** or **Resume**.
2. With the game in windowed or borderless mode, click **Select city label**. Drag around one line of location text, leaving space for longer names.
3. Keep the overlay clear of the selected area. Two matching reads advance the guide. Use the three tabs to switch leaders in Striaton.

The three-dot menu controls smart port transfers, opacity, and how many cities to preview. **Jump → Starting items** reopens the team list. See the [full guide](README.txt) for calibration and troubleshooting.

| Action | Overlay focused | Windows global shortcut |
| --- | --- | --- |
| Back | Left arrow | Ctrl + Alt + Left |
| Next | Right arrow | Ctrl + Alt + Right |
| Toggle compact view | Space | Ctrl + Alt + Space |

Folded panels keep tracking controls visible. **Show notes** expands the fight for warnings and conditions. Use **••• → Clear city selection** to forget a capture box. After upgrading, reselect any box without a matching display profile.

If a Starry Dance update removes a saved gym, choose **Review Starry Dance update**. Select a replacement for each affected panel or cancel to keep the previous route and progress. Suspicious or unreadable documents never replace the working copy automatically.

## Routes and data

- **Starry Dance** checks [Delibird’s published guide](https://docs.google.com/document/d/e/2PACX-1vTMvXyVHj4gsPRpMyqzflq0m7Cv488AmIqfP13S4KJTVV-pc6gSm3_aao2gXHZRkVJbHoJ_iVedtdQG/pub) every five minutes and uses a saved copy offline. [Team and starting items](https://pokepast.es/982e0a5290d40564)
- **Prehistoric 5** follows the [included PDF](Prehistoric%205.pdf) and covers 28 fights. [Team and starting items](https://pokepast.es/61837e2f18d99656)
- **6 Pillars** follows [Potential Plus](https://docs.google.com/document/d/1Hh0miob_zZeQ2f4GqFQd1tGvUx4TeUXXp9bMePFc6XY/edit) from Lavaridge to Nacrene, with 31 fights. [Team and starting items](https://pokepast.es/ff547de2a82247c2)
- **7 Hells → Standard (no item swap)** follows [DaveTheBabe’s guide](https://docs.google.com/document/d/14vrMW-L8blZOxYpGTrRUswsCsuwybWR00Kr1dPmxpz0/edit) with Togekiss and 28 fights. [Team and starting items](https://pokepast.es/08b181627204bba0)
- **7 Hells → Lucky Girl Syndrome (Meloetta)** follows [Alde’s guide](https://docs.google.com/document/d/1PINJU34XcRW0hsQ5U9TPkbihCMZFkclspFo4HFHu9XE/edit?tab=t.0) with 34 fights, including five optional stops. Start at Lavaridge or choose the optional Mossdeep opener. [Team and starting items](https://pokepast.es/1c5d9427775213d5)

6 Pillars and both 7 Hells variants use offline copies in `guides.json`. **Open guide** opens the original document. Each panel remembers the last fight separately for every route and variant. See [the full guide](README.txt) for Meloetta’s item changes and the Excadrill moveset note.

![Standard and Lucky Girl Syndrome showing different openings against Chili in Striaton](docs/seven-hells.png)

OCR runs locally. Screen images and recognized text stay in memory. The app saves the route cache, progress, preferences, and capture coordinates under `~/.gym-route-ovl`. When upgrading from v1.3, the app reads your previous settings and cache from `~/.starryroute` if needed. Pause tracking when another window covers the selected area.

## Run from source

On Windows, run these commands from the repository root with Python 3.12 installed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

On Linux, use `sh start-linux.sh`. The portable Windows launcher expects the bundled runtime supplied in the Windows release.

Run the isolated, offline tests with `python -B checks.py`. See [1.5.0-alpha.2 release notes](RELEASE.md) for build, smoke test and rollback instructions.

This independent companion is unaffiliated with PokeMMO. Route credits appear in the linked guides. See [third-party notices](licenses/NOTICE.txt) for dependency licenses.
