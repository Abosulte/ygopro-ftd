"""Run in the srvpro release directory. config/, logs/ and replays/ are persistent."""
import json
import os
import secrets
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, obj):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.chmod(0o600)
    temp.replace(path)


def add_missing(existing, defaults):
    for key, value in defaults.items():
        if key not in existing:
            existing[key] = value
        elif isinstance(existing[key], dict) and isinstance(value, dict):
            add_missing(existing[key], value)


os.umask(0o077)
for directory in ("config", "logs", "replays", "decks"):
    Path(directory).mkdir(exist_ok=True)
path = Path("config/config.json")
defaults = read("408.json")
cfg = read(path) if path.exists() else {}
add_missing(cfg, defaults)
modules = cfg["modules"]
ports = {key: int(os.getenv(key, default)) for key, default in
         (("GAME_PORT", 4088), ("API_PORT", 7922), ("WS_PORT", 7912), ("WINDBOT_PORT", 2399))}
if len(set(ports.values())) != len(ports) or not all(0 < p < 65536 for p in ports.values()):
    raise SystemExit("端口必须互不重复，取值 1..65535")
cfg["port"] = ports["GAME_PORT"]
cfg["bind"] = os.environ.get("GAME_BIND", "::")
modules["http"].update(port=ports["API_PORT"], bind=os.getenv("API_BIND", "127.0.0.1"))
modules["neos"]["port"] = ports["WS_PORT"]
# Leave explicitly configured remote WindBot endpoints intact.
if modules["windbot"].get("spawn"):
    modules["windbot"]["port"] = ports["WINDBOT_PORT"]
write(path, cfg)

admin = Path("config/admin_user.json")
if not admin.exists():
    users = read("data/default_data.json")["users"]
    users["users"] = {"admin": {"enabled": True, "permissions": "sudo",
                                "password": secrets.token_hex(24)}}
    write(admin, users)
else:
    read(admin)  # Reject invalid JSON before upstream falls back to sample accounts.
print(" ".join(f"{key}={value}" for key, value in ports.items()), flush=True)
