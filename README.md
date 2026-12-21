# gym-route-ovl

An always-on-top gym rerun companion for PokeMMO. Follow one route or run two side by side. See the moves for the current gym and which Pokémon to put first in your party before you fly to the next one.

![Independent Starry Dance (Vee) and Prehistoric 5 runs](docs/two-columns.png)

**[Download v2.0](https://github.com/PilotHaribo/gym-route-ovl/releases/tag/v2.0)** · Six routes, independent columns and local city tracking. Opponent recognition is experimental. You can navigate manually with both OCR features turned off. Check the version at the bottom of **•••** or hover the app name or panel label.

## Get started

Choose your platform below or [run from source](#run-from-source). When upgrading, close the previous version and extract the ZIP into a fresh folder. Your settings and saved gyms live in `~/.gym-route-ovl`. Keep a backup of that folder if you plan to switch back.

- **Windows 10 or 11, x64** — Extract the full Windows ZIP and double-click `gym-route-ovl.cmd`. The portable build includes Python and the OCR engine.
- **Linux, experimental** — Extract the Linux ZIP and run `sh start-linux.sh` from its folder. Use Python 3.12 with venv and an X11 desktop. The first launch downloads dependencies. Wayland may restrict screen capture and overlay placement.

1. Pick **Starry Dance (Vee)**, **Prehistoric 5**, **6 Pillars**, **Reckless Slash**, or a variant under **7 Hells** from the route menu. Check the starting items and press **Start** or **Resume**.
2. With the game in windowed or borderless mode, click **Select city label**. Include the first line and leave space for longer names. The box can include **CITY · CH 4** or **VILLAGE · CH 4** outdoors and **INSIDE · CH 4** indoors. End it above the clock and weather. If **Check label** appears, hover the tracking button to see the last OCR reading. Tracking keeps trying.
3. Keep the overlay clear of the selected area. Two matching reads advance to either of the **next two distinct cities**, indoors or outdoors. This lets you skip one gym. On **Starry Dance (Vee)**, healing in Vermilion after Fuchsia leaves Cinnabar next. To skip Cinnabar deliberately, select Vermilion with **Jump**. Use **Jump** for larger skips and the three tabs to switch leaders in Striaton.

| Before the run | During a fight |
| --- | --- |
| ![Starting items and opening pair at Olivine](docs/starting-items.png) | ![Castelia moves and upcoming teams](docs/castelia.png) |

**Consumables** lists supplies mentioned in the route, including items for conditional plays. Hover an item to see where it comes up or **Swaps** to see held-item changes. Checks stay with each panel and route until you press **Reset** or quit. **Jump → Starting items** reopens the list during a run.

**Up next** shows your opening Pokémon in team colors. Hover a row for the moves. A **★** marks optional gyms across all routes and preserves the guide’s original stars. Hover the city banner to confirm whether a starred fight is optional. The three-dot menu controls opacity and how many cities to preview. This count does not affect tracking. See the [full guide](README.txt) for calibration and troubleshooting.

## Two columns

1. Open the **•••** menu and turn on **Two columns**.
2. Click the route name in each header. Use the same route twice, mix routes, or pick a different **7 Hells** variant on each side.
3. Start or resume each run. Click **Select city label** on each side and draw a box around the corresponding game’s city name. Keep both labels visible and clear of both panels.

Each side saves its own route, progress, OCR boxes, tracking preferences and preview count. Drag either header to move the shared frame. Opacity applies to both sides. Collapse either run independently to reveal the game beneath it. Click **×** to hide that panel or use **Close both panels** to exit.

Menus fade in and the second panel opens from the center divider. **••• → Animations** controls both effects. Choose **On** (default) or **Off** for both panels.

## Opponent lead OCR (experimental)

![Pelipper opening in Violet and a later Toxicroak in Pewter](docs/opponent-leads.png)

Click **Select leads** on each expanded panel during a battle, or open **••• → Opponent leads → Select name area**. Draw **one rectangle around both English names** and include the levels when visible. Both side-by-side and stacked labels work. Keep the box tight to avoid chat or battle messages. Each panel saves its own battle area independently of the city box. Opponent tracking also works with manual gym navigation.

Each panel can read a city and an opponent area at the same time. **No lead rule** means the current fight has no supported opponent condition. The saved area works again at the next eligible fight.

Two consistent readings highlight the matching guide instruction with a check mark. A single-name rule can match either side. Pair rules need both names, in either order. The first decision locks the opening, including when neither lead matches. **Rescan** starts a new opening check, so use it only while the original leads are visible. Folded mode shows the matched instruction. Use **Show notes** for the full sequence.

Only specific follow-ups keep scanning after the opening. Look for **Watching Toxicroak** in Prehistoric 5 at Pewter, **Watching Corsola** in 7 Hells Meloetta at Sootopolis or **Watching Seismitoad** at Driftveil. The reader sees names and levels, so verify the turn yourself. A missed opening or a late switch can affect the result.

**Pause city and opponent tracking separately** before switching tasks. Both use fixed screen areas that can include other windows. Previous two-box selections stay separate until you choose **Reselect name area**. Use **Clear opponent selection** to forget the battle area. Images and recognized text stay in memory. The feature never sends game input.

## Controls and compact view

![Compact view keeps the city, moves and tracking controls visible](docs/compact.png)

Arrow keys move through the focused panel. Press **J** to open Jump. Space folds the panel when focus is on the panel itself. On a focused button, Space and Enter activate it. On Windows, use Ctrl + Alt with the keys below for the left panel, and add Shift for the right. Each menu lists the global shortcuts Windows allowed the app to register.

| Action | Overlay focused | Windows global shortcut |
| --- | --- | --- |
| Back | Left arrow | Ctrl + Alt + Left |
| Next | Right arrow | Ctrl + Alt + Right |
| Toggle compact view | Space | Ctrl + Alt + Space |

Folded panels keep tracking controls visible. **Show notes** expands the fight for warnings and conditions. Use **••• → City tracking → Clear city selection** to forget a capture box. After upgrading, reselect any box without a matching display profile.

## Routes and data

- **Starry Dance (Vee)** checks [Delibird’s published guide](https://docs.google.com/document/d/e/2PACX-1vTMvXyVHj4gsPRpMyqzflq0m7Cv488AmIqfP13S4KJTVV-pc6gSm3_aao2gXHZRkVJbHoJ_iVedtdQG/pub) when selected at launch and when you click the sync status or **Refresh now**. Starting a run before the launch check finishes keeps the saved route. [Team and starting items](https://pokepast.es/982e0a5290d40564)
- **Prehistoric 5** follows the [included PDF](Prehistoric%205.pdf) and covers 28 fights. [Team and starting items](https://pokepast.es/61837e2f18d99656)
- **6 Pillars** follows [Potential Plus](https://docs.google.com/document/d/1Hh0miob_zZeQ2f4GqFQd1tGvUx4TeUXXp9bMePFc6XY/edit) from Lavaridge to Nacrene, with 31 fights. [Team and starting items](https://pokepast.es/ff547de2a82247c2)
- **Reckless Slash** follows the [32-fight guide](https://docs.google.com/document/d/1HuOq1-jv5uaSsu9yc9iAURFXc2FjQK1nM3SbX2PNstk/edit?tab=t.0) from Fortree to Mahogany, including optional Driftveil. Striaton runs Grass → Fire → Water. Check Blastoise before starting. The guide calls for Helping Hand at Blackthorn, which is absent from the [linked team](https://pokepast.es/389f88024824cc2e).
- **7 Hells → Standard (no item swap)** follows [DaveTheBabe’s guide](https://docs.google.com/document/d/14vrMW-L8blZOxYpGTrRUswsCsuwybWR00Kr1dPmxpz0/edit) with Togekiss and 28 fights. [Team and starting items](https://pokepast.es/08b181627204bba0)
- **7 Hells → Lucky Girl Syndrome (Meloetta)** follows [Alde’s guide](https://docs.google.com/document/d/1PINJU34XcRW0hsQ5U9TPkbihCMZFkclspFo4HFHu9XE/edit?tab=t.0) with 34 fights, including five optional stops. Start at Lavaridge or choose the optional Mossdeep opener. [Team and starting items](https://pokepast.es/1c5d9427775213d5)

If a Starry Dance (Vee) update removes a saved gym, choose **Review Starry Dance (Vee) update**. Select a replacement for each affected panel or cancel to keep the previous route and progress. Suspicious or unreadable documents never replace the working copy automatically.

Reckless Slash, 6 Pillars and both 7 Hells variants use offline copies in `guides.json`. **Open guide** opens the original document. Each panel remembers the last fight separately for every route and variant. See [the full guide](README.txt) for Meloetta’s item changes and the Excadrill moveset note.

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

Run the isolated, offline tests with `python -B checks.py`. See the [release notes and build checks](RELEASE.md) for packaging and rollback instructions and the [in-game checklist](docs/in-game-checklist.md) for gameplay tests.

This independent companion is unaffiliated with PokeMMO. Route credits appear in the linked guides. See [third-party notices](licenses/NOTICE.txt) for dependency licenses.
