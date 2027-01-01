"""Offline checks. Push only to temporary local repositories and simulate GitHub."""
import base64
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "native"))
import propose
import resources
import upstream


class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        lock = Path(tmp.name) / "upstream.lock"
        lock.write_bytes(upstream.LOCK.read_bytes())
        self.start_patch(patch.object(propose, "LOCK", lock))
        pins = upstream.read_lock(lock)
        self.candidate = lock.read_bytes().replace(pins["TTT"].encode(), b"a" * 40)
        self.start_patch(patch.dict(os.environ, {
            "GITHUB_REPOSITORY": "sample/ftd", "BASE": "main",
            "CANDIDATE_LOCK": base64.b64encode(self.candidate).decode(),
            "GITHUB_RUN_ID": "10", "GIT_ALLOW_PROTOCOL": "file",
            "GIT_CONFIG_COUNT": "0", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"
        }))
        self.calls = []
        self.prs = [self.pr(1), self.pr(2), self.pr(3, author="user"),
                    self.pr(4, repo="fork/ftd"), self.pr(5, branch="manual"), self.pr(6, marker="")]
        self.run_git = propose.run
        self.start_patch(patch.object(propose, "run", self.command))

    def test_windbot_listener(self):
        repo = propose.LOCK.parent
        program = repo / "Program.cs"
        program.write_bytes(b"legacy\r\n")
        self.assertTrue(upstream.needs_windbot_patch(repo))
        self.assertEqual(program.read_bytes(), b"legacy\n")
        server = repo / "Server.cs"
        server.write_text('string prefix = "http://" + Config.ServerAddress + ":" + Config.ServerPort + "/";')
        config = repo / "App.config"
        xml = '<configuration><appSettings><add key="ServerAddress" value="{}"/></appSettings></configuration>'
        config.write_text(xml.format("+"))
        with self.assertRaisesRegex(ValueError, "loopback"):
            upstream.needs_windbot_patch(repo)
        config.write_text(xml.format("127.0.0.1"))
        self.assertFalse(upstream.needs_windbot_patch(repo))
        server.write_text('string prefix = "http://+:2399/";')
        with self.assertRaisesRegex(ValueError, "loopback"):
            upstream.needs_windbot_patch(repo)

    def test_review_new_cards_against_first_list_only(self):
        def fixture(folder, key, rev, *paths):
            folder.mkdir()
            if key == "TTT":
                (folder / "TTT-MIX").mkdir()
                (folder / "TTT-MIX/lflist.conf").write_text("!first\n2 0\n!second\n3 1\n")
            else:
                self.assertEqual(key, "YGOPRO")
                path = folder / "cards.cdb"
                self.assertEqual(paths, ("/cards.cdb",))
                with closing(sqlite3.connect(path)) as db, db:
                    db.execute("CREATE TABLE datas(id)")
                    db.executemany("INSERT INTO datas VALUES (?)", [(1,)] if rev == "old" else [(1,), (2,), (3,)])

        with tempfile.TemporaryDirectory() as tmp, patch.object(upstream, "checkout", fixture), \
                patch("builtins.print") as warning:
            upstream.report_new_cards(Path(tmp), {"YGOPRO": "old"}, {"YGOPRO": "new", "TTT": "mix"})
            warning.assert_called_once_with("::warning::Review new cards outside the first TTT list: [3]")

    def start_patch(self, p):
        p.start()
        self.addCleanup(p.stop)

    def git(self, *args):
        return self.run_git("git", "-C", str(propose.LOCK.parent), *args)

    def init_remote(self):
        self.git("init", "-q", "-b", "main")
        self.git("init", "-q", "--bare", "remote.git")
        self.git("remote", "add", "origin", "remote.git")
        self.git("add", "upstream.lock")
        self.git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-qm", "base")
        self.git("push", "-q", "origin", "main")

    def pr(self, number, author="github-actions[bot]", repo="sample/ftd",
           branch="automation/mycard-old", marker=propose.MARKER, tip=""):
        return {"number": number, "user": {"login": author}, "body": marker,
                "base": {"ref": "main"}, "head": {"ref": branch, "sha": tip, "repo": {"full_name": repo}},
                "html_url": "https://github.com/sample/ftd/pull/" + str(number)}

    def command(self, *args):
        self.calls.append(args)
        if args[0] == "git":
            return self.git(*args[1:])
        if args[:2] == ("gh", "api"):
            return json.dumps([self.prs])
        if args[:3] == ("gh", "pr", "create"):
            return "https://github.com/sample/ftd/pull/7"
        return ""

    def test_only_close_matching_prs_after_publication(self):
        self.init_remote()
        output = propose.LOCK.with_name("output")
        with patch.dict(os.environ, GITHUB_OUTPUT=str(output)):
            propose.main()
        self.assertEqual(output.read_text(), "url=https://github.com/sample/ftd/pull/7\n")
        ops = [cmd[2:4] for cmd in self.calls if cmd[:2] == ("gh", "pr")]
        self.assertEqual(ops, [("create", "--base"), ("close", "1"), ("close", "2")])
        self.assertEqual(propose.LOCK.read_bytes(), self.candidate)

    def test_failed_creation_keeps_old_prs(self):
        self.init_remote()
        def fail(*args):
            if args[:3] == ("gh", "pr", "create"):
                raise RuntimeError("no write access")
            return self.command(*args)
        with patch.object(propose, "run", fail), self.assertRaises(RuntimeError):
            propose.main()
        self.assertFalse(any("close" in cmd for cmd in self.calls))
        self.git("switch", "-q", "main")
        self.calls.clear()
        os.environ["GITHUB_RUN_ATTEMPT"] = "2"
        propose.main()
        self.assertFalse(any("push" in cmd for cmd in self.calls))
        create = next(cmd for cmd in self.calls if cmd[:3] == ("gh", "pr", "create"))
        self.assertEqual(create[create.index("--head") + 1], "bot/mycard")

    def test_repeated_candidate_reuses_current_pr(self):
        self.init_remote()
        propose.main()
        body = next(cmd[-1] for cmd in self.calls if cmd[:3] == ("gh", "pr", "create"))
        tip = self.git("rev-parse", "HEAD")
        self.prs = [self.pr(7, branch=propose.BRANCH, marker=body, tip=tip)]
        self.git("switch", "-q", "main")
        self.calls.clear()
        propose.main()
        self.assertFalse(any(cmd[:2] == ("gh", "pr") or "push" in cmd or "PATCH" in cmd for cmd in self.calls))

        propose.LOCK.write_bytes(upstream.LOCK.read_bytes())
        os.environ["CANDIDATE_LOCK"] = base64.b64encode(self.candidate.replace(b"a"*40, b"c"*40)).decode()
        propose.main()
        push = next(cmd for cmd in self.calls if "push" in cmd)
        self.assertIn("--force-with-lease=refs/heads/bot/mycard:" + tip, push)
        update = next(cmd for cmd in self.calls if "PATCH" in cmd)
        self.assertIn("repos/sample/ftd/pulls/7", update)
        self.assertIn("c"*40, update[-1])
        self.assertFalse(any(cmd[:2] == ("gh", "pr") for cmd in self.calls))
        self.assertEqual(len(self.git("ls-remote", "--heads", "origin").splitlines()), 2)

    def test_retry_repairs_stale_pr_body_without_pushing(self):
        self.init_remote()
        propose.main()
        tip = self.git("rev-parse", "HEAD")
        self.prs = [self.pr(7, branch=propose.BRANCH, tip=tip)]
        self.git("switch", "-q", "main")
        self.calls.clear()
        propose.main()
        self.assertFalse(any("push" in cmd or cmd[:2] == ("gh", "pr") for cmd in self.calls))
        update = next(cmd for cmd in self.calls if "PATCH" in cmd)
        self.assertIn(tip, update[-1])

    def test_protect_unexpected_branch_and_manual_pr(self):
        self.init_remote()
        self.git("push", "-q", "origin", "main:refs/heads/bot/mycard")
        with self.assertRaisesRegex(SystemExit, "Unexpected commit"):
            propose.main()
        propose.LOCK.write_bytes(upstream.LOCK.read_bytes())
        self.prs = [self.pr(7, branch=propose.BRANCH, author="user", tip=self.git("rev-parse", "main"))]
        with self.assertRaisesRegex(SystemExit, "Unexpected pull request"):
            propose.main()
        self.assertFalse(any("push" in cmd or "PATCH" in cmd or "close" in cmd for cmd in self.calls))

    def test_unexpected_lock_rejected_before_git(self):
        os.environ["CANDIDATE_LOCK"] = base64.b64encode(self.candidate + b"EXTRA=invalid\n").decode()
        with self.assertRaises(ValueError):
            propose.main()
        self.assertFalse(self.calls)

    def test_lagging_mirror_keeps_lock(self):
        lock = propose.LOCK
        old = upstream.read_lock(lock)
        def branch_head(_, *args, **kwargs):
            url = args[-2]
            key = next(k for k, (source, _) in upstream.REPOS.items() if source == url)
            self.assertNotIn(key, upstream.LINKS)
            return ("a" * 40 if key == "SRVPRO" else old[key]) + "\t" + args[-1]
        with patch.object(upstream, "LOCK", lock), patch.object(upstream, "git", branch_head), \
                patch.object(upstream, "advances", return_value=False) as check:
            upstream.update()
        check.assert_called_once()
        self.assertEqual(upstream.read_lock(lock), old)

    def test_changed_gitlink_must_advance(self):
        pins = upstream.read_lock(upstream.LOCK)
        with patch.object(upstream, "gitlinks", return_value={"CORE": "a"*40}), \
                patch.object(upstream, "advances", return_value=False), self.assertRaises(ValueError):
            upstream.checked_links(".", pins, ".")

    def test_skip_unrelated_ttt_changes(self):
        lock = propose.LOCK
        pins = upstream.read_lock(lock)

        def git(_, *args, **kwargs):
            if args[0] == "rev-parse":
                return args[1].split(":")[1]
            key = next(k for k, (url, _) in upstream.REPOS.items() if args[-2] == url)
            return "a"*40 if key == "TTT" else pins[key]

        with patch.object(upstream, "LOCK", lock), patch.object(upstream, "git", git), \
                patch.object(upstream, "advances", return_value=True):
            upstream.update()
        self.assertEqual(pins, upstream.read_lock(lock))

    def test_gitlinks_owned_by_server(self):
        lock = upstream.read_lock(upstream.LOCK)
        def git(_, *args):
            name = args[-1].split(".")[1] if args[0] == "config" else args[-1]
            key = {"script": "SCRIPT", "ocgcore": "CORE"}[name]
            if args[0] == "config":
                return upstream.REPOS[key][0]
            return f"160000 commit {lock[key]}\t{name}"
        with patch.object(upstream, "git", git):
            self.assertEqual(upstream.gitlinks("."), {k: lock[k] for k in ("SCRIPT", "CORE")})

    def test_list_advances_without_server_then_server_catches_up(self):
        lock = propose.LOCK
        old = upstream.read_lock(lock)
        self.assertEqual(list(old), ["SRVPRO", "YGOPRO", "CORE", "SCRIPT", "TTT", "WINDBOT"])
        heads = dict(old, TTT="a" * 40)

        def git(_, *args, **kwargs):
            if args[0] == "rev-parse":
                rev, path = args[1].split(":")
                return rev if path == "TTT-MIX/lflist.conf" else "unchanged"
            key = next(k for k, (url, _) in upstream.REPOS.items() if args[-2] == url)
            return heads[key]

        with patch.object(upstream, "LOCK", lock), patch.object(upstream, "git", git), \
                patch.object(upstream, "advances", return_value=True), \
                patch.object(upstream, "checkout") as checkout, \
                patch.object(upstream, "checked_links", return_value={k: old[k] for k in upstream.LINKS}), \
                patch.object(upstream, "report_new_cards") as review:
            upstream.update()
            first = upstream.read_lock(lock)
            self.assertEqual(first, heads)
            checkout.assert_not_called()
            review.assert_not_called()
            heads["YGOPRO"] = "b" * 40
            upstream.update()
            self.assertEqual(upstream.read_lock(lock), heads)
            review.assert_called_once()
            self.assertEqual(review.call_args.args[1:], (first, heads))


class CardResources(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.server = self.work / "ygopro"
        self.mix = self.work / "ttt/TTT-MIX"
        for folder in (self.server / "gframe", self.server / "script", self.mix / "script",
                       self.work / "windbot"):
            folder.mkdir(parents=True)
        for name in ("constant", "utility", "procedure", "c1"):
            (self.server / f"script/{name}.lua").write_text("return true")
        (self.mix / "script/c1.lua").write_text("return true")
        (self.server / "gframe/config.h").write_text("test")
        (self.server / "lflist.conf").write_text("!base\n")
        self.banlist = self.mix / "lflist.conf"
        self.banlist.write_bytes(b"!2006.3.1\n2 0\n!2005.4.1 TCG\n1 0\n2 1\n!2007.9.1\n1 0\n2 2\n")
        (self.work / "windbot/bots.json").write_text('{"windbots":[{"deck":"Chaos408"}]}')
        self.database = self.server / "cards.cdb"
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("CREATE TABLE datas(id)")
            db.execute("INSERT INTO datas VALUES (1)")

    def prepare(self, deck_id=1):
        app = Path(tempfile.mkdtemp(dir=self.work))
        (app / "windbot/Decks").mkdir(parents=True)
        (app / "windbot/Decks/AI_Chaos408.ydk").write_text(f"{deck_id}\n" * 40)
        resources.prepare(self.work, app)
        return app

    def test_keep_full_lists_and_server_database(self):
        original = self.banlist.read_bytes()
        server_db = self.database.read_bytes()
        with patch("builtins.print") as log:
            app = self.prepare()
        log.assert_any_call("TTT-MIX list kept intact. IDs absent from server cards.cdb: 1 (first 20: [2])")
        for folder in ("ygopro", "windbot"):
            self.assertEqual((app / folder / "cards.cdb").read_bytes(), server_db)
        self.assertEqual((app / "ygopro/expansions/lflist.conf").read_bytes(), original)
        self.assertEqual((app / "ygopro/lflist.conf").read_bytes(), (self.server / "lflist.conf").read_bytes())

    def test_server_catches_up_without_rewriting_list(self):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT INTO datas VALUES (2)")
        with patch("builtins.print") as log:
            app = self.prepare()
        self.assertNotIn("absent from server cards.cdb", str(log.call_args_list))
        self.assertEqual((app / "ygopro/expansions/lflist.conf").read_bytes(), self.banlist.read_bytes())
        self.assertEqual((app / "windbot/cards.cdb").read_bytes(), self.database.read_bytes())

    def test_invalid_list_entries_still_fail(self):
        original = self.banlist.read_bytes()
        for entry in (b"0 0", b"4294967296 0", b"2 3", b"2\t0", b"bad 1"):
            with self.subTest(entry=entry), self.assertRaisesRegex(ValueError, "Invalid .*TTT-MIX"):
                self.banlist.write_bytes(original + entry + b"\n")
                self.prepare()

    def test_unknown_script_still_fails(self):
        (self.mix / "script/c3.lua").write_text("return true")
        with self.assertRaisesRegex(ValueError, "scripts missing"):
            self.prepare()

    def test_unknown_bot_card_still_fails(self):
        with self.assertRaisesRegex(ValueError, "Invalid WindBot deck"):
            self.prepare(deck_id=2)


class SourceLists(unittest.TestCase):
    def test_missing_and_changed_manifests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "gframe").mkdir()
            premake = root / "gframe/premake5.lua"
            premake.write_text("-- new syntax")
            with self.assertRaisesRegex(ValueError, r"Cannot parse.*premake5.lua .*0"):
                upstream.verify_sources(root)
            premake.write_text('"other.cpp"')
            with self.assertRaisesRegex(ValueError, "sources differ.*other.cpp"):
                upstream.verify_sources(root)


if __name__ == "__main__":
    unittest.main()
