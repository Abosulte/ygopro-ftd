"""Offline checks. Never push, create or close a real pull request."""
import base64
from contextlib import closing
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "native"))
import propose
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
            "GITHUB_SHA": "b" * 40, "GITHUB_RUN_ID": "10", "GITHUB_RUN_ATTEMPT": "1"
        }))
        self.calls = []
        self.prs = [self.pr(1), self.pr(2), self.pr(3, author="user"),
                    self.pr(4, repo="fork/ftd"), self.pr(5, branch="manual"), self.pr(6, marker="")]
        self.start_patch(patch.object(propose, "run", self.command))

    def test_review_new_cards_against_first_list_only(self):
        import sqlite3

        def fixture(folder, key, rev, *paths):
            folder.mkdir()
            if key == "TTT":
                (folder / "TTT-MIX").mkdir()
                (folder / "TTT-MIX/lflist.conf").write_text("!first\n2 0\n!second\n3 1\n")
            else:
                with closing(sqlite3.connect(folder / "cards.cdb")) as db, db:
                    db.execute("CREATE TABLE datas(id)")
                    db.executemany("INSERT INTO datas VALUES (?)", [(1,)] if rev == "old" else [(1,), (2,), (3,)])

        with tempfile.TemporaryDirectory() as tmp, patch.object(upstream, "checkout", fixture), \
                patch("builtins.print") as warning:
            upstream.report_new_cards(Path(tmp), {"YGOPRO": "old"}, {"YGOPRO": "new", "TTT": "mix"})
            warning.assert_called_once_with("::warning::Review new cards outside the first TTT list: [3]")

    def start_patch(self, p):
        p.start()
        self.addCleanup(p.stop)

    def pr(self, number, author="github-actions[bot]", repo="sample/ftd",
           branch="automation/mycard-old", marker=propose.MARKER):
        return {"number": number, "user": {"login": author}, "body": marker,
                "head": {"ref": branch, "repo": {"full_name": repo}},
                "html_url": "https://github.com/sample/ftd/pull/" + str(number)}

    def command(self, *args):
        self.calls.append(args)
        if args[:2] in (("git", "ls-remote"), ("git", "rev-parse")):
            return os.environ["GITHUB_SHA"]
        if args[:2] == ("gh", "api"):
            return json.dumps([self.prs])
        if args[:3] == ("gh", "pr", "create"):
            return "https://github.com/sample/ftd/pull/7"
        return ""

    def test_only_close_matching_prs_after_publication(self):
        propose.main()
        ops = [cmd[2:4] for cmd in self.calls if cmd[:2] == ("gh", "pr")]
        self.assertEqual(ops, [("create", "--base"), ("close", "1"), ("close", "2")])
        self.assertEqual(propose.LOCK.read_bytes(), self.candidate)

    def test_failed_creation_keeps_old_prs(self):
        def fail(*args):
            if args[:3] == ("gh", "pr", "create"):
                raise RuntimeError("no write access")
            return self.command(*args)
        with patch.object(propose, "run", fail), self.assertRaises(RuntimeError):
            propose.main()
        self.assertFalse(any("close" in cmd for cmd in self.calls))

    def test_repeated_candidate_reuses_current_pr(self):
        propose.main()
        branch = next(cmd[-1] for cmd in self.calls if cmd[:2] == ("git", "switch"))
        self.prs = [self.pr(7, branch=branch)]
        self.calls.clear()
        propose.LOCK.write_bytes(upstream.LOCK.read_bytes())
        propose.main()
        self.assertFalse(any(cmd[:2] == ("gh", "pr") or "push" in cmd for cmd in self.calls))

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
