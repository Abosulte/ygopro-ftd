"""Pinned Chinese database, server scripts and TTT-MIX resources."""
from contextlib import closing
import json
import re
from pathlib import Path
import shutil
import sqlite3
import sys

DATABASE_PATH = "locales/zh-CN/cards.cdb"
TYPE_NORMAL, TYPE_TOKEN, TYPE_PENDULUM = 0x10, 0x4000, 0x1000000


def pending_cards(work):
    """Only new, unscripted cards can wait for the server's next script update."""
    server = work / "ygopro"
    db_path = work / "database" / DATABASE_PATH
    with closing(sqlite3.connect((server / "cards.cdb").as_uri() + "?mode=ro", uri=True)) as old:
        known = {row[0] for row in old.execute("SELECT id FROM datas")}
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True)) as db:
        rows = {code: (alias, kind) for code, alias, kind in db.execute("SELECT id, alias, type FROM datas")}
    if not known or known - rows.keys():
        raise ValueError(f"Review missing server cards in zh-CN database: {sorted(known - rows.keys())[:20]}")
    result = set()
    for code in rows.keys() - known:
        if not isinstance(code, int) or not 0 < code <= 0xffffffff:
            raise ValueError(f"Invalid database ID {code!r}")
        alias, kind = rows[code]
        # Let the engine resolve alternate artwork and check its actual script.
        if alias or kind & TYPE_TOKEN or (kind & TYPE_NORMAL and not kind & TYPE_PENDULUM):
            continue
        if not any((root / f"script/c{code}.lua").is_file()
                   for root in (server, work / "ttt/TTT-MIX")):
            result.add(code)
    return result


def write_pending_cards(work):
    # A compile-time list keeps the two deployed databases byte-identical to
    # upstream and blocks unsupported cards even in rooms without a banlist.
    codes = pending_cards(work)
    path = work / "ygopro/gframe/pending_cards.inc"
    path.write_text("".join(f"{code}u,\n" for code in sorted(codes)), encoding="ascii")
    if codes:
        print(f"Waiting for server card scripts: {sorted(codes)}")


def check_pending(codes, lists, deck):
    for title, limits in lists.items():
        unsafe = sorted(code for code in codes if limits.get(code) != 0)
        if unsafe:
            raise ValueError(f"Missing scripts for cards not forbidden in {title}: {unsafe}")
    if codes.intersection(deck):
        raise ValueError(f"WindBot requires missing scripts: {sorted(codes.intersection(deck))}")


def prepare(work, app):
    game = app / "ygopro"
    mix = work / "ttt/TTT-MIX"
    server = work / "ygopro"
    (game / "gframe").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(server / "gframe/config.h", game / "gframe/config.h")
    shutil.copyfile(work / "database" / DATABASE_PATH, game / "cards.cdb")
    for src, dst in ((server, game), (mix, game / "expansions")):
        shutil.copytree(src / "script", dst / "script", ignore=shutil.ignore_patterns(".git"))
        shutil.copyfile(src / "lflist.conf", dst / "lflist.conf")
        if not any((dst / "script").glob("c*.lua")):
            raise ValueError(f"Missing scripts in {src}")
    for script in ("constant", "utility", "procedure"):
        if not (game / f"script/{script}.lua").stat().st_size:
            raise ValueError(f"Empty {script}.lua")
    # Both srvpro and the native server enumerate expansions before the base file.
    banlist = game / "expansions/lflist.conf"
    sections = [line.rstrip() for line in banlist.read_text(encoding="utf-8-sig").splitlines()]
    # The native loader requires headings/comments in column one and a literal
    # space after the card ID. Validate the original bytes without rewriting TTT.
    for line in sections:
        if line.lstrip().startswith(("!", "#")) and line != line.lstrip():
            raise ValueError(f"TTT-MIX heading or comment must start in column one: {line!r}")
    titles = [line.strip() for line in sections if line.startswith("!")]
    if titles != ["!2006.3.1", "!2005.4.1 TCG", "!2007.9.1"]:
        raise ValueError(f"Review changed TTT-MIX list order: {titles}")

    bot = app / "windbot"
    entries = json.loads((work / "windbot/bots.json").read_text(encoding="utf-8-sig"))
    bots = [b for b in entries["windbots"] if b["deck"] == "Chaos408" and not b.get("hidden")]
    if not bots:
        raise ValueError("Missing Chaos408 WindBot")
    deck = (bot / "Decks/AI_Chaos408.ydk").read_text(encoding="utf-8-sig")
    ids = [int(line) for line in deck.splitlines() if line.strip().isdigit()]
    with closing(sqlite3.connect((game / "cards.cdb").as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise ValueError("Corrupt cards.cdb")
        cards = {row[0] for row in db.execute("SELECT id FROM datas")}
        scripts = {int(f.stem[1:]) for f in (mix / "script").glob("c*.lua") if f.stem[1:].isdigit()}
        if scripts - cards:
            raise ValueError(f"TTT-MIX scripts missing from cards.cdb: {sorted(scripts - cards)[:20]}")
        lists = {}
        for line in sections:
            if line.startswith("!"):
                limits = lists[line.strip()] = {}
            elif line and not line.startswith("#"):
                entry = re.fullmatch(r"[ \t]*(\d+) +[ \t]*([012])(?:[ \t]+.*)?", line)
                if not lists or not entry:
                    raise ValueError(f"Invalid native TTT-MIX entry: {line!r}")
                code, count = entry.groups()
                if int(code) not in cards or int(count) not in (0, 1, 2):
                    raise ValueError(f"TTT-MIX list and official database disagree: {line}")
                limits[int(code)] = int(count)
        for title, limits in lists.items():
            if not limits or 0 not in limits.values():
                raise ValueError(f"Missing forbidden cards in {title}")
            print(f"{title}: {len(limits)} entries, {list(limits.values()).count(0)} forbidden")
        check_pending(pending_cards(work), lists, ids)
        missing = set(ids) - cards
        if len(ids) < 40 or missing:
            raise ValueError(f"Invalid WindBot deck, missing IDs {missing}")
    (bot / "408.json").write_text(json.dumps({"windbots": bots}), encoding="utf-8")
    shutil.copyfile(game / "cards.cdb", bot / "cards.cdb")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
