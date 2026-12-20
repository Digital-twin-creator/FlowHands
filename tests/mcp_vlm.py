"""MCP check of the Claude (Haiku) layer: open Calculator, click '8' by description via vlm, verify, close."""
import asyncio
import json
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent


async def main():
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "mcp_server.py")])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            steps = [{"launch": "calc.exe", "wait_window": "電卓"},
                     {"click": "クリア", "role": "Button"},
                     {"click": "数字の 8 のボタン", "via": "vlm",
                      "expect": {"value": "表示は 8 ", "of": "表示は", "role": "Text"}},
                     {"key": "alt+f4", "window": "電卓", "expect": {"no_window": "電卓"}}]
            t = time.perf_counter()
            res = await s.call_tool("gui_run", {"steps": steps})
            data = json.loads(res.content[0].text)
            print("ok", data["ok"], "total_ms", data["total_ms"], "call_ms", int((time.perf_counter() - t) * 1000))
            for st in data["steps"]:
                print(st.get("step"), st.get("action"), st.get("layer"), st.get("step_ms"),
                      (st.get("vlm") or {}).get("model"), st.get("message", ""))


asyncio.run(main())
