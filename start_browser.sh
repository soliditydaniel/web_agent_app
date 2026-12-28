#!/usr/bin/env bash
# Launch a headed Chrome session as the desktop user so Playwright can attach
# over CDP without the page seeing a typical automation/bot fingerprint.

set -euo pipefail

DESKTOP_USER="${DESKTOP_USER:-desktop}"
DISPLAY_NUM="${DISPLAY_NUM:-:1}"
CDP_PORT="${CDP_PORT:-9222}"
START_URL="${START_URL:-https://chat.deepseek.com/}"
PROFILE_DIR="${PROFILE_DIR:-/home/${DESKTOP_USER}/.chrome-playwright-profile}"
LOG_FILE="${LOG_FILE:-/home/${DESKTOP_USER}/chrome-playwright.log}"
PID_FILE="${PID_FILE:-/home/${DESKTOP_USER}/chrome-playwright.pid}"

find_chrome() {
  local candidate
  for candidate in \
    "${CHROME_BIN:-}" \
    /usr/bin/google-chrome \
    /usr/bin/google-chrome-stable \
    /opt/google/chrome/chrome \
    /usr/bin/chromium \
    /usr/bin/chromium-browser
  do
    if [[ -n "${candidate}" && -x "${candidate}" ]]; then
      printf '%s\n' "${candidate}"
      return 0
    fi
  done
  return 1
}

cdp_ready() {
  curl -fsS "http://127.0.0.1:${CDP_PORT}/json/version" >/dev/null 2>&1
}

if [[ "$(id -un)" != "${DESKTOP_USER}" ]]; then
  exec sudo -u "${DESKTOP_USER}" -H \
    DISPLAY="${DISPLAY_NUM}" \
    DESKTOP_USER="${DESKTOP_USER}" \
    DISPLAY_NUM="${DISPLAY_NUM}" \
    CDP_PORT="${CDP_PORT}" \
    START_URL="${START_URL}" \
    PROFILE_DIR="${PROFILE_DIR}" \
    LOG_FILE="${LOG_FILE}" \
    PID_FILE="${PID_FILE}" \
    CHROME_BIN="${CHROME_BIN:-}" \
    "$0" "$@"
fi

export DISPLAY="${DISPLAY_NUM}"
export XAUTHORITY="${XAUTHORITY:-/home/${DESKTOP_USER}/.Xauthority}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

if [[ ! -S "/tmp/.X11-unix/X${DISPLAY_NUM#:}" ]]; then
  echo "Display ${DISPLAY_NUM} is not available. Start the desktop VNC session first." >&2
  exit 1
fi

if [[ ! -f "${XAUTHORITY}" ]]; then
  echo "Missing Xauthority file: ${XAUTHORITY}" >&2
  exit 1
fi

CHROME="$(find_chrome)" || {
  echo "Google Chrome/Chromium was not found." >&2
  exit 1
}

mkdir -p "${PROFILE_DIR}"
touch "${LOG_FILE}"

if cdp_ready; then
  echo "Browser already running for Playwright at http://127.0.0.1:${CDP_PORT}"
  exit 0
fi

# Headed Chrome, persistent profile, no Playwright automation flags.
# --disable-blink-features=AutomationControlled keeps navigator.webdriver from
# being advertised the way a default automated browser would.
nohup "${CHROME}" \
  --user-data-dir="${PROFILE_DIR}" \
  --remote-debugging-address=127.0.0.1 \
  --remote-debugging-port="${CDP_PORT}" \
  --no-first-run \
  --no-default-browser-check \
  --disable-blink-features=AutomationControlled \
  --password-store=basic \
  --window-size=1920,1080 \
  --start-maximized \
  --class=Google-chrome \
  "${START_URL}" \
  >>"${LOG_FILE}" 2>&1 &

echo $! >"${PID_FILE}"

for _ in $(seq 1 40); do
  if cdp_ready; then
    echo "Opened user-mode browser as ${DESKTOP_USER} on DISPLAY=${DISPLAY}"
    echo "Playwright CDP: http://127.0.0.1:${CDP_PORT}"
    echo "Profile: ${PROFILE_DIR}"
    exit 0
  fi
  sleep 0.25
done

echo "Chrome started but CDP port ${CDP_PORT} did not become ready. See ${LOG_FILE}" >&2
exit 1
