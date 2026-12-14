import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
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
        process = subprocess.run([sys.executable, ROOT / "native/configure.py"], cwd=self.root,
                                 check=True, capture_output=True, encoding="utf8",
                                 env={**os.environ, "PYTHONIOENCODING": "utf-8", "WINDBOT_PORT": "invalid"})
        self.assertIn("WINDBOT_PORT", process.stderr)
        self.assertNotIn("WINDBOT_PORT", process.stdout)
        modules = json.loads(saved.read_text(encoding="utf8"))["modules"]
        self.assertFalse(modules["save_replays"])
        self.assertEqual(modules["local_replay_retention"]["max_days"], 30)
        self.assertEqual(modules["windbot"]["port"], 8321)
        self.assertEqual(modules["windbot"]["server_ip"], "10.0.0.8")
        self.assertEqual(modules["reconnect"]["wait_time"], 60000)
        self.assertTrue(modules["reconnect"]["enabled"])

    def test_only_enabled_listeners_reserve_ports(self):
        config = self.root / "config"
        config.mkdir()
        (config / "admin_user.json").write_text("{}")
        saved = config / "config.json"
        for enabled, expected in ((False, 0), (True, 1)):
            saved.write_text(json.dumps({"modules": {
                "windbot": {"enabled": enabled, "spawn": True},
                "neos": {"enabled": enabled},
            }}))
            env = dict(os.environ, WS_PORT="4088", GAME_PORT="4088", WINDBOT_PORT="4088")
            proc = subprocess.run([sys.executable, ROOT / "native/configure.py"], env=env,
                                  cwd=self.root, capture_output=True)
            self.assertEqual(proc.returncode, expected)
        saved.write_text('{"modules":{"http":{"ssl":{"enabled":true,"port":4088}}}}')
        proc = subprocess.run([sys.executable, ROOT / "native/configure.py"], cwd=self.root,
                              capture_output=True, env=dict(os.environ, GAME_PORT="4088"))
        self.assertNotEqual(proc.returncode, 0)

    def test_existing_config_starts_without_template(self):
        config = self.root / "config"
        config.mkdir()
        (config / "admin_user.json").write_text("{}")
        saved = config / "config.json"
        saved.write_text('{"hostinfo":{"duel_rule":5}}')
        subprocess.run([sys.executable, ROOT / "native/configure.py"], cwd=self.root, check=True)
        self.assertEqual(json.loads(saved.read_text(encoding="utf8"))["hostinfo"]["duel_rule"], 5)
        saved.unlink()
        result = subprocess.run([sys.executable, ROOT / "native/configure.py"], cwd=self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(saved.exists())

    def test_invalid_ports_report_variable_without_traceback(self):
        config = self.root / "config"
        config.mkdir()
        (config / "config.json").write_text("{}")
        shutil.copyfile(ROOT / "config/default.json", self.root / "408.json")
        for key, value in (("GAME_PORT", "nonnumeric"), ("WS_PORT", "65536"),
                           ("API_PORT", "0"), ("WINDBOT_PORT", "bad")):
            with self.subTest(key=key, value=value):
                result = subprocess.run([sys.executable, ROOT / "native/configure.py"], cwd=self.root,
                                        capture_output=True, encoding="utf8",
                                        env={**os.environ, "PYTHONIOENCODING": "utf-8", key: value})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(key, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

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
        for name in ("release-orphan01", "release-pending1"):
            (self.root / name).mkdir()
        (self.root / "previous").write_text(str(releases[0]))
        (self.root / "running").symlink_to(self.root / "release-pending1", target_is_directory=True)
        (self.root / "current").symlink_to(releases[6], target_is_directory=True)
        subprocess.run([sys.executable, ROOT / "native/prune-releases.py",
                        self.root, "2", releases[2]], check=True)
        self.assertEqual({p for p in releases if p.exists()},
                         {releases[i] for i in (0, 2, 5, 6)})
        self.assertFalse((self.root / "release-orphan01").exists())
        self.assertTrue((self.root / "release-pending1").is_dir())

    @unittest.skipUnless(shutil.which("flock"), "requires Linux deployment tools")
    def test_prune_failure_keeps_successful_publication(self):
        shutil.copyfile(ROOT / "deploy-source.sh", self.root / "deploy-source.sh")
        native = self.root / "native"
        native.mkdir()
        (native / "build.sh").write_text('touch "$2/upstream.lock"\n')
        (native / "prune-releases.py").write_text('raise SystemExit(42)\n')
        result = subprocess.run(["bash", "deploy-source.sh"], cwd=self.root,
                                check=True, capture_output=True, text=True)
        self.assertTrue((self.root / ".native/current/upstream.lock").is_file())
        self.assertIn("清理旧版本失败", result.stderr)

    @unittest.skipUnless(shutil.which("flock"), "requires Linux deployment tools")
    def test_stop_clears_running_pointer_and_verify_rejects_stale_link(self):
        native = self.root / "native"
        native.mkdir()
        for name in ("run.sh", "verify.sh"):
            shutil.copyfile(ROOT / "native" / name, native / name)
        state = self.root / ".native"
        release = state / "release-00000001"
        release.mkdir(parents=True)
        ready = release / "ready"
        (release / "start.sh").write_text(f'touch "{ready}"\nexec sleep 30\n')
        (release / "check.sh").write_text("exit 0\n")
        (state / "current").symlink_to(release, target_is_directory=True)
        running = state / "running"
        with subprocess.Popen(["bash", "native/run.sh"], cwd=self.root) as server:
            try:
                deadline = time.monotonic() + 5
                while not ready.exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertTrue(ready.exists())
                self.assertTrue(running.is_symlink())
                subprocess.run(["bash", "native/verify.sh"], cwd=self.root, check=True)
            finally:
                if server.poll() is None:
                    server.terminate()
                server.wait(timeout=5)
        self.assertFalse(running.is_symlink())
        running.symlink_to(release, target_is_directory=True)
        result = subprocess.run(["bash", "native/verify.sh"], cwd=self.root, capture_output=True)
        self.assertNotEqual(result.returncode, 0)

    @unittest.skipUnless(shutil.which("flock"), "requires Linux deployment tools")
    def test_stop_forces_child_that_ignores_term(self):
        native = self.root / "native"
        native.mkdir()
        shutil.copyfile(ROOT / "native/run.sh", native / "run.sh")
        state = self.root / ".native"
        release = state / "release-00000001"
        release.mkdir(parents=True)
        ready = release / "ready"
        (release / "start.sh").write_text(f"""trap '' TERM
echo "$$" > "{ready}"
exec sleep 45
""")
        (state / "current").symlink_to(release, target_is_directory=True)
        with subprocess.Popen(["bash", "native/run.sh"], cwd=self.root, stderr=subprocess.PIPE,
                              text=True, start_new_session=True) as server:
            try:
                deadline = time.monotonic() + 5
                while not ready.exists() and time.monotonic() < deadline:
                    time.sleep(0.05)
                self.assertTrue(ready.exists())
                server.terminate()
                _, err = server.communicate(timeout=17)
                self.assertEqual(server.returncode, 143)
                self.assertIn("10 秒内未退出", err)
                self.assertFalse((state / "running").is_symlink())
            finally:
                if server.poll() is None:
                    os.killpg(server.pid, 9)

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
  "compose version"|"run --rm") exit 0 ;;
  "inspect --format")
    if [[ $3 == *State.Running* ]]; then echo true; else echo sha256:old; fi
    exit 0 ;;
  "pull registry.example/ftd:main")
    if [[ $FAIL_AT == pull ]]; then exit 42; fi
    exit 0 ;;
  "image tag")
    if [[ $3 == registry.example/ftd:main ]]; then [[ $4 == candidate:local ]]; exit; fi
    echo "restore $3 $4" >> docker.log
    exit 0 ;;
esac
case $4 in
  ps) echo old-container ;;
  build) [[ -z ${FTD_PREBUILT:-} ]] ;;
  up)
    echo "up $(sed -n '1p' "$3")" >> docker.log
    if [[ $3 == *.next && $FAIL_AT == up ]]; then exit 42; fi ;;
  exec) exit 42 ;;
  *) exit 99 ;;
esac
''')
        docker.chmod(0o755)
        for failure in ("up", "probe", "pull", "prebuilt-probe"):
            cmd = subprocess.run(["bash", "deploy.sh"], cwd=self.root, env={
                **os.environ, "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
                "GAME_PORT": "24088", "FTD_IMAGE": "candidate:local", "FAIL_AT": failure,
                "FTD_PREBUILT": "registry.example/ftd:main" if failure in ("pull", "prebuilt-probe") else "",
            })
            self.assertEqual(cmd.returncode, 42)
            self.assertEqual((state / "mycard.env").read_text(), old)
            self.assertFalse((state / "mycard.env.next").exists())
            self.assertEqual((self.root / "docker.log").read_text().splitlines(),
                             ["restore sha256:old previous:local"] if failure == "pull" else [
                "up GAME_PORT=24088", "restore sha256:old previous:local", "up GAME_PORT=14088",
            ])
            (self.root / "docker.log").unlink()

    @unittest.skipUnless(shutil.which("flock"), "requires Linux deployment tools")
    def test_missing_env_leaves_existing_container_untouched(self):
        shutil.copyfile(ROOT / "deploy.sh", self.root / "deploy.sh")
        docker = self.root / "docker"
        docker.write_text("""#!/usr/bin/env bash
echo "$*" >> docker.log
case $2 in
  version) exit 0 ;;
  --env-file) [[ $4 == ps ]] || exit 99; echo old-container ;;
  *) exit 99 ;;
esac
""")
        docker.chmod(0o755)
        result = subprocess.run(["bash", "deploy.sh"], cwd=self.root, env={
            **os.environ, "PATH": str(self.root) + os.pathsep + os.environ["PATH"],
        }, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("mycard.env", result.stderr)
        self.assertFalse((self.root / ".state/mycard.env.next").exists())
        self.assertEqual((self.root / "docker.log").read_text().splitlines(), [
            "compose version", "compose --env-file /dev/null ps -a -q srvpro",
        ])


if __name__ == "__main__":
    unittest.main()
