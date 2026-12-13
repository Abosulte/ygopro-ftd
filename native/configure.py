"""Run in the srvpro release directory. config/, logs/ and replays/ are persistent."""
import json
import os
import secrets
import sys
from pathlib import Path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write(path, obj):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.chmod(0o600)
    temp.replace(path)


def port_from_env(key, default):
    raw = os.getenv(key, str(default))
    try:
        port = int(raw)
    except ValueError:
        raise SystemExit(f"{key} 必须是 1..65535 的整数") from None
    if not 1 <= port <= 65535:
        raise SystemExit(f"{key} 必须是 1..65535 的整数")
    return port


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
template = Path("408.json")
cfg = read(path) if path.exists() else {}
if template.exists():
    add_missing(cfg, read(template))
elif not path.exists():
    raise SystemExit("首次启动需要 408.json 或已有的 config/config.json")
else:
    print("未找到 408.json，沿用已有配置，跳过合服默认值补齐。", file=sys.stderr)

modules = cfg.setdefault("modules", {})
windbot = modules.setdefault("windbot", {})
http = modules.setdefault("http", {})
neos = modules.setdefault("neos", {})
ports = {"GAME_PORT": port_from_env("GAME_PORT", 4088),
         "API_PORT": port_from_env("API_PORT", 7922)}
if neos.get("enabled"):
    ports["WS_PORT"] = port_from_env("WS_PORT", 7912)
if http.get("ssl", {}).get("enabled"):
    ports["HTTPS_PORT"] = port_from_env("HTTPS_PORT", http["ssl"].get("port", 7923))
    http["ssl"]["port"] = ports["HTTPS_PORT"]
if windbot.get("enabled") and windbot.get("spawn"):
    ports["WINDBOT_PORT"] = port_from_env("WINDBOT_PORT", 2399)
elif "WINDBOT_PORT" in os.environ:
    print("未启动本地 WindBot，WINDBOT_PORT 不生效；远程端口由 modules.windbot.port 配置。",
          file=sys.stderr)
if len(set(ports.values())) != len(ports):
    raise SystemExit("本地监听端口必须互不重复")
cfg["port"] = ports["GAME_PORT"]
cfg["bind"] = os.environ.get("GAME_BIND", "::")
http.update(port=ports["API_PORT"], bind=os.getenv("API_BIND") or "127.0.0.1")
if "WS_PORT" in ports:
    neos.update(port=ports["WS_PORT"], bind=os.getenv("NEOS_BIND") or cfg["bind"])
if "WINDBOT_PORT" in ports:
    windbot["port"] = ports["WINDBOT_PORT"]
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
