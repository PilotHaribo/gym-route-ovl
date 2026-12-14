gym-route-ovl     /     1.5.0-alpha.1
A desktop companion for PokeMMO gym reruns.

START

Windows 10 or 11, x64
Extract the whole Windows ZIP to a normal folder. Double-click gym-route-ovl.cmd.
The portable package includes Python, Qt, and the English text-recognition model.
Keep all files together. No administrator access or Google sign-in is needed.
If startup fails, open a terminal in the extracted folder for diagnostics and run
Runtime\python.exe app.py

Linux, experimental
Use the Linux ZIP. Recommended environment is x86-64, Python 3.12 with venv,
and a desktop X11 session. Extract to a writable folder, open a terminal there
and run sh start-linux.sh. First run needs internet for the Python packages.
On Debian or Ubuntu, Qt may need libxcb-cursor0 and the usual X11 libraries.
Wayland may block screen reading, positioning, or always-on-top behavior.
Use the manual controls if capture is unavailable.

TWO COLUMNS (EXPERIMENTAL)

Open the three-dot menu and enable Two columns (experimental). Choose a route
in each header, then Start or Resume each side independently. Each side
remembers its own gyms and screen region. Select each game's label separately.
Both labels must stay visible. Drag either header to move the shared frame.
Folding one run leaves the game visible beneath it.

The three-dot menu's Animations setting controls menu fades and the transition
between one and two columns. System default follows Windows animation effects
or the Qt style on Linux. Choose On or Off to override it for this app only.

Click a panel to focus it for Left, Right and Space. On Windows, Ctrl+Alt
shortcuts act on the left. Add Shift for the right. Check each panel's
menu for available shortcuts. Each minus button folds its own panel.
The × hides one panel. Close both panels exits the overlay.

SET UP AUTOMATIC TRACKING

1   Play in windowed or borderless mode. Stand somewhere the city name is
    visible, ideally a name as long as Blackthorn City. Move the overlay
    away from the location label by dragging its title bar.
2   Choose Start or Resume on the starting items page. Press Select city
    label. Draw a rectangle around just the city text on
    your game screen. Leave enough horizontal space for longer names. Avoid
    other text, clocks and icons. Esc or right-click cancels.
3   Two matching readings advance to that city. A blank label or a location
    outside the route keeps your last fight on screen. The green dot shows
    the detected city. Scanning means there is no confirmed reading yet.
4   Press the green button to pause, or use the three-dot menu to select
    the label again. Repeat setup after moving the game window or changing
    HUD size, display scaling or monitor layout. The selected rectangle
    stays fixed on screen and tracking resumes on next startup if enabled.

If a city is missed, use Jump or click the city banner. Check Last scan in the
menu for what the reader saw. Wider text, a larger game UI, more contrast or a
tighter crop can help. The reader is tuned for light English text on a darker
background. Some German city aliases are also recognized. Short-lived popups,
busy scenery and unusual fonts can cause missed or incorrect readings.
Move overlay means the panel is covering the selected box.

DURING A RUN

• The three-dot menu offers Starry Dance and Prehistoric 5 under Route.
  Opening the app or switching routes shows the five starting items.
  Lead marks the Olivine pair. Start begins at the first gym. Resume
  returns to the saved gym for that route. Choose Jump → Starting items
  to review the list mid-run. Tracking pauses while the list is open.
  The included item lists come from the guides' linked teams.
  Starry Dance   https://pokepast.es/982e0a5290d40564
  Prehistoric 5  https://pokepast.es/61837e2f18d99656
• Smart port transfers is on by default. After Cianwood, seeing Olivine
  or Vermilion brings up Saffron. After Cinnabar, Vermilion is a real stop.
  The rule follows the region order of your selected route. Use Jump to
  choose any fight directly or switch off Smart port transfers in the menu.
• Navigation stays at the top. Drag the title near the top of the screen
  for more room to expand. Only overflow below the available space scrolls.
• Next fight and Back advance by one gym. The numbered previews jump to
  the next distinct cities. Change the preview count from zero to five
  in the three-dot menu. Hover a preview for its full instructions.
• Striaton uses separate Fire, Grass and Water tabs. Choose a tab or press
  Next fight between leaders. A city label alone cannot tell them apart.
• The colored names indicate the opening pair, inferred from the guide’s
  text colors. Follow move text and conditional lines for targeting and
  turn order. Amber reminders include healing, item changes and RNG notes.
  Scroll inside the panel for long fights.
• Collapse with the minus button for the opening play. The title stays
  visible and each move keeps its Pokémon's color. Expand to see
  conditions, warnings and previews. Change opacity from the menu.
• With focus, use Left and Right for navigation and Space to collapse.
  On Windows try Ctrl+Alt+Left, Ctrl+Alt+Right and Ctrl+Alt+Space from the
  game. The menu shows which shortcuts were available to register. Avoid
  conflicting display or game bindings. Restart returns to Starting items.
• Starry Dance starts at Olivine in the bundled snapshot. The route and last
  selected gym are remembered. If you skip ahead manually, tracking waits
  for a different detected city. Pause and resume to rescan in place.

PREHISTORIC 5

The included PDF is the source for this local route. Click Open PDF for
the maps and team links. Follow the written sequence, including all three
Striaton battles between Driftveil and Mistralton. The counter includes those
three in addition to the 25 numbered fights. The optional RED opening and
PI Carlos finish are reminders. The app preserves the guide's abbreviations.
HH means Helping Hand and Plume means Lava Plume.

DATA AND PRIVACY

On Starry Dance, the app requests the document at startup, every five minutes and
whenever you click the sync status. Updates depend on Google publishing
and caching. The menu shows the time of the last successful fetch. A network
error or unsupported document format keeps the last usable route. A parsed
snapshot is bundled for offline use. The original guide is available from the
menu. Only the guide changes automatically. The application code is local.

The app reads the selected screen area every 550 ms while tracking, even if
another window is in that spot. Pause before switching tasks. Images and OCR
text stay in memory and are never uploaded or written to disk by the app.
Only the route, settings, box coordinates and last selected gym are saved
under .gym-route-ovl in your user home folder. When a file is missing, the
app can read the previous version from .starryroute. To reset preferences,
close the app and replace .gym-route-ovl/settings.json with an empty JSON
object ({}). No input is sent to the game. There is no process or game
memory access. This independent companion is unaffiliated with PokeMMO.

Guide and route content by Delibird and the contributors credited in the guide
https://docs.google.com/document/d/e/2PACX-1vTMvXyVHj4gsPRpMyqzflq0m7Cv488AmIqfP13S4KJTVV-pc6gSm3_aao2gXHZRkVJbHoJ_iVedtdQG/pub
