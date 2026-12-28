"""Photographs card.html with Chrome: the picture for shared links, and the ones for launch pages.

python assets/cards.py CHROME [FOLDER]
"""

import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parent / "web" / "public"
SITE = [("card", "card.png", 1200, 630), ("icon", "icon.png", 512, 512)]
LAUNCH = [
    ("card", "1-switch.png", 1270, 760),
    ("ask", "2-asks.png", 1270, 760),
    ("start", "3-start.png", 1270, 760),
    ("proof", "4-proof.png", 1270, 760),
    ("card", "github.png", 1280, 640),
    ("icon", "logo.png", 512, 512),
]


def shoot(chrome: str, part: str, out: Path, width: int, height: int) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        subprocess.run(
            [chrome, "--headless=new", f"--user-data-dir={profile}", "--hide-scrollbars",
             "--allow-file-access-from-files", f"--window-size={width},{height}",
             f"--screenshot={out.resolve()}", f"{(HERE / 'card.html').as_uri()}#{part}"],
            check=True, capture_output=True, timeout=60,
        )  # fmt: skip


if __name__ == "__main__":
    chrome, *folder = sys.argv[1:]
    jobs = [(part, PUBLIC / name, *size) for part, name, *size in SITE]
    jobs += [(part, Path(folder[0]) / name, *size) for part, name, *size in LAUNCH if folder]
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda job: shoot(chrome, *job), jobs))
