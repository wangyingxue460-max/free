#!/usr/bin/env python3
"""给 Nodaroo 爬虫加上 radar feed 推送（幂等，可重复跑）。

改动：
  1. crawler.py 里加 FEED_FILE / FEED_REPO_DIR / FEED_CONF 三个常量；
  2. 加 write_radar_feed()：每轮把新发现写进 radar-feed.json（滚动保留最近 20 条）；
  3. 加 push_radar_feed()：有 github-feed.conf（REPO + GITHUB_USER + GITHUB_TOKEN）时，
     把 radar-feed.json 提交并推送到公开仓库，演示页直接读 raw 文件渲染实时信号；
  4. main() 里每轮结束调用上面两个函数。

用法：python3 patch_radar_feed.py
"""
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
TARGET = os.path.join(BASE, "crawler.py")

CONSTANTS = '''
FEED_FILE = os.path.join(BASE, "radar-feed.json")
FEED_REPO_DIR = os.path.join(BASE, "feed-repo")
FEED_CONF = os.path.join(BASE, "github-feed.conf")
FEED_MAX_ITEMS = 20
'''

FUNCTIONS = '''
# ---------------- radar feed ----------------
def _feed_entry(item):
    return {
        "key": item.get("key", ""),
        "title": item.get("name", ""),
        "what": item.get("what", ""),
        "free": item.get("free", ""),
        "links": item.get("links", []) or [],
        "source": item.get("source", ""),
        "posted_at": item.get("posted_at", ""),
        "card_required": bool(item.get("card_required")),
        "found_at": NOW.strftime("%Y-%m-%d %H:%M"),
    }


def write_radar_feed(new_findings):
    """每轮更新 radar-feed.json：新发现插到最前面，滚动保留最近 20 条。"""
    feed = {"generated_at": NOW.strftime("%Y-%m-%d %H:%M:%S"),
            "last_run": NOW.strftime("%Y-%m-%d %H:%M"),
            "items": []}
    try:
        with open(FEED_FILE, encoding="utf-8") as f:
            old = json.load(f)
            if isinstance(old, dict) and isinstance(old.get("items"), list):
                feed["items"] = old["items"]
    except Exception:
        pass
    have = {it.get("key") for it in feed["items"]}
    for item in new_findings or []:
        e = _feed_entry(item)
        if e["key"] and e["key"] in have:
            continue
        feed["items"].insert(0, e)
        have.add(e["key"])
    feed["items"] = feed["items"][:FEED_MAX_ITEMS]
    tmp = FEED_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(feed, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FEED_FILE)
    log.info("radar feed written: %d items", len(feed["items"]))
    return FEED_FILE


def _load_feed_conf():
    try:
        conf = {}
        with open(FEED_CONF, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                conf[k.strip()] = v.strip()
        return conf
    except Exception:
        return {}


def push_radar_feed():
    """把 radar-feed.json 推到公开仓库；没配 github-feed.conf 就跳过。"""
    conf = _load_feed_conf()
    repo = conf.get("REPO", "")
    if not repo:
        log.info("github-feed.conf missing REPO, skip feed push")
        return
    import shutil
    import subprocess
    feed_repo = FEED_REPO_DIR
    askpass = os.path.join(BASE, "git-askpass.sh")
    env = dict(os.environ)
    env["GIT_ASKPASS"] = askpass
    env["GIT_TERMINAL_PROMPT"] = "0"

    def run(cmd, cwd=None):
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True,
                           text=True, timeout=120)
        if r.returncode != 0:
            log.warning("feed push cmd failed: %s :: %s",
                        " ".join(cmd), (r.stderr or "")[:300])
        return r

    if not os.path.isdir(os.path.join(feed_repo, ".git")):
        os.makedirs(feed_repo, exist_ok=True)
        r = run(["git", "clone", "https://github.com/%s.git" % repo, feed_repo])
        if r.returncode != 0:
            return
    shutil.copyfile(FEED_FILE, os.path.join(feed_repo, "radar-feed.json"))
    run(["git", "-C", feed_repo, "add", "radar-feed.json"])
    r = run(["git", "-C", feed_repo, "status", "--porcelain"])
    if not (r.stdout or "").strip():
        log.info("radar feed unchanged, skip commit")
        return
    msg = "radar feed %s" % NOW.strftime("%Y-%m-%d %H:%M")
    run(["git", "-C", feed_repo, "-c", "user.name=radar-bot",
         "-c", "user.email=radar-bot@local", "commit", "-m", msg])
    r = run(["git", "-C", feed_repo, "push", "origin", "HEAD"])
    log.info("radar feed push rc=%s", r.returncode)

'''

def main():
    with open(TARGET, encoding="utf-8") as f:
        src = f.read()
    orig = src
    if "FEED_FILE" not in src:
        anchor = 'TG_CONF = os.path.join(BASE, "telegram.conf")'
        assert anchor in src, "anchor1 missing"
        src = src.replace(anchor, anchor + CONSTANTS, 1)
    if "def write_radar_feed" not in src:
        anchor = "# ---------------- 主流程 ----------------"
        assert anchor in src, "anchor2 missing"
        src = src.replace(anchor, FUNCTIONS + anchor, 1)
    # 注意：不能用 "write_radar_feed(new_findings)" 当判断条件——函数定义行
    # "def write_radar_feed(new_findings):" 本身就含有这个子串，会让补丁误以为
    # 调用已加好而跳过（2026-12-05 实测踩坑：函数进了文件，main() 里却没调用）。
    # 必须用带缩进的调用行来判断。
    if "\n    write_radar_feed(new_findings)" not in src:
        anchor = "    save_seen(seen)"
        assert anchor in src, "anchor3 missing"
        src = src.replace(anchor,
                          anchor + "\n    write_radar_feed(new_findings)\n    push_radar_feed()", 1)
    if src == orig:
        print("PATCH_ALREADY_APPLIED")
        return
    with open(TARGET, "w", encoding="utf-8") as f:
        f.write(src)
    print("PATCH_OK")


if __name__ == "__main__":
    main()
