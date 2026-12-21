gym-route-ovl     /     2.0.3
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

TWO COLUMNS

Open the three-dot menu and enable Two columns. Choose a route
in each header, then Start or Resume each side independently. Each side
remembers its own gyms and screen region. Select each game's label separately.
Both labels must stay visible. Drag either header to move the shared frame.
Folding one run leaves the game visible beneath it.

Choose Animations → On or Off in the three-dot menu. On is the default.
Menus fade in and the second panel opens from the center divider.

Click a panel to focus it for Left, Right and Space. On Windows, Ctrl+Alt
shortcuts act on the left. Add Shift for the right. Check each panel's
menu for available shortcuts. Each minus button folds its own panel.
The × hides one panel. Close both panels exits the overlay.

SET UP AUTOMATIC TRACKING

1   Play in windowed or borderless mode. Stand somewhere the city name is
    visible, ideally a name as long as Blackthorn City. Move the overlay
    away from the location label by dragging its title bar.
2   Choose Start or Resume on the starting items page. Press Select city
    label. Draw around the first line of your game screen. Leave room for
    longer names. CITY, VILLAGE, INSIDE and the channel can stay. End
    the box above the clock and weather. Esc or right-click cancels.
3   Two matching readings advance to either of the next two distinct cities.
    This works outdoors as well as inside a gym. Other locations and blank
    labels keep your last fight on screen. The tracking button
    shows Scanning while waiting for confirmation. After six missed reads,
    Check label appears. The reader keeps trying every 550 ms. Pause is
    the button action. Hover for the last reading before entering the gym.
    No INSIDE flag is required. The reader isolates the default outlined
    lettering against scenery and falls back to grayscale for other themes.
4   Press the tracking button to pause, or use ••• → City tracking to select
    the label again. Repeat setup after moving the game window or changing
    HUD size, display scaling or monitor layout. The selected rectangle
    stays fixed on screen and tracking resumes on next startup if enabled.
    Clear city selection forgets the box. A box from an earlier version
    without matching display details must be selected again.

The first box selection each session shows a privacy reminder. After you
accept, it covers both kinds of box and both panels until you close the app.

If a city is missed, use Jump or click the city banner. Hover over the tracking
button to see the last reading. A larger game UI, more contrast or a
tighter crop can help. The reader is tuned for light English text on a darker
background. Some German city aliases are also recognized. Short-lived popups,
busy scenery and unusual fonts can cause missed or incorrect readings.
Move overlay means the panel is covering the selected box.

OPPONENT LEADS (EXPERIMENTAL)

1   Start or resume the correct fight. When the opposing leads are visible,
    press Select leads on each expanded panel. You can also use the
    three-dot menu → Opponent leads → Select name area. Draw one
    box around both English names, side by side or stacked. Include levels
    when visible. Keep other text out. The city box stays separate.
    If you saved two opponent boxes, choose Reselect name area to replace
    them with a single box. Until then the old areas stay separate.
2   Two consistent readings highlight a matching guide instruction. A single
    opponent can match on either side even if its partner is unreadable. A pair
    requires both names in either order. Include the level for cases like
    Lv. 85 Arcanine. Folded mode shows the first instruction. Expand for
    multi-turn moves, prerequisites and warnings.
3   The first decision locks the opening, even when no condition matches.
    Include the levels so an unrelated opponent can close the opening check.
    After four seconds of unclear readings from the first detected battle
    label, the reader stops trying to decide the opening. Use Rescan only
    while the original opponents are visible. Pause preserves the decision.
    No lead rule means this fight has no supported name-based instruction.
    Conflicting leads or No lead match leave the original guide visible.
    Weather, abilities and disguises require manual judgment.
    Watching means the guide has a specific follow-up. At Pewter in
    Prehistoric 5, a Toxicroak opener highlights both turns. A later sighting
    highlights only the second instruction. In 7 Hells Meloetta, watch for
    Corsola at Sootopolis and Seismitoad at Driftveil. Two matching reads
    confirm the follow-up. Tracking that name stops when the play is shown
    or you change fights. Confirm the turn yourself. The box cannot tell
    turn two from turn three or recover an opening it never saw.
4   Pause opponent tracking with the button beside the lead status. Pause
    city tracking separately. Both read fixed areas, even when other windows
    cover the game. Opponent leads → Clear opponent selection forgets the
    battle area. Only selections and preferences persist between runs. Tracking
    stops during setup and while the panel is hidden.

DURING A RUN

• Click the route name in the header or use the three-dot menu's Route
  submenu. Choose Starry Dance (Vee), Prehistoric 5, 6 Pillars, Reckless Slash
  or 7 Hells.
  The 7 Hells submenu offers Standard and Lucky Girl Syndrome.
  Opening the app or switching routes shows the starting items.
  Lead marks the opening pair. Start begins at the first regular gym. Resume
  returns to the saved gym for that route. Choose Jump → Starting items
  to review the list mid-run. Tracking pauses while the list is open.
  The included item lists come from the guides' linked teams.
  Starry Dance (Vee)   https://pokepast.es/982e0a5290d40564
  Prehistoric 5  https://pokepast.es/61837e2f18d99656
• Check off Consumables as you pack. Hover an item to see which gyms
  mention it, including conditional plays. Quantities depend on the run.
  Routes with no listed supplies omit the checklist. Hover Swaps for
  held-item changes. Each panel keeps checks separately for each route.
  Reset clears only that list. Closing the app clears all checks.
• Teleporting to heal at a harbour outside the next two cities leaves
  progress alone. For example, after Cianwood on Starry Dance (Vee), Olivine
  and Vermilion are ignored. Saffron or Celadon advances the route.
  After Fuchsia on this route, healing in Vermilion leaves Cinnabar next.
  Use Jump to skip Cinnabar intentionally. For other harbour detours
  inside the next two cities, pause tracking before teleporting.
• Navigation stays at the top. Drag the title near the top of the screen
  for more room to expand. Only overflow below the available space scrolls.
• Next fight and Back advance by one gym. The numbered previews jump to
  the next distinct cities and show your opening Pokémon in team colors.
  Set zero to five previews in the menu without changing detection.
  Hover a preview for its full instructions.
• Striaton uses separate Fire, Grass and Water tabs. Choose a tab or press
  Next fight between leaders. A city label alone cannot tell them apart.
• The colored names indicate the opening pair, inferred from the guide’s
  text colors. Follow move text and conditional lines for targeting and
  turn order. Amber reminders include healing, item changes and RNG notes.
  Scroll inside the panel for long fights.
• Collapse with the minus button for the opening play. The title stays
  visible and each move keeps its Pokémon's color. Expand to see
  conditions, warnings and previews. Change opacity from the menu.
• Use Left and Right for navigation and J to open Jump. Tab through controls.
  Space and Enter activate a focused button. Space on the panel folds it.
  Show notes expands a folded fight with details. ★ marks optional gyms
  and original guide stars. Hover the banner to confirm an optional gym.
  On Windows try Ctrl+Alt+Left, Ctrl+Alt+Right and Ctrl+Alt+Space from the
  game. The menu shows which shortcuts were available to register. Avoid
  conflicting display or game bindings. Restart returns to Starting items.
• Starry Dance (Vee) starts at Olivine in the bundled snapshot. The route and last
  selected gym are remembered. Manual navigation suppresses the previously
  seen city until another is confirmed. Pause and resume to rescan in place.

PREHISTORIC 5

The included PDF is the source for this local route. Click Open PDF for
the maps and team links. Follow the written sequence, including all three
Striaton battles between Driftveil and Mistralton. The counter includes those
three in addition to the 25 numbered fights. The optional RED opening and
PI Carlos finish are reminders. The app preserves the guide's abbreviations.
HH means Helping Hand and Plume means Lava Plume.

6 PILLARS, RECKLESS SLASH AND 7 HELLS

These routes work offline from guides.json. Open guide shows the original
Google Doc. The three-dot menu also links to the team on PokéPaste. Each
panel saves progress separately for both 7 Hells variants. All fight counts
include the three Striaton leaders. Choose their tabs manually.

6 Pillars follows Potential Plus. Start with Blastoise and Togekiss in
Lavaridge. The route covers 31 fights and finishes in Nacrene.
https://docs.google.com/document/d/1Hh0miob_zZeQ2f4GqFQd1tGvUx4TeUXXp9bMePFc6XY/edit
https://pokepast.es/ff547de2a82247c2

Reckless Slash follows the 28 November 2026 guide and MCCUBICBOY's team.
Start with Vanilluxe and Meloetta at Fortree. The route has 32 fights
through Mahogany. Choose Grass, Fire, then Water in Striaton. Driftveil
is optional. At gyms with only matchup-specific plays, check Opening
options or expand Show notes. Check the last turn in Mistralton manually.
If Weezing faints at Pewter, do Fuchsia first and use Jump for Celadon.
The Blackthorn guide calls for Helping Hand on Blastoise. Check your team
before starting, since that move is missing from the linked PokéPaste.
https://docs.google.com/document/d/1HuOq1-jv5uaSsu9yc9iAURFXc2FjQK1nM3SbX2PNstk/edit?tab=t.0
https://pokepast.es/389f88024824cc2e

7 Hells / Standard (no item swap)
DaveTheBabe's 28-fight route uses Togekiss. Start with Aerodactyl and
Blastoise in Lavaridge. Heal between regions and keep held items in place.
https://docs.google.com/document/d/14vrMW-L8blZOxYpGTrRUswsCsuwybWR00Kr1dPmxpz0/edit
https://pokepast.es/08b181627204bba0

7 Hells / Lucky Girl Syndrome (Meloetta)
Alde's route has 34 fights including optional Mossdeep, Sootopolis,
Driftveil, Olivine and Blackthorn. Start goes to Lavaridge, fight 02.
The optional Mossdeep button starts at 01 with Aerodactyl and Excadrill.
Skip other optional fights with Next, Jump, or automatic city detection.
Meloetta starts with Choice Scarf. Use Choice Specs for optional Sootopolis,
restore Scarf for Kanto, then use Specs after Fuchsia for the rest of the run.
Check Excadrill before starting. The guide calls for Rock Slide if Red Card
brings it into Fuchsia, while the linked team lists Drill Run instead.
https://docs.google.com/document/d/1PINJU34XcRW0hsQ5U9TPkbihCMZFkclspFo4HFHu9XE/edit?tab=t.0
https://pokepast.es/1c5d9427775213d5

DATA AND PRIVACY

With Starry Dance (Vee) selected at startup the app checks the document once.
Starting a run before the check finishes keeps the saved guide. To check
again, click the sync status or Refresh now. This updates both panels.
Switching routes and opening a second panel use the current copy.
Updates depend on Google publishing
and caching. The menu shows the time of the last successful fetch. A network
error or unsupported document format keeps the last usable route. A parsed
snapshot is bundled for offline use. The original guide is available from the
menu. Only the guide changes automatically. The application code is local.

If an update removes a saved fight, open Review Starry Dance (Vee) update.
Choose a replacement for each affected panel or cancel to defer the update.
No position changes until all choices are made. Check the original guide
if a format warning appears. Unreadable cache files fall back to the last
backup, a legacy copy or the bundled snapshot. A damaged local guide can be
restored from the ZIP without deleting settings. Only one running instance
can write to the profile. Use Two columns for simultaneous runs.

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
