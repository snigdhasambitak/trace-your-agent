"""An on-call agent: a local model on Ollama that answers with the runbook MCP server, traced end to end."""
import asyncio
import json
import os
import sys

from mcp import Client, StdioServerParameters
from openai import AsyncOpenAI
from opentelemetry import trace
from opentelemetry.trace import StatusCode
from opentelemetry.instrumentation.genai.openai import OpenAIInstrumentor

from otel import setup

MODEL = os.environ.get("MODEL", "qwen3:4b-instruct")
CHECK = os.environ.get("CHECK") == "1"
SYSTEM = "You are an on-call assistant. Find the matching runbook with the tools, read it, and answer with its first step in one or two sentences."

provider = setup("runbook-agent")
OpenAIInstrumentor().instrument()
tracer = trace.get_tracer("runbook-agent")
llm = AsyncOpenAI(base_url="http://localhost:11434/v1/", api_key="ollama", timeout=120)
server = StdioServerParameters(
    command=sys.executable,
    args=["server.py"],
    env={k: v for k, v in os.environ.items() if k.startswith("OTEL_") or k in ("SEARCH", "EMPTY", "RUNBOOKS")},
)


async def ask(question: str) -> tuple[str, bool]:
    """The answer, and whether the agent opened a runbook before giving it."""
    runbook_read = False
    async with Client(server) as mcp:
        tools = [
            {"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.input_schema}}
            for t in (await mcp.list_tools()).tools
        ]
        with tracer.start_as_current_span(
            "invoke_agent runbook-agent",
            attributes={"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "runbook-agent"},
        ) as span:
            print(f"trace id: {span.get_span_context().trace_id:032x}")
            span.set_attribute("gen_ai.input.messages", json.dumps([{"role": "user", "parts": [{"type": "text", "content": question}]}]))
            messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
            for _ in range(6):
                reply = (await llm.chat.completions.create(model=MODEL, messages=messages, tools=tools)).choices[0].message
                messages.append(reply.model_dump(exclude_none=True))
                if not reply.tool_calls:
                    answer = reply.content or ""
                    span.set_attribute("gen_ai.output.messages", json.dumps([{"role": "assistant", "parts": [{"type": "text", "content": answer}]}]))
                    if CHECK and not runbook_read:
                        span.set_status(StatusCode.ERROR, "answered without reading a runbook")
                    return answer, runbook_read
                for call in reply.tool_calls:
                    with tracer.start_as_current_span(
                        f"execute_tool {call.function.name}",
                        attributes={
                            "gen_ai.operation.name": "execute_tool",
                            "gen_ai.tool.name": call.function.name,
                            "gen_ai.tool.call.id": call.id,
                            "gen_ai.tool.call.arguments": call.function.arguments,
                        },
                    ) as tool_span:
                        result = await mcp.call_tool(call.function.name, json.loads(call.function.arguments or "{}"))
                        text = "\n".join(c.text for c in result.content if c.type == "text")
                        tool_span.set_attribute("gen_ai.tool.call.result", json.dumps(result.structured_content) if result.structured_content else text)
                        if result.is_error:
                            tool_span.set_status(StatusCode.ERROR)
                        elif call.function.name == "read_runbook":
                            runbook_read = True
                    print(f"tool: {call.function.name}({call.function.arguments}) -> {len(text)} chars{' (error)' if result.is_error else ''}")
                    messages.append({"role": "tool", "tool_call_id": call.id, "content": text})
            if CHECK:
                span.set_status(StatusCode.ERROR, "gave up after 6 model calls")
            return "Gave up after 6 model calls.", False


if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or "The disk-full alert is firing on db-1. What do I do first?"
    answer, runbook_read = asyncio.run(ask(question))
    print(answer)
    provider.shutdown()
    if CHECK and not runbook_read:
        sys.exit("FAILED: the agent answered without reading a runbook")
