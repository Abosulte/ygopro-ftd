"""Select public ports and retain this Compose project's active bindings."""
import os
import secrets
import socket
import subprocess
import sys
from pathlib import Path


def preferences():
    path = Path(".env")
    if not path.exists():
        return {}
    return dict(line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)


def owned_port(internal):
    if not Path(".env").exists():
        return None
    result = subprocess.run(
        ["docker", "compose", "port", "srvpro2", str(internal)],
        capture_output=True, text=True,
    )
    if result.returncode == 0 and result.stdout.strip():
        return int(result.stdout.splitlines()[0].rsplit(":", 1)[1])
    return None


def choose(start, owned, reserved, fixed=False):
    for distance in range(1 if fixed else 65535):
        for port in dict.fromkeys((start + distance, start - distance)):
            if port in reserved or not 1 <= port <= 65535:
                continue
            if port == owned:
                return port
            try:
                with socket.socket(socket.AF_INET) as probe:
                    probe.bind(("", port))
                if socket.has_ipv6:
                    with socket.socket(socket.AF_INET6) as probe:
                        probe.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                        probe.bind(("::", port))
                return port
            except OSError:
                continue
    raise SystemExit(f"端口 {start} 无法分配，请检查监听进程或设置 GAME_PORT")


if __name__ == "__main__":
    previous = preferences()
    used = set()
    for key, internal in (("GAME_PORT", 7911), ("WS_PORT", 7912), ("API_PORT", 7922)):
        default = 4088 if key == "GAME_PORT" else internal
        start = int(os.environ.get(key, previous.get(key, default)))
        port = choose(start, owned_port(internal), used, key == "GAME_PORT")
        used.add(port)
        print(f"{key}={port}")
    print("BUILD_DIR=" + sys.argv[1])
    secret = Path(".state/db-pass")
    if not secret.exists():
        secret.write_text(previous.get("DB_PASS") or secrets.token_hex(32))
    print("DB_PASS=" + secret.read_text().strip())
