# Model node (1 x EC2, Python): the mock LLM

| file | what it is |
|---|---|
| `mock_llm.py` | the course's mock LLM, **unchanged**: an OpenAI-style `POST /v1/chat/completions` with configurable latency, tail latency, 500s, 429s and token prices; `GET /health`, `GET /config`. It ignores the prompt and returns one fixed sentence. |
| `requirements.txt` | Flask, gunicorn, gevent, packaging |
| `deploy/mock-llm.service` | runs it behind `gunicorn -k gevent` (one worker; thousands of sleeping requests cost almost no memory) |
| `deploy/deploy_model.sh` | one-command deploy from your laptop: `bash deploy/deploy_model.sh <key.pem> <node-ip> [env-file] [bind-address]` (copies the code, creates the virtual environment, installs the service, starts it, checks `/health`; safe to run again) |
| `deploy/mock-llm.env.example` | the `MOCK_LLM_*` knobs, as `/etc/mock-llm.env`: the slow-model run (`MOCK_LLM_TAIL_RATE=0.4`, `MOCK_LLM_TAIL_LATENCY_MS=15000`) and the throttling run (`MOCK_LLM_RATE_LIMIT_RATE=0.3`) |

## Deploy

**Needs:** Python 3.9 or newer. Nothing else has to be running.
**Port:** 9000, open to the agent node's security group.

**One command:** `bash deploy/deploy_model.sh <key.pem> <node-ip>` does all the steps below.

If the model runs on the agent node itself (the lab allows only 9 instances), pass `"" 127.0.0.1` as the last two arguments: it then listens on localhost only, and the agent uses `LLM_BASE_URL=http://127.0.0.1:9000`.

**Steps by hand:**
1. Copy this folder to the node as `/opt/mock-llm` (for example `scp -r ski-model ec2-user@<node-ip>:/tmp/ && sudo mv /tmp/ski-model /opt/mock-llm`).
2. `cd /opt/mock-llm && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
3. `sudo cp deploy/mock-llm.service /etc/systemd/system/`; optionally `sudo cp deploy/mock-llm.env.example /etc/mock-llm.env` (the unit starts without the file; it holds the `MOCK_LLM_*` knobs).
4. `sudo systemctl daemon-reload && sudo systemctl enable --now mock-llm`

**Changing a knob:** edit `/etc/mock-llm.env`, `sudo systemctl restart mock-llm`, then `curl localhost:9000/config` shows what is active.

**Check:** `curl localhost:9000/health` answers `{"status":"ok"}`; `curl -s localhost:9000/v1/chat/completions -H 'Content-Type: application/json' -d '{"messages":[{"role":"user","content":"hi"}]}'` answers after about 1 s with the fixed sentence and a `usage` block.
