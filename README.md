# 3-thread DeepSeek contract auditor

Python worker that repeatedly:

1. Claims a contract from `http://65.109.83.154:5000/api/get_contract`
2. Creates `{chain_id}_{address}`
3. Downloads source with `https://api.cowboy.center/newmcp`
4. Opens a new `https://chat.deepseek.com/` tab for that audit
5. Saves `AUDIT_REPORT.md`, closes the tab, and POSTs the callback

Three threads run this loop. Each thread opens its own DeepSeek tab for every audit and closes that tab when the audit finishes. If `get_contract` fails, that thread waits 5 minutes and retries.

## Setup

```bash
python3 -m pip install -r requirements.txt
```

Start the headed user-mode browser first. It runs as the `desktop` user on the VNC display and is not launched with Playwright automation flags:

```bash
./start_browser.sh
```

The worker attaches to `PLAYWRIGHT_CDP_URL` (default `http://127.0.0.1:9222`).

Log in to [DeepSeek Chat](https://chat.deepseek.com/) in that opened browser and complete any human check. The worker waits for the chat box after login, then attaches `prompt.md` and `source.sol`.

## Run

```bash
python3 main.py
```

Optional:

```bash
PLAYWRIGHT_CDP_URL=http://127.0.0.1:9222 python3 main.py
python3 main.py --output-root /home/web-exp-app
```

## Per-job files

```text
{chain_id}_{address}/
  assignment.json
  metadata.json
  prompt.md
  source.sol
  implementation/source.sol   # when a proxy implementation is saved
  AUDIT_REPORT.md
```

If `implementation/` exists, DeepSeek receives `implementation/source.sol`. Otherwise it receives the folder `source.sol`.

The chat prompt is:

```text
chain id: {chain_id}
 address:{address}
```

The callback body is:

```json
{"chain_id": 1, "address": "0x...", "audit": "...", "success": true}
```
