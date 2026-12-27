#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

SKIP_PULL=0
if [ "${1:-}" = "--no-pull" ]; then
  SKIP_PULL=1
fi

# 0. 自动同步 GitHub 最新代码 (不影响本地 SQLite 数据库、书摘和 API Key)
if [ "$SKIP_PULL" -eq 0 ] && [ -d "$ROOT_DIR/.git" ] && command -v git >/dev/null 2>&1; then
  OLD_HEAD="$(git rev-parse HEAD 2>/dev/null || true)"
  echo "[0/3] 正在检查 GitHub 最新更新..."
  if git pull --ff-only origin main; then
    NEW_HEAD="$(git rev-parse HEAD 2>/dev/null || true)"
    if [ -n "$OLD_HEAD" ] && [ -n "$NEW_HEAD" ] && [ "$OLD_HEAD" != "$NEW_HEAD" ]; then
      echo "[0/3] 已成功更新至最新版本: ${NEW_HEAD:0:7}"
      if git diff --name-only "$OLD_HEAD" "$NEW_HEAD" | grep -qx "start.sh"; then
        echo "[提示] 检测到 start.sh 自身已更新，正在重新执行..."
        exec bash "$ROOT_DIR/start.sh" --no-pull
      fi
    else
      echo "[0/3] 当前已是最新版本。"
    fi
  else
    echo "[提示] 自动拉取更新未成功（可能离线或存在本地改动），将继续使用当前版本启动。"
  fi
elif [ "$SKIP_PULL" -eq 0 ] && [ ! -d "$ROOT_DIR/.git" ]; then
  echo "[提示] 当前目录不是 git 克隆仓库，跳过自动更新。如需自动同步请使用 git clone。"
fi

# 1. 检测并智能同步后端依赖
REQ_HASH="$(python3 -c 'import hashlib; print(hashlib.sha256(open("backend/requirements.txt","rb").read()).hexdigest())')"
OLD_REQ_HASH=""
if [ -f "$ROOT_DIR/backend/.venv/.req_sha256" ]; then
  OLD_REQ_HASH="$(cat "$ROOT_DIR/backend/.venv/.req_sha256")"
fi

if [ ! -d "$ROOT_DIR/backend/.venv" ]; then
  echo "[1/3] 首次运行：正在创建 Python 虚拟环境并安装后端依赖..."
  python3 -m venv "$ROOT_DIR/backend/.venv"
  "$ROOT_DIR/backend/.venv/bin/pip" install -r "$ROOT_DIR/backend/requirements.txt"
  echo "$REQ_HASH" > "$ROOT_DIR/backend/.venv/.req_sha256"
elif [ "$REQ_HASH" != "$OLD_REQ_HASH" ]; then
  echo "[1/3] 检测到后端依赖有更新，正在自动补装..."
  "$ROOT_DIR/backend/.venv/bin/pip" install -r "$ROOT_DIR/backend/requirements.txt"
  echo "$REQ_HASH" > "$ROOT_DIR/backend/.venv/.req_sha256"
else
  echo "[1/3] 后端依赖已是最新，跳过安装。"
fi

# 2. 检测并智能同步前端依赖
PKG_HASH="$(python3 -c 'import hashlib; print(hashlib.sha256(open("frontend/package.json","rb").read()).hexdigest())')"
OLD_PKG_HASH=""
if [ -f "$ROOT_DIR/frontend/node_modules/.pkg_sha256" ]; then
  OLD_PKG_HASH="$(cat "$ROOT_DIR/frontend/node_modules/.pkg_sha256")"
fi

if [ ! -d "$ROOT_DIR/frontend/node_modules" ]; then
  echo "[2/3] 首次运行：正在安装前端依赖..."
  (cd "$ROOT_DIR/frontend" && npm install)
  echo "$PKG_HASH" > "$ROOT_DIR/frontend/node_modules/.pkg_sha256"
elif [ "$PKG_HASH" != "$OLD_PKG_HASH" ]; then
  echo "[2/3] 检测到前端依赖有更新，正在自动补装..."
  (cd "$ROOT_DIR/frontend" && npm install)
  echo "$PKG_HASH" > "$ROOT_DIR/frontend/node_modules/.pkg_sha256"
else
  echo "[2/3] 前端依赖已是最新，跳过安装。"
fi

echo "[3/3] 正在启动后端服务 (http://127.0.0.1:8000) ..."
(cd "$ROOT_DIR/backend" && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000) &
BACK_PID=$!

echo "[3/3] 正在启动前端服务 (http://localhost:5173) ..."
(cd "$ROOT_DIR/frontend" && npm run dev) &
FRONT_PID=$!

trap 'echo "Stopping services..."; kill $BACK_PID $FRONT_PID 2>/dev/null || true' EXIT INT TERM
wait
