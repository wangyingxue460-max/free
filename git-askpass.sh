#!/bin/sh
# 供 git 调用的 askpass：用户名回 GITHUB_USER，密码回 GITHUB_TOKEN。
# token 只来自同目录的 github-feed.conf（600），绝不打印、不写日志。
CONF="$(dirname "$0")/github-feed.conf"
case "$1" in
  *Username*) grep '^GITHUB_USER=' "$CONF" 2>/dev/null | cut -d= -f2- ;;
  *) grep '^GITHUB_TOKEN=' "$CONF" 2>/dev/null | cut -d= -f2- ;;
esac
