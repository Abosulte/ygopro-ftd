"""Fetch pinned sources or prepare a candidate lock. Only --update follows branches."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "upstream.lock"
REPOS = {
    "SRVPRO": ("https://code.moenext.com/mycard/srvpro.git", "master"),
    "YGOPRO": ("https://code.moenext.com/mycard/ygopro.git", "server"),
    "CORE": ("https://github.com/mycard/ygopro-core", "master"),
    "SCRIPT": ("https://github.com/mycard/ygopro-scripts", "master"),
    "TTT": ("https://github.com/MasterYuten/ygo_TTT-MIX.git", "main"),
    "WINDBOT": ("https://code.moenext.com/mycard/windbot.git", "master"),
}
LINKS = {"CORE": "ocgcore", "SCRIPT": "script"}


def git(directory, *args, remote=False):
    for attempt in range(3):
        try:
            return subprocess.check_output(
                ["git", "-c", "core.autocrlf=false", "-c", "http.lowSpeedLimit=256",
                 "-c", "http.lowSpeedTime=45", *args], cwd=directory,
                encoding="utf-8", env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}).strip()
        except subprocess.CalledProcessError:
            if not remote or attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def sha(value):
    if not re.fullmatch("[0-9a-f]{40}", value):
        raise ValueError(f"Invalid commit {value!r}")
    return value


def read_lock(path):
    rows = [line.split("=") for line in path.read_text().splitlines()]
    if [row[0] for row in rows] != list(REPOS):
        raise ValueError("Unexpected lock keys or order")
    return {key: sha(value) for key, value in rows}


def checkout(directory, key, rev, *paths):
    directory.mkdir(parents=True, exist_ok=True)
    if any(directory.iterdir()):
        raise ValueError(f"Expected empty directory: {directory}")
    git(directory, "init", "-q")
    url = REPOS[key][0]
    # The server gitlinks and their repositories are also hosted on GitHub.
    # Keep Moenext authoritative for branch discovery, and fetch identical objects.
    primary = "https://github.com/mycard/ygopro.git" if key == "YGOPRO" else url
    git(directory, "remote", "add", "origin", primary)
    flags = []
    if paths:
        git(directory, "sparse-checkout", "set", "--no-cone", *paths)
        flags.append("--filter=blob:none")
    mirrors = [primary]
    if key == "YGOPRO":
        mirrors.append(url)
    elif key in ("SRVPRO", "WINDBOT"):
        mirrors += ["https://github.com/mycard/" + url.rsplit("/", 1)[1],
                    "https://github.com/Abosulte/ygopro-ftd.git"]
    for index, mirror in enumerate(mirrors):
        if index:
            print(f"Retrying the same {key} commit via {mirror}", flush=True)
            git(directory, "remote", "set-url", "origin", mirror)
        try:
            git(directory, "fetch", "-q", "--depth=1", *flags, "origin", sha(rev), remote=True)
            break
        except subprocess.CalledProcessError:
            if index == len(mirrors) - 1:
                raise
    git(directory, "checkout", "-q", "--detach", "FETCH_HEAD", remote=True)
    if git(directory, "rev-parse", "HEAD") != rev:
        raise ValueError(f"{key} commit mismatch")


def gitlinks(server):
    result = {}
    for key, folder in LINKS.items():
        url = git(server, "config", "-f", ".gitmodules", "--get", f"submodule.{folder}.url")
        mode, kind, commit, name = git(server, "ls-tree", "HEAD", folder).split()
        if (mode, kind, name) != ("160000", "commit", folder) or url.removesuffix(".git") != REPOS[key][0]:
            raise ValueError(f"Review changed submodule {folder} at {url}")
        result[key] = sha(commit)
    return result


def update():
    locks = read_lock(LOCK)
    with tempfile.TemporaryDirectory() as temp:
        server = Path(temp) / "server"
        for key, (url, branch) in REPOS.items():
            head = sha(git(temp, "ls-remote", "--exit-code", url, "refs/heads/" + branch,
                           remote=True).split()[0])
            if key in LINKS:
                print(f"{key} branch {head}, server gitlink {locks[key]}")
                continue
            if key == "YGOPRO" and head != locks[key]:
                checkout(server, key, head, "/.gitmodules")
                locks.update(gitlinks(server))
            locks[key] = head
    LOCK.write_bytes("".join(f"{k}={locks[k]}\n" for k in REPOS).encode("ascii"))


def fetch(work):
    locks = read_lock(LOCK)
    server = work / "ygopro"
    checkout(server, "YGOPRO", locks["YGOPRO"])
    for key, commit in gitlinks(server).items():
        if locks[key] != commit:
            raise ValueError(f"{key} does not match mycard/ygopro server")
        checkout(server / LINKS[key], key, commit)
    checkout(work / "srvpro", "SRVPRO", locks["SRVPRO"])
    checkout(work / "windbot", "WINDBOT", locks["WINDBOT"])
    checkout(work / "ttt", "TTT", locks["TTT"], "/TTT-MIX/script/", "/TTT-MIX/lflist.conf")

    # Program.cs is CRLF in Git. Keep the reviewable patch LF on all platforms.
    program = work / "windbot/Program.cs"
    program.write_bytes(program.read_bytes().replace(b"\r\n", b"\n"))
    for key, repo in (("srvpro", work / "srvpro"), ("ygopro", server),
                      ("core", server / "ocgcore"), ("windbot", work / "windbot")):
        patch = str(ROOT / "patches" / (key + ".patch"))
        git(repo, "apply", "--check", patch)
        git(repo, "apply", patch)
        print(f"Applied {key}.patch to {locks[key.upper()]}")
    definitions = (server / "ocgcore/common.h").read_text()
    bits = re.findall(r"^#define\s+(DUEL_\w+)\s+0x0*200\b", definitions, re.M)
    if bits != ["DUEL_FIRST_TURN_DRAW"]:
        raise ValueError(f"Review conflicting duel flags: {bits}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--update", action="store_true")
    action.add_argument("--fetch", type=Path)
    args = parser.parse_args()
    if args.update:
        update()
    else:
        fetch(args.fetch.resolve())
