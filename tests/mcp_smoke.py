"""Smoke test: start mcp_server.py over stdio like Claude/Codex do, list tools, run a calculator batch."""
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
    t0 = time.perf_counter()
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            tools = await s.list_tools()
            print("startup_ms", int((time.perf_counter() - t0) * 1000))
            print("tools", [t.name for t in tools.tools])
            steps = [{"window": "電卓"}, {"click": "クリア", "role": "Button"}]
            steps += [{"click": d, "role": "Button"} for d in "789"]
            steps += [{"click": "マイナス", "role": "Button"}, {"click": "9", "role": "Button"},
                      {"click": "等号", "role": "Button", "expect": {"value": "780", "of": "表示は", "role": "Text"}}]
            for i in range(2):
                t = time.perf_counter()
                res = await s.call_tool("gui_run", {"steps": steps})
                data = json.loads(res.content[0].text)
                print(f"gui_run #{i+1}: ok={data['ok']} total_ms={data['total_ms']} "
                      f"call_ms={int((time.perf_counter() - t) * 1000)} "
                      f"per_click={[st.get('step_ms') for st in data['steps']]}")
            t = time.perf_counter()
            res = await s.call_tool("gui_dump", {"window": "電卓", "max_items": 5})
            print("gui_dump ms", int((time.perf_counter() - t) * 1000))
            print(res.content[0].text)


asyncio.run(main())
