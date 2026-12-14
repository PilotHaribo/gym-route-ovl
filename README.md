# gym-route-ovl

gym-route-ovl is an always-on-top gym rerun guide for PokeMMO. It reads a selected city label on your screen and shows the current fight, opening moves, conditional plays, and upcoming cities. You can also navigate the entire route manually.

## Two columns (experimental)

![Independent Starry Dance and Prehistoric 5 runs](docs/two-columns.png)

1. Open the **•••** menu and turn on **Two columns (experimental)**.
2. Click the route name in each header. Both sides can use the same route, or you can mix Starry Dance and Prehistoric 5.
3. Start or resume each run. Click **Select city label** on each side and draw a box around the corresponding game’s city name. Keep both labels visible and clear of both panels.

Each side saves its own route, progress, OCR box, tracking preference, preview count and port settings. Drag either header to move the shared frame. Opacity applies to both sides. Collapse either run independently to reveal the game beneath it. Click **×** to hide that panel or use **Close both panels** to exit.

Menus fade in and the second route slides a few pixels into place. **••• → Animations** defaults to your system preference. Choose **On** or **Off** to override it for both panels.

Arrow keys and Space control the focused panel. On Windows, use Ctrl + Alt with the keys below for the left panel, and add Shift for the right. Each menu lists the global shortcuts Windows allowed the app to register.

## Get started

To try two columns, use the experimental ZIP or [run this branch from source](#run-from-source). The [stable release](https://github.com/PilotHaribo/gym-route-ovl/releases/latest) has a separate download.

- **Windows 10 or 11, x64** — Extract the full Windows ZIP and double-click `gym-route-ovl.cmd`. The portable build includes Python and the OCR engine.
- **Linux, experimental** — Extract the Linux ZIP and run `sh start-linux.sh` from its folder. Use Python 3.12 with venv and an X11 desktop. The first launch downloads dependencies. Wayland may restrict screen capture and overlay placement.

1. Pick **Starry Dance** or **Prehistoric 5** from the route menu. Check the starting items and press **Start** or **Resume**.
2. With the game in windowed or borderless mode, click **Select city label**. Drag around one line of location text, leaving space for longer names.
3. Keep the overlay clear of the selected area. Two matching reads advance the guide. Use the three tabs to switch leaders in Striaton.

The three-dot menu controls smart port transfers, opacity, and how many cities to preview. **Jump → Starting items** reopens the team list. See the [full guide](README.txt) for calibration and troubleshooting.

| Action | Overlay focused | Windows global shortcut |
| --- | --- | --- |
| Back | Left arrow | Ctrl + Alt + Left |
| Next | Right arrow | Ctrl + Alt + Right |
| Toggle compact view | Space | Ctrl + Alt + Space |

## Routes and data

- **Starry Dance** checks [Delibird’s published guide](https://docs.google.com/document/d/e/2PACX-1vTMvXyVHj4gsPRpMyqzflq0m7Cv488AmIqfP13S4KJTVV-pc6gSm3_aao2gXHZRkVJbHoJ_iVedtdQG/pub) every five minutes and uses a saved copy offline. [Team and starting items](https://pokepast.es/982e0a5290d40564)
- **Prehistoric 5** follows the [included PDF](Prehistoric%205.pdf) and covers 28 fights. [Team and starting items](https://pokepast.es/61837e2f18d99656)

OCR runs locally. Screen images and recognized text stay in memory. The app saves the route cache, progress, preferences, and capture coordinates under `~/.gym-route-ovl`. When upgrading from v1.3, the app reads your previous settings and cache from `~/.starryroute` if needed. Pause tracking when another window covers the selected area.

## Run from source

On Windows, run these commands from the repository root with Python 3.12 installed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

On Linux, use `sh start-linux.sh`. The portable Windows launcher expects the bundled runtime supplied in the Windows release.

This independent companion is unaffiliated with PokeMMO. Route credits appear in the linked guides. See [third-party notices](licenses/NOTICE.txt) for dependency licenses.
