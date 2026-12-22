#!/usr/bin/env python3
"""Fold index.html and assets/ into one file, for hosts that only accept a single page.

    python3 build_single.py            -> dist/dungeon-claw.html
"""
import base64, mimetypes, pathlib, re
here = pathlib.Path(__file__).parent
page = (here / "index.html").read_text()
page = re.sub(r'<link rel="preload"[^>]+>\n', "", page)
mimetypes.add_type("font/woff2", ".woff2"); mimetypes.add_type("image/webp", ".webp")
def data(name):
    f = here / name
    return f"data:{mimetypes.guess_type(f.name)[0]};base64,{base64.b64encode(f.read_bytes()).decode()}"
# the vault and washi textures appear more than once: keep one copy of the paper in a CSS variable
page = page.replace("url(assets/washi.webp)", "var(--washi)").replace(":root{\n", f":root{{\n  --washi:url({data('assets/washi.webp')});\n", 1)
page = re.sub(r"(?<!com/)assets/[\w.-]+", lambda m: data(m[0]), page)
out = here / "dist"; out.mkdir(exist_ok=True)
(out / "dungeon-claw.html").write_text(page)
print(out / "dungeon-claw.html", f"{len(page)/1e6:.1f} MB")
