#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
ENV_FILE="$PROJECT_DIR/.env"

if [[ -f "$ENV_FILE" ]] && grep -Eq '^JWT_SECRET=.{64,}$' "$ENV_FILE"; then
  exit 0
fi

if ! command -v openssl >/dev/null 2>&1; then
  printf '%s\n' "缺少 openssl，无法安全生成 JWT_SECRET。"
  exit 1
fi

umask 077
JWT_VALUE="$(openssl rand -hex 64)"

if [[ -f "$ENV_FILE" ]]; then
  TEMP_FILE="$(mktemp "${TMPDIR:-/tmp}/elm-demo-env.XXXXXX")"
  grep -v '^JWT_SECRET=' "$ENV_FILE" > "$TEMP_FILE" || true
  printf '%s\n' "JWT_SECRET=$JWT_VALUE" >> "$TEMP_FILE"
  mv "$TEMP_FILE" "$ENV_FILE"
else
  printf '%s\n' "JWT_SECRET=$JWT_VALUE" > "$ENV_FILE"
fi

chmod 600 "$ENV_FILE"
printf '%s\n' "已在本机生成随机 JWT 签名密钥。"
