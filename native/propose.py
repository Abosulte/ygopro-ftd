"""Publish only a tested lock in a fresh job. Never run downloaded source with write access."""
import base64
import hashlib
import json
import os
import subprocess

from upstream import LOCK, read_lock

PREFIX = "automation/mycard-"
MARKER = "<!-- mycard-ftd-upstream -->"


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def ours(pr, repo):
    head = pr["head"]
    return (pr["user"]["login"] == "github-actions[bot]" and
            (head.get("repo") or {}).get("full_name") == repo and
            head["ref"].startswith(PREFIX) and MARKER in (pr["body"] or ""))


def main():
    repo, base = os.environ["GITHUB_REPOSITORY"], os.environ["BASE"]
    old = read_lock(LOCK)
    LOCK.write_bytes(base64.b64decode(os.environ["CANDIDATE_LOCK"], validate=True))
    new = read_lock(LOCK)
    if new == old:
        return
    if run("git", "ls-remote", "origin", "refs/heads/" + base).split()[0] != run("git", "rev-parse", "HEAD"):
        raise SystemExit("Base changed during validation. Run again on the new commit.")
    # Include the base so a change to local patches also triggers a new review.
    fingerprint = hashlib.sha256(LOCK.read_bytes() + os.environ["GITHUB_SHA"].encode()).hexdigest()[:16]
    prefix = PREFIX + fingerprint + "-"
    result = run("gh", "api", "--paginate", "--slurp",
                 f"repos/{repo}/pulls?state=open&base={base}&per_page=100")
    previous = [pr for page in json.loads(result) for pr in page if ours(pr, repo)]
    current = next((p for p in previous if p["head"]["ref"].startswith(prefix)), None)
    if current:
        url = current["html_url"]
    else:
        branch = prefix + os.environ["GITHUB_RUN_ID"] + "-" + os.environ["GITHUB_RUN_ATTEMPT"]
        run("git", "switch", "-c", branch)
        run("git", "config", "user.name", "github-actions[bot]")
        run("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
        run("git", "commit", "-m", "Update tested mycard and TTT-MIX pins", "--", "upstream.lock")
        run("git", "push", "origin", "HEAD:refs/heads/" + branch)
        changes = "\n".join(f"| {k} | {old[k]} | {new[k]} |" for k in old if old[k] != new[k])
        link = f"https://github.com/{repo}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        body = (f"{MARKER}\n本次更新以默认分支为基准，包含尚未合并的上游变化。"
                f"[构建和联调记录]({link})覆盖补丁应用、脚本初始化、抽卡、重连和录像回放。"
                "请审查提交、禁限表及客户端兼容性后手动合并。\n\n"
                "| 组件 | 原提交 | 候选提交 |\n|---|---|---|\n" + changes)
        url = run("gh", "pr", "create", "--base", base, "--head", branch,
                  "--title", "更新 mycard 与 TTT-MIX 合服依赖", "--body", body)
    print(url)
    # A failed build, push or creation must leave the last review open.
    for pr in previous:
        if pr != current:
            run("gh", "pr", "close", str(pr["number"]), "--comment", f"已由 {url} 汇总替代。")


if __name__ == "__main__":
    main()
