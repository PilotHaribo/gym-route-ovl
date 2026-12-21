# In-game checks for v2.0.3

Use the extracted Windows build. Hover the title to check the version. Record the Windows display scale, game resolution, UI scale, window mode and route. Back up `%USERPROFILE%\.gym-route-ovl` before testing an upgrade. Keep the game labels visible and the overlay outside the capture boxes.

## Before using a charm

- [ ] **Cold start.** Click Start and then Next fight immediately. Check for a first-click stall, double advance or a frozen overlay. Go back and repeat with OCR enabled.
- [ ] **Closing animation.** Put different gyms on each side. Close the left panel with ×. The far left disappears first, the wipe moves right to the divider, and the surviving run stays in place. Look for stray text, a flash or a jump. Reopen two columns and close the right side. Repeat with animations off and with one panel folded.
- [ ] **Starting items.** Try all six routes. Check the starting leads, held items, Swaps hints and supplies against the guide. Check an item, change routes and return. Reset must only clear the current list. Checkmarks clear on exit. A route without listed supplies has no checklist.
- [ ] **Reckless Slash.** Start at Fortree with Vanilluxe and Meloetta. Verify Grass → Fire → Water at Striaton, the optional Driftveil skip and the Mahogany finish. Check the Blackthorn moveset warning.
- [ ] **Optional gyms.** On 7 Hells Meloetta, check Mossdeep as an alternate start and Lavaridge as the regular start. Check Driftveil in Up next, Jump, the banner and compact view. Expect a single ★ and no visible Optional label. Hover the banner to distinguish original guide stars.
- [ ] **Game focus.** With PokeMMO focused, try Ctrl+Alt+Left, Right and Space. Add Shift for the right panel. Confirm only the intended panel moves or folds, with no unwanted game or display action. Verify Back, Next and Jump still work with tracking paused.

## One full run

- [ ] **Guide notes.** Check Castelia and Fuchsia on the refreshed Starry Dance (Vee) route. The potion reminder and both targeting and lead reminders should appear below the moves in amber. Compare with Prehistoric 5 in the other column. Fold each panel and use Show notes to expand it again.

- [ ] **Kanto outdoor arrivals.** Follow Starry Dance (Vee) from Saffron to Celadon to Fuchsia. Stay outside each gym for several seconds. Check whether each city advances before entry. Record the area marker, last scan and label box size on a miss. Repeat at Lavaridge with VILLAGE visible and verify entering the gym does not advance twice.

- [ ] **City arrival.** Keep the complete first line in the box. On Starry Dance (Vee), fly from Olivine to Goldenrod with opponent tracking paused. Expect one advance while the label still says Goldenrod City CITY · CH 4. Enter the gym and verify that INSIDE does not trigger a second advance. Repeat for Violet with both scanners on.
- [ ] **Outdoor backgrounds.** Wait outside on bright ground for three seconds, then walk to a darker spot. Try with opponent scans on and off. If the panel says Check label, hover the tracking button and record the last reading, the game UI scale and whether the same box succeeds indoors.
- [ ] **Teleport and skips.** At Cianwood on the bundled Starry Dance (Vee) route, heal via Teleport to Olivine. The guide should stay at Cianwood. Visit Saffron or skip it for Celadon. Either should advance. Use the actual next two distinct cities if the live guide changed. After Fuchsia, heal in Vermilion and verify the guide stays on Fuchsia. Go to Cinnabar, then Vermilion. Confirm both advances.
- [ ] **Opening decision.** Draw one box around both English opponent names and levels. Check the highlighted line against the actual opening pair and guide. At Violet, a single Pelipper or Pidgeot match should select its line on either side. An unrelated opening should leave the default solve. A later switch must not trigger an opening-only line. At Lavaridge, include levels and verify that only level 85 Arcanine highlights its line. Use Rescan only with the original leads visible.
- [ ] **Travel and navigation.** Check the colored party leads before flying and moves on arrival. Try Striaton’s three tabs, a long solve, Show notes, compact mode and scrolling near the bottom of the display. Manual navigation should stay usable throughout.
- [ ] **Recovery.** Pause city and opponent tracking separately. Cover a capture area with the overlay, move it away, then clear and reselect the area. Watch for a false advance, stale highlight or a scanner that never recovers.
- [ ] **Performance.** Compare responsiveness early and late in the run. Record missed cities, wrong highlights, unwanted jumps and game stutter. If performance degrades, note Task Manager CPU and memory with OCR active and paused.

## Two games and persistence

- [ ] **Four areas.** Assign a city box and a battle box to each game. Try different routes and then the same route at different gyms. Move or battle in only one game. Pause, fold, rescan or close one panel. The other run must keep its own progress, highlights and areas.
- [ ] **Restart.** Set different preview counts and positions. Close both panels, reopen and Resume. Verify both routes, saved gyms, tracking settings and selections. After a monitor change, check that invalid selections prompt for reselection.
- [ ] **Starry Dance (Vee) sync.** Launch offline with a saved route. Confirm it runs, then reconnect and refresh manually. Also start a run while the launch check is pending. A late check must leave the active run alone.

## When these encounters come up

Record **not encountered** separately from a pass. The reader sees names and levels and cannot measure turns. Compare the actual turn to the highlight.

| Route and gym | Expected result |
| --- | --- |
| 7 Hells Meloetta, Rustboro | Tyranitar needs Probopass or Relicanth. Tyranitar alone is insufficient. |
| 6 Pillars, Lavaridge | Houndoom or level 85 Arcanine qualifies. Another Arcanine level alone does not. |
| Prehistoric 5, Pewter | Distinguish an opening Toxicroak from a Toxicroak entering on turn two. Check that the corresponding instruction wins. |
| 7 Hells Meloetta, Sootopolis and Driftveil | Check later Corsola and Seismitoad respectively. Leaving the city must clear the watch. |
| 7 Hells Standard, Fortree | An opening Pelipper or Altaria should highlight the Icy Wind alternative. |
| Reckless Slash, Oreburgh | The Tyranitar + Excadrill alternative requires both leads. Without a match, check the opening options manually. |
| Reckless Slash, Mistralton | An opening Pelipper must never trigger the last-turn instruction. |

## Merge decision

Aim for one complete solo run and one sustained two-game session. Hold the merge for crashes, lost settings, cross-panel interference, reproducible wrong advances or solves, or persistent performance problems. Track unobserved encounters separately and keep opponent OCR labeled experimental until verified in live play.

For a failure, record the build, panel, route, gym, turn, visible labels, expected result, actual result and whether it repeats. A cropped screenshot of the labels and overlay is useful. Leave chat and account details out.
