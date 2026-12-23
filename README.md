# trace-your-agent

See every step your AI agent takes: each model call, each tool call and each MCP request, as one OpenTelemetry trace.

The agent is a small on-call assistant. A local model on Ollama answers questions with a runbook MCP server. The traces go to a self-hosted Langfuse, and the same code sends them to Phoenix by swapping one env file.

Guide: [Your agent says it read the runbook. The trace shows it did not.](https://snigdhasambit.com/blog/trace-your-agent/)

## Requirements

| Tool | Tested with |
| --- | --- |
| Docker with Compose | Docker 29.9, Compose 5.7 |
| uv | 0.12 |
| Ollama | 0.40.21 with `qwen3:4b-instruct` |
| jq | 1.7 |

## Run it

```sh
ollama pull qwen3:4b-instruct
docker compose up -d langfuse-web langfuse-worker
until curl -sf localhost:3000/api/public/health; do sleep 5; done
set -a; source ./langfuse.env; set +a
SEARCH=all-words uv run agent.py
uv run trace.py <trace id from the line above>
```

Then open http://localhost:3000 and sign in with the demo user from `.env`.

## Compare tracing tools

24 real kube-prometheus alerts, sent to each tool in turn. 12 of them have a page in the public runbook set, 12 do not. Guide: [Your agent made up a runbook](https://snigdhasambit.com/blog/agent-tracing-compared/)

```sh
docker run -d --name phoenix-trace -p 127.0.0.1:6006:6006 -e PHOENIX_ENABLE_AUTH=false arizephoenix/phoenix:23.0.0
cp braintrust.env.example braintrust.env   # then put your key in it
for tool in langfuse phoenix braintrust; do
  (set -a; source ./$tool.env; set +a; RUNBOOKS=kube-runbooks uv run batch.py alerts.txt > $tool.tsv)
done
```

## Files

| File | What it does |
| --- | --- |
| `agent.py` | The agent loop, with an `invoke_agent` span and an `execute_tool` span per tool call |
| `server.py` | The runbook MCP server. The MCP Python SDK traces each request itself |
| `otel.py` | Sends spans to whatever the `OTEL_EXPORTER_OTLP_*` variables name |
| `trace.py` | Prints one trace from Langfuse as a tree |
| `batch.py` | Asks every line of a file (`questions.txt` by default) and prints one line per run: trace id, empty search, runbook read, answer |
| `alerts.txt` | 24 firing alerts, worded as in the kube-prometheus alert rules, with invented labels |
| `kube-runbooks/` | The 101 runbooks of [prometheus-operator/runbooks](https://github.com/prometheus-operator/runbooks/tree/a685d14cf5128bb30e2bf935c3983decd772d885), Apache-2.0, see its `LICENSE` |
| `langfuse.env`, `phoenix.env`, `braintrust.env.example` | Where to send the traces. Copy the Braintrust one to `braintrust.env` and add your key |
| `docker-compose.yml` | The official Langfuse v4.97.0 compose file, with every port bound to localhost |
| `.env` | Demo values for Langfuse headless setup. Local only |

## Switches

| Variable | What it does |
| --- | --- |
| `SEARCH=all-words` | The strict search that makes the agent fail. Leave it out for the fixed search |
| `RUNBOOKS=kube-runbooks` | Search the public kube-prometheus runbooks instead of the three in `runbooks/` |
| `EMPTY=message` | An empty search answers "No runbook found for this alert." instead of nothing |
| `CHECK=1` | A run that answers without reading a runbook is marked as an error in the trace and exits with 1 |

## Clean up

```sh
docker compose down -v
docker rm -f phoenix-trace
ollama rm qwen3:4b-instruct
```

License: MIT
