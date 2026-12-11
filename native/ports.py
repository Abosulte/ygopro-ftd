"""Reserve distinct listening ports for the native processes before startup."""
import os
import runpy
from pathlib import Path

choose = runpy.run_path(str(Path(__file__).resolve().parents[1] / "ports.py"))["choose"]
previous = Path(".native/ports")
saved = dict(line.split("=", 1) for line in previous.read_text().splitlines()) if previous.exists() else {}
used = set()
for key, default in (("GAME_PORT", 4088), ("WS_PORT", 7912), ("API_PORT", 7922),
                     ("ANGELUS_PORT", 3001), ("WINDBOT_PORT", 2399)):
    port = choose(int(os.environ.get(key, saved.get(key, default))), None, used, key == "GAME_PORT")
    used.add(port)
    print(f"{key}={port}")
