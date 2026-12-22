# dungeon-claw.com

The coming-soon page for Dungeon Claw. Plain HTML, CSS and JavaScript; no build step, no trackers, no third-party requests.

- **To publish on a normal host:** upload `index.html` and the `assets/` folder to the web root.
- **For a host that takes only one file:** run `python3 build_single.py` and upload `dist/dungeon-claw.html` as `index.html`. Upload `assets/share.jpg` too if you can; link previews use it.
- **To preview:** `python3 -m http.server` in this folder.

The page stores visits and the visitor's first accusation in their own browser (`localStorage`) and sends nothing anywhere.

## Credits

- Character lines and paintings come from the `dungeon-claw` repository. The court case was written for this page.
- `assets/drip.mp3`: cut from "Water Dripping in Cave.wav" by Sclolex, [Freesound 177958](https://freesound.org/people/Sclolex/sounds/177958/), CC0.
- Barlow Condensed and IBM Plex Sans: SIL Open Font License.
- Paper texture: KUON.ai.
- The 1977 printout quotes `zork/dung.56` in [MITDDC/zork](https://github.com/MITDDC/zork), published by MIT Libraries, Department of Distinctive Collections, under MIT No Attribution "to the extent that MIT holds rights". Line breaks are ours.

## History, and where each date comes from

- December 1977, the four authors, the Dungeon name and the 12/12/77 date: `dung.56` and `tree.txt` in MITDDC/zork.
- 1980: the [Zork I source repository](https://github.com/historicalsource/zork1).
- 2020: first commit in MITDDC/zork, 5 May 2020.
- November 2025: the [Microsoft announcement](https://opensource.microsoft.com/blog/2025/11/20/preserving-code-that-shaped-generations-zork-i-ii-and-iii-go-open-source/); first npm release of `warelay`, OpenClaw's first name, 25 November 2025.
- 30 January 2026: OpenClaw's own [lore page](https://docs.openclaw.ai/start/lore).

Dungeon Claw is planned as an open source game that runs on the player's own computer with the player's own AI agent. Do not describe a hosted or shared world, name supported agents, or say the code is already open.

The mainframe game was known as Zork as well as Dungeon, so do not write that it was "called Dungeon before it was called Zork". 12 December 2027 is an anniversary, not a launch date.
