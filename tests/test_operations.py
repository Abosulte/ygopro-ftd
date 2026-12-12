import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class OperationsTest(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def test_upgrade_adds_defaults_and_preserves_remote_windbot(self):
        config = self.root / "config"
        config.mkdir()
        (config / "admin_user.json").write_text("{}")
        saved = config / "config.json"
        saved.write_text(json.dumps({"modules": {
            "save_replays": False,
            "windbot": {"spawn": False, "server_ip": "10.0.0.8", "port": 8321},
            "reconnect": {"wait_time": 60000},
        }}))
        shutil.copyfile(ROOT / "config/default.json", self.root / "408.json")
        subprocess.run([sys.executable, ROOT / "native/configure.py"], cwd=self.root, check=True)
        modules = json.loads(saved.read_text(encoding="utf8"))["modules"]
        self.assertFalse(modules["save_replays"])
        self.assertEqual(modules["local_replay_retention"]["max_days"], 30)
        self.assertEqual(modules["windbot"]["port"], 8321)
        self.assertEqual(modules["windbot"]["server_ip"], "10.0.0.8")
        self.assertEqual(modules["reconnect"]["wait_time"], 60000)
        self.assertTrue(modules["reconnect"]["enabled"])

    @unittest.skipIf(os.name == "nt", "requires POSIX release links")
    def test_preserves_active_rollback_and_recent_releases(self):
        releases = []
        for i in range(7):
            release = self.root / f"release-{i:08d}"
            release.mkdir()
            marker = release / "upstream.lock"
            marker.touch()
            os.utime(marker, (i + 100, i + 100))
            releases.append(release)
        (self.root / "previous").write_text(str(releases[0]))
        (self.root / "running").symlink_to(releases[1], target_is_directory=True)
        (self.root / "current").symlink_to(releases[6], target_is_directory=True)
        subprocess.run([sys.executable, ROOT / "native/prune-releases.py",
                        self.root, "2", releases[2]], check=True)
        self.assertEqual({p for p in releases if p.exists()},
                         {releases[i] for i in (0, 1, 2, 5, 6)})

    @unittest.skipUnless(shutil.which("flock"), "requires Linux deployment tools")
    def test_docker_failed_switch_restores_old_image_and_ports(self):
        shutil.copyfile(ROOT / "deploy.sh", self.root / "deploy.sh")
        state = self.root / ".state"
        state.mkdir()
        old = ("GAME_PORT=14088\nWS_PORT=17912\nAPI_PORT=17922\n"
               "API_BIND=127.0.0.1\nFTD_IMAGE=previous:local\n")
        (state / "mycard.env").write_text(old)
        docker = self.root / "docker"
        docker.write_text('''#!/usr/bin/env bash
set -eu
case "$1 $2" in
  "compose version") exit 0 ;;
  "inspect --format")
    if [[ $3 == *State.Running* ]]; then echo true; else echo sha256:old; fi
    exit 0 ;;
  "image tag")
    echo "restore $3 $4" >> docker.log
    exit 0 ;;
esac
case $4 in
  ps) echo old-container ;;
  build) ;;
  up)
    echo "up $(sed -n '1p' "$3")" >> docker.log
    if [[ $3 == *.next ]]; then exit 42; fi ;;
  *) exit 99 ;;
esac
''')
        docker.chmod(0o755)
        cmd = subprocess.run(["bash", "deploy.sh"], cwd=self.root, env={
            **os.environ, "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
            "GAME_PORT": "24088", "FTD_IMAGE": "candidate:local",
        })
        self.assertEqual(cmd.returncode, 42)
        self.assertEqual((state / "mycard.env").read_text(), old)
        self.assertFalse((state / "mycard.env.next").exists())
        self.assertEqual((self.root / "docker.log").read_text().splitlines(), [
            "up GAME_PORT=24088", "restore sha256:old previous:local", "up GAME_PORT=14088",
        ])


if __name__ == "__main__":
    unittest.main()
