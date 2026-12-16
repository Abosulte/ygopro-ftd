"""Official mycard database and base scripts, with TTT-MIX scripts and lists."""
from contextlib import closing
import json
import re
from pathlib import Path
import shutil
import sqlite3
import sys


def prepare(work, app):
    game = app / "ygopro"
    mix = work / "ttt/TTT-MIX"
    server = work / "ygopro"
    (game / "gframe").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(server / "gframe/config.h", game / "gframe/config.h")
    shutil.copyfile(server / "cards.cdb", game / "cards.cdb")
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
    with closing(sqlite3.connect((game / "cards.cdb").resolve().as_uri() + "?mode=ro", uri=True)) as db:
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
                entry = re.fullmatch(r"[ \t]*([0-9]+) +[ \t]*([012])(?:[ \t]+.*)?", line)
                if not lists or not entry:
                    raise ValueError(f"Invalid native TTT-MIX entry: {line!r}")
                code, count = map(int, entry.groups())
                if not 0 < code <= 0xffffffff:
                    raise ValueError(f"Invalid TTT-MIX card ID: {line!r}")
                limits[code] = count
        # The native loader hashes every entry, including IDs not yet in cards.cdb.
        # TTT-MIX can advance first. Report those IDs without filtering them.
        absent_from_db = set()
        for title, limits in lists.items():
            if not limits or 0 not in limits.values():
                raise ValueError(f"Missing forbidden cards in {title}")
            absent_from_db.update(limits.keys() - cards)
            print(f"{title}: {len(limits)} entries, {list(limits.values()).count(0)} forbidden")
        if absent_from_db:
            print(f"TTT-MIX list kept intact. IDs absent from server cards.cdb: "
                  f"{len(absent_from_db)} (first 20: {sorted(absent_from_db)[:20]})")
        missing = set(ids) - cards
        if len(ids) < 40 or missing:
            raise ValueError(f"Invalid WindBot deck, missing IDs {missing}")
    (bot / "408.json").write_text(json.dumps({"windbots": bots}), encoding="utf-8")
    shutil.copyfile(game / "cards.cdb", bot / "cards.cdb")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
