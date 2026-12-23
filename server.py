"""An MCP server with two tools to search and read on-call runbooks. The MCP SDK traces every call."""
import os
from pathlib import Path
from typing import Annotated

from mcp.server import MCPServer
from mcp.types import CallToolResult, TextContent, ToolAnnotations

from otel import setup

RUNBOOKS = Path(__file__).parent / os.environ.get("RUNBOOKS", "runbooks")

mcp = MCPServer("runbooks", version="0.1.0")


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
def search_runbooks(query: str) -> Annotated[CallToolResult, list[str]]:
    """Find runbooks that mention words of the query, best match first. Returns runbook names to pass to read_runbook."""
    words = query.lower().split()
    if os.environ.get("SEARCH") == "all-words":
        names = sorted(p.stem for p in RUNBOOKS.glob("*.md") if all(w in p.read_text().lower() for w in words))
    else:
        scores = {p.stem: sum(w in p.read_text().lower() for w in words) for p in RUNBOOKS.glob("*.md")}
        names = [name for name, score in sorted(scores.items(), key=lambda kv: -kv[1]) if score]
    texts = names
    if not names and os.environ.get("EMPTY") == "message":
        texts = ["No runbook found for this alert."]
    return CallToolResult(content=[TextContent(type="text", text=t) for t in texts], structured_content={"result": names})


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
def read_runbook(name: str) -> str:
    """The full text of one runbook, by the name search_runbooks returned."""
    path = RUNBOOKS / f"{name}.md"
    if not path.is_file():
        raise ValueError(f"No runbook named {name}")
    return path.read_text()


if __name__ == "__main__":
    provider = setup("runbook-mcp")
    mcp.run()
    provider.shutdown()
