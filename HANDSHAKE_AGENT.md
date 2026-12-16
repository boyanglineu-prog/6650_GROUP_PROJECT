# Handshake: ski-server  <->  agent team

What the server side provides, and what the agent (and model) side must do. The server never calls the agent directly:
everything goes through RabbitMQ, PostgreSQL and two read endpoints.

    user --WebSocket--> ski-server --queue concierge.jobs--> agent --> model
    user <--WebSocket-- ski-server <--exchange concierge.results-- agent
                                      (and the agent writes the row in PostgreSQL)

## 1. What the server provides

1. A job message in the queue `concierge.jobs` for every accepted question.
2. A job row in PostgreSQL, table `concierge_job`, already inserted (status `queued`) BEFORE the message is published.
3. Two read endpoints for data (the agent's tools), through the load balancer.
4. A result exchange `concierge.results` where the server listens for the answer.

Connection values (private addresses, user, password) come from the server owner, not from this file.

## 2. Job message (agent reads it)

Queue: `concierge.jobs`. 
Durable, plain queue, declared by the server (declare it the same way: durable true, exclusive false,
auto-delete false, no arguments). Messages are persistent. The agent should take one message at a time per worker
(prefetch 1) and ack it after the work is finished (or after the job is written as failed).

Body, JSON (UTF-8):

    {
      "jobId":    "5f0c...-uuid",
      "kind":     "ask",
      "conversationId": "0b6f...-uuid",
      "skierID":  7,
      "resortID": 3,
      "dayID":    12,
      "question": "How did I do today compared to yesterday?",
      "serverId": "ip-10-0-1-5-a1b2c3"
    }

jobId    string, uuid. The key of everything below.
kind     "ask" (concierge question) or "recap". See section 2b: they are two different jobs.
skierID  integer 1..100000. Always present.
conversationId string, uuid, or null for a recap. All questions of one conversation carry the same id (the server
         generates it for the first question and checks that a later one belongs to the same skier). History is isolated by it.
resortID integer 1..10, or null.
dayID    integer 1..366, or null.
question string up to 500 characters, or null for a recap.
serverId string. Present only when the server runs with CONCIERGE_NOTIFY=on or only. It is the routing key for the answer
         (section 5). If it is missing or null, skip the notification and only write the row.

Treat missing optional fields as null. Treat a message you cannot parse as a failed job: log it, ack it, do not retry forever.
A job may be delivered more than once (a crash before the ack). The writes in section 4 are made safe for that.

## 2b. Two kinds of job

The field `kind` tells the agent which job it is. They are different jobs with different inputs, tools and answers; handle
them separately.

Concierge question (`kind` = "ask"): the user asks a free-text question.
  inputs   skierID, question, conversationId (required); resortID, dayID (optional)
  tools    GET /skiers/{skierID}/stats;
           GET /resorts/{resortID}/leaderboard when resortID is set (or the resort of the skier's chosen day)
  answer   text that answers the question from those facts (the user's day, rank on the leaderboard, and the earlier turns of the conversation)
  model    one call, with the question and the facts as context

Recap (`kind` = "recap"): the user asks for a summary of their own skiing. There is no question.
  inputs   skierID only; question is null, and conversationId, resortID and dayID are ignored
  tools    GET /skiers/{skierID}/stats only
  answer   text with the skier's totals (vertical, runs, days), the best recent day and the favorite lift
  model    optional: one call for a short narrative, or none; the facts alone are a valid answer

Both kinds use the same queue, the same row (section 4) and the same answer message (section 5). A recap with no rides, or an
unknown skier, is still `done` with a short text saying there is nothing to show; it is not `failed`.

## 3. Tools: the data endpoints

Plain HTTP GET through the load balancer: `http://<ALB_DNS>/ski-servlet/...`. No authentication. Calls are rate limited
like any client (429 with a `Retry-After` header in seconds), so retry after that delay. 5xx and timeouts: retry with a short
backoff. 404 is a normal answer, not an error.

GET /skiers/{skierID}/stats

    200 {
      "skierID": 7,
      "totalRuns": 123,
      "totalVertical": 456000,
      "favoriteLift": 12,
      "favoriteLiftRuns": 15,
      "perResortDay": [ {"resortID": 3, "dayID": 12, "runs": 20, "vertical": 51000}, ... ]
    }
    404 the skier has no rides yet.

`vertical` is in feet (the sum of the lift vertical for each ride). `favoriteLift` is a lift id; the id to name and vertical
table is in `resources/lift_vertical.json`.

GET /resorts/{resortID}/leaderboard?day=D&top=N

    200 {
      "resortID": 3,
      "dayID": 12,
      "top": [ {"rank": 1, "skierID": 7, "vertical": 51000, "runs": 20}, ... ]
    }
    404 the resort id is not 1..10 (or the path is wrong). 400 a bad parameter. 503 database unavailable (Retry-After 5).

`day` is optional (default: the busiest day of that resort). `top` is optional, 1..100, default 10. Data is up to about
1 s old (cached on the server).

These are the only two endpoints the agent needs. Do not call POST /skiers (that is the swipe ingest).

## 4. What the agent must write: the job row (PostgreSQL)

Database `ski`, table `concierge_job` (created by the server at startup; the schema is in `ski-server/.../JobStore.java`):

    job_id TEXT PRIMARY KEY, kind TEXT, conversation_id TEXT, skier_id INT, resort_id INT, day_id INT, question TEXT,
    status TEXT, answer TEXT, degraded BOOLEAN, fallback_reason TEXT, error TEXT,
    llm_calls INT, retries INT, tokens_in INT, tokens_out INT, cost_usd DOUBLE PRECISION,
    created_ms BIGINT, started_ms BIGINT, finished_ms BIGINT

Status values: `queued` (set by the server), `running`, `done`, `failed`.

Required writes, in this order:

1. When work starts (optional but useful):

        UPDATE concierge_job SET status='running', started_ms=<now ms> WHERE job_id=? AND status='queued'

2. When finished (ALWAYS, also for a degraded answer or a failure). Write the row FIRST, then send the message (section 5):

        UPDATE concierge_job SET status=?, answer=?, degraded=?, fallback_reason=?, error=?, llm_calls=?, retries=?,
               tokens_in=?, tokens_out=?, cost_usd=?, finished_ms=<now ms>
        WHERE job_id=? AND status IN ('queued','running')

   Keep the `WHERE status IN ('queued','running')`. It makes the write idempotent: if the job is delivered twice, only the
   first finish counts. Check the number of rows changed; if it is 0, someone already finished the job, so do not send a
   second message and do not count the cost again.

Meaning of the fields:

status          `done` for any answer the user can read (also a degraded one). `failed` only when there is no answer.
answer          the text for the user. Null when failed.
degraded        true when the answer is the fallback (no model text, for example facts only).
fallback_reason short text when degraded (for example `llm_timeout`, `circuit_open`), else null.
error           short text when failed, else null.
llm_calls, retries, tokens_in, tokens_out, cost_usd   counters for the cost report; 0 when no model call was made.

Timing rule: the server gives up after 15 s. The agent should answer within 12 s (its own limit) with a degraded answer rather
than nothing. A job that is already older than the limit when it is picked up should be closed as `failed` with
error `sla_expired_in_queue`, without calling the model.

## 5. What the agent must send: the answer message

Only when `serverId` is in the job message. After the row is written, publish ONE message:

    exchange     concierge.results      (type direct, not durable; the server declares it too)
    routing key  <serverId from the job message>
    body         JSON, UTF-8

Body: the job row as the server shows it, with at least these fields:

    {
      "jobId": "5f0c...-uuid",
      "status": "done",
      "answer": "Skier 7 rode 20 runs ...",
      "degraded": false,
      "fallbackReason": null,
      "error": null,
      "llmCalls": 1,
      "retries": 0,
      "tokensIn": 420,
      "tokensOut": 85,
      "costUsd": 0.0004,
      "kind": "ask",
      "conversationId": "0b6f...-uuid",
      "skierID": 7
    }

`jobId` and `status` ("done" or "failed") are required: the server routes by `jobId` and answers the user with HTTP-like code
200 for `done`, 502 for `failed`. Everything else in the body is passed on to the user as it is, so put the whole answer in it.

If the exchange is missing or the publish fails, do not fail the job: the row is already written, and the server reads that
one row when its 15 s wait ends. Messages are dropped by the server's queue after 30 s, so send the answer right after the
write.

## 6. What the user sees (for reference)

The user talks to the server over the WebSocket `/ski-servlet/concierge-ws`; events: `connected`, `queued` (jobId, conversationId), `answer`
(the body above plus code 200 and the conversationId), `failed` (the job failed, code 502), `timeout` (504 with jobId), `error` (400, 429, 503).
The user's client keeps the conversationId from `queued` and sends it with the next question. The agent does not talk to the user.

