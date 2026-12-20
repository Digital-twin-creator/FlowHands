"""MCP check of web_* and flow_* tools against the local practice page."""
import asyncio
import json
import sys
import time
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parent.parent
URL = (ROOT / "tests" / "web_test.html").as_uri()


async def main():
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "mcp_server.py")])
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            names = [t.name for t in (await s.list_tools()).tools]
            print("tools", names)
            t = time.perf_counter()
            d = (await s.call_tool("web_dump", {"url": URL, "max_chars": 600})).content[0].text
            print("web_dump ms", int((time.perf_counter() - t) * 1000)); print(d[:600])
            steps = [{"type": "田中 次郎", "into": "お名前"}, {"select": "北海道", "into": "都道府県"},
                     {"check": "利用規約に同意する"},
                     {"click": "注文を確定する", "expect": {"text": "注文完了：田中 次郎 様／北海道"}}]
            t = time.perf_counter()
            res = json.loads((await s.call_tool("web_run", {"steps": steps})).content[0].text)
            print("web_run ok", res["ok"], "total_ms", res["total_ms"], "call_ms", int((time.perf_counter() - t) * 1000))
            print((await s.call_tool("flow_list", {})).content[0].text[:300])
            t = time.perf_counter()
            res = json.loads((await s.call_tool("flow_run", {"name": "練習_注文", "params": {"name": "高橋 三郎"}})).content[0].text)
            print("flow_run ok", res["ok"], "total_ms", res["total_ms"],
                  "layers", [st.get("layer") for st in res["steps"] if st.get("action") == "click"])
            print((await s.call_tool("web_close", {})).content[0].text)


asyncio.run(main())
