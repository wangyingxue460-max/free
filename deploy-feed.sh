#!/bin/bash
# 在 Nodaroo 面板终端里跑：给爬虫接上 radar feed 推送。
# 先决条件（缺一不可）：
#   1. GitHub 上已建公开仓库 free-resource-radar-feed（建时勾了 Add a README）；
#   2. Luna 已把补丁文件推到该仓库；
#   3. 已建好一个 fine-grained PAT（只给 free-resource-radar-feed 读写 Contents 权限）。
# PAT 只在终端里输入一次，写进 github-feed.conf（600），绝不发到聊天里。
set -e
cd /root/crawler
REPO="wangyingxue460-max/free"
curl -fsSL -o patch_radar_feed.py "https://raw.githubusercontent.com/$REPO/main/patch_radar_feed.py"
curl -fsSL -o git-askpass.sh "https://raw.githubusercontent.com/$REPO/main/git-askpass.sh"
python3 patch_radar_feed.py
chmod 700 git-askpass.sh
python3 -m py_compile crawler.py && echo PY_OK
# 把仓库里的种子 feed 下到本地，首轮爬虫会在它的基础上追加新发现
curl -fsSL -o radar-feed.json "https://raw.githubusercontent.com/$REPO/main/radar-feed.json" && echo SEED_OK
if [ ! -f github-feed.conf ]; then
  echo "REPO=$REPO" > github-feed.conf
  echo "GITHUB_USER=wangyingxue460-max" >> github-feed.conf
  printf "粘贴 GitHub PAT（不回显，粘贴后回车）: "
  stty -echo; read TOKEN; stty echo; echo
  echo "GITHUB_TOKEN=$TOKEN" >> github-feed.conf
  unset TOKEN
  chmod 600 github-feed.conf
  echo CONF_OK
fi
python3 crawler.py --verbose 2>&1 | tail -5
ls -la radar-feed.json && head -c 500 radar-feed.json; echo
echo "=== 部署完成，检查上面有没有 radar feed push rc=0 ==="
