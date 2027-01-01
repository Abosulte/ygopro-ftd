"""Publish only a tested lock in a fresh job. Never run downloaded source with write access."""
import base64
import json
import os
import subprocess

from upstream import LOCK, read_lock

BRANCH = "bot/mycard"
BOT = "github-actions[bot]"
EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"
SUBJECT = "Update tested mycard and TTT-MIX pins"
MARKER = "<!-- mycard-ftd-upstream -->"


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def same_candidate(tip, base_sha):
    run("git", "fetch", "--no-tags", "--depth=2", "origin", tip)
    info = run("git", "show", "-s", "--format=%ce%n%s%n%P", tip).splitlines()
    if (len(info) != 3 or info[:2] != [EMAIL, SUBJECT] or " " in info[2] or
            run("git", "diff", "--name-only", info[2], tip) != "upstream.lock"):
        raise SystemExit(f"Unexpected commit on {BRANCH}. Review it before retrying.")
    return (info[2] == base_sha and
            run("git", "rev-parse", tip + ":upstream.lock") == run("git", "hash-object", "upstream.lock"))


def main():
    repo, base = os.environ["GITHUB_REPOSITORY"], os.environ["BASE"]
    old = read_lock(LOCK)
    LOCK.write_bytes(base64.b64decode(os.environ["CANDIDATE_LOCK"], validate=True))
    new = read_lock(LOCK)
    if new == old:
        return
    ref = "refs/heads/" + BRANCH
    base_sha = run("git", "rev-parse", "HEAD")
    tip = run("git", "ls-remote", "origin", ref).partition("\t")[0]
    result = run("gh", "api", "--paginate", "--slurp",
                 f"repos/{repo}/pulls?state=open&per_page=100")
    current, previous = None, []
    for page in json.loads(result):
        for pr in page:
            head = pr["head"]
            if (head.get("repo") or {}).get("full_name") != repo:
                continue
            ours = (pr["user"]["login"] == BOT and pr["base"]["ref"] == base
                    and MARKER in (pr["body"] or ""))
            if head["ref"] == BRANCH:
                if not ours or head["sha"] != tip:
                    raise SystemExit(f"Unexpected pull request on {BRANCH}. Review it before retrying.")
                current = pr
            elif ours and head["ref"].startswith("automation/mycard-"):
                previous.append(pr)

    reuse = tip and same_candidate(tip, base_sha)
    if run("git", "ls-remote", "origin", "refs/heads/" + base).partition("\t")[0] != base_sha:
        raise SystemExit("Base changed during validation. Run again on the new commit.")
    if not reuse:
        run("git", "switch", "--detach")
        run("git", "config", "user.name", BOT)
        run("git", "config", "user.email", EMAIL)
        run("git", "commit", "-m", SUBJECT, "--", "upstream.lock")
        # An empty lease also protects a branch created since ls-remote.
        run("git", "push", f"--force-with-lease={ref}:{tip}", "origin", "HEAD:" + ref)
        tip = run("git", "rev-parse", "HEAD")

    # Repair a stale description if the previous run stopped just after pushing.
    stamp = f"<!-- tested: {tip} -->"
    if current and stamp in current["body"]:
        url = current["html_url"]
    else:
        changes = "\n".join(f"| {k} | {old[k]} | {new[k]} |" for k in old if old[k] != new[k])
        link = f"https://github.com/{repo}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
        body = (f"{MARKER}\n{stamp}\n推荐使用 **Squash and merge**（压缩合并），将本次版本锁更新保留为一条提交，方便回滚。\n\n"
                "本次更新以默认分支为基准，包含尚未合并的上游变化。"
                f"[构建和联调记录]({link})覆盖补丁应用、脚本初始化、抽卡、重连和录像回放。"
                "请审查提交、禁限表及客户端兼容性后手动合并。\n\n"
                "| 组件 | 原提交 | 候选提交 |\n|---|---|---|\n" + changes)
        if current:
            run("gh", "api", "--method", "PATCH", f"repos/{repo}/pulls/{current['number']}", "-f", "body=" + body)
            url = current["html_url"]
        else:
            url = run("gh", "pr", "create", "--base", base, "--head", BRANCH,
                      "--title", "更新 mycard 与 TTT-MIX 合服依赖", "--body", body)
    print(url)
    if "GITHUB_OUTPUT" in os.environ:
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"url={url}", file=output)
    # A failed build, push or creation must leave the last review open.
    for pr in previous:
        run("gh", "pr", "close", str(pr["number"]), "--comment", f"已由 {url} 汇总替代。")


if __name__ == "__main__":
    main()
