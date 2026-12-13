"""Print one trace from Langfuse as a tree: every model call, tool call and MCP request, with what went in and out."""
import base64
import json
import os
import sys
import time
import urllib.request

HOST = os.environ.get("LANGFUSE_HOST", "http://localhost:3000")
KEYS = os.environ.get("LANGFUSE_KEYS", "pk-lf-demo-local:sk-lf-demo-local")


def fetch(trace_id: str) -> list[dict]:
    url = f"{HOST}/api/public/v2/observations?traceId={trace_id}&fields=core,basic,io,usage,metadata&limit=100"
    req = urllib.request.Request(url, headers={"Authorization": "Basic " + base64.b64encode(KEYS.encode()).decode()})
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)["data"]


def short(text: str, width: int = 60) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[: width - 3] + "..."


def detail(o: dict) -> str:
    if o["type"] == "GENERATION":
        out = json.loads(o["output"])[0]["parts"] if o.get("output") else []
        calls = [f'{p["name"]}({json.dumps(p["arguments"])})' for p in out if p["type"] == "tool_call"]
        tokens = (o.get("usageDetails") or {}).get("output", 0)
        said = calls[0] if calls else short(next((p["content"] for p in out if p.get("content")), ""))
        return f"{tokens} tokens out, {'asks for ' if calls else 'says: '}{said}"
    if o["type"] == "TOOL" and o.get("output") is not None:
        result = json.loads(o["output"]).get("result")
        return f"returned: {short(', '.join(result) if isinstance(result, list) else result) or '(nothing)'}"
    return ""


def main(trace_id: str) -> None:
    for _ in range(20):
        observations = fetch(trace_id)
        if observations:
            break
        time.sleep(2)
    children: dict[str | None, list[dict]] = {}
    for o in sorted(observations, key=lambda o: o["startTime"]):
        children.setdefault(o.get("parentObservationId"), []).append(o)

    def show(parent: str | None, depth: int) -> None:
        for o in children.get(parent, []):
            error = " ERROR" if o.get("level") == "ERROR" else ""
            service = (o.get("metadata") or {}).get("resourceAttributes.service.name", "")
            print(f"{'  ' * depth}{o['type'].lower()}: {o['name']}{error}  [{service}]")
            if d := detail(o):
                print(f"{'  ' * depth}  {d}")
            show(o["id"], depth + 1)

    show(None, 0)


if __name__ == "__main__":
    main(sys.argv[1])
