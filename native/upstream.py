"""Fetch pinned sources or prepare a candidate lock. Only --update follows branches."""
import argparse
from contextlib import closing
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / "upstream.lock"
REPOS = {
    "SRVPRO": ("https://github.com/mycard/srvpro.git", "master"),
    "YGOPRO": ("https://github.com/mycard/ygopro.git", "server"),
    "CORE": ("https://github.com/mycard/ygopro-core", "master"),
    "SCRIPT": ("https://github.com/mycard/ygopro-scripts", "master"),
    "TTT": ("https://github.com/MasterYuten/ygo_TTT-MIX.git", "main"),
    "WINDBOT": ("https://github.com/mycard/windbot.git", "master"),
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
    git(directory, "remote", "add", "origin", REPOS[key][0])
    flags = []
    if paths:
        git(directory, "sparse-checkout", "set", "--no-cone", *paths)
        flags.append("--filter=blob:none")
    git(directory, "fetch", "-q", "--depth=1", *flags, "origin", sha(rev), remote=True)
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


def advances(directory, url, branch, current, head):
    """A lagging or diverged GitHub mirror must never move the lock backward."""
    directory.mkdir()
    git(directory, "init", "-q")
    git(directory, "fetch", "-q", "--filter=blob:none", url, "refs/heads/" + branch if branch else sha(head), remote=True)
    if git(directory, "rev-parse", "FETCH_HEAD") != head:
        raise ValueError("Branch changed during update check. Retry on the new head.")
    result = subprocess.run(
        ["git", "merge-base", "--is-ancestor", current, head],
        cwd=directory, capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"},
    )
    if result.returncode in (0, 1):
        return result.returncode == 0
    # Fetching full branch history includes all ancestors of head. An absent
    # current commit means this mirror has not caught up to the deployed pin.
    if result.returncode == 128 and "Not a valid commit name" in result.stderr:
        return False
    result.check_returncode()


def checked_links(server, locks, temp):
    links = gitlinks(server)
    for key, head in links.items():
        if head != locks[key] and not advances(Path(temp) / key, REPOS[key][0], None, locks[key], head):
            raise ValueError(f"Review non-forward server gitlink: {key} {locks[key]} -> {head}")
    return links


def report_new_cards(temp, old, new):
    """Flag cards not restricted by the first TTT list when the server database changes."""
    import sqlite3

    def ids(name, rev):
        folder = temp / name
        checkout(folder, "YGOPRO", rev, "/cards.cdb")
        with closing(sqlite3.connect((folder / "cards.cdb").as_uri() + "?mode=ro", uri=True)) as db:
            return {row[0] for row in db.execute("SELECT id FROM datas")}

    added = ids("new", new["YGOPRO"]) - ids("old", old["YGOPRO"])
    if not added:
        return
    folder = temp / "list"
    checkout(folder, "TTT", new["TTT"], "/TTT-MIX/lflist.conf")
    first = (folder / "TTT-MIX/lflist.conf").read_text(encoding="utf-8-sig").split("!", 2)[1]
    listed = {int(code) for code in re.findall(r"^(\d+) +[012]\b", first, re.M)}
    unrestricted = sorted(added - listed)
    if unrestricted:
        print(f"::warning::Review new cards outside the first TTT list: {unrestricted}")


def update():
    locks = read_lock(LOCK)
    with tempfile.TemporaryDirectory() as temp:
        server = Path(temp) / "server"
        for key, (url, branch) in REPOS.items():
            if key in LINKS:  # Only the server gitlinks select the core and scripts.
                continue
            head = sha(git(temp, "ls-remote", "--exit-code", url, "refs/heads/" + branch,
                           remote=True).split()[0])
            if head == locks[key]:
                continue
            if not advances(Path(temp) / key, url, branch, locks[key], head):
                print(f"::warning::{key} GitHub head {head} does not descend from {locks[key]}; keeping pin")
                continue
            if key == "TTT":
                def resources(rev):
                    return tuple(git(Path(temp) / key, "rev-parse", f"{rev}:TTT-MIX/{item}")
                                 for item in ("script", "lflist.conf"))
                if resources(head) == resources(locks[key]):
                    print("TTT-MIX scripts and list unchanged, keeping pin")
                    continue
            if key == "YGOPRO":
                checkout(server, key, head, "/.gitmodules")
                locks.update(checked_links(server, locks, temp))
            locks[key] = head
        previous = read_lock(LOCK)
        if locks["YGOPRO"] != previous["YGOPRO"]:
            report_new_cards(Path(temp), previous, locks)
    LOCK.write_bytes("".join(f"{k}={locks[k]}\n" for k in REPOS).encode("ascii"))


def verify_sources(server):
    premake = (server / "gframe/premake5.lua").read_text(encoding="utf-8").split("\nelse\n")[0]
    cpp = set(re.findall(r'"([^"]+\.cpp)"', premake))
    cmake = set(re.findall(r"\$\{gframe\}/([\w_]+\.cpp)", (ROOT / "native/engine.cmake").read_text(encoding="utf-8")))
    summary = f"gframe/premake5.lua ({len(cpp)}), native/engine.cmake ({len(cmake)})"
    if not cpp or not cmake:
        raise ValueError(f"Cannot parse server source list: {summary}. Review file format.")
    if cpp != cmake:
        raise ValueError(f"Server sources differ: {summary}. Only upstream: {sorted(cpp - cmake)}, "
                         f"only CMake: {sorted(cmake - cpp)}")


def needs_windbot_patch(repo):
    if not (repo / "Server.cs").exists():
        # Legacy Program.cs is CRLF in Git, while the patch uses LF.
        program = repo / "Program.cs"
        program.write_bytes(program.read_bytes().replace(b"\r\n", b"\n"))
        return True
    address = ET.parse(repo / "App.config").find("./appSettings/add[@key='ServerAddress']")
    if (address is None or address.get("value") != "127.0.0.1" or
            '"http://" + Config.ServerAddress + ":" + Config.ServerPort' not in
            (repo / "Server.cs").read_text(encoding="utf-8")):
        raise ValueError("Review WindBot HTTP listener: expected loopback ServerAddress")
    return False


def fetch(work):
    locks = read_lock(LOCK)
    server = work / "ygopro"
    checkout(server, "YGOPRO", locks["YGOPRO"])
    verify_sources(server)
    for key, commit in gitlinks(server).items():
        if locks[key] != commit:
            raise ValueError(f"{key} does not match mycard/ygopro server")
        checkout(server / LINKS[key], key, commit)
    checkout(work / "srvpro", "SRVPRO", locks["SRVPRO"])
    checkout(work / "windbot", "WINDBOT", locks["WINDBOT"])
    checkout(work / "ttt", "TTT", locks["TTT"], "/TTT-MIX/script/", "/TTT-MIX/lflist.conf")

    for key, repo in (("srvpro", work / "srvpro"), ("ygopro", server),
                      ("core", server / "ocgcore"), ("windbot", work / "windbot")):
        if key == "windbot" and not needs_windbot_patch(repo):
            continue
        patches = [ROOT / "patches" / (key + ".patch")]
        if key == "srvpro":
            layout = "worker" if (repo / "https-worker-thread.coffee").is_file() else "legacy"
            patches.append(ROOT / "patches" / f"srvpro-{layout}.patch")
        print(f"Checking {', '.join(p.name for p in patches)} against {locks[key.upper()]}", flush=True)
        git(repo, "apply", "--check", *patches)
        git(repo, "apply", *patches)
    definitions = (server / "ocgcore/common.h").read_text()
    for bit, expected in (("8000", "DUEL_FIRST_TURN_DRAW"),
                          ("4000", "DUEL_DISABLE_EXTRA_MONSTER_ZONES")):
        names = re.findall(rf"^#define\s+(DUEL_\w+)\s+0x0*{bit}\b", definitions, re.M)
        if names != [expected]:
            raise ValueError(f"Review conflicting duel flag 0x{bit}: {names}")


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
