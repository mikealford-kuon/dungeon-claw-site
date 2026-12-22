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
