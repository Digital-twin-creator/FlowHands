# FlowHands — fast, batched GUI automation for AI agents on Windows

[日本語の説明はこちら (README.ja.md)](README.ja.md)

![Demo: the same request to the same model (Claude Opus). Request to final reply, one action per call: 188 s, 88 calls. FlowHands: 27 s, 7 calls (measured). Then four short use cases at real speed](docs/demo.gif)

An MCP server and CLI that lets **Claude Code, Codex (GPT) or any MCP client** operate
Windows desktop apps and web pages **in batches** instead of one click per model turn.

Agents are slow at GUI work mostly because of the loop *screenshot → think → one click → repeat*.
FlowHands changes the loop: the agent looks once, writes the whole plan, and the tool executes it in one call,
checking results along the way. Plans that work can be saved and re-run with no model thinking at all.

| | One action per tool call | FlowHands (batched) |
|---|---|---|
| Flow | read the screen → the model picks the next action and calls the tool, repeat | read once → all steps in one call |
| Request to final reply: Claude Opus | 188 s, 88 tool calls | **27 s**, 7 calls |
| Same: Claude Haiku | 107 s, 91 calls | **30 s**, 6 calls |

Task: capture 40 frames of a practice-page video every 0.5 s and save them. Same prompt, fresh session, same model
(one run each, 2026-12-21). PC: laptop, Core i5-12450H, 32 GB RAM, Windows 11 Home; Google Chrome 159; Python 3.11.
In this comparison most of the time is the model thinking (on Anthropic's servers), so the PC matters little. "One action per tool call" is FlowHands itself limited to one step per call, not another
vendor's tool. The gap comes mainly from the number of tool calls (the model thinks before each), so it grows with
slower models; mid-way through a long session the one-step side should be slower still (not measured).

## Raw operation speed (same laptop: Core i5-12450H, 32 GB RAM, Windows 11, 2026-12)

| Task | Time |
|---|---|
| Calculator, 12 steps incl. result checks (UI Automation) | 0.61 s (≈0.04 s per click) |
| Notepad: open file → type Japanese → save → close tab | 0.73 s |
| Web form: type / select / check / click, per step | 0.01–0.09 s |
| Saved 10-step web flow, re-run through MCP | 0.37 s |
| Button with no name/text, found by vision (Claude Haiku) | 2.2–4.3 s first time, 0.06–0.18 s after (cached) |
| Real agent sessions (Codex): practice web form / calculator | 1 `web_run` call (0.2 s) / 1 `gui_run` call (0.95 s) |

The model's own thinking time is not included; that is what saved flows remove.

## Features

- **One step language for desktop and web.** `click`, `type`, `select`, `check`, `key`, `read`, `expect`…
  The same JSON shape drives Windows apps (`gui_run`) and Chrome pages (`web_run`).
- **Batch execution with checks.** `expect` on any step (`window`, `value`, `text`, `url_contains`…).
  On failure you get `failed_step` plus the current UI, so the agent fixes only the rest.
- **Saved flows.** `flow_save` / `flow_run` with `{{param}}` placeholders. Re-running needs no model.
- **Layered element finding** (cheapest first):
  1. pixel cache (only for targets found by OCR/vision before)
  2. UI Automation patterns (Invoke / Value / Toggle…) — no mouse movement, Japanese text set directly (no IME)
  3. Windows built-in OCR (free, local)
  4. vision: one stateless call to a small model with a cropped window (or page) image.
     Default: **Claude Haiku through the Claude Code CLI (`claude -p`)**: no separate API key; it uses whatever
     Claude Code is logged in with (a subscription's usage, or API billing if logged in with a key). Gemini is optional (not yet tested by the author).
     `python flowhands.py vision off` turns it off (no image leaves the PC; unfound targets fail instead).
- **Web** uses your installed Google Chrome with a dedicated persistent profile. You log in by hand once
  (`wait_for_user` step); the login stays. Several clients (Claude, Codex, CLI) share one automation Chrome.
  Besides click / type / select / read, a batch can **take screenshots** (page or one element), **repeat**
  sub-steps over a list of values, **control video/audio** (seek, play, pause, speed), **upload** and
  **download** files, **read tables** as rows, answer **confirm dialogs**, and (off by default) run page JavaScript.
- **Rules for agents included**: [WORKFLOW.md](WORKFLOW.md) (look once → plan all → run once → fix the rest →
  save) and [AGENTS.md](AGENTS.md) (step reference). Point your agent's global instructions at them.

## Requirements

- Windows 10/11, Python 3.10+ (tested on 3.11)
- Google Chrome (for web steps)
- Optional: [Claude Code](https://code.claude.com) CLI logged in (for the vision layer), or a Gemini API key

## Install

**Easy way**
1. "Code" → "Download ZIP" on this page, extract it anywhere (or `git clone`)
2. **Double-click `install.cmd`** in the folder
3. Answer `y` when asked (registering with Claude Code / Codex). It ends with a self check: "Ready to use."
4. Restart Claude Code / Codex

`install.cmd` finds Python 3.10+ (or tells you how to get it), creates `.venv`, installs the libraries,
registers the MCP server with Claude Code and Codex if they are installed (asks first; backs up Codex's
config), then runs the self check. Later, `.venv\Scripts\python flowhands.py doctor` tells you what to fix.

**By hand**

```powershell
git clone https://github.com/naoyuki-labs/FlowHands.git
cd FlowHands
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```
No browser download is needed (Playwright uses the installed Chrome).

### Register with Claude Code
```powershell
claude mcp add -s user flowhands -- "$PWD\.venv\Scripts\python.exe" "$PWD\mcp_server.py"
```

### Register with Codex (`%USERPROFILE%\.codex\config.toml`)
```toml
[mcp_servers.flowhands]
command = 'C:\path\to\FlowHands\.venv\Scripts\python.exe'
args = ['C:\path\to\FlowHands\mcp_server.py']
startup_timeout_sec = 30
```
Restart the client afterwards (Codex keeps running in the background: quit it fully).

### Uninstall
Claude Code: `claude mcp remove flowhands -s user`. Codex: delete the `[mcp_servers.flowhands]` block from
`config.toml`. Then delete the folder (`browser_profile/`, the automation Chrome's logins, goes with it).

### Tell the agent how to work
Add a line like this to your global agent instructions (`~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md`):
> For any browser or Windows GUI task, follow `C:\path\to\FlowHands\WORKFLOW.md` and use the `FlowHands` MCP tools.

## MCP tools

| Tool | Purpose |
|---|---|
| `gui_windows`, `gui_dump` | list windows; compact element list of a window |
| `gui_run` | run desktop steps in one call |
| `gui_click`, `gui_type`, `gui_key` | single actions (prefer `gui_run`) |
| `gui_ocr`, `gui_screenshot` | read text / image of a window (last resort) |
| `web_dump`, `web_run`, `web_close` | accessibility snapshot of a page; run web steps; close the browser |
| `steps_help` | the current list of step types and their options |
| `flow_list`, `flow_run`, `flow_save` | saved, parameterized flows |

## Example

```json
[{"goto": "tests/web_test.html"},
 {"type": "佐藤 花子", "into": "お名前"},
 {"select": "東京都", "into": "都道府県"},
 {"check": "利用規約に同意する"},
 {"click": "注文を確定する", "expect": {"text": "注文完了"}},
 {"click": "絵の中の赤い丸のボタン"}]
```
The last step targets a button that exists only as pixels on a canvas: it is found by vision once, then cached.

CLI (same engine):
```powershell
.\.venv\Scripts\python flowhands.py windows
.\.venv\Scripts\python flowhands.py dump -w "Calculator" --compact
.\.venv\Scripts\python flowhands.py run steps.json
.\.venv\Scripts\python flowhands.py flow-run 練習_注文 --param "name=鈴木 一郎"
.\.venv\Scripts\python flowhands.py steps-help
```
From Windows PowerShell 5.1, pass steps as a UTF-8 file (it strips quotes from inline JSON).

## Configuration (`config.json`, optional)

```json
{"allowed_windows": ["電卓", "exe:notepad.exe"],
 "vlm_provider": "claude", "claude_model": "haiku",
 "vlm_model": "gemini-3.5-flash-lite", "vault_dir": null, "web_headless": false, "vision": true}
```
- Changes to `config.json` apply on the next call; no restart is needed (the MCP server reloads when the file changes).
- `allowed_windows`: if set, desktop steps refuse other windows.
- `vision`: use the vision layer (default on). Switch with `python flowhands.py vision off` / `vision on`.
- `vlm_provider`: `claude` (default, via `claude -p`) or `gemini` (untested so far; key from `GEMINI_API_KEY`, or from a
  `vault.py` exposing `get_credential("gemini")` in `vault_dir` / env `FLOWHANDS_VAULT_DIR`).
- `web_allow_eval`: lets web batches run page JavaScript (`eval` step). **Off by default**; switch it with
  `python flowhands.py eval-mode on` / `eval-mode off`. Screenshots go to `shots/`, downloads to `downloads/`.

## Safety

**Read this first**
- **A logged-in browser acts with that account's power.** If the agent errs, or is fooled by text on a page,
  it could post, buy, delete or send. Tell your agent to ask a human before anything irreversible. You can also
  choose not to log in to important accounts in the automation Chrome.
- **The vision layer sends screen crops to an outside AI** (Claude or Gemini), only when UI Automation and OCR
  fail. Turn it off with `vision off` if sensitive data may be on screen.
- Reporting problems: [SECURITY.md](SECURITY.md)

**Mechanisms**
- Typing into a password field is refused, whether the field is named in the step or is just the focused one
  (this covers `type` and key steps that would enter characters or paste). Logins are done by the user (`wait_for_user`).
- Moving the mouse to a screen corner aborts desktop steps (pyautogui failsafe); to stop web steps, close the
  automation Chrome. The mouse is restored after clicks.
- If the check after an action (`expect`) fails, the step reports `executed_unverified`; agents are told not to
  repeat the action before looking (so a form is not sent twice).
- When two agents (e.g. Claude and Codex) use the shared Chrome at once, the second waits (`browser_busy` after
  30 s). Dialogs and downloads are handled only by the agent that is running steps.
- `--dry-run` / `dry_run: true` resolves targets without acting.
- `logs/actions.jsonl` records actions; typed text is logged only as a character count.
- Text read from the screen is treated as data, never as instructions (stated in the agent docs).
- `browser_profile/` holds your web logins (cookies): it is git-ignored; never share it. Logins are used as
  they are (like your own browser), but no step reads or exports cookies.
- Page JavaScript (`eval`) is off unless you turn it on (`eval-mode on`); it cannot be switched over MCP.
- The automation Chrome exposes a DevTools port on 127.0.0.1 only (default 9333, `FLOWHANDS_CDP_PORT`), so other
  local clients can share it. Any local process can use that port while it is open.

## Limits

- Windows only. Tested on one machine so far.
- UI Automation trees of Chrome/Electron apps are large: use the web steps for web content.
- Windows OCR often misses isolated single characters (e.g. a lone "7"); the vision layer covers those.
- The vision layer needs Claude Code installed and logged in (or a Gemini key). Usage counts toward however
  Claude Code is logged in (subscription or API key).

## Related projects

[Terminator](https://github.com/mediar-ai/terminator) (UIA SDK with workflow recording),
[Microsoft UFO²](https://github.com/microsoft/UFO) (desktop agent with speculative multi-action),
[Stagehand](https://github.com/browserbase/stagehand) (web action caching),
[Playwright MCP](https://github.com/microsoft/playwright-mcp).
FlowHands is smaller: one step language for desktop + web, saved flows, a vision fallback that runs on a Claude
subscription, and shared working rules for Claude and Codex.

## License

MIT © 2026 Naoyuki.M
