"""켜져 있는 Fusion에 Autodesk Fusion MCP로 Python 스크립트를 보내 실행한다.

사용: python tools/modeling/water-purifier/fusion_mcp.py <fusion_script.py> [--set KEY=VALUE ...] [--read-only]
  - 스크립트는 def run(_context: str): 를 가져야 한다 (Fusion MCP 규칙).
  - --set KEY=VALUE 는 스크립트 안의 문자열 "@@KEY@@" 를 VALUE로 바꾼다 (경로·JSON 전달용).
Fusion 기본 설정 > General > API > "Fusion MCP Server" 가 켜져 있어야 한다 (기본 포트 27182).
"""
import json
import re
import sys
import urllib.request

URL = "http://127.0.0.1:27182/mcp"
HDR = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}


def _post(body, sid=None):
    h = dict(HDR)
    if sid:
        h["Mcp-Session-Id"] = sid
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=900) as r:
        return r.headers.get("Mcp-Session-Id"), r.read().decode("utf-8")


def _parse(raw):
    m = re.findall(r"^data: (.*)$", raw, re.M)
    return json.loads(m[-1]) if m else (json.loads(raw) if raw.strip() else {})


def run_script(script, read_only=False):
    sid, _ = _post({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "housetwin-water-purifier", "version": "1"}}})
    _post({"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
    args = {"featureType": "script", "object": {"script": script, **({"readOnly": True} if read_only else {})}}
    _, raw = _post({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "fusion_mcp_execute", "arguments": args}}, sid)
    res = _parse(raw)
    if "error" in res:
        raise RuntimeError(res["error"])
    texts = [c.get("text", "") for c in res.get("result", {}).get("content", []) if c.get("type") == "text"]
    out = "\n".join(texts)
    try:
        j = json.loads(out)
        if not j.get("success", True):
            raise RuntimeError(out)
        return j.get("message", out)
    except json.JSONDecodeError:
        return out


def main():
    path = sys.argv[1]
    script = open(path, encoding="utf-8").read()
    i = 2
    read_only = False
    while i < len(sys.argv):
        if sys.argv[i] == "--set":
            k, v = sys.argv[i + 1].split("=", 1)
            script = script.replace(f"@@{k}@@", v)
            i += 2
        elif sys.argv[i] == "--read-only":
            read_only = True
            i += 1
        else:
            raise SystemExit(f"unknown arg {sys.argv[i]}")
    print(run_script(script, read_only))


if __name__ == "__main__":
    main()
