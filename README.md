# gym-route-ovl

gym-route-ovl is an always-on-top gym rerun guide for PokeMMO. It reads a selected city label on your screen and shows the current fight, opening moves, conditional plays, and upcoming cities. You can also navigate the entire route manually.

<p>
  <img src="docs/starting-items.png" width="370" align="top" alt="Starry Dance team and starting items">
  <img src="docs/castelia.png" width="370" align="top" alt="Castelia moves and upcoming cities">
</p>

## Get started

Download the ZIP for your platform from [the latest release](https://github.com/PilotHaribo/gym-route-ovl/releases/latest).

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
