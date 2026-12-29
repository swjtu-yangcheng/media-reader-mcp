#!/usr/bin/env python3
"""MCP Streamable HTTP 探针：验证本地/远程 MCP 服务存活并列出工具，可选调用工具。

用法:
  python probe_mcp_http.py --url http://localhost:18060/mcp
  python probe_mcp_http.py --url http://localhost:8787/mcp --call read_x_post \
      --args '{"url":"https://x.com/user/status/123"}'

要点: 请求必须带 Accept: application/json, text/event-stream，否则多数实现返回 406。
响应可能是 SSE（data: 行）或纯 JSON，本脚本两者都兼容。
"""
import argparse
import json
import sys
import urllib.request
import urllib.error


def main():
    ap = argparse.ArgumentParser(description="MCP Streamable HTTP probe")
    ap.add_argument("--url", required=True, help="MCP endpoint, e.g. http://localhost:18060/mcp")
    ap.add_argument("--call", help="tool name to call (optional)")
    ap.add_argument("--args", default="{}", help="JSON arguments for the tool call")
    ap.add_argument("--timeout", type=int, default=120)
    ns = ap.parse_args()

    base = ns.url.rstrip("/")
    sid = None
    headers = {"Content-Type": "application/json",
               "Accept": "application/json, text/event-stream"}

    def post(payload, notify=False):
        nonlocal sid
        h = dict(headers)
        if sid:
            h["mcp-session-id"] = sid
        req = urllib.request.Request(base, data=json.dumps(payload).encode(), headers=h)
        r = urllib.request.urlopen(req, timeout=ns.timeout)
        new_sid = r.headers.get("mcp-session-id")
        if new_sid:
            sid = new_sid
        body = r.read().decode()
        if notify:
            return None
        if "data:" in body:
            for line in body.splitlines():
                if line.startswith("data:"):
                    return json.loads(line[5:].strip())
            return None
        return json.loads(body) if body else None

    try:
        init = post({"jsonrpc": "2.0", "method": "initialize",
                     "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                                "clientInfo": {"name": "probe", "version": "1.0"}},
                     "id": 1})
    except urllib.error.HTTPError as e:
        print(f"[FAIL] initialize HTTP {e.code}: {e.reason}", file=sys.stderr)
        print("提示: 若为 406，检查 Accept 头；若为连接拒绝，服务未启动。", file=sys.stderr)
        sys.exit(1)

    info = init["result"]["serverInfo"]
    print(f"[OK] server: {info.get('name')} v{info.get('version', '?')}")
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, notify=True)

    tools = post({"jsonrpc": "2.0", "method": "tools/list", "id": 2})
    names = [t["name"] for t in tools["result"]["tools"]]
    print(f"[OK] {len(names)} tools: {', '.join(names)}")

    if ns.call:
        call = post({"jsonrpc": "2.0", "method": "tools/call",
                     "params": {"name": ns.call, "arguments": json.loads(ns.args)},
                     "id": 3})
        res = call["result"]
        if res.get("isError"):
            print(f"[FAIL] tool call error:", file=sys.stderr)
            for c in res.get("content", []):
                print((c.get("text") or "")[:500], file=sys.stderr)
            sys.exit(2)
        print("[OK] tool call result:")
        for c in res.get("content", []):
            print((c.get("text") or "")[:2000])


if __name__ == "__main__":
    main()
