# Claude Code transcript, part 4 of 5: December 14 and 16: the 70/30 workload and the Concierge test against the real agent

From the Claude Code desktop app, model Claude Opus 5.5. From 2026-12-14 12:15 PST to 2026-12-16 17:24 PST, Pacific time. 3 prompts and 73 tool calls.

Every prompt of mine, every visible reply from Claude and every tool call is included, in order. Each tool call shows its command or input and its output; sensitive values are replaced with `[REDACTED: …]` markers. See [AI_USAGE.md](../../AI_USAGE.md#xingchen-liu) for what was left out.

---

## Xingchen (2026-12-14 12:15 PST)

Quick update: the Assignment 3 baseline doesn’t have the HTTP leaderboard endpoint, so the default JMeter workload now uses 70% skier stats reads and 30% swipe writes on both versions. The existing preload data still works, and we can test the leaderboard separately on Assignment 4. The fix is in PR #5. No action needed on your end.

*[The conversation reached the context limit here, and the app replaced the earlier messages with a summary so Claude could continue. The summary is not reproduced; every exchange it covers appears in full above.]*

## Claude

<details><summary>Tool call: Bash — Show PR 5 title, branches and changed files</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4 && gh pr view 5 --repo boyanglineu-prog/6650_GROUP_PROJECT --json number,title,state,isDraft,baseRefName,headRefName,files --jq '{number,title,state,isDraft,baseRefName,headRefName,files:[.files[].path]}'
```

Result (error):

```text
Exit code 127
(eval):1: command not found: gh
```

</details>

<details><summary>Tool call: Read — &lt;Claude Code project folder&gt;/memory/cs6650-a4-status.md</summary>

Result:

*[Output not reproduced: it shows Claude's memory notes, which hold personal details about me along with project notes. The project facts in them also appear in the conversation.]*

</details>

<details><summary>Tool call: Bash — Read PR 5 summary and changed files from GitHub API</summary>

```bash
curl -s https://api.github.com/repos/boyanglineu-prog/6650_GROUP_PROJECT/pulls/5 | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("title"), "|", d.get("state"), "| draft" if d.get("draft") else "| ready", "| base", d.get("base",{}).get("ref"), "| head", d.get("head",{}).get("ref"), d.get("head",{}).get("sha","")[:7])'; echo ---; curl -s "https://api.github.com/repos/boyanglineu-prog/6650_GROUP_PROJECT/pulls/5/files?per_page=100" | python3 -c 'import json,sys; [print(f["status"], f["filename"]) for f in json.load(sys.stdin)]'
```

Result:

```text
Use shared endpoints for JMeter baseline comparisons | closed | ready | base main | head jmeter-tests 89efbf2
---
modified ski-client/jmeter/README.md
modified ski-client/jmeter/bench.env.example
modified ski-client/jmeter/mixed.jmx
added ski-client/jmeter/prepare_common_data.py
modified ski-client/jmeter/run_mixed.sh
added ski-client/jmeter/test_common_data.py
```

</details>

<details><summary>Tool call: Bash — Check whether PR 5 merged and PR 3 still merges</summary>

```bash
curl -s https://api.github.com/repos/boyanglineu-prog/6650_GROUP_PROJECT/pulls/5 | python3 -c 'import json,sys; d=json.load(sys.stdin); print("merged:", d.get("merged"), "| merged_at:", d.get("merged_at"), "| closed_at:", d.get("closed_at"))'; echo ---; curl -s https://api.github.com/repos/boyanglineu-prog/6650_GROUP_PROJECT/pulls/3 | python3 -c 'import json,sys; d=json.load(sys.stdin); print("PR3", d.get("state"), "draft" if d.get("draft") else "ready", "| base", d["base"]["ref"], d["base"]["sha"][:7], "| head", d["head"]["sha"][:7], "| mergeable:", d.get("mergeable"), d.get("mergeable_state"))'; echo ---; curl -s https://api.github.com/repos/boyanglineu-prog/6650_GROUP_PROJECT/pulls/1 | python3 -c 'import json,sys; d=json.load(sys.stdin); print("PR1", d.get("state"), "| merged:", d.get("merged"), "| head", d["head"]["sha"][:7])'
```

Result:

```text
merged: True | merged_at: 2026-12-14T18:53:22Z | closed_at: 2026-12-14T18:53:22Z
---
PR3 open draft | base jmeter-tests 40b78bd | head f57b35a | mergeable: None unknown
---
PR1 closed | merged: True | head 40b78bd
```

</details>

<details><summary>Tool call: Bash — Fetch and test whether the concierge branch merges cleanly</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && git fetch -q origin && git log --oneline -1 origin/jmeter-tests && git log --oneline -1 origin/main && echo "--- concierge-test vs origin/jmeter-tests" && git merge-tree --write-tree --name-only origin/jmeter-tests origin/concierge-test >/dev/null 2>&1; echo "exit $?"; git merge-tree --write-tree --name-only origin/jmeter-tests origin/concierge-test | sed -n '2,20p'; echo "--- vs origin/main"; git merge-tree --write-tree --name-only origin/main origin/concierge-test >/dev/null 2>&1; echo "exit $?"
```

Result:

```text
89efbf2 Use shared endpoints for JMeter baseline comparisons
3ec09af Merge pull request #5 from boyanglineu-prog/jmeter-tests
--- concierge-test vs origin/jmeter-tests
exit 0
--- vs origin/main
exit 0
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Compare PR 5 settings changes with concierge runner variables</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && git diff --stat 40b78bd origin/jmeter-tests && git diff 40b78bd origin/jmeter-tests -- ski-client/jmeter/bench.env.example | grep '^[-+][A-Z#]' | head -40; echo "--- vars the concierge runner reads"; grep -o '\${\?[A-Z_][A-Z0-9_]*' ski-client/jmeter/concierge/run_concierge.sh | tr -d '${' | sort -u | tr '\n' ' '
```

Result:

```text
 ski-client/jmeter/README.md              | 28 ++++++++++++++-----
 ski-client/jmeter/bench.env.example      |  2 +-
 ski-client/jmeter/mixed.jmx              |  2 +-
 ski-client/jmeter/prepare_common_data.py | 48 ++++++++++++++++++++++++++++++++
 ski-client/jmeter/run_mixed.sh           | 17 ++++++++---
 ski-client/jmeter/test_common_data.py    | 34 ++++++++++++++++++++++
 6 files changed, 118 insertions(+), 13 deletions(-)
-PROFILE=local                 # test data: data/<profile>/ from  python3 make_test_data.py --profile local
+PROFILE=local                 # dataset size and preload; the comparison runs 70% stats and 30% swipes
--- vars the concierge runner reads
AGENT_COMMIT AGENT_HEALTH_URL APP_COMMIT BASE BENCH_ENV CHECK_VIA CONCIERGE_CONNECTIONS CONCIERGE_RAMPUP CONCIERGE_RATE CONCIERGE_READ_TIMEOUT_MS CONCIERGE_SEND_S CONCIERGE_WARMUP CONDITION CONNECTIONS DB_NODE DB_OK END ENV_FILE HERE JDIR JM JMETER JMETER_HEAP JMETER_JAVA_HOME JM_PID JM_START JOBS_READ_MS LABEL LAPTOP_LABEL LOCAL_APP LOCAL_PSQL MODEL NOW_MS OUT PG_CONTAINER PROFILE QUESTIONS RAMPUP RATE READ_MS SAMPLER_PID SEND_S SSH_KEY SSH_OPTS SSH_USER STAGE STARTED TARGET_CONTEXT TARGET_HOST TARGET_LABEL TARGET_PORT TOOLS_COMMIT TOOLS_DIRTY WARMUP
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

I read PR #5 and checked whether it affects the other PRs; nothing there needs changing. Updating my notes now.

<details><summary>Tool call: Edit — &lt;Claude Code project folder&gt;/memory/cs6650-a4-status.md</summary>

*[Change not reproduced: Claude's memory notes, which hold personal details about me.]*

Result:

*[Output not reproduced: it shows Claude's memory notes, which hold personal details about me along with project notes. The project facts in them also appear in the conversation.]*

</details>

<details><summary>Tool call: Bash — Update the A4 line in the memory index</summary>

```bash
cd <Claude Code project folder>/memory && sed -i '' 's/^- \[A4 status\](cs6650-a4-status.md) — .*/- [A4 status](cs6650-a4-status.md) — A4 due 12\/18 5PM PST; user owns JMeter testing + PG backups to S3; PRs 1 and 5 merged 12\/14, default mix now 70% stats \/ 30% swipes on A3 and A4/' MEMORY.md && grep 'A4 status' MEMORY.md
```

Result:

*[Output not reproduced: it shows Claude's memory notes, which hold personal details about me along with project notes. The project facts in them also appear in the conversation.]*

</details>

Thanks for the update. I checked PR #5 against my open work, and nothing needs to change.

- **PR #5:** it was merged into main today, and so was PR #1. `jmeter-tests` is now at `89efbf2`.
- **Concierge test (draft PR #3):** its base is `jmeter-tests`, and it still merges cleanly into both `jmeter-tests` and main, so there are no conflicts. The Concierge test has its own JMeter test plan, separate from the default mixed test that PR #5 changed. In the settings example, PR #5 changed only a comment, and none of the settings the Concierge runner reads.
- **Backup impact numbers (draft PR #2):** the local "with vs without backup" runs used the old mix, which included leaderboard reads. The numbers are still valid as local measurements, but they won't compare directly with runs on the new 70/30 mix. When we redo the impact test on AWS, it should use the new default mix.

I've added the new 70/30 default to my notes for A4.

## Xingchen (2026-12-16 16:29 PST)

Now you can catch up on the latest `main` first. My team merged a few changes since we last worked together, including fixes to the baseline tests and backup restore checks. Please look through how the Java server, Python agent, and existing JMeter tests fit together, then update the Concierge tests to match what’s actually implemented. For the load test, use the same set of ask questions across the healthy, slow, and rate-limited model runs. Remove the old friendID questions and make sure the runner picks up the updated question file. Add a small two-turn check where the same skier asks a follow-up using the conversationId from the first reply. After the measured run, request one recap for a skier with known rides, save the answer, and check it against their stats. Keep that example out of the load-test numbers.
Also, verify what you can locally and tell me what changed and what still needs the deployed agent. Our teammate is handling the agent’s internal logs.

## Claude

I'll start by fetching the latest `main` and seeing what changed since the branch was last in sync.

<details><summary>Tool call: Bash — Fetch and list what changed on main</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && git fetch -q --prune origin && git status -sb | head && git worktree list && echo "--- branches" && git branch -avv | cut -c1-150 && echo "--- main since c5efe66" && git log --format='%h %ad %an | %s' --date=short c5efe66..origin/main && echo "--- files" && git diff --stat=150 $(git merge-base HEAD origin/main) origin/main | tail -80; df -h / | tail -1
```

Result:

```text
## concierge-test...origin/concierge-test
~/Desktop/NEU_CSA/cs6650/Assignment_4            89efbf2 [jmeter-tests]
~/Desktop/NEU_CSA/cs6650/Assignment_4-backup     56d606d [pg-backup-s3]
~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge  f57b35a [concierge-test]
--- branches
* concierge-test                              f57b35a [origin/concierge-test] Concierge test: compare conditions side by side; provisional cost
+ jmeter-tests                                89efbf2 (~/Desktop/NEU_CSA/cs6650/Assignment_4) [origin/jmeter-tests] Use shared endpoints
  main                                        c5efe66 [origin/main: behind 65] Boyang: add redis, edit server accordingly
+ pg-backup-s3                                56d606d (~/Desktop/NEU_CSA/cs6650/Assignment_4-backup) [origin/pg-backup-s3: behind 26] Ba
  remotes/origin/HEAD                         -> origin/main
  remotes/origin/agent-metrics                13c6267 update the deployment guide and readme
  remotes/origin/agent-recap                  b2bfa50 add the agent worker's entry point, which links the agent to RabbitMQ: it takes recap and concie
  remotes/origin/codex/restore-and-test-fixes f7729df Verify Concierge data on restore and reject incomplete test results
  remotes/origin/concierge-test               f57b35a Concierge test: compare conditions side by side; provisional cost
  remotes/origin/hewen-agent                  823be9d refactor(concierge): remove friend ID and enforce conversation ID
  remotes/origin/jmeter-tests                 89efbf2 Use shared endpoints for JMeter baseline comparisons
  remotes/origin/main                         dcfc4ee Merge pull request #14 from boyanglineu-prog/agent-metrics
  remotes/origin/pg-backup-s3                 3843fd1 Merge main into pg-backup-s3 and keep both sets of ignore rules
--- main since c5efe66
dcfc4ee 2026-12-16 Jaelyn | Merge pull request #14 from boyanglineu-prog/agent-metrics
13c6267 2026-12-16 ygie3679 | update the deployment guide and readme
0179155 2026-12-16 ygie3679 | add agent tests
682b43b 2026-12-16 Jaelyn | Merge pull request #13 from boyanglineu-prog/agent-metrics
4439635 2026-12-16 ygie3679 | rename '/recap_service' to be '/recap'
97746cb 2026-12-16 ygie3679 | move recap schema file location
5c8800d 2026-12-16 ygie3679 | record per-job results and periodic queue and circuit breaker samples on each worker; add scripts to turn loggins into metrics needed
9a86278 2026-12-16 ygie3679 | remove the friend skier from agent jobs matching with ski-server (no longer sends friendId)
be0bdf3 2026-12-16 ygie3679 | publish answer to user before saving history so a slow save doesn't delay the user getting answer
084f324 2026-12-16 StarliMoon | Merge pull request #12 from boyanglineu-prog/hewen-agent
823be9d 2026-12-16 hewen | refactor(concierge): remove friend ID and enforce conversation ID
88c8412 2026-12-16 boyanglineu-prog | add conversationID, remove friendID
465f25a 2026-12-16 boyanglineu-prog | Merge branch 'main' of https://github.com/boyanglineu-prog/6650_GROUP_PROJECT
a201f81 2026-12-16 boyanglineu-prog | minor update
8df6f23 2026-12-15 StarliMoon | Merge pull request #11 from boyanglineu-prog/hewen-agent
91aa685 2026-12-15 hewen | feat(concierge): enhance agent execution, context management, and worker integration
f0c4918 2026-12-15 StarliMoon | Merge pull request #10 from boyanglineu-prog/hewen-agent
24c1ff1 2026-12-15 hewen | docs: add Concierge conversation ID and database proposal
a60a59c 2026-12-15 Jaelyn | Merge pull request #9 from boyanglineu-prog/agent-recap
b2bfa50 2026-12-15 ygie3679 | add the agent worker's entry point, which links the agent to RabbitMQ: it takes recap and concierge jobs from the queue and returns each answer to the server
6c56cb5 2026-12-15 ygie3679 | connect the worker to the concierge part so it can serve queued questions correctly
b1dfe95 2026-12-15 ygie3679 | add mq job processing: each queued job is routed by its kind to the daily recap or the concierge, with dedupe
d94b689 2026-12-15 ygie3679 | add db schema and defines how daily recaps are stored; make sure a skier's recap for a day is generated only once and reused later; creates this table on startup if it is missing
68df26a 2026-12-15 ygie3679 | add the async HTTP caller to LLM
5843399 2026-12-15 ygie3679 | move deadline and retry into shared/; rename resilience/ to gateway/; update the imports
0dfa48b 2026-12-15 ygie3679 | add shared/ for code used by tools, recap and the gateway: job and result types, errors, deadline, retry
09d21e5 2026-12-15 boyanglineu-prog | deployed redis and db-backup, server and comsuer edited accordingly
38615db 2026-12-15 ygie3679 | make the recap handler and LLM client async
fdea492 2026-12-15 ygie3679 | stop tracking .idea and add to gitignore
3563766 2026-12-15 boyanglineu-prog | Merge branch 'main' of https://github.com/boyanglineu-prog/6650_GROUP_PROJECT
bd98ab9 2026-12-15 boyanglineu-prog | rerun a3 test on new deployment
9e5e964 2026-12-15 Xingchen | Merge pull request #8 from boyanglineu-prog/codex/restore-and-test-fixes
f7729df 2026-12-15 ivanlxc | Verify Concierge data on restore and reject incomplete test results
a06f091 2026-12-15 Xingchen | Merge pull request #3 from boyanglineu-prog/concierge-test
3661c2c 2026-12-15 Xingchen | Merge pull request #2 from boyanglineu-prog/pg-backup-s3
3843fd1 2026-12-15 ivanlxc | Merge main into pg-backup-s3 and keep both sets of ignore rules
eac9701 2026-12-14 StarliMoon | Merge pull request #7 from boyanglineu-prog/hewen-agent
1a67390 2026-12-14 hewen | Merge branch 'main' into hewen-agent
f6d07bc 2026-12-14 hewen | update resort-info corpus
cb366eb 2026-12-14 boyanglineu-prog | minor change on server and consumer
e6f3964 2026-12-14 StarliMoon | Merge pull request #6 from boyanglineu-prog/hewen-agent
d9e0991 2026-12-14 hewen | Remove some files
064e33d 2026-12-14 hewen | integration
5b9684e 2026-12-14 hewen | Merge latest main into hewen-agent
3f91b93 2026-12-14 Jaelyn | Merge pull request #4 from boyanglineu-prog/yj-agent
e08276e 2026-12-14 boyanglineu-prog | add a3 test result
3c3c028 2026-12-14 boyanglineu-prog | add a3 test result
81303b5 2026-12-14 boyanglineu-prog | add a3 test result
5c8411f 2026-12-14 hewen | Add SkiTrak Concierge Python service
3ec09af 2026-12-14 Boyang | Merge pull request #5 from boyanglineu-prog/jmeter-tests
89efbf2 2026-12-14 ivanlxc | Use shared endpoints for JMeter baseline comparisons
a039499 2026-12-14 boyanglineu-prog | add IP_ADDRESS of each node
748b99d 2026-12-14 Boyang | Merge pull request #1 from boyanglineu-prog/jmeter-tests
f57b35a 2026-12-13 ivanlxc | Concierge test: compare conditions side by side; provisional cost
ea6aa2f 2026-12-13 ygie3679 | update imports
26e8083 2026-12-13 ygie3679 | Add agent recap service with facts-only fallback
1c5e937 2026-12-13 ygie3679 | add retry policy, failure-rate circuit breaker and resilient LLM client: every model call gets a timeout, exponential backoff, retry-after and cost metering
24c82c7 2026-12-13 ygie3679 | add tool layer for skier stats and resort leaderboard
074e09c 2026-12-13 ygie3679 | add agent part skeleton
1d82367 2026-12-13 ivanlxc | Add a JMeter test of the concierge: time from a question to its final reply
56d606d 2026-12-13 ivanlxc | Backup check: never take a failed store listing for an empty store
40b78bd 2026-12-13 ivanlxc | Local stack: optional PostgreSQL 16 in Docker, and no Tomcat access log
47a665d 2026-12-13 ivanlxc | Add scheduled PostgreSQL backups with a verified restore and a backup-impact test
6198875 2026-12-13 ivanlxc | Pace JMeter with the Precise Throughput Timer
444d5d5 2026-12-12 ivanlxc | Add JMeter mixed workload and throughput tests
--- files
 .../local-measurements/2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/jmeter.log  |   388 ++
 .../local-measurements/2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/jmeter.out  |    68 +
 .../2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/jmeter_status.json             |     1 +
 .../2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/manifest.json                  |    43 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/mixed.jmx   |   194 +
 .../2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/preload.json                   |     1 +
 .../2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/preload/jmeter.log             |   245 ++
 .../2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/preload/jmeter.out             |    38 +
 .../2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/preload/jmeter_status.json     |     1 +
 .../2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/preload/summary.json           |    54 +
 .../2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/preload/summary.md             |     8 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/run.json    |    44 +
 .../2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/summary.json                   |    97 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/summary.md  |    10 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/jmeter/writes.json |     1 +
 .../backup/local-measurements/2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/runner.out  |    73 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_1_20261213T233618Z/windows.json       |    18 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/assert_leaderboard.groovy      |    34 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/assert_stats.groovy            |    40 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/checks.json |    46 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/checks.md   |    12 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/jmeter.log  |   389 ++
 .../local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/jmeter.out  |    66 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/jmeter_status.json             |     1 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/manifest.json                  |    43 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/mixed.jmx   |   194 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/preload.json                   |     1 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/preload/jmeter.log             |   247 ++
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/preload/jmeter.out             |    40 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/preload/jmeter_status.json     |     1 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/preload/summary.json           |    54 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/preload/summary.md             |     8 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/run.json    |    44 +
 .../2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/summary.json                   |    97 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/summary.md  |    10 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/jmeter/writes.json |     1 +
 .../backup/local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/runner.out  |    73 +
 .../local-measurements/2026-12-13_laptop/impact/nobackup_2_20261214T000324Z/windows.json       |    18 +
 ski-database/backup/local-measurements/2026-12-13_laptop/impact/per_second.csv                 |   965 +++++
 .../backup/local-measurements/2026-12-13_laptop/restore-docker-pg16/clean_restore/checks.json  |    71 +
 .../backup/local-measurements/2026-12-13_laptop/restore-docker-pg16/clean_restore/checks.md    |     8 +
 .../local-measurements/2026-12-13_laptop/restore-docker-pg16/clean_restore/manifest.json       |    88 +
 .../local-measurements/2026-12-13_laptop/restore-docker-pg16/clean_restore/restore_report.json |    58 +
 .../local-measurements/2026-12-13_laptop/restore-docker-pg16/clean_restore/restore_report.md   |    23 +
 .../local-measurements/2026-12-13_laptop/restore-docker-pg16/clean_restore/work/pg_restore.log |     0
 .../restore-docker-pg16/clean_restore/work/ski_20261213T232839Z.manifest.json                  |    88 +
 .../local-measurements/2026-12-13_laptop/restore-docker-pg16/restore_used_for_tamper_tests.md  |    24 +
 .../local-measurements/2026-12-13_laptop/restore-docker-pg16/tamper_B_unasked_skier36.md       |     9 +
 .../local-measurements/2026-12-13_laptop/restore-docker-pg16/tamper_C_skier4_lift_and_index.md |     9 +
 .../2026-12-13_laptop/restore-docker-pg16/tamper_skier36_and_index_before_day_total_check.md   |     8 +
 ski-database/backup/pg_backup.sh                                                               |    79 +
 ski-database/backup/pg_restore_verify.sh                                                       |   170 +
 ski-database/backup/ski-backup.service                                                         |    11 +
 ski-database/backup/ski-backup.timer                                                           |    10 +
 ski-database/backup/test_restore_docker.sh                                                     |    81 +
 ski-database/backup/test_s3_paths.sh                                                           |    38 +
 ski-database/postgresql_tuning_4gb.sql                                                         |    16 +
 ski-database/setup_postgres.sh                                                                 |    11 +-
 ski-rabbitMQ/rabbitmq_run.sh                                                                   |    20 +-
 ski-server/README.md                                                                           |     2 +-
 ski-server/deploy/setenv.sh.example                                                            |     6 +
 ski-server/src/main/java/ConciergeSocket.java                                                  |    28 +-
 ski-server/src/main/java/LeaderboardBackplane.java                                             |    24 +-
 ski-server/src/main/java/LeaderboardEndpoint.java                                              |    25 +
 ski-server/src/main/java/ResortServlet.java                                                    |    26 +-
 ski-server/src/main/java/SkierServlet.java                                                     |    16 +-
 ski-server/src/main/java/util/ClientAddress.java                                               |    43 +
 ski-server/src/main/java/util/ConciergeService.java                                            |    60 +-
 ski-server/src/main/java/util/JobStore.java                                                    |    29 +-
 ski-server/src/main/java/util/JobWaiter.java                                                   |    50 +-
 ski-server/src/main/java/util/RateLimiter.java                                                 |     8 +-
 ski-server/src/main/java/util/StatsDao.java                                                    |    33 +-
 ski-server/tools/CacheTtlCheck.java                                                            |    29 +
 ski-server/tools/ClientAddressCheck.java                                                       |    55 +
 ski-server/tools/ConversationIdCheck.java                                                      |    42 +
 ski-server/tools/JobWaiterCheck.java                                                           |    22 +
 ski-server/tools/LeaderboardSnapshotCheck.java                                                 |    16 +
 ski-server/tools/ResolveDayCheck.java                                                          |    43 +
 ski-server/tools/UrlNormalizeCheck.java                                                        |    45 +
 4939 files changed, 1418840 insertions(+), 414 deletions(-)
/dev/disk3s1s1   460Gi    15Gi   8.4Gi    65%    410k   88M    0%   /
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — List the state of all pull requests</summary>

```bash
for n in 1 2 3 4 5 6 7 8 9 10 11 12; do curl -s https://api.github.com/repos/boyanglineu-prog/6650_GROUP_PROJECT/pulls/$n | python3 -c 'import json,sys
d=json.load(sys.stdin)
if d.get("number"): print(d["number"], d["state"], "merged" if d.get("merged") else "-", "draft" if d.get("draft") else "ready", d["base"]["ref"], "<-", d["head"]["ref"], d["head"]["sha"][:7], "|", d["title"], "| mergeable", d.get("mergeable"), d.get("merged_at"))'; done
```

Result:

```text
1 closed merged ready main <- jmeter-tests 40b78bd | Add JMeter tests for skier stats, leaderboards, and swipes | mergeable None 2026-12-14T16:58:12Z
2 closed merged ready main <- pg-backup-s3 3843fd1 | Add scheduled PostgreSQL backups to S3 and restore verification | mergeable None 2026-12-15T19:28:46Z
3 closed merged ready main <- concierge-test f57b35a | Add a JMeter test for Concierge response times | mergeable None 2026-12-15T19:28:58Z
4 closed merged ready main <- yj-agent ea6aa2f | Add ski-agent: skeleton, tool layer, resilience layer and recap service | mergeable None 2026-12-14T22:31:33Z
5 closed merged ready main <- jmeter-tests 89efbf2 | Use shared endpoints for JMeter baseline comparisons | mergeable None 2026-12-14T18:53:22Z
6 closed merged ready main <- hewen-agent d9e0991 | Integrate Resort RAG into ToolRegistry and Add SkiTrak Concierge Service | mergeable None 2026-12-14T23:39:49Z
7 closed merged ready main <- hewen-agent 1a67390 | update resort-info corpus and rag logic | mergeable None 2026-12-15T07:10:34Z
8 closed merged ready main <- codex/restore-and-test-fixes f7729df | Verify Concierge data on restore and reject incomplete test results | mergeable None 2026-12-15T20:02:26Z
9 closed merged ready main <- agent-recap b2bfa50 | Add the agent worker that runs recap and concierge jobs from RabbitMQ | mergeable None 2026-12-15T23:57:52Z
10 closed merged ready main <- hewen-agent 24c1ff1 | docs: add Concierge conversation ID and database proposal | mergeable None 2026-12-16T03:05:20Z
11 closed merged ready main <- hewen-agent 91aa685 | feat(concierge): enhance agent execution, context management, and worker integration | mergeable None 2026-12-16T04:41:54Z
12 closed merged ready main <- hewen-agent 823be9d | refactor(concierge): remove friend ID and enforce conversation ID | mergeable None 2026-12-16T20:48:50Z
```

</details>

<details><summary>Tool call: Bash — Measure the size of main and list relevant changed files</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && git ls-tree -r -l origin/main | awk '{split($5,p,"/"); k=p[1]"/"p[2]"/"p[3]; n[k]++; s[k]+=$4} END{for(k in n) printf "%7.1f MB %6d %s\n", s[k]/1e6, n[k], k}' | sort -rn | head -30; echo; git diff --name-status f57b35a origin/main -- ski-client ski-server ski-consumer docs '*.md' | grep -v local-measurements | head -80
```

Result:

```text
  201.6 MB    327 ski-client/load-tests/results
  106.1 MB   4477 ski-client/jmeter/results
    1.0 MB     12 ski-client/load-tests/charts
    0.7 MB    164 ski-database/backup/local-measurements
    0.7 MB     87 ski-agent/src/ski_agent
    0.3 MB      1 ski-client/load-tests/skier_ids.csv
    0.1 MB     38 ski-client/jmeter/concierge
    0.1 MB     26 ski-server/src/main
    0.1 MB     13 ski-consumer/src/main
    0.1 MB      1 DESIGN_AND_OPTIMIZATIONS.md//
    0.0 MB      6 ski-client/client/src
    0.0 MB      5 ski-agent/tests/worker
    0.0 MB      4 ski-database/backup/impact
    0.0 MB      3 ski-client/client/.idea
    0.0 MB      2 ski-agent/tests/recap
    0.0 MB      2 ski-agent/tests/gateway
    0.0 MB      1 ski-server/web/index.jsp
    0.0 MB      1 ski-server/web/WEB-INF
    0.0 MB      1 ski-server/tools/UrlNormalizeCheck.java
    0.0 MB      1 ski-server/tools/ResolveDayCheck.java
    0.0 MB      1 ski-server/tools/RedisCacheCheck.java
    0.0 MB      1 ski-server/tools/LeaderboardSnapshotCheck.java
    0.0 MB      1 ski-server/tools/JobWaiterCheck.java
    0.0 MB      1 ski-server/tools/ConversationIdCheck.java
    0.0 MB      1 ski-server/tools/ClientAddressCheck.java
    0.0 MB      1 ski-server/tools/CacheTtlCheck.java
    0.0 MB      1 ski-server/pom.xml/
    0.0 MB      1 ski-server/deploy/tomcat.service
    0.0 MB      1 ski-server/deploy/setenv.sh.example
    0.0 MB      1 ski-server/deploy/deploy_tomcat.sh

M	DESIGN_AND_OPTIMIZATIONS.md
M	HANDSHAKE_AGENT.md
A	IP_ADDRESS.md
A	PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md
A	ski-agent/DEPLOYMENT.md
A	ski-agent/README.md
A	ski-agent/src/ski_agent/concierge-service/README.md
M	ski-client/jmeter/README.md
M	ski-client/jmeter/bench.env.example
M	ski-client/jmeter/concierge/README.md
M	ski-client/jmeter/concierge/concierge_reply.groovy
A	ski-client/jmeter/concierge/test_reply.groovy
A	ski-client/jmeter/jmeter.log
M	ski-client/jmeter/mixed.jmx
A	ski-client/jmeter/prepare_common_data.py
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/assert_leaderboard.groovy
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/assert_stats.groovy
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/checks.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/checks.md
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/jmeter.log
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/jmeter.out
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/jmeter_status.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/manifest.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/mixed.jmx
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/mon_a3_baseline_20261215_095515/consumer.csv
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/mon_a3_baseline_20261215_095515/db.csv
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/mon_a3_baseline_20261215_095515/rabbit.csv
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/mon_a3_baseline_20261215_095515/server_[REDACTED: public IP].csv
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/mon_a3_baseline_20261215_095515/server_[REDACTED: public IP].csv
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/mon_a3_baseline_20261215_095515/server_[REDACTED: public IP].csv
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/mon_a3_baseline_20261215_095515/server_[REDACTED: public IP].csv
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/mon_a3_baseline_20261215_095515/times.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/preload.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/css/dashboard.css
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/css/jquery-ui.min.css
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/css/jquery-ui.structure.min.css
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/css/jquery-ui.theme.min.css
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/css/legends.css
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/css/theme.blue.css
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/curvedLines.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/customGraph.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/dashboard-commons.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/dashboard.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/graph.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/hashtable.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/jquery-ui.min.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/jquery.cookie.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/jquery.flot.stack.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/jquery.numberformatter-1.2.3.min.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/js/jquery.tablesorter.min.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/pages/CustomsGraphs.html
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/pages/OverTime.html
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/pages/ResponseTimes.html
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/pages/Throughput.html
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/content/pages/icon-apache.png
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/index.html
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/README.md
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/bootstrap/.bower.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/bootstrap/README.md
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/bootstrap/dist/css/bootstrap.min.css
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/bootstrap/dist/fonts/glyphicons-halflings-regular.eot
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/bootstrap/dist/fonts/glyphicons-halflings-regular.svg
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/bootstrap/dist/fonts/glyphicons-halflings-regular.ttf
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/bootstrap/dist/fonts/glyphicons-halflings-regular.woff
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/bootstrap/dist/fonts/glyphicons-halflings-regular.woff2
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/bootstrap/dist/js/bootstrap.min.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot-axislabels/.bower.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot-axislabels/README.md
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot-axislabels/jquery.flot.axislabels.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot.tooltip/.bower.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot.tooltip/bower.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot.tooltip/js/excanvas.min.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot.tooltip/js/jquery.flot.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot.tooltip/js/jquery.flot.tooltip.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot.tooltip/js/jquery.flot.tooltip.min.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot.tooltip/js/jquery.flot.tooltip.source.js
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot/.bower.json
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot/.travis.yml
A	ski-client/jmeter/results/a3_baseline_20261215T175538Z/report/sbadmin2-1.0.7/bower_components/flot/API.md
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — List the Python agent files on main</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && git ls-tree -r --name-only origin/main ski-agent | grep -v -E 'node_modules|\.venv|site-packages' | head -150
```

Result:

```text
ski-agent/.gitignore
ski-agent/DEPLOYMENT.md
ski-agent/README.md
ski-agent/__init__.py
ski-agent/requirements.txt
ski-agent/scripts/analyze.py
ski-agent/scripts/collect_run.sh
ski-agent/setup_history_db.sh
ski-agent/setup_rag_db.sh
ski-agent/src/__init__.py
ski-agent/src/ski_agent/__init__.py
ski-agent/src/ski_agent/concierge-service/README.md
ski-agent/src/ski_agent/concierge-service/app/__init__.py
ski-agent/src/ski_agent/concierge-service/app/agent/__init__.py
ski-agent/src/ski_agent/concierge-service/app/agent/context_builder.py
ski-agent/src/ski_agent/concierge-service/app/agent/factory.py
ski-agent/src/ski_agent/concierge-service/app/agent/fallback.py
ski-agent/src/ski_agent/concierge-service/app/agent/llm.py
ski-agent/src/ski_agent/concierge-service/app/agent/orchestrator.py
ski-agent/src/ski_agent/concierge-service/app/memory/__init__.py
ski-agent/src/ski_agent/concierge-service/app/memory/concierge_schema.sql
ski-agent/src/ski_agent/concierge-service/app/memory/history.py
ski-agent/src/ski_agent/concierge-service/app/memory/postgres_history.py
ski-agent/src/ski_agent/concierge-service/app/models/__init__.py
ski-agent/src/ski_agent/concierge-service/app/models/schemas.py
ski-agent/src/ski_agent/concierge-service/app/retrieval/__init__.py
ski-agent/src/ski_agent/concierge-service/app/retrieval/config.py
ski-agent/src/ski_agent/concierge-service/app/retrieval/corpus.py
ski-agent/src/ski_agent/concierge-service/app/retrieval/embeddings.py
ski-agent/src/ski_agent/concierge-service/app/retrieval/hybrid.py
ski-agent/src/ski_agent/concierge-service/app/retrieval/ingestion.py
ski-agent/src/ski_agent/concierge-service/app/retrieval/pg_resort_rag.py
ski-agent/src/ski_agent/concierge-service/app/retrieval/resort_documents_schema.sql
ski-agent/src/ski_agent/concierge-service/app/retrieval/resort_rag.py
ski-agent/src/ski_agent/concierge-service/app/tools/__init__.py
ski-agent/src/ski_agent/concierge-service/app/tools/resort_info_tool.py
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/global.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_1.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_10.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_2.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_3.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_4.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_5.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_6.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_7.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_8.json
ski-agent/src/ski_agent/concierge-service/data/resort_corpus/resort_9.json
ski-agent/src/ski_agent/concierge-service/pytest.ini
ski-agent/src/ski_agent/concierge-service/requirements.txt
ski-agent/src/ski_agent/concierge-service/scripts/ingest_resort_docs.py
ski-agent/src/ski_agent/concierge-service/tests/__init__.py
ski-agent/src/ski_agent/concierge-service/tests/conftest.py
ski-agent/src/ski_agent/concierge-service/tests/fakes.py
ski-agent/src/ski_agent/concierge-service/tests/shared_tool_layer.py
ski-agent/src/ski_agent/concierge-service/tests/test_agent_loop.py
ski-agent/src/ski_agent/concierge-service/tests/test_context_builder.py
ski-agent/src/ski_agent/concierge-service/tests/test_context_limits.py
ski-agent/src/ski_agent/concierge-service/tests/test_history.py
ski-agent/src/ski_agent/concierge-service/tests/test_history_after_finish.py
ski-agent/src/ski_agent/concierge-service/tests/test_history_db_setup.py
ski-agent/src/ski_agent/concierge-service/tests/test_job_payload.py
ski-agent/src/ski_agent/concierge-service/tests/test_llm_fallback.py
ski-agent/src/ski_agent/concierge-service/tests/test_modules.py
ski-agent/src/ski_agent/concierge-service/tests/test_orchestrator_resilience.py
ski-agent/src/ski_agent/concierge-service/tests/test_pg_resort_rag_integration.py
ski-agent/src/ski_agent/concierge-service/tests/test_postgres_history_integration.py
ski-agent/src/ski_agent/concierge-service/tests/test_rag_db_setup.py
ski-agent/src/ski_agent/concierge-service/tests/test_resort_rag.py
ski-agent/src/ski_agent/concierge-service/tests/test_tool_registry_async.py
ski-agent/src/ski_agent/concierge-service/tests/test_worker_deadline.py
ski-agent/src/ski_agent/gateway/__init__.py
ski-agent/src/ski_agent/gateway/circuit_breaker.py
ski-agent/src/ski_agent/gateway/llm_api.py
ski-agent/src/ski_agent/gateway/resilient_llm_client.py
ski-agent/src/ski_agent/recap/__init__.py
ski-agent/src/ski_agent/recap/daily_recap_schema.sql
ski-agent/src/ski_agent/recap/recap_facts.py
ski-agent/src/ski_agent/recap/recap_handler.py
ski-agent/src/ski_agent/recap/recap_store.py
ski-agent/src/ski_agent/recap/recap_template.py
ski-agent/src/ski_agent/shared/__init__.py
ski-agent/src/ski_agent/shared/deadline.py
ski-agent/src/ski_agent/shared/errors.py
ski-agent/src/ski_agent/shared/job.py
ski-agent/src/ski_agent/shared/job_handler.py
ski-agent/src/ski_agent/shared/retry_policy.py
ski-agent/src/ski_agent/tools/__init__.py
ski-agent/src/ski_agent/tools/ski_api_client.py
ski-agent/src/ski_agent/tools/tool_registry.py
ski-agent/src/ski_agent/tools/tool_specs.py
ski-agent/src/ski_agent/worker/__init__.py
ski-agent/src/ski_agent/worker/__main__.py
ski-agent/src/ski_agent/worker/concierge_adapter.py
ski-agent/src/ski_agent/worker/job_processor.py
ski-agent/src/ski_agent/worker/job_store.py
ski-agent/src/ski_agent/worker/metrics.py
ski-agent/src/ski_agent/worker/mq_job_consumer.py
ski-agent/tests/conftest.py
ski-agent/tests/gateway/test_llm_api.py
ski-agent/tests/gateway/test_resilience.py
ski-agent/tests/recap/test_postgres_recap_store.py
ski-agent/tests/recap/test_recap.py
ski-agent/tests/scripts/test_analyze.py
ski-agent/tests/tools/test_tools.py
ski-agent/tests/worker/test_concierge_adapter.py
ski-agent/tests/worker/test_job_processor.py
ski-agent/tests/worker/test_job_store.py
ski-agent/tests/worker/test_metrics.py
ski-agent/tests/worker/test_mq_job_consumer.py
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Create a fresh branch from latest main in the worktree</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && git switch --no-track -c concierge-test-agent origin/main 2>&1 | tail -3; git status -sb | head; git merge-base --is-ancestor f57b35a HEAD && echo "old concierge-test work is in main"; cat .gitignore; ls ski-client/jmeter ski-client/jmeter/results ski-client/jmeter/concierge ski-client/jmeter/data 2>/dev/null; du -sh ski-client/jmeter/results; git show --stat --format='%h %s%n%b' f7729df 64e33d 2>/dev/null | head -40; df -h /System/Volumes/Data | tail -1
```

Result:

```text
Switched to a new branch 'concierge-test-agent'
## concierge-test-agent
?? ski-client/jmeter/results/concierge_answer_path_selfcheck_20261214T055412Z/
?? ski-client/jmeter/results/concierge_end_check2_20261214T062644Z/
?? ski-client/jmeter/results/concierge_example_healthy_20261214T062721Z/
?? ski-client/jmeter/results/concierge_example_rate-limited_20261214T063047Z/
?? ski-client/jmeter/results/concierge_example_slow_20261214T062859Z/
?? ski-client/jmeter/results/concierge_interrupt_check_20261214T055326Z/
?? ski-client/jmeter/results/concierge_no_agent_check_20261214T055049Z/
?? ski-client/jmeter/results/concierge_short_wait_check_20261214T055239Z/
?? ski-client/jmeter/results/superseded/
old concierge-test work is in main
# build output
target/

# Python
__pycache__/
*.pyc

# macOS
.DS_Store

# real addresses and keys: never commit (copy the *.example files and fill them in)
ski-client/load-tests/nodes.env
*.pem

# JMeter tests: personal settings and generated data stay on the laptop
ski-client/jmeter/bench.env
ski-client/jmeter/data/
# the run results are committed, but not the raw per-request files (results.jtl: up to 1.5 GB, GitHub refuses files over 100 MB)
ski-client/jmeter/results/**/*.jtl

# backup settings and local restore results stay on the machine
ski-database/backup/backup.env
ski-database/backup/restore-results/
ski-database/backup/impact-results/
# raw JMeter output of the local measurements is large: keep the summaries, checks and reports only
ski-database/backup/local-measurements/**/results.jtl*
ski-database/backup/local-measurements/**/report/
.idea/
ski-client/jmeter:
README.md
assert_leaderboard.groovy
assert_stats.groovy
bench.env.example
check_run.py
concierge
data
jmeter.log
local
make_test_data.py
mixed.jmx
prepare_common_data.py
results
run_mixed.sh
run_steps.sh
summarize_jtl.py
summarize_steps.py
test_common_data.py
test_run_steps.py

ski-client/jmeter/concierge:
README.md
compare_concierge.py
concierge.jmx
concierge_reply.groovy
example
make_questions.py
run_concierge.sh
sample_status.py
summarize_concierge.py
test_reply.groovy
test_summarize_concierge.py

ski-client/jmeter/data:
aws

ski-client/jmeter/results:
a3_baseline_20261215T175538Z
a3_baseline_20261215T180430Z
a3_baseline_20261215T181339Z
a3_steps_20261215T182329Z
a3_stress_250_20261215T194550Z
archive
concierge_answer_path_selfcheck_20261214T055412Z
concierge_end_check2_20261214T062644Z
concierge_example_healthy_20261214T062721Z
concierge_example_rate-limited_20261214T063047Z
concierge_example_slow_20261214T062859Z
concierge_interrupt_check_20261214T055326Z
concierge_no_agent_check_20261214T055049Z
concierge_short_wait_check_20261214T055239Z
first_20261215T174003Z
new_baseline_ttl30_20261215T212008Z
superseded
113M	ski-client/jmeter/results
/dev/disk3s5   460Gi   398Gi   8.3Gi    98%    3.5M   87M    4%   /System/Volumes/Data
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the server-agent contract</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && cat HANDSHAKE_AGENT.md
```

Result:

```text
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
      "serverId": "[REDACTED: EC2 private hostname]-a1b2c3"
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
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the server&#x27;s Concierge code</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-server/src/main/java && cat ConciergeSocket.java util/ConciergeService.java util/JobStore.java
```

Result:

*[The app saved this 34.6KB output to a file and showed Claude a 2 KB preview. The full output is reproduced here.]*

```text
import com.google.gson.Gson;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.google.gson.JsonSyntaxException;
import util.ConciergeService;
import util.ConciergeService.Outcome;
import util.ConciergeService.Req;
import util.JobWaiter;

import javax.websocket.EndpointConfig;
import javax.websocket.HandshakeResponse;
import javax.websocket.OnClose;
import javax.websocket.OnError;
import javax.websocket.OnMessage;
import javax.websocket.OnOpen;
import javax.websocket.Session;
import javax.websocket.server.HandshakeRequest;
import javax.websocket.server.ServerEndpoint;
import javax.websocket.server.ServerEndpointConfig;
import java.nio.ByteBuffer;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

/**
 * The WebSocket front door of the SkiTrak Concierge: ws://host/ski-servlet/concierge-ws
 *
 * The user talks to the server over one WebSocket; from the server on, everything is the same asynchronous path as for the
 * HTTP endpoint (ConciergeService.submit: job row, queue concierge.jobs, the agent, the model; the answer comes back
 * through the JobWaiter, by notification or by polling the job table). Nothing here blocks a thread while the agent works.
 *
 * Messages are JSON text. The client sends one per question:
 *   {"requestId":"q1","skierID":7,"question":"How did I do today?"}      or  {"requestId":"q2","kind":"recap","skierID":7}
 * The first question of a conversation has no conversationId: the server starts one and returns it (in "queued" and in the
 * answer). The client sends it back with its next question ({"conversationId":"...","skierID":7,"question":"And yesterday?"}) so the
 * agent sees the earlier turns. An id the skier does not own is refused (400). A recap has no conversation.
 * The server answers on the same connection, each message carrying that requestId, so questions can overlap
 * (at most CONCIERGE_WS_MAX_INFLIGHT per connection):
 *   {"event":"connected","maxInFlight":5}                                   once, when the connection opens
 *   {"requestId":"q1","event":"queued","jobId":"...","conversationId":"..."}                       the question was accepted
 *   {"requestId":"q1","event":"answer","code":200,"answer":"...","degraded":false,...}   the answer (the job row)
 *   {"requestId":"q1","event":"timeout","code":504,"jobId":"...","error":"..."}          not finished in time; the job goes on,
 *                                                                           read it later with GET /concierge/{jobId}
 *   {"requestId":"q1","event":"error","code":400|429|503,"message":"...","retryAfterSec":2}   refused
 * If the connection closes while a question is open, its answer is not lost: the job row has it (GET /concierge/{jobId}).
 */
@ServerEndpoint(value = "/concierge-ws", configurator = ConciergeSocket.Config.class)
public class ConciergeSocket {
    private static final Gson gson = new Gson();
    private static final Map<String, State> states = new ConcurrentHashMap<>();
    private static final AtomicLong generated = new AtomicLong();
    private static final int MAX_MESSAGE_BYTES = 8_192;
    private static final int MAX_OUTBOX = 200;
    private static volatile ScheduledExecutorService pinger;

    /** Remembers the client address (the load balancer's X-Forwarded-For) for the rate limiter.
     *  Safe with concurrent handshakes: Tomcat passes every handshake its own copy of the endpoint config
     *  (WsPerSessionServerEndpointConfig), so the user properties written here belong to that one connection. */
    public static class Config extends ServerEndpointConfig.Configurator {
        @Override
        public void modifyHandshake(ServerEndpointConfig sec, HandshakeRequest request, HandshakeResponse response) {
            String client = null;
            for (Map.Entry<String, List<String>> h : request.getHeaders().entrySet()) {
                if ("x-forwarded-for".equalsIgnoreCase(h.getKey()) && !h.getValue().isEmpty()) {
                    // the LAST entry is the one the load balancer appended; the first can be anything the caller sent
                    client = util.ClientAddress.of(h.getValue(), null);
                }
            }
            sec.getUserProperties().put("client", client == null || "unknown".equals(client) ? "ws-direct" : client);
        }
    }

    /** One connection: its open questions, and an outbox so that answers are sent one at a time without blocking. */
    private static class State {
        final Session session;
        final String client;
        final String base; // the application's context path, for the "read it later" hint
        final Map<String, String> inflight = new ConcurrentHashMap<>(); // requestId -> jobId
        private final Deque<String> outbox = new ArrayDeque<>();
        private boolean sending;

        State(Session session, String client) {
            this.session = session;
            this.client = client;
            String path = session.getRequestURI().getPath(); // /ski-servlet/concierge-ws
            this.base = path.substring(0, Math.max(0, path.lastIndexOf('/')));
        }

        void send(JsonObject message) {
            synchronized (this) {
                if (!session.isOpen()) {
                    return;
                }
                if (outbox.size() >= MAX_OUTBOX) { // a client that does not read: do not keep growing
                    try {
                        session.close();
                    } catch (Exception ignored) {
                        // closing anyway
                    }
                    return;
                }
                outbox.add(gson.toJson(message));
            }
            pump();
        }

        private void pump() {
            String next;
            synchronized (this) {
                if (sending || outbox.isEmpty() || !session.isOpen()) {
                    return;
                }
                next = outbox.poll();
                sending = true;
            }
            try {
                session.getAsyncRemote().sendText(next, result -> {
                    synchronized (State.this) {
                        sending = false;
                    }
                    pump();
                });
            } catch (RuntimeException e) {
                synchronized (this) {
                    sending = false;
                }
            }
        }
    }

    /** Answers one question: sends the job (or the timeout) to the client with its requestId. */
    private static class SocketSink implements JobWaiter.Sink {
        private final State state;
        private final String requestId;
        private final String conversationId;

        SocketSink(State state, String requestId, String conversationId) {
            this.state = state;
            this.requestId = requestId;
            this.conversationId = conversationId;
        }

        @Override
        public void deliver(int status, String json) {
            state.inflight.remove(requestId);
            JsonObject o;
            try {
                o = JsonParser.parseString(json).getAsJsonObject();
            } catch (RuntimeException e) {
                o = new JsonObject();
                o.addProperty("message", json);
            }
            o.addProperty("requestId", requestId);
            if (conversationId != null && !o.has("conversationId")) { // the agent's message may not carry it: the client needs it
                o.addProperty("conversationId", conversationId);
            }
            o.addProperty("event", status == 200 ? "answer" : status == 504 ? "timeout" : "failed");
            o.addProperty("code", status);
            state.send(o);
        }

        @Override
        public String pollUrl(String jobId) {
            return "GET " + state.base + "/concierge/" + jobId;
        }
    }

    @OnOpen
    public void onOpen(Session session) {
        String client = (String) session.getUserProperties().getOrDefault("client", "ws-direct");
        State st = new State(session, client);
        states.put(session.getId(), st);
        ConciergeService svc = ConciergeService.get();
        JsonObject hello = new JsonObject();
        hello.addProperty("event", "connected");
        hello.addProperty("maxInFlight", svc == null ? 0 : svc.wsMaxInFlight());
        st.send(hello);
        startPinger(svc);
    }

    @OnMessage(maxMessageSize = MAX_MESSAGE_BYTES)
    public void onMessage(Session session, String text) {
        State st = states.get(session.getId());
        if (st == null) {
            return;
        }
        Req req;
        try {
            req = gson.fromJson(text, Req.class);
        } catch (JsonSyntaxException e) {
            st.send(error(null, 400, "invalid JSON", 0));
            return;
        }
        if (req == null) {
            st.send(error(null, 400, "missing message", 0));
            return;
        }
        String rid = req.requestId == null || req.requestId.trim().isEmpty() ? "r" + generated.incrementAndGet() : req.requestId.trim();
        if (rid.length() > 64) {
            st.send(error(null, 400, "requestId is at most 64 characters", 0));
            return;
        }
        ConciergeService svc = ConciergeService.get();
        if (svc == null || !svc.ready()) {
            st.send(error(rid, 503, "concierge not configured", 0));
            return;
        }
        if (st.inflight.containsKey(rid)) {
            st.send(error(rid, 400, "requestId is already in flight on this connection", 0));
            return;
        }
        if (st.inflight.size() >= svc.wsMaxInFlight()) {
            st.send(error(rid, 429, "too many questions in flight on this connection (at most " + svc.wsMaxInFlight() + ")", 1));
            return;
        }
        Outcome o = svc.submit(st.client, req, true);
        if (!o.ok()) {
            st.send(error(rid, o.code, o.message, o.retryAfterSec));
            return;
        }
        st.inflight.put(rid, o.jobId);
        JsonObject queued = new JsonObject();
        queued.addProperty("requestId", rid);
        queued.addProperty("event", "queued");
        queued.addProperty("jobId", o.jobId);
        if (o.conversationId != null) {
            queued.addProperty("conversationId", o.conversationId);
        }
        st.send(queued);
        // the answer may be ready already (the waiter then delivers it at once, after the "queued" message above)
        svc.waiter().register(o.jobId, new SocketSink(st, rid, o.conversationId));
    }

    @OnClose
    public void onClose(Session session) {
        State st = states.remove(session.getId());
        ConciergeService svc = ConciergeService.get();
        if (st != null && svc != null && svc.ready()) {
            for (String jobId : st.inflight.values()) {
                svc.waiter().cancel(jobId); // nobody to answer; the job and its row go on
            }
        }
    }

    @OnError
    public void onError(Session session, Throwable t) {
        // onClose follows for a broken connection and cleans up
    }

    private static JsonObject error(String requestId, int code, String message, int retryAfterSec) {
        JsonObject o = new JsonObject();
        if (requestId != null) {
            o.addProperty("requestId", requestId);
        }
        o.addProperty("event", "error");
        o.addProperty("code", code);
        o.addProperty("message", message);
        if (retryAfterSec > 0) {
            o.addProperty("retryAfterSec", retryAfterSec);
        }
        return o;
    }

    /** The load balancer closes a connection that is silent for its idle timeout: ping every connection now and then. */
    private static synchronized void startPinger(ConciergeService svc) {
        if (pinger != null || svc == null || svc.wsPingSec() <= 0) {
            return;
        }
        pinger = Executors.newSingleThreadScheduledExecutor(r -> {
            Thread t = new Thread(r, "concierge-ws-ping");
            t.setDaemon(true);
            return t;
        });
        pinger.scheduleAtFixedRate(() -> {
            for (State st : states.values()) {
                try {
                    st.session.getAsyncRemote().sendPing(ByteBuffer.allocate(0));
                } catch (Exception ignored) {
                    // a dead connection is cleaned up by onClose
                }
            }
        }, svc.wsPingSec(), svc.wsPingSec(), TimeUnit.SECONDS);
    }
}
package util;

import com.google.gson.Gson;
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.MessageProperties;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.SQLException;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeoutException;

/**
 * The concierge of THIS server, shared by its two front doors: the HTTP endpoint (ConciergeServlet) and the WebSocket
 * (ConciergeSocket). Whichever door a question comes in by, it is validated, limited, turned into a job row and a job
 * message the same way; the answer comes back through the one JobWaiter. The servers only accept jobs and deliver answers;
 * the protection of the model call is on the agent node.
 */
public class ConciergeService {
    public static final String QUEUE = "concierge.jobs";

    /** A question, as JSON from either front door. requestId is the WebSocket client's own label for it (echoed back). */
    public static class Req {
        public String requestId;
        public String kind;
        public Integer skierID;
        public String conversationId;   // optional: continue a conversation (an id the server returned earlier); absent = start a new one
        public Integer resortID;
        public Integer dayID;
        public String question;
    }

    /** The result of submit(): a job id, or an HTTP-style error code with a message. */
    public static class Outcome {
        public final int code;          // 0 = accepted
        public final String message;
        public final String jobId;
        public final String conversationId; // the conversation this question belongs to (null for a recap)
        public final int retryAfterSec; // for 429 and 503

        private Outcome(int code, String message, String jobId, String conversationId, int retryAfterSec) {
            this.code = code;
            this.message = message;
            this.jobId = jobId;
            this.conversationId = conversationId;
            this.retryAfterSec = retryAfterSec;
        }

        public boolean ok() {
            return code == 0;
        }

        static Outcome accepted(String jobId, String conversationId) {
            return new Outcome(0, null, jobId, conversationId, 0);
        }

        static Outcome error(int code, String message, int retryAfterSec) {
            return new Outcome(code, message, null, null, retryAfterSec);
        }
    }

    private static volatile ConciergeService instance;

    /** null until a servlet has started it (load-on-startup) */
    public static ConciergeService get() {
        return instance;
    }

    public static synchronized ConciergeService start() {
        if (instance == null) {
            instance = new ConciergeService();
        }
        return instance;
    }

    public static synchronized void stop() {
        if (instance != null) {
            instance.close();
            instance = null;
        }
    }

    private final Gson gson = new Gson();
    private ChannelPool channelPool;
    private JobStore store;
    private JobWaiter waiter;
    private RateLimiter limiter;
    private int queueMax;
    private boolean notifyOn;
    private String serverId;
    private ResultListener resultListener;
    private int wsMaxInFlight;
    private int wsPingSec;

    // the queue length is read at most every 250 ms, not for every request
    private volatile long depthReadAtMs;
    private volatile int depthCached;

    private ConciergeService() {
        String dbUrl = env("DB_URL", "");
        if (dbUrl.isEmpty()) {
            return; // no database: every question answers 503
        }
        queueMax = Integer.parseInt(env("CONCIERGE_QUEUE_MAX", "2000"));
        wsMaxInFlight = Integer.parseInt(env("CONCIERGE_WS_MAX_INFLIGHT", "5"));
        wsPingSec = Integer.parseInt(env("CONCIERGE_WS_PING_SEC", "55"));
        limiter = new RateLimiter(Double.parseDouble(env("CONCIERGE_RATE_PER_SEC", "50")),
                Integer.parseInt(env("CONCIERGE_RATE_BURST", "100")));
        store = new JobStore(dbUrl, env("DB_USER", "ski"), env("DB_PASSWORD", ""),
                Integer.parseInt(env("CONCIERGE_DB_POOL", "3")));
        try {
            store.ensureSchema();
        } catch (SQLException e) {
            // the database may come up later; the first question creates the table again
        }
        // an own channel pool: a flood of concierge jobs cannot take the channels of the swipe ingest
        channelPool = new ChannelPool(env("RABBITMQ_HOST", "localhost"), Integer.parseInt(env("RABBITMQ_PORT", "5672")),
                env("RABBITMQ_USER", "guest"), env("RABBITMQ_PASSWORD", "guest"),
                Integer.parseInt(env("CONCIERGE_CHANNELS", "10")));
        channelPool.setSetup(ch -> ch.queueDeclare(QUEUE, true, false, false, null)); // durable, plain queue
        try {
            channelPool.init();
        } catch (IOException | TimeoutException e) {
            // borrowChannel() reconnects on a later question
        }
        String notifyMode = env("CONCIERGE_NOTIFY", "off");
        boolean only = "only".equalsIgnoreCase(notifyMode); // the answer comes in the agent's message; the job table is never read
        notifyOn = only || "on".equalsIgnoreCase(notifyMode);
        // with notifications the poll is only a fallback, so it can be slow (fewer database queries)
        long pollMs = only ? 200 : notifyOn ? Long.parseLong(env("CONCIERGE_FALLBACK_POLL_MS", "1000"))
                : Long.parseLong(env("CONCIERGE_POLL_MS", "150"));
        waiter = new JobWaiter(store, Long.parseLong(env("CONCIERGE_WAIT_MS", "15000")), pollMs,
                Integer.parseInt(env("CONCIERGE_MAX_WAITING", "200")), !only);
        if (notifyOn) {
            serverId = hostName() + "-" + Integer.toHexString(new java.util.Random().nextInt(0xFFFFFF));
            resultListener = new ResultListener(env("RABBITMQ_HOST", "localhost"), Integer.parseInt(env("RABBITMQ_PORT", "5672")),
                    env("RABBITMQ_USER", "guest"), env("RABBITMQ_PASSWORD", "guest"), serverId, waiter::complete);
            resultListener.start();
        }
    }

    public boolean ready() {
        return store != null && channelPool != null && waiter != null;
    }

    public JobStore store() {
        return store;
    }

    public JobWaiter waiter() {
        return waiter;
    }

    public int wsMaxInFlight() {
        return wsMaxInFlight;
    }

    public int wsPingSec() {
        return wsPingSec;
    }

    private void close() {
        if (resultListener != null) {
            resultListener.close();
        }
        if (waiter != null) {
            waiter.close();
        }
        if (channelPool != null) {
            channelPool.close();
        }
        if (store != null) {
            store.close();
        }
    }

    /**
     * Accept a question: rate limit, validate, shed load, insert the job row (queued), publish the job message.
     * holdsConnection: the caller will wait for the answer on an open connection (counts against the waiting cap).
     */
    public Outcome submit(String client, Req r, boolean holdsConnection) {
        if (!ready()) {
            return Outcome.error(503, "concierge not configured", 0);
        }
        if (!limiter.tryAcquire(client)) {
            return Outcome.error(429, "rate limit exceeded", 1);
        }
        String invalid = validate(r);
        if (invalid != null) {
            return Outcome.error(400, invalid, 0);
        }
        // admission control: shed load before creating work
        if (holdsConnection && waiter.isFull()) {
            return Outcome.error(503, "too many requests are waiting", 2);
        }
        int depth = queueDepth();
        if (depth >= queueMax) {
            return Outcome.error(503, "the job queue is full (" + depth + ")", 2);
        }
        String jobId = UUID.randomUUID().toString();
        String kind = r.kind == null ? "ask" : r.kind;
        // a question belongs to a conversation: a recap does not. The id is a capability (an unguessable UUID that only the
        // skier's own client received), and it is accepted only for the skier that owns it.
        String conversationId = null;
        if (!"recap".equals(kind)) {
            if (r.conversationId == null) {
                conversationId = UUID.randomUUID().toString();
            } else {
                String id = normalizeConversationId(r.conversationId);
                try {
                    if (!store.conversationExists(id, r.skierID)) {
                        return Outcome.error(400, "unknown conversationId for this skier (leave it out to start a new conversation)", 0);
                    }
                } catch (SQLException e) {
                    return Outcome.error(503, "database unavailable", 2);
                }
                conversationId = id;
            }
        }
        try {
            store.insert(jobId, kind, conversationId, r.skierID, r.resortID, r.dayID, r.question);
        } catch (SQLException e) {
            try {
                store.ensureSchema(); // the table may not exist yet if the database was down at startup
            } catch (SQLException ignored) {
                // fall through to 503
            }
            return Outcome.error(503, "database unavailable", 2);
        }
        if (!publish(jobId, kind, conversationId, r)) {
            try {
                store.failIfOpen(jobId, "could not publish the job");
            } catch (SQLException ignored) {
                // the row stays queued and is never picked up; it is old data
            }
            return Outcome.error(503, "queue unavailable", 2);
        }
        return Outcome.accepted(jobId, conversationId);
    }

    /** GET /concierge/status */
    public Map<String, Object> status() {
        Map<String, Object> out = new LinkedHashMap<>();
        if (ready()) {
            out.put("queueDepth", queueDepth());
            out.put("waiter", waiter.stats());
        }
        out.put("notify", notifyOn ? (waiter.stats().get("dbPoll").equals(Boolean.FALSE) ? "only" : "on") : "off");
        if (resultListener != null) {
            Map<String, Object> l = new LinkedHashMap<>();
            l.put("serverId", serverId);
            l.put("received", resultListener.getReceived());
            l.put("reconnects", resultListener.getReconnects());
            out.put("resultListener", l);
        }
        return out;
    }

    private static String validate(Req r) {
        if (r == null) {
            return "missing body";
        }
        if (r.kind != null && !r.kind.equals("ask") && !r.kind.equals("recap")) {
            return "kind must be ask or recap";
        }
        if (r.skierID == null || r.skierID < 1 || r.skierID > 100_000) {
            return "skierID must be 1 to 100000";
        }
        if (r.conversationId != null && normalizeConversationId(r.conversationId) == null) {
            return "conversationId must be a UUID";
        }
        if (r.resortID != null && (r.resortID < 1 || r.resortID > 10)) {
            return "resortID must be 1 to 10";
        }
        if (r.dayID != null && (r.dayID < 1 || r.dayID > 366)) {
            return "dayID must be 1 to 366";
        }
        boolean recap = "recap".equals(r.kind);
        if (!recap && (r.question == null || r.question.trim().isEmpty() || r.question.length() > 500)) {
            return "question is required (at most 500 characters)";
        }
        if (r.question != null && r.question.length() > 500) {
            return "question is at most 500 characters";
        }
        return null;
    }

    /** The id in its canonical form (lower case UUID), or null if it is not a UUID. */
    public static String normalizeConversationId(String id) {
        if (id == null) {
            return null;
        }
        String t = id.trim();
        if (t.length() != 36) {
            return null;
        }
        try {
            return UUID.fromString(t).toString().equals(t.toLowerCase()) ? t.toLowerCase() : null;
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    private boolean publish(String jobId, String kind, String conversationId, Req r) {
        Map<String, Object> msg = new LinkedHashMap<>();
        msg.put("jobId", jobId);
        msg.put("kind", kind);
        msg.put("skierID", r.skierID);
        msg.put("conversationId", conversationId);
        msg.put("resortID", r.resortID);
        msg.put("dayID", r.dayID);
        msg.put("question", r.question);
        if (notifyOn) {
            msg.put("serverId", serverId); // the agent sends the answer to this server's result queue
        }
        Channel channel = null;
        try {
            channel = channelPool.borrowChannel();
            channel.basicPublish("", QUEUE, MessageProperties.PERSISTENT_TEXT_PLAIN,
                    gson.toJson(msg).getBytes(StandardCharsets.UTF_8));
            return true;
        } catch (IOException | TimeoutException | RuntimeException e) {
            return false;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        } finally {
            channelPool.returnChannel(channel);
        }
    }

    // messages waiting in concierge.jobs (cached for 250 ms); 0 if the broker cannot be asked
    private int queueDepth() {
        long now = System.currentTimeMillis();
        if (now - depthReadAtMs < 250) {
            return depthCached;
        }
        Channel channel = null;
        try {
            channel = channelPool.borrowChannel();
            AMQP.Queue.DeclareOk ok = channel.queueDeclarePassive(QUEUE);
            depthCached = ok.getMessageCount();
        } catch (IOException | TimeoutException | RuntimeException e) {
            depthCached = 0; // unknown: the publish decides
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            channelPool.returnChannel(channel);
        }
        depthReadAtMs = now;
        return depthCached;
    }

    private static String hostName() {
        try {
            return java.net.InetAddress.getLocalHost().getHostName();
        } catch (java.io.IOException e) {
            return "server";
        }
    }

    private static String env(String name, String fallback) {
        String v = System.getenv(name);
        return v == null || v.isEmpty() ? fallback : v;
    }
}
package util;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

import java.sql.Array;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * The concierge job table in PostgreSQL: the servlet inserts a job, the agent node completes it, any servlet node reads it.
 * The pool is small and separate from the read-only stats pool (StatsDao), so a flood of concierge requests cannot take
 * the connections of the stats endpoints.
 *
 * created_ms is taken from the DATABASE clock, so the agent (another node) measures the age of a job on the same clock.
 */
public class JobStore {
    private static final String COLUMNS = "job_id, kind, conversation_id, status, skier_id, answer, degraded, fallback_reason, error, "
            + "llm_calls, retries, tokens_in, tokens_out, cost_usd, created_ms, started_ms, finished_ms";

    private final HikariDataSource pool;

    public JobStore(String url, String user, String password, int poolSize) {
        HikariConfig config = new HikariConfig();
        config.setDriverClassName("org.postgresql.Driver");
        config.setJdbcUrl(url);
        config.setUsername(user);
        config.setPassword(password);
        config.setMaximumPoolSize(poolSize);
        config.setConnectionTimeout(2_000);
        config.setInitializationFailTimeout(-1); // the servlet starts even if the database is down
        this.pool = new HikariDataSource(config);
    }

    public void ensureSchema() throws SQLException {
        try (Connection c = pool.getConnection(); Statement s = c.createStatement()) {
            s.execute("CREATE TABLE IF NOT EXISTS concierge_job ("
                    + "job_id TEXT PRIMARY KEY, kind TEXT NOT NULL, skier_id INT NOT NULL, resort_id INT, day_id INT,"
                    + "question TEXT, status TEXT NOT NULL, answer TEXT, degraded BOOLEAN NOT NULL DEFAULT FALSE,"
                    + "fallback_reason TEXT, error TEXT, llm_calls INT NOT NULL DEFAULT 0, retries INT NOT NULL DEFAULT 0,"
                    + "tokens_in INT NOT NULL DEFAULT 0, tokens_out INT NOT NULL DEFAULT 0, cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,"
                    + "created_ms BIGINT NOT NULL, started_ms BIGINT, finished_ms BIGINT)");
            // tables made by an earlier version have no conversation_id (and still have an unused friend_id column: harmless)
            s.execute("ALTER TABLE concierge_job ADD COLUMN IF NOT EXISTS conversation_id TEXT");
            s.execute("CREATE INDEX IF NOT EXISTS concierge_job_conversation ON concierge_job (conversation_id, skier_id)");
            s.execute("CREATE INDEX IF NOT EXISTS concierge_job_created ON concierge_job (created_ms)");
        }
    }

    /** A new job, status queued. Run BEFORE the message is published, so the agent always finds the row. */
    public void insert(String jobId, String kind, String conversationId, int skierId, Integer resortId, Integer dayId, String question)
            throws SQLException {
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "INSERT INTO concierge_job (job_id, kind, conversation_id, skier_id, resort_id, day_id, question, status, created_ms) "
                             + "VALUES (?,?,?,?,?,?,?,'queued',(EXTRACT(EPOCH FROM clock_timestamp())*1000)::bigint)")) {
            ps.setString(1, jobId);
            ps.setString(2, kind);
            ps.setString(3, conversationId);
            ps.setInt(4, skierId);
            setNullableInt(ps, 5, resortId);
            setNullableInt(ps, 6, dayId);
            ps.setString(7, question);
            ps.executeUpdate();
        }
    }

    /** Is there a conversation with this id that belongs to this skier? (it exists once its first job does) */
    public boolean conversationExists(String conversationId, int skierId) throws SQLException {
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT 1 FROM concierge_job WHERE conversation_id = ? AND skier_id = ? LIMIT 1")) {
            ps.setString(1, conversationId);
            ps.setInt(2, skierId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }

    /** One job, or null if there is none with that id. */
    public Map<String, Object> get(String jobId) throws SQLException {
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement("SELECT " + COLUMNS + " FROM concierge_job WHERE job_id = ?")) {
            ps.setString(1, jobId);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? row(rs) : null;
            }
        }
    }

    /** Of these jobs, the ones that are finished (done or failed), by job id: ONE query for all the waiting requests. */
    public Map<String, Map<String, Object>> findFinished(Collection<String> jobIds) throws SQLException {
        Map<String, Map<String, Object>> out = new HashMap<>();
        if (jobIds.isEmpty()) {
            return out;
        }
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement("SELECT " + COLUMNS
                     + " FROM concierge_job WHERE job_id = ANY (?) AND status IN ('done','failed')")) {
            Array ids = c.createArrayOf("text", jobIds.toArray());
            ps.setArray(1, ids);
            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    Map<String, Object> row = row(rs);
                    out.put((String) row.get("jobId"), row);
                }
            }
        }
        return out;
    }

    /** Mark a job failed unless the agent already finished it (used when the message could not be published). */
    public void failIfOpen(String jobId, String error) throws SQLException {
        try (Connection c = pool.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "UPDATE concierge_job SET status='failed', error=?, finished_ms=(EXTRACT(EPOCH FROM clock_timestamp())*1000)::bigint "
                             + "WHERE job_id=? AND status IN ('queued','running')")) {
            ps.setString(1, error);
            ps.setString(2, jobId);
            ps.executeUpdate();
        }
    }

    public void close() {
        pool.close();
    }

    private static void setNullableInt(PreparedStatement ps, int index, Integer value) throws SQLException {
        if (value == null) {
            ps.setNull(index, Types.INTEGER);
        } else {
            ps.setInt(index, value);
        }
    }

    private static Map<String, Object> row(ResultSet rs) throws SQLException {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("jobId", rs.getString("job_id"));
        m.put("kind", rs.getString("kind"));
        m.put("conversationId", rs.getString("conversation_id"));
        m.put("status", rs.getString("status"));
        m.put("skierID", rs.getInt("skier_id"));
        m.put("answer", rs.getString("answer"));
        m.put("degraded", rs.getBoolean("degraded"));
        m.put("fallbackReason", rs.getString("fallback_reason"));
        m.put("error", rs.getString("error"));
        m.put("llmCalls", rs.getInt("llm_calls"));
        m.put("retries", rs.getInt("retries"));
        m.put("tokensIn", rs.getInt("tokens_in"));
        m.put("tokensOut", rs.getInt("tokens_out"));
        m.put("costUsd", rs.getDouble("cost_usd"));
        long created = rs.getLong("created_ms");
        long finished = rs.getLong("finished_ms");
        m.put("latencyMs", rs.wasNull() ? null : finished - created); // time from creation to the answer, on the database clock
        return m;
    }
}
```

</details>

<details><summary>Tool call: Read — &lt;Claude Code project folder&gt;/&lt;session id&gt;/tool-results/&lt;local id&gt;.txt</summary>

Result:

```text
1	import com.google.gson.Gson;
2	import com.google.gson.JsonObject;
3	import com.google.gson.JsonParser;
4	import com.google.gson.JsonSyntaxException;
5	import util.ConciergeService;
6	import util.ConciergeService.Outcome;
7	import util.ConciergeService.Req;
8	import util.JobWaiter;
9	
10	import javax.websocket.EndpointConfig;
11	import javax.websocket.HandshakeResponse;
12	import javax.websocket.OnClose;
13	import javax.websocket.OnError;
14	import javax.websocket.OnMessage;
15	import javax.websocket.OnOpen;
16	import javax.websocket.Session;
17	import javax.websocket.server.HandshakeRequest;
18	import javax.websocket.server.ServerEndpoint;
19	import javax.websocket.server.ServerEndpointConfig;
20	import java.nio.ByteBuffer;
21	import java.util.ArrayDeque;
22	import java.util.Deque;
23	import java.util.List;
24	import java.util.Map;
25	import java.util.concurrent.ConcurrentHashMap;
26	import java.util.concurrent.Executors;
27	import java.util.concurrent.ScheduledExecutorService;
28	import java.util.concurrent.TimeUnit;
29	import java.util.concurrent.atomic.AtomicLong;
30	
31	/**
32	 * The WebSocket front door of the SkiTrak Concierge: ws://host/ski-servlet/concierge-ws
33	 *
34	 * The user talks to the server over one WebSocket; from the server on, everything is the same asynchronous path as for the
35	 * HTTP endpoint (ConciergeService.submit: job row, queue concierge.jobs, the agent, the model; the answer comes back
36	 * through the JobWaiter, by notification or by polling the job table). Nothing here blocks a thread while the agent works.
37	 *
38	 * Messages are JSON text. The client sends one per question:
39	 *   {"requestId":"q1","skierID":7,"question":"How did I do today?"}      or  {"requestId":"q2","kind":"recap","skierID":7}
40	 * The first question of a conversation has no conversationId: the server starts one and returns it (in "queued" and in the
41	 * answer). The client sends it back with its next question ({"conversationId":"...","skierID":7,"question":"And yesterday?"}) so the
42	 * agent sees the earlier turns. An id the skier does not own is refused (400). A recap has no conversation.
43	 * The server answers on the same connection, each message carrying that requestId, so questions can overlap
44	 * (at most CONCIERGE_WS_MAX_INFLIGHT per connection):
45	 *   {"event":"connected","maxInFlight":5}                                   once, when the connection opens
46	 *   {"requestId":"q1","event":"queued","jobId":"...","conversationId":"..."}                       the question was accepted
47	 *   {"requestId":"q1","event":"answer","code":200,"answer":"...","degraded":false,...}   the answer (the job row)
48	 *   {"requestId":"q1","event":"timeout","code":504,"jobId":"...","error":"..."}          not finished in time; the job goes on,
49	 *                                                                           read it later with GET /concierge/{jobId}
50	 *   {"requestId":"q1","event":"error","code":400|429|503,"message":"...","retryAfterSec":2}   refused
51	 * If the connection closes while a question is open, its answer is not lost: the job row has it (GET /concierge/{jobId}).
52	 */
53	@ServerEndpoint(value = "/concierge-ws", configurator = ConciergeSocket.Config.class)
54	public class ConciergeSocket {
55	    private static final Gson gson = new Gson();
56	    private static final Map<String, State> states = new ConcurrentHashMap<>();
57	    private static final AtomicLong generated = new AtomicLong();
58	    private static final int MAX_MESSAGE_BYTES = 8_192;
59	    private static final int MAX_OUTBOX = 200;
60	    private static volatile ScheduledExecutorService pinger;
61	
62	    /** Remembers the client address (the load balancer's X-Forwarded-For) for the rate limiter.
63	     *  Safe with concurrent handshakes: Tomcat passes every handshake its own copy of the endpoint config
64	     *  (WsPerSessionServerEndpointConfig), so the user properties written here belong to that one connection. */
65	    public static class Config extends ServerEndpointConfig.Configurator {
66	        @Override
67	        public void modifyHandshake(ServerEndpointConfig sec, HandshakeRequest request, HandshakeResponse response) {
68	            String client = null;
69	            for (Map.Entry<String, List<String>> h : request.getHeaders().entrySet()) {
70	                if ("x-forwarded-for".equalsIgnoreCase(h.getKey()) && !h.getValue().isEmpty()) {
71	                    // the LAST entry is the one the load balancer appended; the first can be anything the caller sent
72	                    client = util.ClientAddress.of(h.getValue(), null);
73	                }
74	            }
75	            sec.getUserProperties().put("client", client == null || "unknown".equals(client) ? "ws-direct" : client);
76	        }
77	    }
78	
79	    /** One connection: its open questions, and an outbox so that answers are sent one at a time without blocking. */
80	    private static class State {
81	        final Session session;
82	        final String client;
83	        final String base; // the application's context path, for the "read it later" hint
84	        final Map<String, String> inflight = new ConcurrentHashMap<>(); // requestId -> jobId
85	        private final Deque<String> outbox = new ArrayDeque<>();
86	        private boolean sending;
87	
88	        State(Session session, String client) {
89	            this.session = session;
90	            this.client = client;
91	            String path = session.getRequestURI().getPath(); // /ski-servlet/concierge-ws
92	            this.base = path.substring(0, Math.max(0, path.lastIndexOf('/')));
93	        }
94	
95	        void send(JsonObject message) {
96	            synchronized (this) {
97	                if (!session.isOpen()) {
98	                    return;
99	                }
100	                if (outbox.size() >= MAX_OUTBOX) { // a client that does not read: do not keep growing
101	                    try {
102	                        session.close();
103	                    } catch (Exception ignored) {
104	                        // closing anyway
105	                    }
106	                    return;
107	                }
108	                outbox.add(gson.toJson(message));
109	            }
110	            pump();
111	        }
112	
113	        private void pump() {
114	            String next;
115	            synchronized (this) {
116	                if (sending || outbox.isEmpty() || !session.isOpen()) {
117	                    return;
118	                }
119	                next = outbox.poll();
120	                sending = true;
121	            }
122	            try {
123	                session.getAsyncRemote().sendText(next, result -> {
124	                    synchronized (State.this) {
125	                        sending = false;
126	                    }
127	                    pump();
128	                });
129	            } catch (RuntimeException e) {
130	                synchronized (this) {
131	                    sending = false;
132	                }
133	            }
134	        }
135	    }
136	
137	    /** Answers one question: sends the job (or the timeout) to the client with its requestId. */
138	    private static class SocketSink implements JobWaiter.Sink {
139	        private final State state;
140	        private final String requestId;
141	        private final String conversationId;
142	
143	        SocketSink(State state, String requestId, String conversationId) {
144	            this.state = state;
145	            this.requestId = requestId;
146	            this.conversationId = conversationId;
147	        }
148	
149	        @Override
150	        public void deliver(int status, String json) {
151	            state.inflight.remove(requestId);
152	            JsonObject o;
153	            try {
154	                o = JsonParser.parseString(json).getAsJsonObject();
155	            } catch (RuntimeException e) {
156	                o = new JsonObject();
157	                o.addProperty("message", json);
158	            }
159	            o.addProperty("requestId", requestId);
160	            if (conversationId != null && !o.has("conversationId")) { // the agent's message may not carry it: the client needs it
161	                o.addProperty("conversationId", conversationId);
162	            }
163	            o.addProperty("event", status == 200 ? "answer" : status == 504 ? "timeout" : "failed");
164	            o.addProperty("code", status);
165	            state.send(o);
166	        }
167	
168	        @Override
169	        public String pollUrl(String jobId) {
170	            return "GET " + state.base + "/concierge/" + jobId;
171	        }
172	    }
173	
174	    @OnOpen
175	    public void onOpen(Session session) {
176	        String client = (String) session.getUserProperties().getOrDefault("client", "ws-direct");
177	        State st = new State(session, client);
178	        states.put(session.getId(), st);
179	        ConciergeService svc = ConciergeService.get();
180	        JsonObject hello = new JsonObject();
181	        hello.addProperty("event", "connected");
182	        hello.addProperty("maxInFlight", svc == null ? 0 : svc.wsMaxInFlight());
183	        st.send(hello);
184	        startPinger(svc);
185	    }
186	
187	    @OnMessage(maxMessageSize = MAX_MESSAGE_BYTES)
188	    public void onMessage(Session session, String text) {
189	        State st = states.get(session.getId());
190	        if (st == null) {
191	            return;
192	        }
193	        Req req;
194	        try {
195	            req = gson.fromJson(text, Req.class);
196	        } catch (JsonSyntaxException e) {
197	            st.send(error(null, 400, "invalid JSON", 0));
198	            return;
199	        }
200	        if (req == null) {
201	            st.send(error(null, 400, "missing message", 0));
202	            return;
203	        }
204	        String rid = req.requestId == null || req.requestId.trim().isEmpty() ? "r" + generated.incrementAndGet() : req.requestId.trim();
205	        if (rid.length() > 64) {
206	            st.send(error(null, 400, "requestId is at most 64 characters", 0));
207	            return;
208	        }
209	        ConciergeService svc = ConciergeService.get();
210	        if (svc == null || !svc.ready()) {
211	            st.send(error(rid, 503, "concierge not configured", 0));
212	            return;
213	        }
214	        if (st.inflight.containsKey(rid)) {
215	            st.send(error(rid, 400, "requestId is already in flight on this connection", 0));
216	            return;
217	        }
218	        if (st.inflight.size() >= svc.wsMaxInFlight()) {
219	            st.send(error(rid, 429, "too many questions in flight on this connection (at most " + svc.wsMaxInFlight() + ")", 1));
220	            return;
221	        }
222	        Outcome o = svc.submit(st.client, req, true);
223	        if (!o.ok()) {
224	            st.send(error(rid, o.code, o.message, o.retryAfterSec));
225	            return;
226	        }
227	        st.inflight.put(rid, o.jobId);
228	        JsonObject queued = new JsonObject();
229	        queued.addProperty("requestId", rid);
230	        queued.addProperty("event", "queued");
231	        queued.addProperty("jobId", o.jobId);
232	        if (o.conversationId != null) {
233	            queued.addProperty("conversationId", o.conversationId);
234	        }
235	        st.send(queued);
236	        // the answer may be ready already (the waiter then delivers it at once, after the "queued" message above)
237	        svc.waiter().register(o.jobId, new SocketSink(st, rid, o.conversationId));
238	    }
239	
240	    @OnClose
241	    public void onClose(Session session) {
242	        State st = states.remove(session.getId());
243	        ConciergeService svc = ConciergeService.get();
244	        if (st != null && svc != null && svc.ready()) {
245	            for (String jobId : st.inflight.values()) {
246	                svc.waiter().cancel(jobId); // nobody to answer; the job and its row go on
247	            }
248	        }
249	    }
250	
251	    @OnError
252	    public void onError(Session session, Throwable t) {
253	        // onClose follows for a broken connection and cleans up
254	    }
255	
256	    private static JsonObject error(String requestId, int code, String message, int retryAfterSec) {
257	        JsonObject o = new JsonObject();
258	        if (requestId != null) {
259	            o.addProperty("requestId", requestId);
260	        }
261	        o.addProperty("event", "error");
262	        o.addProperty("code", code);
263	        o.addProperty("message", message);
264	        if (retryAfterSec > 0) {
265	            o.addProperty("retryAfterSec", retryAfterSec);
266	        }
267	        return o;
268	    }
269	
270	    /** The load balancer closes a connection that is silent for its idle timeout: ping every connection now and then. */
271	    private static synchronized void startPinger(ConciergeService svc) {
272	        if (pinger != null || svc == null || svc.wsPingSec() <= 0) {
273	            return;
274	        }
275	        pinger = Executors.newSingleThreadScheduledExecutor(r -> {
276	            Thread t = new Thread(r, "concierge-ws-ping");
277	            t.setDaemon(true);
278	            return t;
279	        });
280	        pinger.scheduleAtFixedRate(() -> {
281	            for (State st : states.values()) {
282	                try {
283	                    st.session.getAsyncRemote().sendPing(ByteBuffer.allocate(0));
284	                } catch (Exception ignored) {
285	                    // a dead connection is cleaned up by onClose
286	                }
287	            }
288	        }, svc.wsPingSec(), svc.wsPingSec(), TimeUnit.SECONDS);
289	    }
290	}
291	package util;
292	
293	import com.google.gson.Gson;
294	import com.rabbitmq.client.AMQP;
295	import com.rabbitmq.client.Channel;
296	import com.rabbitmq.client.MessageProperties;
297	
298	import java.io.IOException;
299	import java.nio.charset.StandardCharsets;
300	import java.sql.SQLException;
301	import java.util.LinkedHashMap;
302	import java.util.Map;
303	import java.util.UUID;
304	import java.util.concurrent.TimeoutException;
305	
306	/**
307	 * The concierge of THIS server, shared by its two front doors: the HTTP endpoint (ConciergeServlet) and the WebSocket
308	 * (ConciergeSocket). Whichever door a question comes in by, it is validated, limited, turned into a job row and a job
309	 * message the same way; the answer comes back through the one JobWaiter. The servers only accept jobs and deliver answers;
310	 * the protection of the model call is on the agent node.
311	 */
312	public class ConciergeService {
313	    public static final String QUEUE = "concierge.jobs";
314	
315	    /** A question, as JSON from either front door. requestId is the WebSocket client's own label for it (echoed back). */
316	    public static class Req {
317	        public String requestId;
318	        public String kind;
319	        public Integer skierID;
320	        public String conversationId;   // optional: continue a conversation (an id the server returned earlier); absent = start a new one
321	        public Integer resortID;
322	        public Integer dayID;
323	        public String question;
324	    }
325	
326	    /** The result of submit(): a job id, or an HTTP-style error code with a message. */
327	    public static class Outcome {
328	        public final int code;          // 0 = accepted
329	        public final String message;
330	        public final String jobId;
331	        public final String conversationId; // the conversation this question belongs to (null for a recap)
332	        public final int retryAfterSec; // for 429 and 503
333	
334	        private Outcome(int code, String message, String jobId, String conversationId, int retryAfterSec) {
335	            this.code = code;
336	            this.message = message;
337	            this.jobId = jobId;
338	            this.conversationId = conversationId;
339	            this.retryAfterSec = retryAfterSec;
340	        }
341	
342	        public boolean ok() {
343	            return code == 0;
344	        }
345	
346	        static Outcome accepted(String jobId, String conversationId) {
347	            return new Outcome(0, null, jobId, conversationId, 0);
348	        }
349	
350	        static Outcome error(int code, String message, int retryAfterSec) {
351	            return new Outcome(code, message, null, null, retryAfterSec);
352	        }
353	    }
354	
355	    private static volatile ConciergeService instance;
356	
357	    /** null until a servlet has started it (load-on-startup) */
358	    public static ConciergeService get() {
359	        return instance;
360	    }
361	
362	    public static synchronized ConciergeService start() {
363	        if (instance == null) {
364	            instance = new ConciergeService();
365	        }
366	        return instance;
367	    }
368	
369	    public static synchronized void stop() {
370	        if (instance != null) {
371	            instance.close();
372	            instance = null;
373	        }
374	    }
375	
376	    private final Gson gson = new Gson();
377	    private ChannelPool channelPool;
378	    private JobStore store;
379	    private JobWaiter waiter;
380	    private RateLimiter limiter;
381	    private int queueMax;
382	    private boolean notifyOn;
383	    private String serverId;
384	    private ResultListener resultListener;
385	    private int wsMaxInFlight;
386	    private int wsPingSec;
387	
388	    // the queue length is read at most every 250 ms, not for every request
389	    private volatile long depthReadAtMs;
390	    private volatile int depthCached;
391	
392	    private ConciergeService() {
393	        String dbUrl = env("DB_URL", "");
394	        if (dbUrl.isEmpty()) {
395	            return; // no database: every question answers 503
396	        }
397	        queueMax = Integer.parseInt(env("CONCIERGE_QUEUE_MAX", "2000"));
398	        wsMaxInFlight = Integer.parseInt(env("CONCIERGE_WS_MAX_INFLIGHT", "5"));
399	        wsPingSec = Integer.parseInt(env("CONCIERGE_WS_PING_SEC", "55"));
400	        limiter = new RateLimiter(Double.parseDouble(env("CONCIERGE_RATE_PER_SEC", "50")),
401	                Integer.parseInt(env("CONCIERGE_RATE_BURST", "100")));
402	        store = new JobStore(dbUrl, env("DB_USER", "ski"), env("DB_PASSWORD", ""),
403	                Integer.parseInt(env("CONCIERGE_DB_POOL", "3")));
404	        try {
405	            store.ensureSchema();
406	        } catch (SQLException e) {
407	            // the database may come up later; the first question creates the table again
408	        }
409	        // an own channel pool: a flood of concierge jobs cannot take the channels of the swipe ingest
410	        channelPool = new ChannelPool(env("RABBITMQ_HOST", "localhost"), Integer.parseInt(env("RABBITMQ_PORT", "5672")),
411	                env("RABBITMQ_USER", "guest"), env("RABBITMQ_PASSWORD", "guest"),
412	                Integer.parseInt(env("CONCIERGE_CHANNELS", "10")));
413	        channelPool.setSetup(ch -> ch.queueDeclare(QUEUE, true, false, false, null)); // durable, plain queue
414	        try {
415	            channelPool.init();
416	        } catch (IOException | TimeoutException e) {
417	            // borrowChannel() reconnects on a later question
418	        }
419	        String notifyMode = env("CONCIERGE_NOTIFY", "off");
420	        boolean only = "only".equalsIgnoreCase(notifyMode); // the answer comes in the agent's message; the job table is never read
421	        notifyOn = only || "on".equalsIgnoreCase(notifyMode);
422	        // with notifications the poll is only a fallback, so it can be slow (fewer database queries)
423	        long pollMs = only ? 200 : notifyOn ? Long.parseLong(env("CONCIERGE_FALLBACK_POLL_MS", "1000"))
424	                : Long.parseLong(env("CONCIERGE_POLL_MS", "150"));
425	        waiter = new JobWaiter(store, Long.parseLong(env("CONCIERGE_WAIT_MS", "15000")), pollMs,
426	                Integer.parseInt(env("CONCIERGE_MAX_WAITING", "200")), !only);
427	        if (notifyOn) {
428	            serverId = hostName() + "-" + Integer.toHexString(new java.util.Random().nextInt(0xFFFFFF));
429	            resultListener = new ResultListener(env("RABBITMQ_HOST", "localhost"), Integer.parseInt(env("RABBITMQ_PORT", "5672")),
430	                    env("RABBITMQ_USER", "guest"), env("RABBITMQ_PASSWORD", "guest"), serverId, waiter::complete);
431	            resultListener.start();
432	        }
433	    }
434	
435	    public boolean ready() {
436	        return store != null && channelPool != null && waiter != null;
437	    }
438	
439	    public JobStore store() {
440	        return store;
441	    }
442	
443	    public JobWaiter waiter() {
444	        return waiter;
445	    }
446	
447	    public int wsMaxInFlight() {
448	        return wsMaxInFlight;
449	    }
450	
451	    public int wsPingSec() {
452	        return wsPingSec;
453	    }
454	
455	    private void close() {
456	        if (resultListener != null) {
457	            resultListener.close();
458	        }
459	        if (waiter != null) {
460	            waiter.close();
461	        }
462	        if (channelPool != null) {
463	            channelPool.close();
464	        }
465	        if (store != null) {
466	            store.close();
467	        }
468	    }
469	
470	    /**
471	     * Accept a question: rate limit, validate, shed load, insert the job row (queued), publish the job message.
472	     * holdsConnection: the caller will wait for the answer on an open connection (counts against the waiting cap).
473	     */
474	    public Outcome submit(String client, Req r, boolean holdsConnection) {
475	        if (!ready()) {
476	            return Outcome.error(503, "concierge not configured", 0);
477	        }
478	        if (!limiter.tryAcquire(client)) {
479	            return Outcome.error(429, "rate limit exceeded", 1);
480	        }
481	        String invalid = validate(r);
482	        if (invalid != null) {
483	            return Outcome.error(400, invalid, 0);
484	        }
485	        // admission control: shed load before creating work
486	        if (holdsConnection && waiter.isFull()) {
487	            return Outcome.error(503, "too many requests are waiting", 2);
488	        }
489	        int depth = queueDepth();
490	        if (depth >= queueMax) {
491	            return Outcome.error(503, "the job queue is full (" + depth + ")", 2);
492	        }
493	        String jobId = UUID.randomUUID().toString();
494	        String kind = r.kind == null ? "ask" : r.kind;
495	        // a question belongs to a conversation: a recap does not. The id is a capability (an unguessable UUID that only the
496	        // skier's own client received), and it is accepted only for the skier that owns it.
497	        String conversationId = null;
498	        if (!"recap".equals(kind)) {
499	            if (r.conversationId == null) {
500	                conversationId = UUID.randomUUID().toString();
501	            } else {
502	                String id = normalizeConversationId(r.conversationId);
503	                try {
504	                    if (!store.conversationExists(id, r.skierID)) {
505	                        return Outcome.error(400, "unknown conversationId for this skier (leave it out to start a new conversation)", 0);
506	                    }
507	                } catch (SQLException e) {
508	                    return Outcome.error(503, "database unavailable", 2);
509	                }
510	                conversationId = id;
511	            }
512	        }
513	        try {
514	            store.insert(jobId, kind, conversationId, r.skierID, r.resortID, r.dayID, r.question);
515	        } catch (SQLException e) {
516	            try {
517	                store.ensureSchema(); // the table may not exist yet if the database was down at startup
518	            } catch (SQLException ignored) {
519	                // fall through to 503
520	            }
521	            return Outcome.error(503, "database unavailable", 2);
522	        }
523	        if (!publish(jobId, kind, conversationId, r)) {
524	            try {
525	                store.failIfOpen(jobId, "could not publish the job");
526	            } catch (SQLException ignored) {
527	                // the row stays queued and is never picked up; it is old data
528	            }
529	            return Outcome.error(503, "queue unavailable", 2);
530	        }
531	        return Outcome.accepted(jobId, conversationId);
532	    }
533	
534	    /** GET /concierge/status */
535	    public Map<String, Object> status() {
536	        Map<String, Object> out = new LinkedHashMap<>();
537	        if (ready()) {
538	            out.put("queueDepth", queueDepth());
539	            out.put("waiter", waiter.stats());
540	        }
541	        out.put("notify", notifyOn ? (waiter.stats().get("dbPoll").equals(Boolean.FALSE) ? "only" : "on") : "off");
542	        if (resultListener != null) {
543	            Map<String, Object> l = new LinkedHashMap<>();
544	            l.put("serverId", serverId);
545	            l.put("received", resultListener.getReceived());
546	            l.put("reconnects", resultListener.getReconnects());
547	            out.put("resultListener", l);
548	        }
549	        return out;
550	    }
551	
552	    private static String validate(Req r) {
553	        if (r == null) {
554	            return "missing body";
555	        }
556	        if (r.kind != null && !r.kind.equals("ask") && !r.kind.equals("recap")) {
557	            return "kind must be ask or recap";
558	        }
559	        if (r.skierID == null || r.skierID < 1 || r.skierID > 100_000) {
560	            return "skierID must be 1 to 100000";
561	        }
562	        if (r.conversationId != null && normalizeConversationId(r.conversationId) == null) {
563	            return "conversationId must be a UUID";
564	        }
565	        if (r.resortID != null && (r.resortID < 1 || r.resortID > 10)) {
566	            return "resortID must be 1 to 10";
567	        }
568	        if (r.dayID != null && (r.dayID < 1 || r.dayID > 366)) {
569	            return "dayID must be 1 to 366";
570	        }
571	        boolean recap = "recap".equals(r.kind);
572	        if (!recap && (r.question == null || r.question.trim().isEmpty() || r.question.length() > 500)) {
573	            return "question is required (at most 500 characters)";
574	        }
575	        if (r.question != null && r.question.length() > 500) {
576	            return "question is at most 500 characters";
577	        }
578	        return null;
579	    }
580	
581	    /** The id in its canonical form (lower case UUID), or null if it is not a UUID. */
582	    public static String normalizeConversationId(String id) {
583	        if (id == null) {
584	            return null;
585	        }
586	        String t = id.trim();
587	        if (t.length() != 36) {
588	            return null;
589	        }
590	        try {
591	            return UUID.fromString(t).toString().equals(t.toLowerCase()) ? t.toLowerCase() : null;
592	        } catch (IllegalArgumentException e) {
593	            return null;
594	        }
595	    }
596	
597	    private boolean publish(String jobId, String kind, String conversationId, Req r) {
598	        Map<String, Object> msg = new LinkedHashMap<>();
599	        msg.put("jobId", jobId);
600	        msg.put("kind", kind);
601	        msg.put("skierID", r.skierID);
602	        msg.put("conversationId", conversationId);
603	        msg.put("resortID", r.resortID);
604	        msg.put("dayID", r.dayID);
605	        msg.put("question", r.question);
606	        if (notifyOn) {
607	            msg.put("serverId", serverId); // the agent sends the answer to this server's result queue
608	        }
609	        Channel channel = null;
610	        try {
611	            channel = channelPool.borrowChannel();
612	            channel.basicPublish("", QUEUE, MessageProperties.PERSISTENT_TEXT_PLAIN,
613	                    gson.toJson(msg).getBytes(StandardCharsets.UTF_8));
614	            return true;
615	        } catch (IOException | TimeoutException | RuntimeException e) {
616	            return false;
617	        } catch (InterruptedException e) {
618	            Thread.currentThread().interrupt();
619	            return false;
620	        } finally {
621	            channelPool.returnChannel(channel);
622	        }
623	    }
624	
625	    // messages waiting in concierge.jobs (cached for 250 ms); 0 if the broker cannot be asked
626	    private int queueDepth() {
627	        long now = System.currentTimeMillis();
628	        if (now - depthReadAtMs < 250) {
629	            return depthCached;
630	        }
631	        Channel channel = null;
632	        try {
633	            channel = channelPool.borrowChannel();
634	            AMQP.Queue.DeclareOk ok = channel.queueDeclarePassive(QUEUE);
635	            depthCached = ok.getMessageCount();
636	        } catch (IOException | TimeoutException | RuntimeException e) {
637	            depthCached = 0; // unknown: the publish decides
638	        } catch (InterruptedException e) {
639	            Thread.currentThread().interrupt();
640	        } finally {
641	            channelPool.returnChannel(channel);
642	        }
643	        depthReadAtMs = now;
644	        return depthCached;
645	    }
646	
647	    private static String hostName() {
648	        try {
649	            return java.net.InetAddress.getLocalHost().getHostName();
650	        } catch (java.io.IOException e) {
651	            return "server";
652	        }
653	    }
654	
655	    private static String env(String name, String fallback) {
656	        String v = System.getenv(name);
657	        return v == null || v.isEmpty() ? fallback : v;
658	    }
659	}
660	package util;
661	
662	import com.zaxxer.hikari.HikariConfig;
663	import com.zaxxer.hikari.HikariDataSource;
664	
665	import java.sql.Array;
666	import java.sql.Connection;
667	import java.sql.PreparedStatement;
668	import java.sql.ResultSet;
669	import java.sql.SQLException;
670	import java.sql.Statement;
671	import java.sql.Types;
672	import java.util.Collection;
673	import java.util.HashMap;
674	import java.util.LinkedHashMap;
675	import java.util.Map;
676	
677	/**
678	 * The concierge job table in PostgreSQL: the servlet inserts a job, the agent node completes it, any servlet node reads it.
679	 * The pool is small and separate from the read-only stats pool (StatsDao), so a flood of concierge requests cannot take
680	 * the connections of the stats endpoints.
681	 *
682	 * created_ms is taken from the DATABASE clock, so the agent (another node) measures the age of a job on the same clock.
683	 */
684	public class JobStore {
685	    private static final String COLUMNS = "job_id, kind, conversation_id, status, skier_id, answer, degraded, fallback_reason, error, "
686	            + "llm_calls, retries, tokens_in, tokens_out, cost_usd, created_ms, started_ms, finished_ms";
687	
688	    private final HikariDataSource pool;
689	
690	    public JobStore(String url, String user, String password, int poolSize) {
691	        HikariConfig config = new HikariConfig();
692	        config.setDriverClassName("org.postgresql.Driver");
693	        config.setJdbcUrl(url);
694	        config.setUsername(user);
695	        config.setPassword(password);
696	        config.setMaximumPoolSize(poolSize);
697	        config.setConnectionTimeout(2_000);
698	        config.setInitializationFailTimeout(-1); // the servlet starts even if the database is down
699	        this.pool = new HikariDataSource(config);
700	    }
701	
702	    public void ensureSchema() throws SQLException {
703	        try (Connection c = pool.getConnection(); Statement s = c.createStatement()) {
704	            s.execute("CREATE TABLE IF NOT EXISTS concierge_job ("
705	                    + "job_id TEXT PRIMARY KEY, kind TEXT NOT NULL, skier_id INT NOT NULL, resort_id INT, day_id INT,"
706	                    + "question TEXT, status TEXT NOT NULL, answer TEXT, degraded BOOLEAN NOT NULL DEFAULT FALSE,"
707	                    + "fallback_reason TEXT, error TEXT, llm_calls INT NOT NULL DEFAULT 0, retries INT NOT NULL DEFAULT 0,"
708	                    + "tokens_in INT NOT NULL DEFAULT 0, tokens_out INT NOT NULL DEFAULT 0, cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,"
709	                    + "created_ms BIGINT NOT NULL, started_ms BIGINT, finished_ms BIGINT)");
710	            // tables made by an earlier version have no conversation_id (and still have an unused friend_id column: harmless)
711	            s.execute("ALTER TABLE concierge_job ADD COLUMN IF NOT EXISTS conversation_id TEXT");
712	            s.execute("CREATE INDEX IF NOT EXISTS concierge_job_conversation ON concierge_job (conversation_id, skier_id)");
713	            s.execute("CREATE INDEX IF NOT EXISTS concierge_job_created ON concierge_job (created_ms)");
714	        }
715	    }
716	
717	    /** A new job, status queued. Run BEFORE the message is published, so the agent always finds the row. */
718	    public void insert(String jobId, String kind, String conversationId, int skierId, Integer resortId, Integer dayId, String question)
719	            throws SQLException {
720	        try (Connection c = pool.getConnection();
721	             PreparedStatement ps = c.prepareStatement(
722	                     "INSERT INTO concierge_job (job_id, kind, conversation_id, skier_id, resort_id, day_id, question, status, created_ms) "
723	                             + "VALUES (?,?,?,?,?,?,?,'queued',(EXTRACT(EPOCH FROM clock_timestamp())*1000)::bigint)")) {
724	            ps.setString(1, jobId);
725	            ps.setString(2, kind);
726	            ps.setString(3, conversationId);
727	            ps.setInt(4, skierId);
728	            setNullableInt(ps, 5, resortId);
729	            setNullableInt(ps, 6, dayId);
730	            ps.setString(7, question);
731	            ps.executeUpdate();
732	        }
733	    }
734	
735	    /** Is there a conversation with this id that belongs to this skier? (it exists once its first job does) */
736	    public boolean conversationExists(String conversationId, int skierId) throws SQLException {
737	        try (Connection c = pool.getConnection();
738	             PreparedStatement ps = c.prepareStatement(
739	                     "SELECT 1 FROM concierge_job WHERE conversation_id = ? AND skier_id = ? LIMIT 1")) {
740	            ps.setString(1, conversationId);
741	            ps.setInt(2, skierId);
742	            try (ResultSet rs = ps.executeQuery()) {
743	                return rs.next();
744	            }
745	        }
746	    }
747	
748	    /** One job, or null if there is none with that id. */
749	    public Map<String, Object> get(String jobId) throws SQLException {
750	        try (Connection c = pool.getConnection();
751	             PreparedStatement ps = c.prepareStatement("SELECT " + COLUMNS + " FROM concierge_job WHERE job_id = ?")) {
752	            ps.setString(1, jobId);
753	            try (ResultSet rs = ps.executeQuery()) {
754	                return rs.next() ? row(rs) : null;
755	            }
756	        }
757	    }
758	
759	    /** Of these jobs, the ones that are finished (done or failed), by job id: ONE query for all the waiting requests. */
760	    public Map<String, Map<String, Object>> findFinished(Collection<String> jobIds) throws SQLException {
761	        Map<String, Map<String, Object>> out = new HashMap<>();
762	        if (jobIds.isEmpty()) {
763	            return out;
764	        }
765	        try (Connection c = pool.getConnection();
766	             PreparedStatement ps = c.prepareStatement("SELECT " + COLUMNS
767	                     + " FROM concierge_job WHERE job_id = ANY (?) AND status IN ('done','failed')")) {
768	            Array ids = c.createArrayOf("text", jobIds.toArray());
769	            ps.setArray(1, ids);
770	            try (ResultSet rs = ps.executeQuery()) {
771	                while (rs.next()) {
772	                    Map<String, Object> row = row(rs);
773	                    out.put((String) row.get("jobId"), row);
774	                }
775	            }
776	        }
777	        return out;
778	    }
779	
780	    /** Mark a job failed unless the agent already finished it (used when the message could not be published). */
781	    public void failIfOpen(String jobId, String error) throws SQLException {
782	        try (Connection c = pool.getConnection();
783	             PreparedStatement ps = c.prepareStatement(
784	                     "UPDATE concierge_job SET status='failed', error=?, finished_ms=(EXTRACT(EPOCH FROM clock_timestamp())*1000)::bigint "
785	                             + "WHERE job_id=? AND status IN ('queued','running')")) {
786	            ps.setString(1, error);
787	            ps.setString(2, jobId);
788	            ps.executeUpdate();
789	        }
790	    }
791	
792	    public void close() {
793	        pool.close();
794	    }
795	
796	    private static void setNullableInt(PreparedStatement ps, int index, Integer value) throws SQLException {
797	        if (value == null) {
798	            ps.setNull(index, Types.INTEGER);
799	        } else {
800	            ps.setInt(index, value);
801	        }
802	    }
803	
804	    private static Map<String, Object> row(ResultSet rs) throws SQLException {
805	        Map<String, Object> m = new LinkedHashMap<>();
806	        m.put("jobId", rs.getString("job_id"));
807	        m.put("kind", rs.getString("kind"));
808	        m.put("conversationId", rs.getString("conversation_id"));
809	        m.put("status", rs.getString("status"));
810	        m.put("skierID", rs.getInt("skier_id"));
811	        m.put("answer", rs.getString("answer"));
812	        m.put("degraded", rs.getBoolean("degraded"));
813	        m.put("fallbackReason", rs.getString("fallback_reason"));
814	        m.put("error", rs.getString("error"));
815	        m.put("llmCalls", rs.getInt("llm_calls"));
816	        m.put("retries", rs.getInt("retries"));
817	        m.put("tokensIn", rs.getInt("tokens_in"));
818	        m.put("tokensOut", rs.getInt("tokens_out"));
819	        m.put("costUsd", rs.getDouble("cost_usd"));
820	        long created = rs.getLong("created_ms");
821	        long finished = rs.getLong("finished_ms");
822	        m.put("latencyMs", rs.wasNull() ? null : finished - created); // time from creation to the answer, on the database clock
823	        return m;
824	    }
825	}
826
```

</details>

<details><summary>Tool call: Bash — Read the job waiter and the stats endpoint code</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-server/src/main/java && cat util/JobWaiter.java && sed -n 1,400p SkierServlet.java | grep -n -i -A60 'stats' | head -220; cat util/ClientAddress.java | head -45
```

Result:

```text
package util;

import com.google.gson.Gson;

import java.sql.SQLException;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * Holds the questions of clients that wait for their answer: a question asked over the WebSocket /concierge-ws (the only
 * front door). Each is a "Sink" that is answered at most once.
 *
 * A held question costs one open connection and one entry here, NOT a thread.
 * One background thread of this server looks, every pollMs, at the job table with ONE query for all the jobs that this
 * server is waiting for, and completes the requests whose job is done. The result never goes through RabbitMQ and is
 * never broadcast to the other servers: the server that holds the connection finds the finished row itself.
 *
 * If the job is not finished after waitMs (the agent node is down, or far behind) the client gets 504 with the job id.
 *
 * With CONCIERGE_NOTIFY=on the agent also sends the finished job to this server (ResultListener calls complete()), so the
 * request is answered at once and the poll is only a slower fallback. A result that arrives before its request is
 * registered (a fast fallback answer can) is kept for a few seconds and used by register().
 */
public class JobWaiter {
    /** Whoever asked (a WebSocket question): gets the answer, or an error body with the status that fits it, at most once. */
    public interface Sink {
        void deliver(int status, String json);

        /** where the client can read the job later, for the "still running" answer */
        String pollUrl(String jobId);
    }

    private static class Waiting {
        final String jobId;
        final Sink sink;
        final long deadlineMs;

        Waiting(String jobId, Sink sink, long deadlineMs) {
            this.jobId = jobId;
            this.sink = sink;
            this.deadlineMs = deadlineMs;
        }
    }

    private final JobStore store;
    private final long waitMs;
    private final long pollMs;
    private final int maxWaiting;
    private final boolean dbPoll; // false: the answer only comes in the agent's message, the job table is never read here
    private final Gson gson = new Gson();
    private final ConcurrentHashMap<String, Waiting> waiting = new ConcurrentHashMap<>();

    private static class Early {
        final int status;
        final String json;
        final long atMs = System.currentTimeMillis();

        Early(int status, String json) {
            this.status = status;
            this.json = json;
        }
    }

    private static final long EARLY_KEEP_MS = 10_000;
    private final ConcurrentHashMap<String, Early> early = new ConcurrentHashMap<>();
    private volatile boolean running = true;
    private final Thread poller;

    // counters for /health-style output
    private volatile long completed;
    private volatile long notified;
    private volatile long earlyUsed;
    private volatile long timedOut;
    private volatile long deadlineRescued; // answered by the one read of the job row at the deadline (no-poll mode)
    private volatile long pollErrors;

    public JobWaiter(JobStore store, long waitMs, long pollMs, int maxWaiting) {
        this(store, waitMs, pollMs, maxWaiting, true);
    }

    public JobWaiter(JobStore store, long waitMs, long pollMs, int maxWaiting, boolean dbPoll) {
        this.dbPoll = dbPoll;
        this.store = store;
        this.waitMs = waitMs;
        this.pollMs = pollMs;
        this.maxWaiting = maxWaiting;
        this.poller = new Thread(this::pollLoop, "concierge-waiter");
        this.poller.setDaemon(true);
        this.poller.start();
    }

    public int size() {
        return waiting.size();
    }

    public boolean isFull() {
        return waiting.size() >= maxWaiting;
    }

    public Map<String, Object> stats() {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("waiting", waiting.size());
        m.put("completed", completed);
        m.put("completedByNotification", notified);
        m.put("notificationBeforeRegister", earlyUsed);
        m.put("pollMs", dbPoll ? pollMs : 0);
        m.put("dbPoll", dbPoll);
        m.put("timedOut", timedOut);
        m.put("rescuedAtDeadline", deadlineRescued);
        m.put("pollErrors", pollErrors);
        return m;
    }

    /** Hold this question (a WebSocket message) until the job is done. */
    public void register(String jobId, Sink sink) {
        add(jobId, sink);
    }

    /** The client gave up (its WebSocket closed): forget the question. The job itself keeps running; its row stays. */
    public void cancel(String jobId) {
        waiting.remove(jobId);
    }

    private void add(String jobId, Sink sink) {
        Waiting w = new Waiting(jobId, sink, System.currentTimeMillis() + waitMs);
        waiting.put(jobId, w);
        // a result that came before this request was registered
        Early e = early.remove(jobId);
        if (e != null && waiting.remove(jobId, w)) {
            earlyUsed++;
            completed++;
            respond(w, e.status, e.json);
        }
    }

    /**
     * The agent sent the finished job to this server. Answer the waiting request now, or keep the result for a moment
     * if the request is not registered yet (the poll would also find it, later).
     */
    public void complete(String jobId, int status, String json) {
        Waiting w = waiting.remove(jobId);
        if (w != null) {
            notified++;
            completed++;
            respond(w, status, json);
        } else {
            early.put(jobId, new Early(status, json));
        }
    }

    public void close() {
        running = false;
        poller.interrupt();
    }

    private void pollLoop() {
        while (running) {
            try {
                Thread.sleep(pollMs);
            } catch (InterruptedException e) {
                return;
            }
            try {
                pollOnce();
            } catch (RuntimeException e) {
                // this thread is the only one that answers or expires the waiting questions: one bad iteration
                // (a driver or cast error, for example) must not end it, or every held question would hang
                pollErrors++;
            }
        }
    }

    private void pollOnce() {
        long keepAfter = System.currentTimeMillis() - EARLY_KEEP_MS;
        early.values().removeIf(e -> e.atMs < keepAfter);
        if (waiting.isEmpty()) {
            return;
        }
        if (dbPoll) try {
            List<String> ids = new ArrayList<>(waiting.keySet());
            for (Map.Entry<String, Map<String, Object>> e : store.findFinished(ids).entrySet()) {
                Waiting w = waiting.remove(e.getKey());
                if (w != null) {
                    completed++;
                    respond(w, "done".equals(e.getValue().get("status")) ? 200 : 502, gson.toJson(e.getValue()));
                }
            }
        } catch (SQLException | RuntimeException e) {
            // database or driver trouble: the waiting requests run into their deadline and get 504.
            // Caught here, not only in pollLoop(), so that the expiry below still runs when every poll fails.
            pollErrors++;
        }
        long now = System.currentTimeMillis();
        for (Waiting w : new ArrayList<>(waiting.values())) {
            if (now >= w.deadlineMs && waiting.remove(w.jobId) != null) {
                expire(w);
            }
        }
    }

    /**
     * The deadline passed without the agent's message. In no-poll mode the job table has not been read so far, so read this
     * one row now (the agent writes the row before it sends the message): if the answer is there, give it; else 504.
     */
    private void expire(Waiting w) {
        if (!dbPoll) {
            try {
                Map<String, Object> row = store.get(w.jobId);
                Object st = row == null ? null : row.get("status");
                if ("done".equals(st) || "failed".equals(st)) {
                    deadlineRescued++;
                    completed++;
                    respond(w, "done".equals(st) ? 200 : 502, gson.toJson(row));
                    return;
                }
            } catch (SQLException e) {
                pollErrors++; // database trouble: fall through to the 504
            }
        }
        timeoutResponse(w);
    }

    private void timeoutResponse(Waiting w) {
        timedOut++;
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("jobId", w.jobId);
        body.put("status", "running");
        body.put("error", "not finished within " + waitMs + " ms; the job continues, read it with " + w.sink.pollUrl(w.jobId));
        respond(w, 504, gson.toJson(body));
    }

    private void respond(Waiting w, int status, String json) {
        try {
            w.sink.deliver(status, json);
        } catch (RuntimeException e) {
            // one client's trouble must not stop the thread that answers the others
        }
    }
}
13:import util.RequestStats;
14-import util.RateLimiter;
15-import util.RedisCacheClient;
16:import util.StatsDao;
17-
18-import javax.servlet.ServletException;
19-import javax.servlet.http.HttpServlet;
20-import javax.servlet.http.HttpServletRequest;
21-import javax.servlet.http.HttpServletResponse;
22-import java.io.BufferedReader;
23-import java.io.IOException;
24-import java.io.InputStream;
25-import java.io.InputStreamReader;
26-import java.net.InetAddress;
27-import java.sql.SQLException;
28-import java.nio.charset.StandardCharsets;
29-import java.time.Instant;
30-import java.util.Collections;
31-import java.util.HashMap;
32-import java.util.LinkedHashMap;
33-import java.util.List;
34-import java.util.Map;
35-import java.util.UUID;
36-import java.util.concurrent.TimeoutException;
37-
38-
39-
40-public class SkierServlet extends HttpServlet {
41-
42-    private static final String SERVER_ID = resolveServerId();
43-    private final Gson gson = new Gson();
44-
45-    private static final String EXCHANGE_NAME = "skitrak.exchange"; // topic exchange
46-    private static final String QUEUE_PREFIX = "resort."; // queues and routing keys: resort.1 ... resort.10
47-    private static final int NUM_RESORTS = 10;
48-    private static final int QUEUE_TTL_MS = 60_000;      // messages expire after 60 s
49-    private static final int QUEUE_MAX_LENGTH = 100_000; // at most 100,000 messages per queue
50-    // channels per server; a tuning knob (export CHANNEL_POOL_SIZE=... in setenv.sh)
51-    private static final int CHANNEL_POOL_SIZE = Integer.parseInt(envOrDefault("CHANNEL_POOL_SIZE", "200"));
52-    private ChannelPool channelPool;
53-    // rate limits for the two database read endpoints (per client address, per node); the ingest POST is not limited.
54:    // /metrics runs about ten queries, so it gets a much lower limit than the single-query skier stats
55:    private final RateLimiter statsLimiter = new RateLimiter(
56:            Double.parseDouble(envOrDefault("STATS_RATE_PER_SEC", "50")), Integer.parseInt(envOrDefault("STATS_RATE_BURST", "100")));
57-    private final RateLimiter metricsLimiter = new RateLimiter(
58-            Double.parseDouble(envOrDefault("METRICS_RATE_PER_SEC", "2")), Integer.parseInt(envOrDefault("METRICS_RATE_BURST", "5")));
59-
60:    private StatsDao statsDao; // null when DB_URL is not set: the stats endpoints then answer 503
61-    private Map<Integer, Integer> liftVerticals; // liftID -> vertical (ft), loaded once in init()
62-
63-    // runs once when Tomcat creates the servlet, get the connection pool ready
64-    @Override
65-    public void init() throws ServletException {
66-        // fail loudly if the lookup table is missing: every event needs a vertical
67-        try {
68-            liftVerticals = loadLiftVerticals();
69-        } catch (IOException e) {
70-            throw new ServletException("cannot load lift_vertical.json", e);
71-        }
72-
73-        channelPool = new ChannelPool(
74-                envOrDefault("RABBITMQ_HOST", "localhost"),
75-                Integer.parseInt(envOrDefault("RABBITMQ_PORT", "5672")),
76-                envOrDefault("RABBITMQ_USER", "guest"),
77-                envOrDefault("RABBITMQ_PASSWORD", "guest"),
78-                CHANNEL_POOL_SIZE);
79-        // tell Rabbit what I need: runs inside init() and again after every reconnect
80-        channelPool.setSetup(SkierServlet::declareQueues);
81-        try {
82-            channelPool.init();
83-        } catch (IOException | TimeoutException e) {
84-            // do not stop the servlet: borrowChannel() will try to reconnect on the next request
85-        }
86-
87:        // the database is only read here (the consumer writes it); without DB_URL the stats endpoints are off
88-        String dbUrl = envOrDefault("DB_URL", "");
89-        if (!dbUrl.isEmpty()) {
90:            statsDao = new StatsDao(dbUrl,
91-                    envOrDefault("DB_USER", "ski"),
92-                    envOrDefault("DB_PASSWORD", ""),
93-                    Integer.parseInt(envOrDefault("DB_POOL_SIZE", "5")),
94:                    Long.parseLong(envOrDefault("STATS_CACHE_TTL_MS", "0")),       // 0 = no cache for GET /skiers/{id}/stats
95:                    Integer.parseInt(envOrDefault("STATS_CACHE_MAX", "20000")),
96-                    RedisCacheClient.fromEnv()); // null without REDIS_HOST: the caches then stay in this server's memory
97:            getServletContext().setAttribute("statsDao", statsDao); // shared with ResortServlet (the agent's leaderboard tool)
98-        }
99-    }
100-
101-    // don't forget to close the channel pool
102-    @Override
103-    public void destroy() {
104-        if (channelPool != null) { // null if init() failed before the pool was created
105-            channelPool.close();
106-        }
107:        if (statsDao != null) {
108:            statsDao.close();
109-        }
110-    }
111-
112-    // reads lift_vertical.json (packaged in WEB-INF/classes) into liftID -> vertical (ft)
113-    private static Map<Integer, Integer> loadLiftVerticals() throws IOException {
114-        try (InputStream in = SkierServlet.class.getResourceAsStream("/lift_vertical.json")) {
115-            if (in == null) {
116-                throw new IOException("lift_vertical.json not found on the classpath");
117-            }
118-            JsonObject lifts = JsonParser.parseReader(new InputStreamReader(in, StandardCharsets.UTF_8))
119-                    .getAsJsonObject().getAsJsonObject("lifts");
120-            Map<Integer, Integer> table = new HashMap<>();
121-            for (Map.Entry<String, JsonElement> entry : lifts.entrySet()) {
122-                table.put(Integer.parseInt(entry.getKey()), entry.getValue().getAsInt());
123-            }
124-            return Collections.unmodifiableMap(table); // read-only, safe to share between request threads
125-        }
126-    }
127-
128-    // declaring is idempotent, so it is safe to run on every (re)connect
129-    private static void declareQueues(Channel channel) throws IOException {
130-        channel.exchangeDeclare(EXCHANGE_NAME, BuiltinExchangeType.TOPIC, true); // durable
131-
132-        // same limits for every queue
133-        Map<String, Object> args = new HashMap<>();
134-        args.put("x-message-ttl", QUEUE_TTL_MS);
135-        args.put("x-max-length", QUEUE_MAX_LENGTH);
136-        args.put("x-overflow", "drop-head"); // when full, the oldest message is dropped
137-
138-        // one queue per resort, bound with the key "resort.N"
139-        for (int i = 1; i <= NUM_RESORTS; i++) {
140-            String name = QUEUE_PREFIX + i;
141-            channel.queueDeclare(name, true, false, false, args); // durable queue
142-            channel.queueBind(name, EXCHANGE_NAME, name);
143-        }
144-    }
145-
146-    private static String envOrDefault(String name, String fallback) {
147-        String value = System.getenv(name);
148-        return value == null ? fallback : value;
149-    }
150-
151-    @Override
152-    protected void doGet(HttpServletRequest req, HttpServletResponse res) throws ServletException, IOException {
153-
154-        String servletPath = req.getServletPath();
155-        String urlPath = req.getPathInfo();
156-
157-
158-        res.setContentType("application/json");
159-        res.setCharacterEncoding("UTF-8");
160-
161-        // Special endpoint for statistics
162:        if ("/stats".equals(servletPath)) {
163-            res.setStatus(HttpServletResponse.SC_OK); // 200
164:            res.getWriter().write(gson.toJson(new ResponseMsg(RequestStats.getStats())));
165-            return;
166-        }
167-
168-        // Special endpoint for health
169-        if ("/health".equals(servletPath)) {
170-            res.setStatus(HttpServletResponse.SC_OK); // 200
171-            res.getWriter().write(gson.toJson(new ResponseMsg("OK")));
172-            return;
173-        }
174-
175-        // Metrics: the results of the core and analytics queries in one JSON
176-        if ("/metrics".equals(servletPath)) {
177-            handleMetrics(req, res);
178-            return;
179-        }
180-
181:        // GET /skiers/{skierID}/stats (3 path parts); not counted in the GET counter, which is for the original endpoint
182:        if (urlPath != null && urlPath.endsWith("/stats")) {
183:            handleSkierStats(urlPath, req, res);
184-            return;
185-        }
186-
187-        // else, servletPath == /skiers
188:        RequestStats.incrementGet(); // for stats
189-
190-        // Check URL
191-        if (urlPath == null || urlPath.isEmpty()) {
192-            res.setStatus(HttpServletResponse.SC_NOT_FOUND); // 404
193-            res.getWriter().write(gson.toJson(new ResponseMsg("missing parameters")));
194-            return;
195-        }
196-
197-        String[] urlParts = urlPath.split("/");
198-
199-        if (!isUrlValid(urlParts)) {
200-            res.setStatus(HttpServletResponse.SC_BAD_REQUEST); // 400
201-            res.getWriter().write(gson.toJson(new ResponseMsg("invalid url")));
202-            return;
203-        }
204-
205-
206-        // Extract URL parameters, for HTTP response
207-        String resortID = urlParts[1];
208-        String seasonID = urlParts[3];
209-        String dayID = urlParts[5];
210-        String skierID = urlParts[7];
211-
212-        // Create response
213-        res.setStatus(HttpServletResponse.SC_OK); // 200
214-        ResponseMsg response = new ResponseMsg(
215-                String.format("GET request processed for skier %s at resort %s, season %s, day %s",
216-                        skierID, resortID, seasonID, dayID)
217-        );
218-
219-        res.getWriter().write(gson.toJson(response));
220-    }
221-
222:    // ---------------------------------------------------------------- stats API (read from PostgreSQL)
223-
224:    // GET /skiers/{skierID}/stats: the skier's totals from the persisted data.
225-    // Read-your-own-writes: the consumer writes in batches about once a second, so a ride from the last
226-    // second or so may not be in this answer yet (documented tradeoff: durable and simple, slightly stale).
227:    private void handleSkierStats(String urlPath, HttpServletRequest req, HttpServletResponse res) throws IOException {
228:        if (tooManyRequests(statsLimiter, req, res)) {
229-            return;
230-        }
231:        String[] parts = urlPath.split("/"); // ["", "123", "stats"]
232-        int skierId;
package util;

import java.util.List;

/**
 * The address a rate limiter charges a request to.
 *
 * Behind the load balancer the connection comes from the balancer, so the client is read from X-Forwarded-For. The caller
 * can put anything into that header; the balancer APPENDS the address it really saw as the LAST entry. So the last entry is
 * the one to trust, never the first (a client that sent "X-Forwarded-For: <random>" on every call would otherwise get a fresh,
 * full bucket each time and never be limited).
 */
public final class ClientAddress {
    private ClientAddress() {
    }

    /** The last X-Forwarded-For entry, else the connection's own address. */
    public static String of(String forwardedFor, String remoteAddr) {
        if (forwardedFor != null) {
            String[] parts = forwardedFor.split(",");
            for (int i = parts.length - 1; i >= 0; i--) {
                String entry = parts[i].trim();
                if (!entry.isEmpty()) {
                    return entry;
                }
            }
        }
        return remoteAddr == null || remoteAddr.isEmpty() ? "unknown" : remoteAddr;
    }

    /** The same for a header that may arrive as several lines: the last line's last entry counts. */
    public static String of(List<String> forwardedForLines, String remoteAddr) {
        if (forwardedForLines != null) {
            for (int i = forwardedForLines.size() - 1; i >= 0; i--) {
                String found = of(forwardedForLines.get(i), null);
                if (!"unknown".equals(found)) {
                    return found;
                }
            }
        }
        return of((String) null, remoteAddr);
    }
}
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the agent&#x27;s README and deployment guide</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent && cat README.md DEPLOYMENT.md requirements.txt
```

Result:

*[The app saved this 33KB output to a file and showed Claude a 2 KB preview. The full output is reproduced here.]*

````text
# Agent (Python: Concierge + Recap)

| path | what it is |
|---|---|
| `setup_history_db.sh` | Conversation History database setup: creates `concierge.conversations` and `concierge.conversation_messages` in the shared database. Idempotent, non-destructive, no pgvector needed. |
| `setup_rag_db.sh` | Resort RAG database setup: enables pgvector and creates the agent's table `concierge.resort_documents` in the shared database. Idempotent, non-destructive. |
| `requirements.txt` | Python dependencies of the shared agent code (`src/ski_agent/`). |
| `src/ski_agent/concierge-service/` | The Concierge (agent loop, Conversation History, Resort RAG). Its own `requirements.txt` and `README.md` (design, configuration, tests). |
| `src/ski_agent/worker/` | The worker process, `python -m ski_agent.worker` (settings: [`DEPLOYMENT.md`](DEPLOYMENT.md) §4). Consumes `concierge.jobs` from RabbitMQ and runs up to `WORKER_PREFETCH` jobs at once (`mq_job_consumer`), processes each job (`job_processor`: SLA check, handler, row write, publish), writes the `concierge_job` row once (`job_store`), runs `ask` jobs through the Concierge (`concierge_adapter`) and writes the metrics files (`metrics`). |
| `src/ski_agent/recap/` | Recap agent (`kind = "recap"`): the facts from the stats API, one model call for a short narrative, facts only when the model is unavailable; each (skier, day) recap is stored once in `daily_recap` (table: `daily_recap_schema.sql`, created by the worker at startup if it is missing). |
| `src/ski_agent/gateway/` | The only path to the model: per-call timeout, retry with backoff, `Retry-After` on 429, circuit breaker, token and cost metering. |
| `src/ski_agent/tools/` | Tool layer used by recap and the Concierge: stats and leaderboard clients and the tool registry (a tool reads only the asking skier). |
| `src/ski_agent/shared/` | Job and result types, the job-handler interface, deadlines (12 s SLA) and the retry policy. |
| `scripts/analyze.py`, `scripts/collect_run.sh` | Load-test analysis (see *Metrics and load-test analysis*). |
| `tests/` | Tests of the shared agent code, one subfolder per package: `recap/`, `worker/`, `gateway/`, `tools/`, `scripts/` (see *Tests*). |

The agent uses the **shared** PostgreSQL of `../ski-database/` (database `ski`, user `ski`); it does not run its own
database. The Concierge's objects are in the schema `concierge`; `concierge_job` and `daily_recap` are in the default
schema. None has foreign keys to the Java tables:

| object | created by | when |
|---|---|---|
| `concierge_job` | ski-server at startup; the worker only checks that it exists and stops if it does not | once |
| `daily_recap` | the worker at startup (`recap/daily_recap_schema.sql`, `IF NOT EXISTS`), when it handles `recap` | once; then a no-op |
| extension `vector` (pgvector) | `setup_rag_db.sh` | once per database |
| `concierge.resort_documents` (+ constraints, index `resort_documents_scope`) | `setup_rag_db.sh`; also re-applied (`IF NOT EXISTS`) by the ingestion script | once; then a no-op |
| documents in `concierge.resort_documents` | `scripts/ingest_resort_docs.py` | when the corpus or the embedding model changes |
| `concierge.conversations`, `concierge.conversation_messages` (+ keys, constraints, index `conversation_messages_recent`) | `setup_history_db.sh`; also the agent at startup (`IF NOT EXISTS`) | once; then a no-op |
| conversations and messages | the worker, one turn per `done` job, saved after the job result is stored and the answer published (`ConciergeAdapter.after_finish`) | at run time |

Each schema lives in one file, which the setup script applies as it is, so there is no second copy to keep in sync:
`src/ski_agent/concierge-service/app/memory/concierge_schema.sql` (history; `setup_history_db.sh` and the agent's
startup) and `src/ski_agent/concierge-service/app/retrieval/resort_documents_schema.sql` (RAG; `setup_rag_db.sh`,
after `CREATE EXTENSION`, and the ingestion script).
Embeddings are `VECTOR(384)` (`sentence-transformers/all-MiniLM-L6-v2`). No vector index on purpose: about 500 rows,
so an exact cosine scan is fast and always returns the true top-k within a resort.

## First-time setup: order

| # | step | who / where | how often |
|---|---|---|---|
| 0 | Shared PostgreSQL runs `pgvector/pgvector:pg16` (needed by step 2, not by step 1) | `ski-database/` owner, database node | once |
| 1 | **History schema:** `bash setup_history_db.sh` | agent node (or database node with `--docker pg`) | once; safe to repeat |
| 2 | **RAG schema:** `bash setup_rag_db.sh` | agent node (or database node with `--docker pg`) | once; safe to repeat |
| 3 | **Corpus:** `scripts/ingest_resort_docs.py` | agent node | once, then only when the corpus files or the embedding model change |
| 4 | **Start the agent** | agent node | every deploy / restart |

Steps 1 and 2 are independent: either order, or at the same time. Neither creates or changes the other's tables,
and both take the agent's schema lock (`pg_advisory_xact_lock(hashtext('concierge.schema'))`, the same one the
agent's startup takes) around `CREATE SCHEMA concierge`, so they never collide on a fresh database. Step 1 can run
before step 0 (plain `postgres:16` is enough for history); step 1 is also optional, since the agent creates the same
tables at startup, but running it first checks the connection and the permissions before the agent is deployed.

Steps 2 to 4 each need the previous one, and each is its own command: setup never loads documents, ingestion never runs
on its own, and startup changes nothing in the database for RAG. At startup the agent only opens its connection pool
(`PostgresConversationHistory`, which also creates the Conversation History tables), loads the embedding model, and
runs `create_resort_retriever(...)` -> `verify()`: a read-only check that pgvector, the table, `embedding vector(384)`
and `lift_ids` exist. If they do not, startup fails with `RetrievalUnavailableError` ("run setup / ingestion"), never
with a silent fallback; an empty table only logs a warning (step 2 not done yet). Steps 1 to 3 can be run again at
any time while the agent is running: steps 1 and 2 change nothing, and step 3 updates only changed documents in one
transaction.

## Conversation History database: deploy

**Needs:** the shared PostgreSQL 16 (pgvector not required), a `psql` client or `--docker pg` on the database node,
port 5432 open from that node, and the `DB_*` variables below (the same as for the RAG setup).

**Steps** (from this folder, `ski-agent/`):
```bash
export DB_URL=postgresql://<db-private-ip>:5432/ski DB_USER=ski
read -rs DB_PASSWORD && export DB_PASSWORD

bash setup_history_db.sh --check   # read-only: connection, what exists (exit 4 = not set up yet)
bash setup_history_db.sh           # schema in one transaction, then verify; prints "ready"
```
Or on the database node: `DB_URL=postgresql://localhost:5432/ski DB_USER=ski bash setup_history_db.sh --docker pg`.

It applies `app/memory/concierge_schema.sql` and checks what `PostgresConversationHistory` relies on: both tables,
the primary keys, the foreign key `conversation_messages_conversation_fk`, the check `conversation_messages_role_check`,
the unique `conversation_messages_turn_unique` (`append_turn`'s `ON CONFLICT` needs it: a retried job never stores a
turn twice) and the index `conversation_messages_recent (conversation_id, id DESC)`. Only `CREATE ... IF NOT EXISTS`:
no `DROP`, `TRUNCATE`, `DELETE` or `UPDATE`, existing conversations are kept, and running it again changes nothing.
It never alters an existing table: if one differs (for example a table created by hand without the unique
constraint), it reports `MISSING ...` and exits 4, and the table and its rows stay as they are. Exit codes: 0 ready,
1 configuration, 2 cannot connect or the SQL failed (rolled back, nothing changed), 4 not set up / verification failed.

## Resort RAG database: deploy

**Needs:**
- The shared PostgreSQL server must run an image **with pgvector**: `pgvector/pgvector:pg16` (PostgreSQL 16 plus
  pgvector). `../ski-database/setup_postgres.sh` currently starts `postgres:16`, which has **no** pgvector files;
  `setup_rag_db.sh` then stops with exit code 3 and changes nothing. Switching the image is a change to the shared
  server, for the `ski-database/` owner (same PostgreSQL 16 data format, so the `pgdata` volume can be kept; the
  container has to be recreated, a short outage). Agree on it before deploying RAG.
- The first `CREATE EXTENSION` needs a superuser or the database owner. `ski` is both on the `ski-database/` setup.
- A PostgreSQL client: `psql` on the node that runs the script (`sudo dnf install -y postgresql16`), **or** run the
  script on the database node with `--docker pg` (uses the `psql` inside the `pg` container).
- Port 5432 open from that node to the database node (`../ski-database/README.md`: open to the agent node).

**Environment** (the same variables as `setup_history_db.sh` and the ingestion script; the worker itself does not
read them, it connects with `AGENT_DB_DSN`, see `DEPLOYMENT.md`):

| variable | example | meaning |
|---|---|---|
| `DB_URL` | `postgresql://<db-private-ip>:5432/ski` | libpq URL (not the Java `jdbc:` URL); private address of the database node |
| `DB_USER` | `ski` | database user |
| `DB_PASSWORD` | (from the `ski-database/` owner) | read it without echo: `read -rs DB_PASSWORD && export DB_PASSWORD`; never put it in a file in the repo or on a command line |

**Steps** (from this folder, `ski-agent/`, on the agent node):
```bash
export DB_URL=postgresql://<db-private-ip>:5432/ski DB_USER=ski
read -rs DB_PASSWORD && export DB_PASSWORD

bash setup_rag_db.sh --check     # read-only: connection, pgvector, what exists (exit 4 = not set up yet)
bash setup_rag_db.sh             # CREATE EXTENSION + schema in one transaction, then verify; prints "ready"
```
Or on the database node, with the client inside the container (the URL is then as seen from inside it):
```bash
DB_URL=postgresql://localhost:5432/ski DB_USER=ski bash setup_rag_db.sh --docker pg
```

Running it again is safe and changes nothing: only `CREATE ... IF NOT EXISTS` / `ADD COLUMN IF NOT EXISTS`, no
`DROP`, `TRUNCATE`, `DELETE` or `UPDATE`, and existing rows are kept. It takes the agent's schema lock (see the order
above) and the same advisory lock as the ingestion script, so it never changes the schema while an ingestion is writing. On any error the transaction rolls
back. Exit codes: 0 ready, 1 configuration, 2 cannot connect or the SQL failed (nothing changed), 3 pgvector not
available on the server, 4 not set up / verification failed.

## Resort RAG corpus: ingest

Separate from the schema setup. Run it after `setup_rag_db.sh`, and again whenever the corpus files
(`src/ski_agent/concierge-service/data/resort_corpus/`) or the embedding model change. Uses the same `DB_*` variables.
```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt -r src/ski_agent/concierge-service/requirements.txt

cd src/ski_agent/concierge-service
../../../.venv/bin/python scripts/ingest_resort_docs.py --dry-run     # what would change; rolls back
../../../.venv/bin/python scripts/ingest_resort_docs.py               # insert new, update changed, skip unchanged
../../../.venv/bin/python scripts/ingest_resort_docs.py --full-sync   # also delete documents removed from the corpus
```
The first run downloads the embedding model (about 90 MB) to `~/.cache/fastembed` (`RAG_EMBEDDING_CACHE_DIR`) and
embeds the 508 sample documents; later runs re-embed only documents whose content changed. Without `--full-sync`
nothing is ever deleted. Exit codes: 0 ok, 1 corpus/configuration, 2 database (for example pgvector missing).

## Verify

1. `bash setup_history_db.sh --check` prints `ok` for both tables, the five constraints and the index, the number of
   conversations and messages, and `ready`.
2. `bash setup_rag_db.sh --check` prints `ok` for the extension, the table, `embedding vector(384)`, `lift_ids integer[]`,
   the index and the six constraints, then `documents: 508` and `ready`.
3. Run the ingestion again: `inserted=0 updated=0 skipped=508`.
4. On the database node (read-only):
   ```bash
   docker exec pg psql -U ski -d ski -c "SELECT document_type, count(*) FROM concierge.resort_documents GROUP BY 1 ORDER BY 1"
   ```
   general 21, hours 20, lift 400, trail 67.
5. The Concierge's startup check passes: `create_resort_retriever(...)` calls `verify()`, which reports
   `{'pgvector': ..., 'documents': 508, 'model': 'sentence-transformers/all-MiniLM-L6-v2'}`; it raises
   `RetrievalUnavailableError` instead if pgvector, the table or the `lift_ids` column is missing.

Tests never use the shared database: the setup scripts are tested by `tests/test_history_db_setup.py` and
`tests/test_rag_db_setup.py` against local containers only (`CONCIERGE_TEST_DB_URL`, `CONCIERGE_TEST_PGVECTOR_URL`;
see `src/ski_agent/concierge-service/README.md`).

## Metrics and load-test analysis

Each worker process writes two files to `METRICS_DIR` (default `logs/`; empty turns them off), one JSON object per line:

| file | one line per | fields |
|---|---|---|
| `jobs-<host>-<pid>.jsonl` | processed job | kind, outcome, degraded and the reason, queue wait, run time, model calls, retries, tokens, cost |
| `samples-<host>-<pid>.jsonl` | `METRICS_SAMPLE_S` seconds (default 2) | queue depth (messages waiting), jobs in flight, prefetch, breaker state, model-call outcomes so far |

After a JMeter run, on the machine that has its `results.jtl`:
```bash
mkdir -p runs/healthy && cp <path>/results.jtl runs/healthy/
scripts/collect_run.sh runs/healthy <agent-host>     # copies the metrics files over SSH, then runs analyze.py
python scripts/analyze.py runs/healthy               # or only this, when the files are already in the folder
```
`analyze.py` writes `runs/<name>/report/`: `summary.md` and `summary.json` (client p50/p95/p99, throughput and error
rate per JMeter label; per job kind: latency, queue wait, degraded share and reasons, model calls, cost per 1K;
queue depth; breaker time share), `timeseries.csv`, and the graphs `latency.png`, `queue_depth.png`, `breaker.png` and
`jobs.png` when `matplotlib` is installed (`pip install matplotlib`; the worker does not need it).

- Only the time of the JMeter load counts: jobs created before or after it are left out, so the workers need no
  restart between runs.
- JMeter rows labelled `post_*` are not load and are left out. A successful `post_recap` row (the sample recap after
  the load) is required; `--no-post-check` skips that check. A file `sample_recap*` in the run folder is copied into
  the report.
- `results.jtl` must be CSV, JMeter's default for `-l`.

## Tests

The tests of the shared agent code are in `tests/`, one subfolder per package (`recap/`, `worker/`, `gateway/`,
`tools/`, `scripts/`); `tests/conftest.py` puts `src/` on the import path. They need no running services:
```bash
.venv/bin/python -m pytest tests -q          # all
.venv/bin/python -m pytest tests/recap -q    # one package
```
They need the venv of [`DEPLOYMENT.md`](DEPLOYMENT.md) §3: Python 3.11 with `requirements.txt` and the Concierge's packages.
Tests that need a database or a broker are skipped unless these point at local throwaway instances (they drop and
recreate their tables): `AGENT_TEST_DB_DSN` (PostgreSQL: `tests/worker/test_job_store.py`,
`tests/recap/test_postgres_recap_store.py`) and `AGENT_TEST_AMQP_URL` (RabbitMQ: `tests/worker/test_mq_job_consumer.py`).
# Deployment: Agent Worker (Python: Concierge + Recap)

This guide covers the Python agent worker: the Concierge (`ask` jobs), the Recap (`recap` jobs) and the metrics files
the worker writes. It lists the packages, the configuration, how to start the worker, and how to check that it works.
The infrastructure it connects to is deployed and managed by other team members and is not covered here. For the
Concierge's design (agent loop, limits, fallback, history, RAG), see
[`src/ski_agent/concierge-service/README.md`](src/ski_agent/concierge-service/README.md); for the other agent code and
the metrics analysis, see [`README.md`](README.md).

All commands below run from this folder, `ski-agent/`, unless stated otherwise. Placeholders in angle brackets and
every password come from the owner of that service. Never put a password in a file in the repository or on a
command line; the commands below read it without echo (`read -rs`).

## 1. Overview

The Concierge and the Recap run **inside one Python worker process** (`ski_agent.worker`). The worker consumes job
messages from RabbitMQ and runs up to `WORKER_PREFETCH` of them at once, of either kind: `kind = "ask"` jobs go to the
Concierge (`src/ski_agent/worker/concierge_adapter.py`), `kind = "recap"` jobs to the Recap
(`src/ski_agent/recap/recap_handler.py`). Both use the same model client, so they share one circuit breaker.
The Recap code runs only when a recap job arrives. There is no separate web service and no container definition: the
worker runs as a Python process from a virtual environment, and it opens no network port.

```
RabbitMQ concierge.jobs ──► Python worker (ski_agent.worker: "ask" → Concierge, "recap" → Recap)
                                ├─► LLM endpoint     POST <LLM_BASE_URL>/v1/chat/completions
                                ├─► ski-server API   GET  <SKI_API_BASE_URL>/skiers/{id}/stats, /resorts/{id}/leaderboard
                                ├─► PostgreSQL       concierge_job row; daily_recap; schema concierge (history, RAG)
                                ├─► RabbitMQ         answers to concierge.results
                                └─► local files      METRICS_DIR/jobs-*.jsonl, samples-*.jsonl
```

## 2. External services (managed by their owners)

The worker needs these services running and reachable. Ask each owner for the values in the last column.

| Service | What the worker needs from it | Values to get from the owner |
|---|---|---|
| PostgreSQL (database `ski`) | the table `concierge_job` (created by ski-server); permission to create `daily_recap` (the worker creates it at startup); the schema `concierge` with the Conversation History and RAG tables; the pgvector extension; the resort corpus loaded (only for `RAG_BACKEND=postgres`, the default) | host, port, database, user, password → `AGENT_DB_DSN` |
| RabbitMQ | the queue `concierge.jobs` and the exchange `concierge.results` | host, port, user, password → `RABBITMQ_URL` |
| ski-server | has started once against the same database (it creates `concierge_job`); the read endpoints `/skiers/{id}/stats` and `/resorts/{id}/leaderboard` | base URL → `SKI_API_BASE_URL` |
| LLM (the course's mock LLM, not in this repository) | an OpenAI-style `POST /v1/chat/completions` | base URL (and key, if any) → `LLM_BASE_URL`, `LLM_API_KEY` |

The database objects in the `concierge` schema and the corpus are set up with the scripts described in
[`README.md`](README.md) (this folder), not as part of deploying the worker. The job message and result formats are in
[`../HANDSHAKE_AGENT.md`](../HANDSHAKE_AGENT.md).

## 3. Prerequisites and Python packages

- **Python 3.11 or newer** (the code uses `asyncio.timeout`; the tests run on Python 3.11).
- Network access from the worker node to the four services of §2.
- Outbound internet on the first start, or a pre-filled model cache: the embedding model
  `sentence-transformers/all-MiniLM-L6-v2` (about 90 MB) is downloaded to `~/.cache/fastembed`
  (`RAG_EMBEDDING_CACHE_DIR`).

```bash
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt -r src/ski_agent/concierge-service/requirements.txt
```

`requirements.txt` holds the worker's dependencies (aio-pika, psycopg 3 and its pool, psycopg2 for the recap store,
httpx, pydantic, pytest);
`src/ski_agent/concierge-service/requirements.txt` adds `fastembed` (embeddings) and the psycopg pool extra. There is
no `.env` file for the worker: settings are environment variables (§4).

## 4. Configuration

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `RABBITMQ_URL` | **yes** | – | `amqp://<user>:<password>@<rabbit-host>:5672/` |
| `AGENT_DB_DSN` | **yes** | – | PostgreSQL for job rows **and** Concierge history/RAG (one database). URL `postgresql://<user>:<password>@<db-host>:5432/ski` or keyword form `host=<db-host> port=5432 dbname=ski user=<user> password=<password>`; not a `jdbc:` URL |
| `SKI_API_BASE_URL` | **yes** | – | the ski-server base URL, e.g. `http://<ALB_DNS>/ski-servlet` |
| `LLM_BASE_URL` | no | `http://localhost:9000` | LLM base URL; the worker posts to `<LLM_BASE_URL>/v1/chat/completions` |
| `LLM_MODEL` | no | `mock-llm-1` | model name sent in each request |
| `LLM_API_KEY` | no | unset | sent as a Bearer token, only if set |
| `LLM_MAX_CONNECTIONS` | no | `64` | HTTP connection pool to the LLM |
| `WORKER_KINDS` | no | `recap,ask` | job kinds handled: `recap,ask` both, `ask` Concierge only, `recap` Recap only (§5) |
| `WORKER_PREFETCH` | no | `8` | jobs run at once by this process |
| `JOBS_QUEUE` | no | `concierge.jobs` | queue consumed; keep the default unless ski-server uses another |
| `BREAKER_COUNT_RATE_LIMIT` | no | `0` | `1` = a 429 counts as a circuit-breaker failure |
| `RAG_BACKEND` | no | `postgres` | `postgres` (production; needs the RAG tables, pgvector and the corpus) or `memory` (local development only: the corpus in `src/ski_agent/concierge-service/data/resort_corpus/` is loaded into memory) |
| `RAG_CORPUS_DIR` | no | `src/ski_agent/concierge-service/data/resort_corpus` | corpus for the `memory` backend |
| `RAG_EMBEDDING_MODEL` | no | `sentence-transformers/all-MiniLM-L6-v2` | must match the model the corpus was ingested with |
| `RAG_EMBEDDING_CACHE_DIR` | no | `$FASTEMBED_CACHE_PATH` or `~/.cache/fastembed` | model cache |
| `RAG_EMBEDDING_THREADS` | no | library default | ONNX Runtime threads |
| `METRICS_DIR` | no | `logs` | folder for the metrics files `jobs-<host>-<pid>.jsonl` and `samples-<host>-<pid>.jsonl`; relative to the folder the worker starts in; empty = no metrics files |
| `METRICS_SAMPLE_S` | no | `2` | seconds between two lines of `samples-*.jsonl` |

Sources: `src/ski_agent/worker/__main__.py`, `src/ski_agent/gateway/llm_api.py`,
`src/ski_agent/concierge-service/app/retrieval/config.py` and `.../embeddings.py`.

The worker builds the Conversation History pool from `AGENT_DB_DSN` with its built-in defaults: `DB_URL`, `DB_USER`,
`DB_PASSWORD` and `HISTORY_DB_*` are **not** read by the worker (only by the database scripts of [`README.md`](README.md)).

Example (the passwords are read without echo, then placed into the variables):

```bash
read -rs DB_PW && read -rs RABBIT_PW
export AGENT_DB_DSN="host=<db-host> port=5432 dbname=ski user=<user> password=$DB_PW"
export RABBITMQ_URL="amqp://<user>:$RABBIT_PW@<rabbit-host>:5672/"
export SKI_API_BASE_URL="http://<ALB_DNS>/ski-servlet"
export LLM_BASE_URL="http://<llm-host>:<port>"     # confirm with the LLM's owner
export METRICS_DIR="$PWD/logs"                      # an absolute path, so the files are easy to find and collect
unset DB_PW RABBIT_PW
```

## 5. Start the worker

With the variables of §4 exported:

```bash
PYTHONPATH=src .venv/bin/python -m ski_agent.worker
```

The process runs in the foreground and logs to stderr at INFO. The repository has no service unit or container
definition for it; to keep it running after logout, use your own process supervisor.

What happens at startup (`src/ski_agent/worker/__main__.py`), in order; any failure stops the process:
1. connects to PostgreSQL with `AGENT_DB_DSN` and checks that `concierge_job` exists;
2. builds the LLM client (`LLM_*`) and the tool client (`SKI_API_BASE_URL`);
3. for `recap`: creates the table `daily_recap` if it is missing
   (`src/ski_agent/recap/daily_recap_schema.sql`, `CREATE TABLE IF NOT EXISTS`);
4. for `ask`: opens the Conversation History pool (it also creates the `concierge` history tables if they are
   missing), loads the embedding model, and builds the retriever (`RAG_BACKEND=postgres`: a read-only check of
   pgvector, the table and its columns; it raises `RetrievalUnavailableError` if any is missing; no silent fallback);
5. logs `handling ask, recap` (or only the kinds of `WORKER_KINDS`), and `metrics: <jobs file>, <samples file>`
   unless `METRICS_DIR` is empty;
6. connects to RabbitMQ and logs `consuming concierge.jobs with prefetch <n>`.

**Job kinds.** `WORKER_KINDS` defaults to `recap,ask`. Keep the default unless another worker handles the other kind:
recap and ask jobs share the queue, so a worker without a kind closes every job of that kind it receives as failed
(`unsupported_kind:<kind>`). A load test that sends only questions still sends a recap at the end (the sample
`post_recap` request), so its workers need `recap` too. Recap jobs answer from the skier's stats with one model call;
when the model is unavailable they are still `done`, with the facts only (`degraded: true`). Each (skier, day) recap
is stored once in `daily_recap` and served from there afterwards, without a model call.

**Queue behavior.** The worker declares `concierge.jobs` as ski-server does (durable, no arguments) and acks a message
only after the job row is written, the result published and, for `ask`, the conversation turn saved; a message unacked
when the worker stops or dies goes back to the queue. `WORKER_PREFETCH` is how many jobs one process runs at once; to
use more than one process on a node, start the command again (each process writes its own metrics files).

**Metrics.** Each process writes one line per job to `METRICS_DIR/jobs-<host>-<pid>.jsonl` and one line every
`METRICS_SAMPLE_S` seconds to `METRICS_DIR/samples-<host>-<pid>.jsonl` (queue depth, jobs in flight, breaker state).
The files only grow; the worker never deletes them. After a load test, copy them next to JMeter's `results.jtl` and
analyze the run with `scripts/collect_run.sh` or `scripts/analyze.py` ([`README.md`](README.md), *Metrics and
load-test analysis*). `collect_run.sh` looks for the files in `ski-agent/logs` under the SSH user's home folder;
set `AGENT_METRICS_DIR` when collecting if `METRICS_DIR` points elsewhere.

## 6. Verify

The worker has no health endpoint. Check it in this order:

1. **Started:** the log shows `handling ask, recap`, `metrics: ...` and `consuming concierge.jobs with prefetch <n>`,
   and no traceback. The samples file gets a line every `METRICS_SAMPLE_S` seconds:
   `tail -n 1 "$METRICS_DIR"/samples-*.jsonl` shows `"breaker":"closed"` and a `queue_depth`.
2. **Tools reachable from the worker node:** `curl -s "$SKI_API_BASE_URL/skiers/<skierID>/stats"` returns the
   skier's stats (use a skier that has data in the database).
3. **LLM reachable from the worker node** (expected: a JSON body with `choices[0].message` and `usage`):

   ```bash
   curl -s -X POST "$LLM_BASE_URL/v1/chat/completions" -H 'Content-Type: application/json' \
     -d '{"model":"mock-llm-1","messages":[{"role":"user","content":"hello"}]}'
   ```

4. **End to end (manual; not yet run against a live deployment):** questions reach the Concierge only through the
   ski-server WebSocket `/ski-servlet/concierge-ws` (there is no `POST /concierge`). With the `websockets` package that
   `requirements.txt` installs (via `uvicorn[standard]`):

   ```bash
   .venv/bin/python - <<'EOF'
   import asyncio, json, websockets
   async def main():
       async with websockets.connect("ws://<ski-server-host>/ski-servlet/concierge-ws") as ws:
           print(await ws.recv())                                      # {"event":"connected",...}
           await ws.send(json.dumps({"requestId": "q1", "skierID": 7, "question": "How did I do today?"}))
           await ws.send(json.dumps({"requestId": "r1", "kind": "recap", "skierID": 7}))
           for _ in range(4):                                          # per request: "queued", then "answer" (or "timeout")
               print(await asyncio.wait_for(ws.recv(), 20))
   asyncio.run(main())
   EOF
   ```

   Expected: for each request, `queued` with a `jobId`, then `answer` with code 200 (`degraded: true` when the answer
   is the facts-only fallback). The worker logs one line per job:
   `job <jobId> kind=ask outcome=done degraded=... reason=... wait_ms=... run_s=...`, and `jobs-*.jsonl` in
   `METRICS_DIR` gets one line per job. The job row can be read afterwards with
   `curl -s http://<ski-server-host>/ski-servlet/concierge/<jobId>`.

## 7. Tests

The tests of the worker, Recap, gateway, tools and metrics (`tests/`, one subfolder per package) need no running
services; the database and broker tests are skipped unless `AGENT_TEST_DB_DSN` and `AGENT_TEST_AMQP_URL` point at
local throwaway instances ([`README.md`](README.md), *Tests*):

```bash
.venv/bin/python -m pytest tests -q
```

The Concierge tests need no running services and **never use the shared database**:

```bash
cd src/ski_agent/concierge-service
../../../.venv/bin/python -m pytest -q
```

Without database URLs, the PostgreSQL and pgvector integration tests are skipped. To run them against local
throwaway containers, set `CONCIERGE_TEST_DB_URL` and `CONCIERGE_TEST_PGVECTOR_URL` as shown in the Concierge README
(sections *Conversation History* → **Tests** and *Resort RAG* → **Tests**); the tests refuse any non-local host.

## 8. Troubleshooting

| Symptom | Cause | What to do |
|---|---|---|
| `KeyError: 'AGENT_DB_DSN'` (or `'SKI_API_BASE_URL'`, `'RABBITMQ_URL'`) at startup | required variable not exported | export it (§4) |
| `RuntimeError: table concierge_job not found: start ski-server first, it creates the table` | ski-server has not started against this database, or `AGENT_DB_DSN` points at another database | check `AGENT_DB_DSN`; ask the ski-server owner |
| `database connection string is a JDBC URL ...` | the Java form `jdbc:postgresql://...` was used | use `postgresql://...` or the keyword form (§4) |
| `RetrievalUnavailableError` at startup | pgvector, `concierge.resort_documents` or its columns are missing | ask the database owner (pgvector) and see [`README.md`](README.md) for the RAG setup; for local development only, `RAG_BACKEND=memory` |
| warning `RAG: no documents for model ...; run scripts/ingest_resort_docs.py` | the RAG table is empty, or the corpus was ingested with another `RAG_EMBEDDING_MODEL` | load the corpus ([`README.md`](README.md)) with the same model |
| first start is slow or fails offline | embedding model download (about 90 MB) | allow outbound access once, or copy the cache into `RAG_EMBEDDING_CACHE_DIR` |
| jobs end `failed` with `sla_expired_in_queue` | the job waited more than 12 s in the queue (the SLA counts from job creation) | run more workers or raise `WORKER_PREFETCH`; check the worker is consuming (§6) |
| `ask` jobs end `failed` with `no_conversation_id` | the job message has no `conversationId` (ski-server sends it with every `ask` job since commit `88c8412`; the Concierge never substitutes one) | check the ski-server version with its owner |
| jobs end `failed` with `unsupported_kind:recap` (or `:ask`) | that kind is missing from `WORKER_KINDS` while such jobs are being sent | see §5 |
| answers are all `degraded`, or jobs fail with `llm_unavailable:...` | the LLM is unreachable, slow or rate limiting | check `LLM_BASE_URL` (§6 step 3); ask the LLM's owner how it is configured |
| permission error creating `daily_recap` at startup | the database user may not create tables in the default schema | ask the database owner, or run `daily_recap_schema.sql` once as a user that may |
| every recap logs a traceback "saving the recap ... failed" and recaps are never reused | `daily_recap` is missing or unreachable; recap answers still go out, but are not stored | check the startup log for step 3 of §5 and the database connection |
| no `jobs-*.jsonl` / `samples-*.jsonl` files | `METRICS_DIR` is empty, or the worker started in another folder (a relative `METRICS_DIR` is relative to it) | check the `metrics: ...` line in the startup log; use an absolute `METRICS_DIR` |

## 9. Shutdown

- **Worker:** Ctrl-C or `kill -TERM <pid>`. It stops taking new jobs, waits up to 20 s for running jobs, then closes
  the connection; any job still unacked returns to the queue (`src/ski_agent/worker/mq_job_consumer.py`). The metrics
  files get their last lines before the process exits.
- **Metrics files:** they stay in `METRICS_DIR` after the worker stops. Delete them only after the runs that need them
  were collected; the analysis keeps only the jobs of a run's own time window, so old lines do no harm.
- **Model cache:** `~/.cache/fastembed` (or `RAG_EMBEDDING_CACHE_DIR`) can be deleted; it is downloaded again on the
  next start.
# Python 3.11 or newer (the Concierge uses asyncio.timeout; pip does not check this, create the venv with python3.11).
# ---- HTTP / tools ----
requests>=2.31
httpx==0.29.0

# ---- Web service ----
fastapi==0.168.0
uvicorn[standard]==0.56.0   # pulls in httptools/uvloop/watchfiles/websockets automatically; uvloop is skipped on Windows
pydantic==2.14.4
python-dotenv==1.2.4
PyYAML==6.0.4

# ---- Storage / messaging ----
psycopg2-binary>=2.9        # PostgresRecapRepository (daily_recap); tests do not need it
psycopg[binary]>=3.2        # async PostgreSQL: worker job store (concierge_job)
psycopg-pool>=3.2
aio-pika>=10,<11             # async RabbitMQ: the worker
pika>=1.3                   # RabbitMQ: worker + recap scheduler

# ---- Observability (keep only if the code actually imports it) ----
opentelemetry-api==1.46.1

# ---- Misc ----
typing_extensions>=4.0

# ---- Testing ----
pytest==9.2.0
pytest-asyncio==1.5.0
````

</details>

<details><summary>Tool call: Read — &lt;Claude Code project folder&gt;/&lt;session id&gt;/tool-results/&lt;local id&gt;.txt</summary>

Result:

````text
1	# Agent (Python: Concierge + Recap)
2	
3	| path | what it is |
4	|---|---|
5	| `setup_history_db.sh` | Conversation History database setup: creates `concierge.conversations` and `concierge.conversation_messages` in the shared database. Idempotent, non-destructive, no pgvector needed. |
6	| `setup_rag_db.sh` | Resort RAG database setup: enables pgvector and creates the agent's table `concierge.resort_documents` in the shared database. Idempotent, non-destructive. |
7	| `requirements.txt` | Python dependencies of the shared agent code (`src/ski_agent/`). |
8	| `src/ski_agent/concierge-service/` | The Concierge (agent loop, Conversation History, Resort RAG). Its own `requirements.txt` and `README.md` (design, configuration, tests). |
9	| `src/ski_agent/worker/` | The worker process, `python -m ski_agent.worker` (settings: [`DEPLOYMENT.md`](DEPLOYMENT.md) §4). Consumes `concierge.jobs` from RabbitMQ and runs up to `WORKER_PREFETCH` jobs at once (`mq_job_consumer`), processes each job (`job_processor`: SLA check, handler, row write, publish), writes the `concierge_job` row once (`job_store`), runs `ask` jobs through the Concierge (`concierge_adapter`) and writes the metrics files (`metrics`). |
10	| `src/ski_agent/recap/` | Recap agent (`kind = "recap"`): the facts from the stats API, one model call for a short narrative, facts only when the model is unavailable; each (skier, day) recap is stored once in `daily_recap` (table: `daily_recap_schema.sql`, created by the worker at startup if it is missing). |
11	| `src/ski_agent/gateway/` | The only path to the model: per-call timeout, retry with backoff, `Retry-After` on 429, circuit breaker, token and cost metering. |
12	| `src/ski_agent/tools/` | Tool layer used by recap and the Concierge: stats and leaderboard clients and the tool registry (a tool reads only the asking skier). |
13	| `src/ski_agent/shared/` | Job and result types, the job-handler interface, deadlines (12 s SLA) and the retry policy. |
14	| `scripts/analyze.py`, `scripts/collect_run.sh` | Load-test analysis (see *Metrics and load-test analysis*). |
15	| `tests/` | Tests of the shared agent code, one subfolder per package: `recap/`, `worker/`, `gateway/`, `tools/`, `scripts/` (see *Tests*). |
16	
17	The agent uses the **shared** PostgreSQL of `../ski-database/` (database `ski`, user `ski`); it does not run its own
18	database. The Concierge's objects are in the schema `concierge`; `concierge_job` and `daily_recap` are in the default
19	schema. None has foreign keys to the Java tables:
20	
21	| object | created by | when |
22	|---|---|---|
23	| `concierge_job` | ski-server at startup; the worker only checks that it exists and stops if it does not | once |
24	| `daily_recap` | the worker at startup (`recap/daily_recap_schema.sql`, `IF NOT EXISTS`), when it handles `recap` | once; then a no-op |
25	| extension `vector` (pgvector) | `setup_rag_db.sh` | once per database |
26	| `concierge.resort_documents` (+ constraints, index `resort_documents_scope`) | `setup_rag_db.sh`; also re-applied (`IF NOT EXISTS`) by the ingestion script | once; then a no-op |
27	| documents in `concierge.resort_documents` | `scripts/ingest_resort_docs.py` | when the corpus or the embedding model changes |
28	| `concierge.conversations`, `concierge.conversation_messages` (+ keys, constraints, index `conversation_messages_recent`) | `setup_history_db.sh`; also the agent at startup (`IF NOT EXISTS`) | once; then a no-op |
29	| conversations and messages | the worker, one turn per `done` job, saved after the job result is stored and the answer published (`ConciergeAdapter.after_finish`) | at run time |
30	
31	Each schema lives in one file, which the setup script applies as it is, so there is no second copy to keep in sync:
32	`src/ski_agent/concierge-service/app/memory/concierge_schema.sql` (history; `setup_history_db.sh` and the agent's
33	startup) and `src/ski_agent/concierge-service/app/retrieval/resort_documents_schema.sql` (RAG; `setup_rag_db.sh`,
34	after `CREATE EXTENSION`, and the ingestion script).
35	Embeddings are `VECTOR(384)` (`sentence-transformers/all-MiniLM-L6-v2`). No vector index on purpose: about 500 rows,
36	so an exact cosine scan is fast and always returns the true top-k within a resort.
37	
38	## First-time setup: order
39	
40	| # | step | who / where | how often |
41	|---|---|---|---|
42	| 0 | Shared PostgreSQL runs `pgvector/pgvector:pg16` (needed by step 2, not by step 1) | `ski-database/` owner, database node | once |
43	| 1 | **History schema:** `bash setup_history_db.sh` | agent node (or database node with `--docker pg`) | once; safe to repeat |
44	| 2 | **RAG schema:** `bash setup_rag_db.sh` | agent node (or database node with `--docker pg`) | once; safe to repeat |
45	| 3 | **Corpus:** `scripts/ingest_resort_docs.py` | agent node | once, then only when the corpus files or the embedding model change |
46	| 4 | **Start the agent** | agent node | every deploy / restart |
47	
48	Steps 1 and 2 are independent: either order, or at the same time. Neither creates or changes the other's tables,
49	and both take the agent's schema lock (`pg_advisory_xact_lock(hashtext('concierge.schema'))`, the same one the
50	agent's startup takes) around `CREATE SCHEMA concierge`, so they never collide on a fresh database. Step 1 can run
51	before step 0 (plain `postgres:16` is enough for history); step 1 is also optional, since the agent creates the same
52	tables at startup, but running it first checks the connection and the permissions before the agent is deployed.
53	
54	Steps 2 to 4 each need the previous one, and each is its own command: setup never loads documents, ingestion never runs
55	on its own, and startup changes nothing in the database for RAG. At startup the agent only opens its connection pool
56	(`PostgresConversationHistory`, which also creates the Conversation History tables), loads the embedding model, and
57	runs `create_resort_retriever(...)` -> `verify()`: a read-only check that pgvector, the table, `embedding vector(384)`
58	and `lift_ids` exist. If they do not, startup fails with `RetrievalUnavailableError` ("run setup / ingestion"), never
59	with a silent fallback; an empty table only logs a warning (step 2 not done yet). Steps 1 to 3 can be run again at
60	any time while the agent is running: steps 1 and 2 change nothing, and step 3 updates only changed documents in one
61	transaction.
62	
63	## Conversation History database: deploy
64	
65	**Needs:** the shared PostgreSQL 16 (pgvector not required), a `psql` client or `--docker pg` on the database node,
66	port 5432 open from that node, and the `DB_*` variables below (the same as for the RAG setup).
67	
68	**Steps** (from this folder, `ski-agent/`):
69	```bash
70	export DB_URL=postgresql://<db-private-ip>:5432/ski DB_USER=ski
71	read -rs DB_PASSWORD && export DB_PASSWORD
72	
73	bash setup_history_db.sh --check   # read-only: connection, what exists (exit 4 = not set up yet)
74	bash setup_history_db.sh           # schema in one transaction, then verify; prints "ready"
75	```
76	Or on the database node: `DB_URL=postgresql://localhost:5432/ski DB_USER=ski bash setup_history_db.sh --docker pg`.
77	
78	It applies `app/memory/concierge_schema.sql` and checks what `PostgresConversationHistory` relies on: both tables,
79	the primary keys, the foreign key `conversation_messages_conversation_fk`, the check `conversation_messages_role_check`,
80	the unique `conversation_messages_turn_unique` (`append_turn`'s `ON CONFLICT` needs it: a retried job never stores a
81	turn twice) and the index `conversation_messages_recent (conversation_id, id DESC)`. Only `CREATE ... IF NOT EXISTS`:
82	no `DROP`, `TRUNCATE`, `DELETE` or `UPDATE`, existing conversations are kept, and running it again changes nothing.
83	It never alters an existing table: if one differs (for example a table created by hand without the unique
84	constraint), it reports `MISSING ...` and exits 4, and the table and its rows stay as they are. Exit codes: 0 ready,
85	1 configuration, 2 cannot connect or the SQL failed (rolled back, nothing changed), 4 not set up / verification failed.
86	
87	## Resort RAG database: deploy
88	
89	**Needs:**
90	- The shared PostgreSQL server must run an image **with pgvector**: `pgvector/pgvector:pg16` (PostgreSQL 16 plus
91	  pgvector). `../ski-database/setup_postgres.sh` currently starts `postgres:16`, which has **no** pgvector files;
92	  `setup_rag_db.sh` then stops with exit code 3 and changes nothing. Switching the image is a change to the shared
93	  server, for the `ski-database/` owner (same PostgreSQL 16 data format, so the `pgdata` volume can be kept; the
94	  container has to be recreated, a short outage). Agree on it before deploying RAG.
95	- The first `CREATE EXTENSION` needs a superuser or the database owner. `ski` is both on the `ski-database/` setup.
96	- A PostgreSQL client: `psql` on the node that runs the script (`sudo dnf install -y postgresql16`), **or** run the
97	  script on the database node with `--docker pg` (uses the `psql` inside the `pg` container).
98	- Port 5432 open from that node to the database node (`../ski-database/README.md`: open to the agent node).
99	
100	**Environment** (the same variables as `setup_history_db.sh` and the ingestion script; the worker itself does not
101	read them, it connects with `AGENT_DB_DSN`, see `DEPLOYMENT.md`):
102	
103	| variable | example | meaning |
104	|---|---|---|
105	| `DB_URL` | `postgresql://<db-private-ip>:5432/ski` | libpq URL (not the Java `jdbc:` URL); private address of the database node |
106	| `DB_USER` | `ski` | database user |
107	| `DB_PASSWORD` | (from the `ski-database/` owner) | read it without echo: `read -rs DB_PASSWORD && export DB_PASSWORD`; never put it in a file in the repo or on a command line |
108	
109	**Steps** (from this folder, `ski-agent/`, on the agent node):
110	```bash
111	export DB_URL=postgresql://<db-private-ip>:5432/ski DB_USER=ski
112	read -rs DB_PASSWORD && export DB_PASSWORD
113	
114	bash setup_rag_db.sh --check     # read-only: connection, pgvector, what exists (exit 4 = not set up yet)
115	bash setup_rag_db.sh             # CREATE EXTENSION + schema in one transaction, then verify; prints "ready"
116	```
117	Or on the database node, with the client inside the container (the URL is then as seen from inside it):
118	```bash
119	DB_URL=postgresql://localhost:5432/ski DB_USER=ski bash setup_rag_db.sh --docker pg
120	```
121	
122	Running it again is safe and changes nothing: only `CREATE ... IF NOT EXISTS` / `ADD COLUMN IF NOT EXISTS`, no
123	`DROP`, `TRUNCATE`, `DELETE` or `UPDATE`, and existing rows are kept. It takes the agent's schema lock (see the order
124	above) and the same advisory lock as the ingestion script, so it never changes the schema while an ingestion is writing. On any error the transaction rolls
125	back. Exit codes: 0 ready, 1 configuration, 2 cannot connect or the SQL failed (nothing changed), 3 pgvector not
126	available on the server, 4 not set up / verification failed.
127	
128	## Resort RAG corpus: ingest
129	
130	Separate from the schema setup. Run it after `setup_rag_db.sh`, and again whenever the corpus files
131	(`src/ski_agent/concierge-service/data/resort_corpus/`) or the embedding model change. Uses the same `DB_*` variables.
132	```bash
133	python3.12 -m venv .venv
134	.venv/bin/pip install -r requirements.txt -r src/ski_agent/concierge-service/requirements.txt
135	
136	cd src/ski_agent/concierge-service
137	../../../.venv/bin/python scripts/ingest_resort_docs.py --dry-run     # what would change; rolls back
138	../../../.venv/bin/python scripts/ingest_resort_docs.py               # insert new, update changed, skip unchanged
139	../../../.venv/bin/python scripts/ingest_resort_docs.py --full-sync   # also delete documents removed from the corpus
140	```
141	The first run downloads the embedding model (about 90 MB) to `~/.cache/fastembed` (`RAG_EMBEDDING_CACHE_DIR`) and
142	embeds the 508 sample documents; later runs re-embed only documents whose content changed. Without `--full-sync`
143	nothing is ever deleted. Exit codes: 0 ok, 1 corpus/configuration, 2 database (for example pgvector missing).
144	
145	## Verify
146	
147	1. `bash setup_history_db.sh --check` prints `ok` for both tables, the five constraints and the index, the number of
148	   conversations and messages, and `ready`.
149	2. `bash setup_rag_db.sh --check` prints `ok` for the extension, the table, `embedding vector(384)`, `lift_ids integer[]`,
150	   the index and the six constraints, then `documents: 508` and `ready`.
151	3. Run the ingestion again: `inserted=0 updated=0 skipped=508`.
152	4. On the database node (read-only):
153	   ```bash
154	   docker exec pg psql -U ski -d ski -c "SELECT document_type, count(*) FROM concierge.resort_documents GROUP BY 1 ORDER BY 1"
155	   ```
156	   general 21, hours 20, lift 400, trail 67.
157	5. The Concierge's startup check passes: `create_resort_retriever(...)` calls `verify()`, which reports
158	   `{'pgvector': ..., 'documents': 508, 'model': 'sentence-transformers/all-MiniLM-L6-v2'}`; it raises
159	   `RetrievalUnavailableError` instead if pgvector, the table or the `lift_ids` column is missing.
160	
161	Tests never use the shared database: the setup scripts are tested by `tests/test_history_db_setup.py` and
162	`tests/test_rag_db_setup.py` against local containers only (`CONCIERGE_TEST_DB_URL`, `CONCIERGE_TEST_PGVECTOR_URL`;
163	see `src/ski_agent/concierge-service/README.md`).
164	
165	## Metrics and load-test analysis
166	
167	Each worker process writes two files to `METRICS_DIR` (default `logs/`; empty turns them off), one JSON object per line:
168	
169	| file | one line per | fields |
170	|---|---|---|
171	| `jobs-<host>-<pid>.jsonl` | processed job | kind, outcome, degraded and the reason, queue wait, run time, model calls, retries, tokens, cost |
172	| `samples-<host>-<pid>.jsonl` | `METRICS_SAMPLE_S` seconds (default 2) | queue depth (messages waiting), jobs in flight, prefetch, breaker state, model-call outcomes so far |
173	
174	After a JMeter run, on the machine that has its `results.jtl`:
175	```bash
176	mkdir -p runs/healthy && cp <path>/results.jtl runs/healthy/
177	scripts/collect_run.sh runs/healthy <agent-host>     # copies the metrics files over SSH, then runs analyze.py
178	python scripts/analyze.py runs/healthy               # or only this, when the files are already in the folder
179	```
180	`analyze.py` writes `runs/<name>/report/`: `summary.md` and `summary.json` (client p50/p95/p99, throughput and error
181	rate per JMeter label; per job kind: latency, queue wait, degraded share and reasons, model calls, cost per 1K;
182	queue depth; breaker time share), `timeseries.csv`, and the graphs `latency.png`, `queue_depth.png`, `breaker.png` and
183	`jobs.png` when `matplotlib` is installed (`pip install matplotlib`; the worker does not need it).
184	
185	- Only the time of the JMeter load counts: jobs created before or after it are left out, so the workers need no
186	  restart between runs.
187	- JMeter rows labelled `post_*` are not load and are left out. A successful `post_recap` row (the sample recap after
188	  the load) is required; `--no-post-check` skips that check. A file `sample_recap*` in the run folder is copied into
189	  the report.
190	- `results.jtl` must be CSV, JMeter's default for `-l`.
191	
192	## Tests
193	
194	The tests of the shared agent code are in `tests/`, one subfolder per package (`recap/`, `worker/`, `gateway/`,
195	`tools/`, `scripts/`); `tests/conftest.py` puts `src/` on the import path. They need no running services:
196	```bash
197	.venv/bin/python -m pytest tests -q          # all
198	.venv/bin/python -m pytest tests/recap -q    # one package
199	```
200	They need the venv of [`DEPLOYMENT.md`](DEPLOYMENT.md) §3: Python 3.11 with `requirements.txt` and the Concierge's packages.
201	Tests that need a database or a broker are skipped unless these point at local throwaway instances (they drop and
202	recreate their tables): `AGENT_TEST_DB_DSN` (PostgreSQL: `tests/worker/test_job_store.py`,
203	`tests/recap/test_postgres_recap_store.py`) and `AGENT_TEST_AMQP_URL` (RabbitMQ: `tests/worker/test_mq_job_consumer.py`).
204	# Deployment: Agent Worker (Python: Concierge + Recap)
205	
206	This guide covers the Python agent worker: the Concierge (`ask` jobs), the Recap (`recap` jobs) and the metrics files
207	the worker writes. It lists the packages, the configuration, how to start the worker, and how to check that it works.
208	The infrastructure it connects to is deployed and managed by other team members and is not covered here. For the
209	Concierge's design (agent loop, limits, fallback, history, RAG), see
210	[`src/ski_agent/concierge-service/README.md`](src/ski_agent/concierge-service/README.md); for the other agent code and
211	the metrics analysis, see [`README.md`](README.md).
212	
213	All commands below run from this folder, `ski-agent/`, unless stated otherwise. Placeholders in angle brackets and
214	every password come from the owner of that service. Never put a password in a file in the repository or on a
215	command line; the commands below read it without echo (`read -rs`).
216	
217	## 1. Overview
218	
219	The Concierge and the Recap run **inside one Python worker process** (`ski_agent.worker`). The worker consumes job
220	messages from RabbitMQ and runs up to `WORKER_PREFETCH` of them at once, of either kind: `kind = "ask"` jobs go to the
221	Concierge (`src/ski_agent/worker/concierge_adapter.py`), `kind = "recap"` jobs to the Recap
222	(`src/ski_agent/recap/recap_handler.py`). Both use the same model client, so they share one circuit breaker.
223	The Recap code runs only when a recap job arrives. There is no separate web service and no container definition: the
224	worker runs as a Python process from a virtual environment, and it opens no network port.
225	
226	```
227	RabbitMQ concierge.jobs ──► Python worker (ski_agent.worker: "ask" → Concierge, "recap" → Recap)
228	                                ├─► LLM endpoint     POST <LLM_BASE_URL>/v1/chat/completions
229	                                ├─► ski-server API   GET  <SKI_API_BASE_URL>/skiers/{id}/stats, /resorts/{id}/leaderboard
230	                                ├─► PostgreSQL       concierge_job row; daily_recap; schema concierge (history, RAG)
231	                                ├─► RabbitMQ         answers to concierge.results
232	                                └─► local files      METRICS_DIR/jobs-*.jsonl, samples-*.jsonl
233	```
234	
235	## 2. External services (managed by their owners)
236	
237	The worker needs these services running and reachable. Ask each owner for the values in the last column.
238	
239	| Service | What the worker needs from it | Values to get from the owner |
240	|---|---|---|
241	| PostgreSQL (database `ski`) | the table `concierge_job` (created by ski-server); permission to create `daily_recap` (the worker creates it at startup); the schema `concierge` with the Conversation History and RAG tables; the pgvector extension; the resort corpus loaded (only for `RAG_BACKEND=postgres`, the default) | host, port, database, user, password → `AGENT_DB_DSN` |
242	| RabbitMQ | the queue `concierge.jobs` and the exchange `concierge.results` | host, port, user, password → `RABBITMQ_URL` |
243	| ski-server | has started once against the same database (it creates `concierge_job`); the read endpoints `/skiers/{id}/stats` and `/resorts/{id}/leaderboard` | base URL → `SKI_API_BASE_URL` |
244	| LLM (the course's mock LLM, not in this repository) | an OpenAI-style `POST /v1/chat/completions` | base URL (and key, if any) → `LLM_BASE_URL`, `LLM_API_KEY` |
245	
246	The database objects in the `concierge` schema and the corpus are set up with the scripts described in
247	[`README.md`](README.md) (this folder), not as part of deploying the worker. The job message and result formats are in
248	[`../HANDSHAKE_AGENT.md`](../HANDSHAKE_AGENT.md).
249	
250	## 3. Prerequisites and Python packages
251	
252	- **Python 3.11 or newer** (the code uses `asyncio.timeout`; the tests run on Python 3.11).
253	- Network access from the worker node to the four services of §2.
254	- Outbound internet on the first start, or a pre-filled model cache: the embedding model
255	  `sentence-transformers/all-MiniLM-L6-v2` (about 90 MB) is downloaded to `~/.cache/fastembed`
256	  (`RAG_EMBEDDING_CACHE_DIR`).
257	
258	```bash
259	python3.11 -m venv .venv
260	.venv/bin/pip install -r requirements.txt -r src/ski_agent/concierge-service/requirements.txt
261	```
262	
263	`requirements.txt` holds the worker's dependencies (aio-pika, psycopg 3 and its pool, psycopg2 for the recap store,
264	httpx, pydantic, pytest);
265	`src/ski_agent/concierge-service/requirements.txt` adds `fastembed` (embeddings) and the psycopg pool extra. There is
266	no `.env` file for the worker: settings are environment variables (§4).
267	
268	## 4. Configuration
269	
270	| Variable | Required | Default | Meaning |
271	|---|---|---|---|
272	| `RABBITMQ_URL` | **yes** | – | `amqp://<user>:<password>@<rabbit-host>:5672/` |
273	| `AGENT_DB_DSN` | **yes** | – | PostgreSQL for job rows **and** Concierge history/RAG (one database). URL `postgresql://<user>:<password>@<db-host>:5432/ski` or keyword form `host=<db-host> port=5432 dbname=ski user=<user> password=<password>`; not a `jdbc:` URL |
274	| `SKI_API_BASE_URL` | **yes** | – | the ski-server base URL, e.g. `http://<ALB_DNS>/ski-servlet` |
275	| `LLM_BASE_URL` | no | `http://localhost:9000` | LLM base URL; the worker posts to `<LLM_BASE_URL>/v1/chat/completions` |
276	| `LLM_MODEL` | no | `mock-llm-1` | model name sent in each request |
277	| `LLM_API_KEY` | no | unset | sent as a Bearer token, only if set |
278	| `LLM_MAX_CONNECTIONS` | no | `64` | HTTP connection pool to the LLM |
279	| `WORKER_KINDS` | no | `recap,ask` | job kinds handled: `recap,ask` both, `ask` Concierge only, `recap` Recap only (§5) |
280	| `WORKER_PREFETCH` | no | `8` | jobs run at once by this process |
281	| `JOBS_QUEUE` | no | `concierge.jobs` | queue consumed; keep the default unless ski-server uses another |
282	| `BREAKER_COUNT_RATE_LIMIT` | no | `0` | `1` = a 429 counts as a circuit-breaker failure |
283	| `RAG_BACKEND` | no | `postgres` | `postgres` (production; needs the RAG tables, pgvector and the corpus) or `memory` (local development only: the corpus in `src/ski_agent/concierge-service/data/resort_corpus/` is loaded into memory) |
284	| `RAG_CORPUS_DIR` | no | `src/ski_agent/concierge-service/data/resort_corpus` | corpus for the `memory` backend |
285	| `RAG_EMBEDDING_MODEL` | no | `sentence-transformers/all-MiniLM-L6-v2` | must match the model the corpus was ingested with |
286	| `RAG_EMBEDDING_CACHE_DIR` | no | `$FASTEMBED_CACHE_PATH` or `~/.cache/fastembed` | model cache |
287	| `RAG_EMBEDDING_THREADS` | no | library default | ONNX Runtime threads |
288	| `METRICS_DIR` | no | `logs` | folder for the metrics files `jobs-<host>-<pid>.jsonl` and `samples-<host>-<pid>.jsonl`; relative to the folder the worker starts in; empty = no metrics files |
289	| `METRICS_SAMPLE_S` | no | `2` | seconds between two lines of `samples-*.jsonl` |
290	
291	Sources: `src/ski_agent/worker/__main__.py`, `src/ski_agent/gateway/llm_api.py`,
292	`src/ski_agent/concierge-service/app/retrieval/config.py` and `.../embeddings.py`.
293	
294	The worker builds the Conversation History pool from `AGENT_DB_DSN` with its built-in defaults: `DB_URL`, `DB_USER`,
295	`DB_PASSWORD` and `HISTORY_DB_*` are **not** read by the worker (only by the database scripts of [`README.md`](README.md)).
296	
297	Example (the passwords are read without echo, then placed into the variables):
298	
299	```bash
300	read -rs DB_PW && read -rs RABBIT_PW
301	export AGENT_DB_DSN="host=<db-host> port=5432 dbname=ski user=<user> password=$DB_PW"
302	export RABBITMQ_URL="amqp://<user>:$RABBIT_PW@<rabbit-host>:5672/"
303	export SKI_API_BASE_URL="http://<ALB_DNS>/ski-servlet"
304	export LLM_BASE_URL="http://<llm-host>:<port>"     # confirm with the LLM's owner
305	export METRICS_DIR="$PWD/logs"                      # an absolute path, so the files are easy to find and collect
306	unset DB_PW RABBIT_PW
307	```
308	
309	## 5. Start the worker
310	
311	With the variables of §4 exported:
312	
313	```bash
314	PYTHONPATH=src .venv/bin/python -m ski_agent.worker
315	```
316	
317	The process runs in the foreground and logs to stderr at INFO. The repository has no service unit or container
318	definition for it; to keep it running after logout, use your own process supervisor.
319	
320	What happens at startup (`src/ski_agent/worker/__main__.py`), in order; any failure stops the process:
321	1. connects to PostgreSQL with `AGENT_DB_DSN` and checks that `concierge_job` exists;
322	2. builds the LLM client (`LLM_*`) and the tool client (`SKI_API_BASE_URL`);
323	3. for `recap`: creates the table `daily_recap` if it is missing
324	   (`src/ski_agent/recap/daily_recap_schema.sql`, `CREATE TABLE IF NOT EXISTS`);
325	4. for `ask`: opens the Conversation History pool (it also creates the `concierge` history tables if they are
326	   missing), loads the embedding model, and builds the retriever (`RAG_BACKEND=postgres`: a read-only check of
327	   pgvector, the table and its columns; it raises `RetrievalUnavailableError` if any is missing; no silent fallback);
328	5. logs `handling ask, recap` (or only the kinds of `WORKER_KINDS`), and `metrics: <jobs file>, <samples file>`
329	   unless `METRICS_DIR` is empty;
330	6. connects to RabbitMQ and logs `consuming concierge.jobs with prefetch <n>`.
331	
332	**Job kinds.** `WORKER_KINDS` defaults to `recap,ask`. Keep the default unless another worker handles the other kind:
333	recap and ask jobs share the queue, so a worker without a kind closes every job of that kind it receives as failed
334	(`unsupported_kind:<kind>`). A load test that sends only questions still sends a recap at the end (the sample
335	`post_recap` request), so its workers need `recap` too. Recap jobs answer from the skier's stats with one model call;
336	when the model is unavailable they are still `done`, with the facts only (`degraded: true`). Each (skier, day) recap
337	is stored once in `daily_recap` and served from there afterwards, without a model call.
338	
339	**Queue behavior.** The worker declares `concierge.jobs` as ski-server does (durable, no arguments) and acks a message
340	only after the job row is written, the result published and, for `ask`, the conversation turn saved; a message unacked
341	when the worker stops or dies goes back to the queue. `WORKER_PREFETCH` is how many jobs one process runs at once; to
342	use more than one process on a node, start the command again (each process writes its own metrics files).
343	
344	**Metrics.** Each process writes one line per job to `METRICS_DIR/jobs-<host>-<pid>.jsonl` and one line every
345	`METRICS_SAMPLE_S` seconds to `METRICS_DIR/samples-<host>-<pid>.jsonl` (queue depth, jobs in flight, breaker state).
346	The files only grow; the worker never deletes them. After a load test, copy them next to JMeter's `results.jtl` and
347	analyze the run with `scripts/collect_run.sh` or `scripts/analyze.py` ([`README.md`](README.md), *Metrics and
348	load-test analysis*). `collect_run.sh` looks for the files in `ski-agent/logs` under the SSH user's home folder;
349	set `AGENT_METRICS_DIR` when collecting if `METRICS_DIR` points elsewhere.
350	
351	## 6. Verify
352	
353	The worker has no health endpoint. Check it in this order:
354	
355	1. **Started:** the log shows `handling ask, recap`, `metrics: ...` and `consuming concierge.jobs with prefetch <n>`,
356	   and no traceback. The samples file gets a line every `METRICS_SAMPLE_S` seconds:
357	   `tail -n 1 "$METRICS_DIR"/samples-*.jsonl` shows `"breaker":"closed"` and a `queue_depth`.
358	2. **Tools reachable from the worker node:** `curl -s "$SKI_API_BASE_URL/skiers/<skierID>/stats"` returns the
359	   skier's stats (use a skier that has data in the database).
360	3. **LLM reachable from the worker node** (expected: a JSON body with `choices[0].message` and `usage`):
361	
362	   ```bash
363	   curl -s -X POST "$LLM_BASE_URL/v1/chat/completions" -H 'Content-Type: application/json' \
364	     -d '{"model":"mock-llm-1","messages":[{"role":"user","content":"hello"}]}'
365	   ```
366	
367	4. **End to end (manual; not yet run against a live deployment):** questions reach the Concierge only through the
368	   ski-server WebSocket `/ski-servlet/concierge-ws` (there is no `POST /concierge`). With the `websockets` package that
369	   `requirements.txt` installs (via `uvicorn[standard]`):
370	
371	   ```bash
372	   .venv/bin/python - <<'EOF'
373	   import asyncio, json, websockets
374	   async def main():
375	       async with websockets.connect("ws://<ski-server-host>/ski-servlet/concierge-ws") as ws:
376	           print(await ws.recv())                                      # {"event":"connected",...}
377	           await ws.send(json.dumps({"requestId": "q1", "skierID": 7, "question": "How did I do today?"}))
378	           await ws.send(json.dumps({"requestId": "r1", "kind": "recap", "skierID": 7}))
379	           for _ in range(4):                                          # per request: "queued", then "answer" (or "timeout")
380	               print(await asyncio.wait_for(ws.recv(), 20))
381	   asyncio.run(main())
382	   EOF
383	   ```
384	
385	   Expected: for each request, `queued` with a `jobId`, then `answer` with code 200 (`degraded: true` when the answer
386	   is the facts-only fallback). The worker logs one line per job:
387	   `job <jobId> kind=ask outcome=done degraded=... reason=... wait_ms=... run_s=...`, and `jobs-*.jsonl` in
388	   `METRICS_DIR` gets one line per job. The job row can be read afterwards with
389	   `curl -s http://<ski-server-host>/ski-servlet/concierge/<jobId>`.
390	
391	## 7. Tests
392	
393	The tests of the worker, Recap, gateway, tools and metrics (`tests/`, one subfolder per package) need no running
394	services; the database and broker tests are skipped unless `AGENT_TEST_DB_DSN` and `AGENT_TEST_AMQP_URL` point at
395	local throwaway instances ([`README.md`](README.md), *Tests*):
396	
397	```bash
398	.venv/bin/python -m pytest tests -q
399	```
400	
401	The Concierge tests need no running services and **never use the shared database**:
402	
403	```bash
404	cd src/ski_agent/concierge-service
405	../../../.venv/bin/python -m pytest -q
406	```
407	
408	Without database URLs, the PostgreSQL and pgvector integration tests are skipped. To run them against local
409	throwaway containers, set `CONCIERGE_TEST_DB_URL` and `CONCIERGE_TEST_PGVECTOR_URL` as shown in the Concierge README
410	(sections *Conversation History* → **Tests** and *Resort RAG* → **Tests**); the tests refuse any non-local host.
411	
412	## 8. Troubleshooting
413	
414	| Symptom | Cause | What to do |
415	|---|---|---|
416	| `KeyError: 'AGENT_DB_DSN'` (or `'SKI_API_BASE_URL'`, `'RABBITMQ_URL'`) at startup | required variable not exported | export it (§4) |
417	| `RuntimeError: table concierge_job not found: start ski-server first, it creates the table` | ski-server has not started against this database, or `AGENT_DB_DSN` points at another database | check `AGENT_DB_DSN`; ask the ski-server owner |
418	| `database connection string is a JDBC URL ...` | the Java form `jdbc:postgresql://...` was used | use `postgresql://...` or the keyword form (§4) |
419	| `RetrievalUnavailableError` at startup | pgvector, `concierge.resort_documents` or its columns are missing | ask the database owner (pgvector) and see [`README.md`](README.md) for the RAG setup; for local development only, `RAG_BACKEND=memory` |
420	| warning `RAG: no documents for model ...; run scripts/ingest_resort_docs.py` | the RAG table is empty, or the corpus was ingested with another `RAG_EMBEDDING_MODEL` | load the corpus ([`README.md`](README.md)) with the same model |
421	| first start is slow or fails offline | embedding model download (about 90 MB) | allow outbound access once, or copy the cache into `RAG_EMBEDDING_CACHE_DIR` |
422	| jobs end `failed` with `sla_expired_in_queue` | the job waited more than 12 s in the queue (the SLA counts from job creation) | run more workers or raise `WORKER_PREFETCH`; check the worker is consuming (§6) |
423	| `ask` jobs end `failed` with `no_conversation_id` | the job message has no `conversationId` (ski-server sends it with every `ask` job since commit `88c8412`; the Concierge never substitutes one) | check the ski-server version with its owner |
424	| jobs end `failed` with `unsupported_kind:recap` (or `:ask`) | that kind is missing from `WORKER_KINDS` while such jobs are being sent | see §5 |
425	| answers are all `degraded`, or jobs fail with `llm_unavailable:...` | the LLM is unreachable, slow or rate limiting | check `LLM_BASE_URL` (§6 step 3); ask the LLM's owner how it is configured |
426	| permission error creating `daily_recap` at startup | the database user may not create tables in the default schema | ask the database owner, or run `daily_recap_schema.sql` once as a user that may |
427	| every recap logs a traceback "saving the recap ... failed" and recaps are never reused | `daily_recap` is missing or unreachable; recap answers still go out, but are not stored | check the startup log for step 3 of §5 and the database connection |
428	| no `jobs-*.jsonl` / `samples-*.jsonl` files | `METRICS_DIR` is empty, or the worker started in another folder (a relative `METRICS_DIR` is relative to it) | check the `metrics: ...` line in the startup log; use an absolute `METRICS_DIR` |
429	
430	## 9. Shutdown
431	
432	- **Worker:** Ctrl-C or `kill -TERM <pid>`. It stops taking new jobs, waits up to 20 s for running jobs, then closes
433	  the connection; any job still unacked returns to the queue (`src/ski_agent/worker/mq_job_consumer.py`). The metrics
434	  files get their last lines before the process exits.
435	- **Metrics files:** they stay in `METRICS_DIR` after the worker stops. Delete them only after the runs that need them
436	  were collected; the analysis keeps only the jobs of a run's own time window, so old lines do no harm.
437	- **Model cache:** `~/.cache/fastembed` (or `RAG_EMBEDDING_CACHE_DIR`) can be deleted; it is downloaded again on the
438	  next start.
439	# Python 3.11 or newer (the Concierge uses asyncio.timeout; pip does not check this, create the venv with python3.11).
440	# ---- HTTP / tools ----
441	requests>=2.31
442	httpx==0.29.0
443	
444	# ---- Web service ----
445	fastapi==0.168.0
446	uvicorn[standard]==0.56.0   # pulls in httptools/uvloop/watchfiles/websockets automatically; uvloop is skipped on Windows
447	pydantic==2.14.4
448	python-dotenv==1.2.4
449	PyYAML==6.0.4
450	
451	# ---- Storage / messaging ----
452	psycopg2-binary>=2.9        # PostgresRecapRepository (daily_recap); tests do not need it
453	psycopg[binary]>=3.2        # async PostgreSQL: worker job store (concierge_job)
454	psycopg-pool>=3.2
455	aio-pika>=10,<11             # async RabbitMQ: the worker
456	pika>=1.3                   # RabbitMQ: worker + recap scheduler
457	
458	# ---- Observability (keep only if the code actually imports it) ----
459	opentelemetry-api==1.46.1
460	
461	# ---- Misc ----
462	typing_extensions>=4.0
463	
464	# ---- Testing ----
465	pytest==9.2.0
466	pytest-asyncio==1.5.0
````

</details>

<details><summary>Tool call: Bash — Read the worker entry point and job processor</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent/src/ski_agent && cat worker/__main__.py worker/mq_job_consumer.py worker/job_processor.py
```

Result:

```text
"""Run the worker:  PYTHONPATH=src python -m ski_agent.worker

Settings (environment):
    RABBITMQ_URL               amqp://[REDACTED: credentials]@host:5672/            required
    AGENT_DB_DSN               postgresql://user:password@host:5432/ski   required
    SKI_API_BASE_URL           http://<ALB_DNS>/ski-servlet               required (the stats and leaderboard tools)
    LLM_BASE_URL, LLM_MODEL, LLM_API_KEY                                   the model (gateway/llm_api.py)
    WORKER_PREFETCH            jobs run at once by this process           default 8
    JOBS_QUEUE                 the queue consumed                         default concierge.jobs
    BREAKER_COUNT_RATE_LIMIT   1 = a 429 counts as a breaker failure      default 0
    WORKER_KINDS               job kinds handled                          default recap,ask
    RAG_BACKEND, RAG_*         resort search for "ask" (concierge-service/app/retrieval/config.py)
    METRICS_DIR                where jobs-*.jsonl and samples-*.jsonl go; empty = off   default logs
    METRICS_SAMPLE_S           seconds between samples                    default 2
"""
from __future__ import annotations

import asyncio
import logging
import os
import signal
from contextlib import AsyncExitStack

from ski_agent.gateway.circuit_breaker import BreakerConfig, CircuitBreaker
from ski_agent.gateway.llm_api import LlmApi
from ski_agent.gateway.resilient_llm_client import ResilientLlmClient
from ski_agent.recap.recap_handler import RecapHandler
from ski_agent.recap.recap_store import PostgresRecapStore
from ski_agent.tools.ski_api_client import SkiApiClient
from ski_agent.tools.tool_registry import ToolRegistry
from ski_agent.worker.job_processor import JobProcessor
from ski_agent.worker.job_store import JobStore
from ski_agent.worker.metrics import JobLog, MetricsFiles, Sampler
from ski_agent.worker.mq_job_consumer import JOBS_QUEUE, MqJobConsumer

log = logging.getLogger("ski_agent.worker")


async def add_concierge(handlers, env, llm, tools, exits: AsyncExitStack) -> None:
    from ski_agent.worker.concierge_adapter import build_concierge_adapter   # puts concierge-service on sys.path
    from app.memory.postgres_history import PostgresConversationHistory, PostgresHistoryConfig
    from app.retrieval.config import RagConfig, create_resort_retriever

    history = PostgresConversationHistory(PostgresHistoryConfig(url=env["AGENT_DB_DSN"]))
    await history.open()
    exits.push_async_callback(history.close)
    retriever = await create_resort_retriever(RagConfig.from_env(env), pool=history.pool)
    handlers["ask"] = build_concierge_adapter(llm, tools, history, retriever)


async def main() -> None:
    env = os.environ
    kinds = {k.strip() for k in env.get("WORKER_KINDS", "recap,ask").split(",") if k.strip()}
    async with AsyncExitStack() as exits:
        store = await JobStore.from_env()
        exits.push_async_callback(store.close)
        await store.check_table()
        llm_api = LlmApi.from_env()
        exits.push_async_callback(llm_api.aclose)
        breaker = CircuitBreaker(BreakerConfig(count_rate_limit=env.get("BREAKER_COUNT_RATE_LIMIT", "0") == "1"))
        llm = ResilientLlmClient(llm_api, breaker)
        tools = ToolRegistry(SkiApiClient(env["SKI_API_BASE_URL"]))
        handlers = {}
        if "recap" in kinds:
            recap_store = PostgresRecapStore(env["AGENT_DB_DSN"])
            exits.callback(recap_store.close)
            await asyncio.to_thread(recap_store.create_table)
            handlers["recap"] = RecapHandler(tools, llm, recap_store)
        if "ask" in kinds:
            await add_concierge(handlers, env, llm, tools, exits)
        log.info("handling %s", ", ".join(sorted(handlers)))
        files = None
        if env.get("METRICS_DIR", "logs"):
            files = MetricsFiles(env.get("METRICS_DIR", "logs"))
            exits.callback(files.close)
            log.info("metrics: %s, %s", files.jobs_path, files.samples_path)
        consumer = MqJobConsumer(JobProcessor(store, handlers), env["RABBITMQ_URL"],
                                 queue=env.get("JOBS_QUEUE", JOBS_QUEUE),
                                 prefetch=int(env.get("WORKER_PREFETCH", "8")),
                                 on_processed=JobLog(files).record if files else None)

        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, stop.set)
        async def consume() -> None:
            try:
                await consumer.run(stop)
            finally:
                stop.set()                       # the sampler stops with the consumer

        tasks = [consume()]
        if files:
            tasks.append(Sampler(files, consumer.queue_depth, lambda: consumer.in_flight, llm.stats,
                                 consumer.prefetch, float(env.get("METRICS_SAMPLE_S", "2"))).run(stop))
        await asyncio.gather(*tasks)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    asyncio.run(main())
"""Consumes job messages from a RabbitMQ queue and runs up to `prefetch` of them at once.

Each message goes through JobProcessor, then is acked, or requeued when the processor asks for a retry.
On stop: no new messages, running jobs finish, then the connection closes (unacked messages return to the queue).
"""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Callable, Dict, Optional, Set

import aio_pika
from aio_pika.abc import AbstractIncomingMessage

from ski_agent.worker.job_processor import JobProcessor, Processed, Verdict

log = logging.getLogger(__name__)

JOBS_QUEUE = "concierge.jobs"
RESULTS_EXCHANGE = "concierge.results"


class MqJobConsumer:
    def __init__(self, processor: JobProcessor, amqp_url: str, queue: str = JOBS_QUEUE,
                 results_exchange: str = RESULTS_EXCHANGE, prefetch: int = 8, retry_delay_s: float = 1.0,
                 drain_timeout_s: float = 20.0, on_processed: Optional[Callable[[Processed], None]] = None):
        self._processor = processor
        self._on_processed = on_processed        # called once per message, e.g. JobLog.record
        self._url = amqp_url
        self._queue_name = queue
        self._exchange_name = results_exchange
        self._prefetch = prefetch
        self._retry_delay_s = retry_delay_s      # pause before a requeue
        self._drain_timeout_s = drain_timeout_s
        self._exchange: Optional[aio_pika.abc.AbstractExchange] = None
        self._queue: Optional[aio_pika.abc.AbstractQueue] = None
        self._in_flight: Set[asyncio.Task] = set()

    @property
    def in_flight(self) -> int:
        """Jobs running now."""
        return len(self._in_flight)

    @property
    def prefetch(self) -> int:
        return self._prefetch

    async def queue_depth(self) -> Optional[int]:
        """Messages waiting in the queue (not counting the ones delivered and not yet acked); None before connecting."""
        if self._queue is None:
            return None
        return (await self._queue.declare()).message_count

    async def run(self, stop: asyncio.Event) -> None:
        connection = await aio_pika.connect_robust(self._url)     # reconnects after a broker restart
        try:
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=self._prefetch)
            queue = self._queue = await channel.declare_queue(self._queue_name, durable=True)
            self._exchange = await channel.declare_exchange(self._exchange_name, aio_pika.ExchangeType.DIRECT,
                                                            durable=False)
            tag = await queue.consume(self._on_message)
            log.info("consuming %s with prefetch %d", self._queue_name, self._prefetch)

            await stop.wait()
            log.info("stopping: no new jobs, waiting for %d running", len(self._in_flight))
            await queue.cancel(tag)
            if self._in_flight:
                await asyncio.wait(set(self._in_flight), timeout=self._drain_timeout_s)
            for task in list(self._in_flight):   # past the drain timeout
                task.cancel()
        finally:
            await connection.close()

    async def _on_message(self, message: AbstractIncomingMessage) -> None:
        task = asyncio.ensure_future(self._handle(message))     # one task per message
        self._in_flight.add(task)
        task.add_done_callback(self._in_flight.discard)

    async def _handle(self, message: AbstractIncomingMessage) -> None:
        try:
            p = await self._processor.process(message.body, self._publish)
        except Exception:
            log.exception("processing a message failed")
            p = Processed(Verdict.RETRY, "worker_error")
        _log(p)
        if self._on_processed is not None:
            try:
                self._on_processed(p)
            except Exception:
                log.exception("recording the job's metrics failed")
        if p.verdict is Verdict.ACK:
            await message.ack()
        else:
            await asyncio.sleep(self._retry_delay_s)
            await message.nack(requeue=True)

    async def _publish(self, routing_key: str, body: Dict[str, Any]) -> None:
        assert self._exchange is not None
        await self._exchange.publish(
            aio_pika.Message(json.dumps(body).encode(), content_type="application/json"), routing_key=routing_key)


def _log(p: Processed) -> None:
    r = p.result
    log.info("job %s kind=%s outcome=%s degraded=%s reason=%s wait_ms=%s run_s=%.2f",
             p.job.job_id if p.job else "-", p.job.kind if p.job else "-", p.outcome,
             r.degraded if r else None, (r.fallback_reason or r.error) if r else None, p.queue_wait_ms, p.latency_s)
"""Processes one job message:

  1. parse          not a job                -> failed "bad_message" (if it has a jobId)
  2. begin          no row, or already done  -> skip
  3. SLA check      older than sla_s         -> failed "sla_expired_in_queue"
  4. run handler    by kind, within the time left; overrun or crash -> failed
  5. finish         write the row once; skip the rest if it was already finished
  6. publish        the answer, if the job has a serverId
  7. after finish   a "done" row just written: the handler's optional after_finish (ask: conversation history)

Returns RETRY when the database failed, ACK otherwise.
"""
from __future__ import annotations

import asyncio
import enum
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, Mapping, Optional

from ski_agent.shared.deadline import AGENT_SLA_S, Deadline
from ski_agent.shared.job import Job, JobResult
from ski_agent.shared.job_handler import JobHandler
from ski_agent.worker.job_store import JobStore

log = logging.getLogger(__name__)

# (routing key, body) -> publish one answer message
Publish = Callable[[str, Dict[str, Any]], Awaitable[None]]

OVERRUN_GRACE_S = 1.0    # a handler is cut off at deadline + grace


class Verdict(enum.Enum):
    ACK = "ack"          # remove the message
    RETRY = "retry"      # requeue the message


@dataclass(frozen=True)
class Processed:
    """What happened to one message."""
    verdict: Verdict
    outcome: str                        # done | failed | duplicate | no_row | bad_message | db_error | not_json
    job: Optional[Job] = None
    result: Optional[JobResult] = None
    latency_s: float = 0.0              # time spent in this worker
    queue_wait_ms: Optional[int] = None  # job age when picked up


class JobProcessor:
    def __init__(self, store: JobStore, handlers: Mapping[str, JobHandler], sla_s: float = AGENT_SLA_S,
                 overrun_grace_s: float = OVERRUN_GRACE_S):
        self._store = store
        self._handlers = dict(handlers)
        self._sla_s = sla_s
        self._grace_s = overrun_grace_s

    async def process(self, body: bytes, publish: Publish) -> Processed:
        start = time.monotonic()
        try:
            raw = json.loads(body)
            if not isinstance(raw, dict):
                raise ValueError("not a JSON object")
        except ValueError:
            log.warning("dropping a message that is not a JSON object: %.200r", body)
            return Processed(Verdict.ACK, "not_json")

        try:
            job = Job.from_message(raw)
        except ValueError as e:
            return await self._bad_message(raw, e, publish)

        try:
            row = await self._store.begin(job.job_id)
        except Exception:
            log.exception("job %s: begin failed; requeueing", job.job_id)
            return Processed(Verdict.RETRY, "db_error", job)
        if row is None:
            log.warning("job %s: no concierge_job row; dropping the message", job.job_id)
            return Processed(Verdict.ACK, "no_row", job)
        if row.finished:
            log.info("job %s: already %s (redelivered); acking", job.job_id, row.status)
            return Processed(Verdict.ACK, "duplicate", job, queue_wait_ms=row.age_ms)

        left_s = self._sla_s - row.age_ms / 1000.0
        if left_s <= 0:
            result = JobResult(status="failed", error="sla_expired_in_queue")
        else:
            result = await self._run(job, Deadline.after(left_s))

        try:
            finished_now = await self._store.finish(job.job_id, result)
        except Exception:
            log.exception("job %s: finish failed; requeueing", job.job_id)
            return Processed(Verdict.RETRY, "db_error", job, result, time.monotonic() - start, row.age_ms)
        if not finished_now:
            log.info("job %s: finished by an earlier delivery; not publishing", job.job_id)
            return Processed(Verdict.ACK, "duplicate", job, result, time.monotonic() - start, row.age_ms)

        await self._publish(job, result, publish)
        if result.status == "done":
            await self._after_finish(job, result)
        return Processed(Verdict.ACK, result.status, job, result, time.monotonic() - start, row.age_ms)

    async def _after_finish(self, job: Job, result: JobResult) -> None:
        """Only after this delivery stored a "done" row; an error is logged, the row stays the result."""
        hook = getattr(self._handlers.get(job.kind), "after_finish", None)
        if hook is None:
            return
        try:
            await hook(job, result)
        except Exception:
            log.exception("job %s: after_finish failed (the row is written)", job.job_id)

    async def _run(self, job: Job, deadline: Deadline) -> JobResult:
        handler = self._handlers.get(job.kind)
        if handler is None:
            return JobResult(status="failed", error=f"unsupported_kind:{job.kind}")
        try:
            return await asyncio.wait_for(handler.handle(job, deadline), deadline.remaining() + self._grace_s)
        except asyncio.TimeoutError:
            log.error("job %s: %s handler overran its deadline", job.job_id, job.kind)
            return JobResult(status="failed", error="agent_timeout")
        except Exception:
            log.exception("job %s: %s handler crashed", job.job_id, job.kind)
            return JobResult(status="failed", error="internal_error")

    async def _bad_message(self, raw: Dict[str, Any], why: Exception, publish: Publish) -> Processed:
        """A message with a jobId but bad fields: close its row as failed."""
        job_id = raw.get("jobId")
        log.warning("bad job message (%s): %.200r", why, raw)
        if job_id is None:
            return Processed(Verdict.ACK, "bad_message")
        job = Job(job_id=str(job_id), kind=str(raw.get("kind") or "unknown"), skier_id=_int_or_zero(raw.get("skierID")),
                  server_id=raw.get("serverId"))
        result = JobResult(status="failed", error="bad_message")
        try:
            if await self._store.finish(job.job_id, result):
                await self._publish(job, result, publish)
        except Exception:
            log.exception("job %s: could not close the bad message's row; requeueing", job.job_id)
            return Processed(Verdict.RETRY, "db_error", job, result)
        return Processed(Verdict.ACK, "bad_message", job, result)

    @staticmethod
    async def _publish(job: Job, result: JobResult, publish: Publish) -> None:
        if not job.server_id:
            return
        try:
            await publish(job.server_id, result.to_message(job))
        except Exception:
            log.exception("job %s: publishing the answer failed (the row is written)", job.job_id)


def _int_or_zero(v: Any) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the adapter, job store, metrics and recap code</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent/src/ski_agent && cat worker/concierge_adapter.py worker/job_store.py worker/metrics.py recap/recap_handler.py recap/recap_facts.py recap/recap_template.py
```

Result:

```text
"""The "ask" job handler: runs the concierge orchestrator (concierge-service/app) for one job.

The conversation history turn is written by after_finish, which the worker calls only after it has stored the
job result (JobStore.finish returned True) with status "done", so history only holds answers the job row has.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import uuid
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

_CONCIERGE_DIR = str(Path(__file__).resolve().parents[1] / "concierge-service")
if _CONCIERGE_DIR not in sys.path:
    sys.path.insert(0, _CONCIERGE_DIR)

from app.agent.llm import ChatMessage, LLMReply, TokenUsage, ToolCall  # noqa: E402
from app.agent.orchestrator import AgentLimits, ConciergeOrchestrator  # noqa: E402
from app.agent.factory import build_orchestrator  # noqa: E402
from app.memory.history import ConversationHistory  # noqa: E402
from app.models.schemas import ConciergeJob, ConciergeJobResult  # noqa: E402
from app.retrieval.resort_rag import ResortRetriever  # noqa: E402

from ski_agent.gateway.resilient_llm_client import ResilientLlmClient  # noqa: E402
from ski_agent.shared.deadline import AGENT_SLA_S, Deadline  # noqa: E402
from ski_agent.shared.errors import LlmUnavailable  # noqa: E402
from ski_agent.shared.job import Job, JobResult, UsageMeter  # noqa: E402
from ski_agent.tools.tool_registry import ToolContext, ToolRegistry  # noqa: E402

log = logging.getLogger(__name__)


@dataclass
class _JobScope:
    job: Job
    deadline: Deadline
    meter: UsageMeter
    llm_unavailable: Optional[str] = None    # the last LlmUnavailable reason


_SCOPE: ContextVar[_JobScope] = ContextVar("concierge_job_scope")


class ResilientAgentLlm:
    """AgentLLM over ResilientLlmClient, using the current job's deadline and usage meter."""

    def __init__(self, client: ResilientLlmClient):
        self._client = client

    async def complete(self, messages: List[ChatMessage], tools: List[Dict[str, Any]]) -> LLMReply:
        scope = _SCOPE.get()
        tokens_in, tokens_out = scope.meter.tokens_in, scope.meter.tokens_out
        try:
            reply = await self._client.chat([to_openai_message(m) for m in messages], scope.deadline, scope.meter,
                                            tools=tools or None)
        except LlmUnavailable as e:
            scope.llm_unavailable = e.reason
            raise
        return LLMReply(content=reply.content,
                        tool_calls=[to_tool_call(c) for c in reply.tool_calls or []],
                        usage=TokenUsage(prompt_tokens=scope.meter.tokens_in - tokens_in,
                                         completion_tokens=scope.meter.tokens_out - tokens_out),
                        finish_reason=reply.finish_reason)


class ConciergeAdapter:
    def __init__(self, orchestrator: ConciergeOrchestrator, history: Optional[ConversationHistory] = None,
                 history_timeout_s: Optional[float] = None):
        self._orchestrator = orchestrator
        self._history = history
        self._history_timeout_s = history_timeout_s

    async def handle(self, job: Job, deadline: Deadline) -> JobResult:
        if not job.question:
            return JobResult(status="failed", error="no_question")
        if not job.conversation_id:    # ski-server owns the conversation id; never substitute one
            return JobResult(status="failed", error="no_conversation_id")
        scope = _JobScope(job, deadline, UsageMeter())
        token = _SCOPE.set(scope)
        try:
            result = await self._orchestrator.run(to_concierge_job(job))
        finally:
            _SCOPE.reset(token)
        return to_job_result(result, scope)

    async def after_finish(self, job: Job, result: JobResult) -> None:
        """Save the question and answer to the conversation history. Called by the worker after JobStore.finish
        stored this result; does nothing unless it is "done" with an answer. A failed or slow save is logged, not
        raised: the job result is already stored."""
        if (self._history is None or result.status != "done" or not result.answer or not job.question
                or not job.conversation_id):
            return
        try:
            async with asyncio.timeout(self._history_timeout_s):
                await self._history.append_turn(job.conversation_id, job.skier_id, job.job_id, job.question,
                                                result.answer)
        except TimeoutError:
            log.warning("job %s: history save timed out after %ss; the job result is stored", job.job_id,
                        self._history_timeout_s)
        except Exception as e:
            log.warning("job %s: history save failed (%s); the job result is stored", job.job_id, type(e).__name__)


def build_concierge_adapter(llm: ResilientLlmClient, tools: ToolRegistry, history: ConversationHistory,
                            retriever: ResortRetriever, sla_s: float = AGENT_SLA_S) -> ConciergeAdapter:
    """Also registers search_resort_info in `tools`."""
    orchestrator = build_orchestrator(ResilientAgentLlm(llm), history=history, retriever=retriever, registry=tools,
                                      tool_context=_tool_context, agent_limits=AgentLimits(job_deadline_s=sla_s))
    return ConciergeAdapter(orchestrator, history, orchestrator.limits.history_timeout_s)


def _tool_context(job: ConciergeJob, job_deadline_s: float) -> ToolContext:
    scope = _SCOPE.get()
    return ToolContext(job=scope.job, deadline=scope.deadline)


def to_concierge_job(job: Job) -> ConciergeJob:
    """The job's conversationId exactly as ski-server sent it (ski-server owns it); handle() rejects a job without one."""
    return ConciergeJob(job_id=job.job_id, conversation_id=job.conversation_id,
                        question=job.question or "", skier_id=str(job.skier_id),
                        resort_id=None if job.resort_id is None else str(job.resort_id), day_id=job.day_id)


def to_job_result(r: ConciergeJobResult, scope: _JobScope) -> JobResult:
    if r.status == "completed":
        if r.error:
            log.warning("job %s: %s", r.job_id, r.error)
        return JobResult(status="done", answer=r.answer, usage=scope.meter)
    if r.status == "degraded":   # facts-only answer: the model was unavailable
        log.warning("job %s: degraded answer (%s)", r.job_id, r.trace.fallback_reason)
        return JobResult(status="done", answer=r.answer, degraded=True,
                         fallback_reason=r.trace.fallback_reason, usage=scope.meter)
    log.warning("job %s: %s: %s", r.job_id, r.status, r.error)
    if r.status == "llm_error" and scope.llm_unavailable:
        return JobResult(status="failed", error=f"llm_unavailable:{scope.llm_unavailable}", usage=scope.meter)
    return JobResult(status="failed", error=r.status, usage=scope.meter)


def to_openai_message(m: ChatMessage) -> Dict[str, Any]:
    d: Dict[str, Any] = {"role": m.role, "content": m.content}
    if m.tool_calls:
        d["tool_calls"] = [{"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                           for c in m.tool_calls]
    if m.tool_call_id is not None:
        d["tool_call_id"] = m.tool_call_id
    return d


def to_tool_call(c: Dict[str, Any]) -> ToolCall:
    fn = c["function"]
    args = fn.get("arguments")
    return ToolCall(id=c.get("id") or f"call_{uuid.uuid4().hex[:8]}", name=fn["name"],
                    arguments=args if isinstance(args, str) else json.dumps(args or {}))
"""Updates the concierge_job row that ski-server inserted.

    begin(job_id)           queued -> running; returns the status found and the job's age
    finish(job_id, result)  queued/running -> done/failed; True only for the call that changed the row

Timestamps come from the database clock. Database errors are raised.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from psycopg_pool import AsyncConnectionPool

from ski_agent.shared.job import JobResult

_NOW_MS = "(EXTRACT(EPOCH FROM clock_timestamp()) * 1000)::bigint"

_BEGIN = (f"UPDATE concierge_job SET status = 'running', started_ms = {_NOW_MS} "
          f"WHERE job_id = %s AND status = 'queued' RETURNING {_NOW_MS} - created_ms")

_PEEK = f"SELECT status, {_NOW_MS} - created_ms FROM concierge_job WHERE job_id = %s"

_FINISH = (f"UPDATE concierge_job SET status = %s, answer = %s, degraded = %s, fallback_reason = %s, error = %s, "
           f"llm_calls = %s, retries = %s, tokens_in = %s, tokens_out = %s, cost_usd = %s, finished_ms = {_NOW_MS} "
           f"WHERE job_id = %s AND status IN ('queued', 'running')")

FINISHED = ("done", "failed")


@dataclass(frozen=True)
class JobRow:
    status: str     # status before begin(): queued | running | done | failed
    age_ms: int     # now - created_ms, on the database clock

    @property
    def finished(self) -> bool:
        """Already done or failed."""
        return self.status in FINISHED


class JobStore:
    def __init__(self, pool: AsyncConnectionPool):
        self._pool = pool

    @staticmethod
    async def open(conninfo: str, max_size: int = 8, timeout_s: float = 5.0,
                   statement_timeout_ms: int = 3000) -> "JobStore":
        """conninfo like "host=[REDACTED: private IP] dbname=ski user=... password=...". Statements and pool waits time out."""
        pool = AsyncConnectionPool(conninfo, min_size=1, max_size=max_size, timeout=timeout_s, open=False,
                                   kwargs={"autocommit": True,
                                           "options": f"-c statement_timeout={int(statement_timeout_ms)}"})
        await pool.open(wait=True, timeout=timeout_s)
        return JobStore(pool)

    @staticmethod
    async def from_env() -> "JobStore":
        return await JobStore.open(os.environ["AGENT_DB_DSN"],
                                   max_size=int(os.environ.get("AGENT_DB_POOL_SIZE", "8")))

    async def check_table(self) -> None:
        """Raise if concierge_job does not exist."""
        async with self._pool.connection() as conn:
            row = await (await conn.execute("SELECT to_regclass('concierge_job')")).fetchone()
        if row[0] is None:
            raise RuntimeError("table concierge_job not found: start ski-server first, it creates the table")

    async def begin(self, job_id: str) -> Optional[JobRow]:
        """Mark the job running. None when there is no row."""
        async with self._pool.connection() as conn:
            row = await (await conn.execute(_BEGIN, (job_id,))).fetchone()
            if row is not None:
                return JobRow("queued", int(row[0]))
            row = await (await conn.execute(_PEEK, (job_id,))).fetchone()   # not queued
        return None if row is None else JobRow(row[0], int(row[1]))

    async def finish(self, job_id: str, result: JobResult) -> bool:
        """Write the final row. False if the job was already finished."""
        u = result.usage
        async with self._pool.connection() as conn:
            cur = await conn.execute(_FINISH, (result.status, result.answer, result.degraded, result.fallback_reason,
                                               result.error, u.llm_calls, u.retries, u.tokens_in, u.tokens_out,
                                               round(u.cost_usd, 6), job_id))
            return cur.rowcount == 1

    async def close(self) -> None:
        await self._pool.close()
"""Metrics files of one worker process, one JSON object per line:

  jobs-<worker>.jsonl      one line per processed message (JobLog)
  samples-<worker>.jsonl   one line every few seconds: queue depth, jobs in flight, breaker state (Sampler)

Lines are written by a background thread, so a slow disk never blocks the event loop.
"""
from __future__ import annotations

import asyncio
import json
import logging
import logging.handlers
import os
import queue
import socket
import time
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional

from ski_agent.worker.job_processor import Processed

log = logging.getLogger(__name__)


def worker_id() -> str:
    return f"{socket.gethostname()}-{os.getpid()}"


class MetricsFiles:
    """The two files of this process. close() writes out every queued line."""

    def __init__(self, directory: str, worker: Optional[str] = None):
        self.worker = worker or worker_id()
        Path(directory).mkdir(parents=True, exist_ok=True)
        self.jobs_path = Path(directory) / f"jobs-{self.worker}.jsonl"
        self.samples_path = Path(directory) / f"samples-{self.worker}.jsonl"
        self._queue: "queue.Queue[logging.LogRecord]" = queue.Queue()
        self._handlers: List[logging.Handler] = []
        self.jobs = self._logger("jobs", self.jobs_path)
        self.samples = self._logger("samples", self.samples_path)
        self._listener = logging.handlers.QueueListener(self._queue, _ByLogger(self._handlers),
                                                        respect_handler_level=False)
        self._listener.start()

    def _logger(self, name: str, path: Path) -> logging.Logger:
        logger = logging.getLogger(f"ski_agent.metrics.{name}.{id(self)}")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        logger.handlers = [logging.handlers.QueueHandler(self._queue)]
        handler = logging.FileHandler(path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(message)s"))
        handler.set_name(logger.name)
        self._handlers.append(handler)
        return logger

    def close(self) -> None:
        self._listener.stop()
        for h in self._handlers:
            h.close()


class _ByLogger(logging.Handler):
    """Sends each record to the file of the logger that made it."""

    def __init__(self, handlers: List[logging.Handler]):
        super().__init__()
        self._handlers = handlers

    def handle(self, record: logging.LogRecord) -> bool:
        for h in self._handlers:
            if h.get_name() == record.name:
                h.handle(record)
        return True


def _line(logger: logging.Logger, row: Dict[str, Any]) -> None:
    logger.info(json.dumps(row, separators=(",", ":")))


class JobLog:
    """One line per processed message."""

    def __init__(self, files: MetricsFiles, clock: Callable[[], float] = time.time):
        self._files = files
        self._clock = clock

    def record(self, p: Processed) -> None:
        r, job = p.result, p.job
        _line(self._files.jobs, {
            "ts": round(self._clock(), 3),                 # when the job finished here
            "worker": self._files.worker,
            "job": job.job_id if job else None,
            "kind": job.kind if job else None,
            "outcome": p.outcome,                          # done | failed | duplicate | no_row | bad_message | ...
            "degraded": bool(r and r.degraded),
            "reason": (r.fallback_reason or r.error) if r else None,
            "queue_wait_ms": p.queue_wait_ms,
            "run_ms": round(p.latency_s * 1000, 1),
            "llm_calls": r.usage.llm_calls if r else 0,
            "retries": r.usage.retries if r else 0,
            "tokens_in": r.usage.tokens_in if r else 0,
            "tokens_out": r.usage.tokens_out if r else 0,
            "cost_usd": round(r.usage.cost_usd, 8) if r else 0.0,
        })


class Sampler:
    """Every interval_s: queue depth, jobs in flight, and the model gateway's breaker and counters."""

    def __init__(self, files: MetricsFiles, queue_depth: Callable[[], Awaitable[Optional[int]]],
                 in_flight: Callable[[], int], llm_stats: Callable[[], Dict[str, Any]], prefetch: int,
                 interval_s: float = 2.0, clock: Callable[[], float] = time.time):
        self._files = files
        self._queue_depth = queue_depth
        self._in_flight = in_flight
        self._llm_stats = llm_stats
        self._prefetch = prefetch
        self._interval_s = interval_s
        self._clock = clock

    async def sample(self) -> None:
        try:
            depth = await self._queue_depth()
        except Exception as e:
            log.warning("queue depth unavailable: %s", type(e).__name__)
            depth = None
        stats = self._llm_stats()
        breaker = stats.get("breaker", {})
        _line(self._files.samples, {
            "ts": round(self._clock(), 3),
            "worker": self._files.worker,
            "queue_depth": depth,                          # messages waiting, not yet delivered to any worker
            "in_flight": self._in_flight(),
            "prefetch": self._prefetch,
            "breaker": breaker.get("state"),
            "breaker_failure_rate": breaker.get("failure_rate"),
            "breaker_rejected": breaker.get("rejected"),   # calls refused while open, since start
            "llm_attempts": stats.get("attempts", {}),     # attempt outcomes since start
            "llm_give_ups": stats.get("give_ups", {}),     # give-up reasons since start
        })

    async def run(self, stop: asyncio.Event) -> None:
        while not stop.is_set():
            await self.sample()
            try:
                await asyncio.wait_for(stop.wait(), self._interval_s)
            except asyncio.TimeoutError:
                pass
        await self.sample()
"""The end-of-day recap agent (kind = "recap"). Implements JobHandler.

The inputs are fixed (one skier, one day), so the model does not choose tools: the flow is fixed and makes at most
one model call. That keeps a recap's latency and cost predictable (a tradeoff to state against the concierge's free
agent loop). handle() is async, like the shared ToolRegistry and ResilientLlmClient; the store is blocking (psycopg2),
so its calls run in a worker thread.

  1. tool get_skier_stats(job.skier_id)
       not found        -> done, "no rides yet" text, cost 0
       tool error       -> failed, error="stats_unavailable:<reason>" (no facts = no answer)
  2. day = job.day_id, or the latest day with rides
     a full recap of (skier, day) is already stored -> return it (cost 0: the recap's cache)
  3. base = facts_sentence(compute_facts(...))
  4. one model call (no tools)
       ok             -> answer = base + narrative
       LlmUnavailable -> answer = base, degraded, fallback_reason = why
  5. save (idempotent upsert); a failed save is logged and does not fail the job

The worker (jobs/, later) does the SLA check, the concierge_job write, the answer message and the ack.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Optional

from ski_agent.shared.errors import LlmUnavailable
from ski_agent.shared.job import Job, JobResult, UsageMeter
from ski_agent.recap.recap_facts import LiftNamer, compute_facts, pick_day
from ski_agent.recap.recap_store import RecapStore, StoredRecap
from ski_agent.recap.recap_template import facts_sentence, llm_messages, no_rides_text
from ski_agent.shared.deadline import Deadline
from ski_agent.gateway.resilient_llm_client import ResilientLlmClient
from ski_agent.tools.tool_registry import ToolContext, ToolRegistry
from ski_agent.tools.tool_specs import GET_SKIER_STATS

log = logging.getLogger(__name__)


class RecapHandler:
    def __init__(self, tools: ToolRegistry, llm: ResilientLlmClient, store: RecapStore,
                 lift_namer: Optional[LiftNamer] = None):
        self._tools = tools
        self._llm = llm
        self._store = store
        self._lift_namer = lift_namer

    async def handle(self, job: Job, deadline: Deadline) -> JobResult:
        meter = UsageMeter()
        ctx = ToolContext(job=job, deadline=deadline)

        # 1. facts
        stats = await self._tools.execute(GET_SKIER_STATS, {"skierID": job.skier_id}, ctx)
        if not stats.ok:
            return JobResult(status="failed", error=f"stats_unavailable:{stats.error}", usage=meter)
        day = None if stats.not_found else pick_day(stats.data or {}, job.day_id)
        if day is None:
            return JobResult(status="done", answer=no_rides_text(job.skier_id), usage=meter)

        # 2. already done?
        stored = await self._safe_get(job.skier_id, day)
        if stored is not None and not stored.degraded:
            return JobResult(status="done", answer=stored.answer, usage=meter)

        # 3 + 4. facts sentence, then the narrative
        facts = compute_facts(stats.data or {}, day, self._lift_namer)
        base = facts_sentence(facts)
        degraded, reason = False, None
        try:
            reply = await self._llm.chat(llm_messages(facts), deadline, meter)
            narrative = (reply.content or "").strip()
            if not narrative:
                degraded, reason = True, "empty_llm_reply"
        except LlmUnavailable as e:
            narrative, degraded, reason = "", True, e.reason
        answer = base if degraded else f"{base}\n\n{narrative}"

        # 5. save once
        try:
            await asyncio.to_thread(self._store.save, StoredRecap(job.skier_id, day, answer, degraded, reason), meter)
        except Exception:
            log.exception("job %s: saving the recap of skier %s day %s failed", job.job_id, job.skier_id, day)

        return JobResult(status="done", answer=answer, degraded=degraded, fallback_reason=reason, usage=meter)

    async def _safe_get(self, skier_id: int, day: int) -> Optional[StoredRecap]:
        try:
            return await asyncio.to_thread(self._store.get, skier_id, day)
        except Exception:
            log.exception("reading the stored recap of skier %s day %s failed; recomputing", skier_id, day)
            return None
"""Turn the stats JSON into the facts of a recap. Pure functions, no I/O.

Numbers are computed here, never by the model: the mock returns canned text, and a real model can get arithmetic wrong.

Data limits (ski-server StatsDao.skierStatsFresh):
- perResortDay has runs and vertical per (resort, day); a skier can ride two resorts on one day, so sum per day
- favoriteLift is over ALL days (the API has no per-day lift), so the text says "favorite lift", not "today's"
- lift names are not in lift_vertical.json: a LiftNamer (e.g. from the concierge's resort corpus) gives them, else "Lift 12"
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

LiftNamer = Callable[[int], Optional[str]]   # lift id -> "Summit Express", or None if unknown


@dataclass(frozen=True)
class RecapFacts:
    skier_id: int
    day_id: int                   # the day being recapped
    day_runs: int
    day_vertical: int
    day_resorts: List[int]
    season_runs: int
    season_vertical: int
    season_days: int              # distinct days with rides
    best_day_id: int
    best_day_vertical: int
    favorite_lift_id: Optional[int]
    favorite_lift_name: Optional[str]
    favorite_lift_runs: int

    @property
    def rode_that_day(self) -> bool:
        return self.day_runs > 0

    def as_prompt_dict(self) -> Dict[str, Any]:
        """Compact form for the model prompt (short on purpose: the mock bills input as len(prompt)//4 tokens)."""
        d: Dict[str, Any] = {"day": self.day_id, "dayRuns": self.day_runs, "dayVerticalFt": self.day_vertical,
                             "seasonRuns": self.season_runs, "seasonVerticalFt": self.season_vertical,
                             "seasonDays": self.season_days, "bestDay": self.best_day_id,
                             "bestDayVerticalFt": self.best_day_vertical}
        if self.favorite_lift_name:
            d["favoriteLift"] = self.favorite_lift_name
            d["favoriteLiftRuns"] = self.favorite_lift_runs
        return d


def _rows(stats: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [r for r in (stats.get("perResortDay") or []) if r.get("dayID") is not None]


def pick_day(stats: Dict[str, Any], requested_day: Optional[int]) -> Optional[int]:
    """The day to recap: the requested day (batch recap of day D), else the latest day with rides (on-demand).
    None when the skier has no rides at all."""
    rows = _rows(stats)
    if not rows:
        return None
    if requested_day is not None:
        return int(requested_day)
    return max(int(r["dayID"]) for r in rows)


def compute_facts(stats: Dict[str, Any], day_id: int, lift_namer: Optional[LiftNamer] = None) -> RecapFacts:
    rows = _rows(stats)
    runs_by_day: Dict[int, int] = {}
    vert_by_day: Dict[int, int] = {}
    resorts_by_day: Dict[int, set] = {}
    for r in rows:
        d = int(r["dayID"])
        runs_by_day[d] = runs_by_day.get(d, 0) + int(r.get("runs") or 0)
        vert_by_day[d] = vert_by_day.get(d, 0) + int(r.get("vertical") or 0)
        resorts_by_day.setdefault(d, set()).add(int(r["resortID"]))

    if vert_by_day:
        best_day = min(vert_by_day, key=lambda d: (-vert_by_day[d], d))   # most vertical; tie -> earliest day
        best_vert = vert_by_day[best_day]
    else:
        best_day, best_vert = day_id, 0

    lift_id = stats.get("favoriteLift")
    lift_name = None
    if lift_id is not None:
        lift_id = int(lift_id)
        lift_name = (lift_namer(lift_id) if lift_namer else None) or f"Lift {lift_id}"

    return RecapFacts(
        skier_id=int(stats.get("skierID") or 0),
        day_id=int(day_id),
        day_runs=runs_by_day.get(day_id, 0),
        day_vertical=vert_by_day.get(day_id, 0),
        day_resorts=sorted(resorts_by_day.get(day_id, set())),
        season_runs=int(stats.get("totalRuns") if stats.get("totalRuns") is not None else sum(runs_by_day.values())),
        season_vertical=int(stats.get("totalVertical") if stats.get("totalVertical") is not None
                            else sum(vert_by_day.values())),
        season_days=len(runs_by_day),
        best_day_id=best_day,
        best_day_vertical=best_vert,
        favorite_lift_id=lift_id,
        favorite_lift_name=lift_name,
        favorite_lift_runs=int(stats.get("favoriteLiftRuns") or 0),
    )
"""Text built from facts only, no model. It opens every recap, and it is the whole recap when degraded
(the assignment's fallback option "stats only, no narrative").
"""
from __future__ import annotations

import json
from typing import Any, Dict, List

from ski_agent.recap.recap_facts import RecapFacts

SYSTEM_PROMPT = ("You write a skier's end-of-day recap in 2-3 upbeat sentences. "
                 "Use only the numbers given; do not invent or change any number.")


def facts_sentence(f: RecapFacts) -> str:
    """e.g. "On day 12 you skied 14,000 vertical feet across 22 runs at resort 3; your favorite lift is
    Summit Express (15 runs). Season so far: 51,000 vertical feet and 80 runs over 4 days; your best day was day 9
    with 18,000 feet." """
    parts: List[str] = []
    if f.rode_that_day:
        where = ""
        if len(f.day_resorts) == 1:
            where = f" at resort {f.day_resorts[0]}"
        elif f.day_resorts:
            where = " at resorts " + ", ".join(str(r) for r in f.day_resorts)
        first = f"On day {f.day_id} you skied {f.day_vertical:,} vertical feet across {_n(f.day_runs, 'run')}{where}"
    else:
        first = f"You did not ride on day {f.day_id}"
    if f.favorite_lift_name:
        first += f"; your favorite lift is {f.favorite_lift_name} ({_n(f.favorite_lift_runs, 'run')})"
    parts.append(first + ".")
    parts.append(f"Season so far: {f.season_vertical:,} vertical feet and {_n(f.season_runs, 'run')} over "
                 f"{_n(f.season_days, 'day')}; your best day was day {f.best_day_id} with "
                 f"{f.best_day_vertical:,} feet.")
    return " ".join(parts)


def no_rides_text(skier_id: int) -> str:
    """404 or empty stats: still status "done" (handshake 2b), not "failed"."""
    return f"Skier {skier_id} has no rides yet, so there is nothing to recap."


def llm_messages(f: RecapFacts) -> List[Dict[str, Any]]:
    """The narrative prompt. No tools are sent, so the mock never answers with a tool_call: a recap is at most one
    model call, which keeps its latency and cost predictable."""
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(f.as_prompt_dict(), separators=(",", ":"))},
    ]


def _n(k: int, word: str) -> str:
    return f"{k:,} {word}" + ("" if k == 1 else "s")
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the agent team&#x27;s load-test analysis scripts</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent && cat scripts/analyze.py scripts/collect_run.sh
```

Result:

````text
#!/usr/bin/env python3
"""The numbers and graphs of one load-test run.

    python scripts/analyze.py runs/<name> [--bucket-s 5] [--since TS --until TS] [--no-post-check]

Reads from the run folder:
  results.jtl          JMeter results (CSV). Optional. Rows labelled post_* are not load: they are left out of every
                       number, and a successful post_recap row is required unless --no-post-check.
  jobs-*.jsonl         the workers' job lines
  samples-*.jsonl      the workers' samples
  sample_recap*        optional: the post_recap answer, copied into the report

The measured window is the time of the JMeter load rows (or --since/--until, or everything). A job belongs to the
run when it was created inside the window.

Writes runs/<name>/report/: summary.md, summary.json, timeseries.csv, and graphs (*.png) when matplotlib is installed.
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import math
import os
import sys
from collections import Counter, defaultdict
from typing import Any, Dict, Iterable, List, Optional, Tuple

SERVED = ("done", "failed")              # outcomes of jobs that ran; the rest (duplicate, no_row, ...) are not counted
BREAKER_LEVEL = {"closed": 0, "half_open": 1, "open": 2}


class RunError(Exception):
    pass


# ---- reading ----

def read_jsonl(pattern: str) -> List[Dict[str, Any]]:
    rows = []
    for path in sorted(glob.glob(pattern)):
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    print(f"warning: {path}:{n} is not JSON; skipped", file=sys.stderr)
    return rows


def read_jtl(path: str) -> List[Dict[str, Any]]:
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                start = int(r["timeStamp"]) / 1000.0
                elapsed = int(r["elapsed"])
            except (KeyError, ValueError):
                raise RunError(f"{path} is not a JMeter CSV result file (needs timeStamp, elapsed, label, success)")
            rows.append({"start": start, "end": start + elapsed / 1000.0, "elapsed_ms": elapsed,
                         "label": r.get("label", ""), "code": r.get("responseCode", ""),
                         "success": r.get("success", "").lower() == "true",
                         "message": r.get("failureMessage") or r.get("responseMessage") or ""})
    return rows


def created_at(job: Dict[str, Any]) -> float:
    """When the server created the job: finish time minus time in the worker minus time in the queue."""
    return job["ts"] - (job.get("run_ms") or 0) / 1000.0 - (job.get("queue_wait_ms") or 0) / 1000.0


# ---- statistics ----

def percentile(values: List[float], p: float) -> Optional[float]:
    """Nearest-rank percentile."""
    if not values:
        return None
    s = sorted(values)
    return s[max(0, math.ceil(p / 100.0 * len(s)) - 1)]


def dist(values: List[float]) -> Dict[str, Optional[float]]:
    return {"n": len(values), "avg": round(sum(values) / len(values), 1) if values else None,
            "p50": percentile(values, 50), "p95": percentile(values, 95), "p99": percentile(values, 99),
            "max": max(values) if values else None}


def agent_summary(jobs: List[Dict[str, Any]], seconds: float) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    by_kind: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for j in jobs:
        by_kind[j.get("kind") or "unknown"].append(j)
    for kind, rows in sorted(by_kind.items()):
        served = [j for j in rows if j.get("outcome") in SERVED]
        done = [j for j in served if j["outcome"] == "done"]
        degraded = [j for j in done if j.get("degraded")]
        cost = sum(j.get("cost_usd") or 0.0 for j in served)
        out[kind] = {
            "outcomes": dict(Counter(j.get("outcome") for j in rows)),
            "jobs": len(served),
            "done": len(done),
            "failed": len(served) - len(done),
            "degraded": len(degraded),
            "degraded_share": round(len(degraded) / len(done), 4) if done else None,
            "reasons": dict(Counter(j.get("reason") for j in served if j.get("reason"))),
            "throughput_per_s": round(len(done) / seconds, 2) if seconds > 0 else None,
            "agent_latency_ms": dist([(j.get("queue_wait_ms") or 0) + (j.get("run_ms") or 0) for j in served]),
            "queue_wait_ms": dist([j["queue_wait_ms"] for j in served if j.get("queue_wait_ms") is not None]),
            "run_ms": dist([j.get("run_ms") or 0 for j in served]),
            "llm_calls": sum(j.get("llm_calls") or 0 for j in served),
            "retries": sum(j.get("retries") or 0 for j in served),
            "tokens_in": sum(j.get("tokens_in") or 0 for j in served),
            "tokens_out": sum(j.get("tokens_out") or 0 for j in served),
            "cost_usd": round(cost, 6),
            "cost_per_1k_usd": round(cost / len(served) * 1000, 4) if served else None,
        }
    return out


def jmeter_summary(rows: List[Dict[str, Any]], seconds: float) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    by_label: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_label[r["label"]].append(r)
    for label, rs in sorted(by_label.items()):
        errors = [r for r in rs if not r["success"]]
        out[label] = {
            "requests": len(rs),
            "errors": len(errors),
            "error_rate": round(len(errors) / len(rs), 4),
            "codes": dict(Counter(r["code"] for r in rs)),
            "throughput_per_s": round(len(rs) / seconds, 2) if seconds > 0 else None,
            "latency_ms": dist([float(r["elapsed_ms"]) for r in rs]),
        }
    return out


def samples_summary(samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    depths = [s["queue_depth"] for s in samples if s.get("queue_depth") is not None]
    states = Counter(s.get("breaker") for s in samples if s.get("breaker"))
    total = sum(states.values())
    return {"samples": len(samples), "workers": len({s.get("worker") for s in samples}),
            "queue_depth": dist([float(d) for d in depths]),
            "breaker_time_share": {k: round(v / total, 4) for k, v in sorted(states.items())} if total else {}}


# ---- over time ----

def timeseries(jobs, samples, jtl, start: float, end: float, bucket_s: float) -> List[Dict[str, Any]]:
    n = max(1, math.ceil((end - start) / bucket_s))
    buckets = [{"t_s": round(i * bucket_s, 1), "jobs_done": 0, "jobs_degraded": 0, "jobs_failed": 0,
                "queue_depth": None, "in_flight": None, "workers_open": None, "breaker": None,
                "jmeter_requests": 0, "jmeter_errors": 0, "jmeter_p50_ms": None, "jmeter_p95_ms": None}
               for i in range(n)]

    def at(ts: float) -> Optional[Dict[str, Any]]:
        i = int((ts - start) // bucket_s)
        return buckets[i] if 0 <= i < n else None

    for j in jobs:
        b = at(j["ts"])
        if b is None or j.get("outcome") not in SERVED:
            continue
        if j["outcome"] == "failed":
            b["jobs_failed"] += 1
        else:
            b["jobs_done"] += 1
            b["jobs_degraded"] += 1 if j.get("degraded") else 0

    per_bucket: Dict[int, Dict[str, Dict[str, Any]]] = defaultdict(dict)    # bucket -> worker -> last sample
    for s in sorted(samples, key=lambda s: s["ts"]):
        i = int((s["ts"] - start) // bucket_s)
        if 0 <= i < n:
            per_bucket[i][s.get("worker")] = s
    for i, by_worker in per_bucket.items():
        last = list(by_worker.values())
        depths = [s["queue_depth"] for s in last if s.get("queue_depth") is not None]
        levels = [BREAKER_LEVEL.get(s.get("breaker"), 0) for s in last]
        buckets[i]["queue_depth"] = max(depths) if depths else None       # one queue: every worker sees it
        buckets[i]["in_flight"] = sum(s.get("in_flight") or 0 for s in last)
        buckets[i]["workers_open"] = sum(1 for s in last if s.get("breaker") == "open")
        buckets[i]["breaker"] = max(levels) if levels else None           # the worst worker

    elapsed: Dict[int, List[float]] = defaultdict(list)
    for r in jtl:
        b = at(r["start"])
        if b is None:
            continue
        b["jmeter_requests"] += 1
        b["jmeter_errors"] += 0 if r["success"] else 1
        elapsed[int((r["start"] - start) // bucket_s)].append(float(r["elapsed_ms"]))
    for i, vs in elapsed.items():
        buckets[i]["jmeter_p50_ms"] = percentile(vs, 50)
        buckets[i]["jmeter_p95_ms"] = percentile(vs, 95)
    return buckets


# ---- output ----

def fmt(v: Any) -> str:
    if v is None:
        return "-"
    if isinstance(v, float):
        return f"{v:,.4f}".rstrip("0").rstrip(".") if abs(v) < 1 else f"{v:,.1f}"
    return f"{v:,}" if isinstance(v, int) else str(v)


def markdown(summary: Dict[str, Any], sample_recap: Optional[str]) -> str:
    w = summary["window"]
    lines = [f"# Run {summary['run']}", "",
             f"Window: {w['seconds']:.0f} s ({w['source']}); {summary['samples']['workers']} worker(s).", ""]
    if summary["jmeter"]:
        lines += ["## Client (JMeter)", "",
                  "| label | requests | error rate | p50 ms | p95 ms | p99 ms | req/s | codes |",
                  "|---|---|---|---|---|---|---|---|"]
        for label, s in summary["jmeter"].items():
            d = s["latency_ms"]
            lines.append(f"| {label} | {fmt(s['requests'])} | {s['error_rate']:.2%} | {fmt(d['p50'])} | "
                         f"{fmt(d['p95'])} | {fmt(d['p99'])} | {fmt(s['throughput_per_s'])} | "
                         f"{', '.join(f'{k}: {v}' for k, v in sorted(s['codes'].items()))} |")
        lines.append("")
    lines += ["## Agent", "",
              "| kind | jobs | done | failed | degraded | p50 ms | p95 ms | p99 ms | queue wait p95 ms | done/s | "
              "model calls | retries | cost per 1K |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for kind, s in summary["agent"].items():
        d = s["agent_latency_ms"]
        share = f" ({s['degraded_share']:.1%})" if s["degraded_share"] is not None else ""
        lines.append(f"| {kind} | {fmt(s['jobs'])} | {fmt(s['done'])} | {fmt(s['failed'])} | "
                     f"{fmt(s['degraded'])}{share} | {fmt(d['p50'])} | {fmt(d['p95'])} | {fmt(d['p99'])} | "
                     f"{fmt(s['queue_wait_ms']['p95'])} | {fmt(s['throughput_per_s'])} | {fmt(s['llm_calls'])} | "
                     f"{fmt(s['retries'])} | ${s['cost_per_1k_usd'] if s['cost_per_1k_usd'] is not None else '-'} |")
    lines.append("")
    for kind, s in summary["agent"].items():
        if s["reasons"]:
            lines.append(f"- {kind} degraded/failed reasons: "
                         + ", ".join(f"{k} {v}" for k, v in sorted(s["reasons"].items(), key=lambda kv: -kv[1])))
    smp = summary["samples"]
    lines += ["", "## Queue and breaker", "",
              f"- Queue depth: avg {fmt(smp['queue_depth']['avg'])}, p95 {fmt(smp['queue_depth']['p95'])}, "
              f"max {fmt(smp['queue_depth']['max'])}",
              "- Breaker time share: " + (", ".join(f"{k} {v:.1%}" for k, v in smp["breaker_time_share"].items())
                                          or "no samples")]
    if summary.get("post"):
        p = summary["post"]
        lines += ["", "## Sample recap (post_recap)", "", f"- {p['label']}: code {p['code']}, {p['elapsed_ms']} ms"]
    if sample_recap:
        lines += ["", "```", sample_recap.strip(), "```"]
    return "\n".join(lines) + "\n"


def graphs(series: List[Dict[str, Any]], out_dir: str) -> List[str]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed: no graphs (pip install matplotlib)", file=sys.stderr)
        return []
    t = [b["t_s"] for b in series]
    made = []

    def save(fig, name):
        path = os.path.join(out_dir, name)
        fig.tight_layout()
        fig.savefig(path, dpi=130)
        plt.close(fig)
        made.append(path)

    def plot(title, ylabel, lines, step=False):
        fig, ax = plt.subplots(figsize=(9, 3.2))
        for label, key in lines:
            ys = [b[key] for b in series]
            if all(y is None for y in ys):
                continue
            (ax.step if step else ax.plot)(t, [math.nan if y is None else y for y in ys], label=label,
                                           **({"where": "post"} if step else {}))
        ax.set_title(title)
        ax.set_xlabel("seconds since start")
        ax.set_ylabel(ylabel)
        ax.grid(alpha=0.3)
        if len(ax.get_lines()) > 1:
            ax.legend()
        return fig, ax

    fig, _ = plot("Queue depth (messages waiting)", "messages", [("queue depth", "queue_depth")])
    save(fig, "queue_depth.png")
    if any(b["jmeter_p50_ms"] is not None for b in series):
        fig, _ = plot("Client latency (JMeter)", "ms", [("p50", "jmeter_p50_ms"), ("p95", "jmeter_p95_ms")])
        save(fig, "latency.png")
    fig, ax = plot("Circuit breaker (worst worker)", "", [("state", "breaker")], step=True)
    ax.set_yticks([0, 1, 2])
    ax.set_yticklabels(["closed", "half open", "open"])
    save(fig, "breaker.png")
    for b in series:
        b["full"] = b["jobs_done"] - b["jobs_degraded"]
    fig, _ = plot("Agent jobs finished per bucket", "jobs",
                  [("done (full)", "full"), ("done (degraded)", "jobs_degraded"), ("failed", "jobs_failed")])
    save(fig, "jobs.png")
    return made


# ---- main ----

def analyze(run_dir: str, bucket_s: float = 5.0, since: Optional[float] = None, until: Optional[float] = None,
            post_check: bool = True) -> Tuple[Dict[str, Any], List[Dict[str, Any]], Optional[str]]:
    jtl_path = os.path.join(run_dir, "results.jtl")
    jtl_all = read_jtl(jtl_path) if os.path.exists(jtl_path) else []
    load = [r for r in jtl_all if not r["label"].startswith("post_")]
    post = [r for r in jtl_all if r["label"].startswith("post_")]
    jobs_all = read_jsonl(os.path.join(run_dir, "jobs-*.jsonl"))
    samples_all = read_jsonl(os.path.join(run_dir, "samples-*.jsonl"))
    if not jobs_all and not load:
        raise RunError(f"{run_dir}: no results.jtl and no jobs-*.jsonl")

    post_row = None
    if jtl_all and post_check:
        ok = [r for r in post if r["label"] == "post_recap" and r["success"]]
        if not ok:
            raise RunError("no successful post_recap row in results.jtl (the sample recap after the load); "
                           "use --no-post-check to analyze anyway")
        post_row = ok[-1]

    if since is not None or until is not None:
        start = since if since is not None else min(j["ts"] for j in jobs_all)
        end = until if until is not None else max(j["ts"] for j in jobs_all)
        source = "--since/--until"
    elif load:
        start, end, source = min(r["start"] for r in load), max(r["end"] for r in load), "JMeter load rows"
    else:
        start, end = min(created_at(j) for j in jobs_all), max(j["ts"] for j in jobs_all)
        source = "all job lines"
    seconds = max(end - start, 1e-9)

    jobs = [j for j in jobs_all if start <= created_at(j) < end]
    samples = [s for s in samples_all if start <= s["ts"] <= end]
    load = [r for r in load if start <= r["start"] < end]

    summary = {
        "run": os.path.basename(os.path.normpath(run_dir)),
        "window": {"start": start, "end": end, "seconds": round(seconds, 1), "source": source},
        "jmeter": jmeter_summary(load, seconds),
        "agent": agent_summary(jobs, seconds),
        "samples": samples_summary(samples),
        "post": ({"label": post_row["label"], "code": post_row["code"], "elapsed_ms": post_row["elapsed_ms"]}
                 if post_row else None),
    }
    series = timeseries(jobs, samples, load, start, end, bucket_s)
    recap_files = sorted(glob.glob(os.path.join(run_dir, "sample_recap*")))
    sample_recap = open(recap_files[-1], encoding="utf-8").read() if recap_files else None
    return summary, series, sample_recap


def write_report(run_dir: str, summary, series, sample_recap) -> str:
    out = os.path.join(run_dir, "report")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(out, "timeseries.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(series[0].keys()))
        w.writeheader()
        w.writerows(series)
    md = markdown(summary, sample_recap)
    with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
        f.write(md)
    graphs(series, out)
    return md


def main(argv: Optional[Iterable[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Numbers and graphs of one load-test run.")
    ap.add_argument("run_dir")
    ap.add_argument("--bucket-s", type=float, default=5.0, help="time-series bucket, seconds (default 5)")
    ap.add_argument("--since", type=float, help="window start, epoch seconds")
    ap.add_argument("--until", type=float, help="window end, epoch seconds")
    ap.add_argument("--no-post-check", action="store_true", help="do not require the post_recap row")
    a = ap.parse_args(list(argv) if argv is not None else None)
    try:
        summary, series, sample_recap = analyze(a.run_dir, a.bucket_s, a.since, a.until, not a.no_post_check)
    except RunError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(write_report(a.run_dir, summary, series, sample_recap))
    print(f"report: {os.path.join(a.run_dir, 'report')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
#!/usr/bin/env bash
# Copy the agent workers' metrics next to a JMeter result, then analyze the run.
#
#   scripts/collect_run.sh <run-dir> <agent-host> [<agent-host> ...]
#
# <run-dir> holds results.jtl (e.g. runs/healthy). Every jobs-*.jsonl and samples-*.jsonl of each host is copied in;
# analyze.py keeps only the jobs created during the JMeter load, so the workers need no restart between runs.
#
# Environment:
#   AGENT_SSH_USER      default ec2-user
#   AGENT_SSH_KEY       private key file (ssh -i); default: ssh's own
#   AGENT_METRICS_DIR   the workers' METRICS_DIR on the hosts; default ski-agent/logs (relative to the home folder)
#   PYTHON              default python3
set -euo pipefail

if [ $# -lt 2 ]; then
    echo "usage: $0 <run-dir> <agent-host> [<agent-host> ...]" >&2
    exit 2
fi
RUN_DIR=$1; shift
USER_NAME=${AGENT_SSH_USER:-ec2-user}
REMOTE_DIR=${AGENT_METRICS_DIR:-ski-agent/logs}
SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=10)
if [ -n "${AGENT_SSH_KEY:-}" ]; then SSH_OPTS+=(-i "$AGENT_SSH_KEY"); fi

mkdir -p "$RUN_DIR"
for host in "$@"; do
    echo "copying metrics from $host:$REMOTE_DIR"
    scp -q "${SSH_OPTS[@]}" "$USER_NAME@$host:$REMOTE_DIR/jobs-*.jsonl" "$USER_NAME@$host:$REMOTE_DIR/samples-*.jsonl" \
        "$RUN_DIR/"
done

"${PYTHON:-python3}" "$(dirname "$0")/analyze.py" "$RUN_DIR"
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
````

</details>

<details><summary>Tool call: Bash — Read the job types and the model gateway</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent && cat src/ski_agent/shared/job.py src/ski_agent/shared/deadline.py src/ski_agent/shared/retry_policy.py src/ski_agent/gateway/llm_api.py src/ski_agent/gateway/resilient_llm_client.py src/ski_agent/gateway/circuit_breaker.py
```

Result:

```text
"""Job and JobResult: the shapes shared by the worker, the concierge and the recap.

Field names follow HANDSHAKE_AGENT.md. The queue message uses camelCase (skierID, jobId); Python uses snake_case and
from_message() / to_message() map between them, so the wire format never changes.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class Job:
    job_id: str
    kind: str                          # "ask" | "recap"
    skier_id: int
    resort_id: Optional[int] = None
    day_id: Optional[int] = None
    question: Optional[str] = None
    server_id: Optional[str] = None    # routing key for concierge.results; None = do not notify
    conversation_id: Optional[str] = None  # sent by ski-server with every "ask" job (a UUID); absent for "recap"
    created_ms: Optional[int] = None   # not sent by ski-server yet (the worker can read it from concierge_job)

    @staticmethod
    def from_message(body: Dict[str, Any]) -> "Job":
        """Build a Job from the queue JSON. Raises ValueError for a message that cannot be a job."""
        try:
            return Job(
                job_id=str(body["jobId"]),
                kind=str(body["kind"]),
                skier_id=int(body["skierID"]),
                resort_id=_opt_int(body.get("resortID")),
                day_id=_opt_int(body.get("dayID")),
                question=body.get("question"),
                server_id=body.get("serverId"),
                conversation_id=body.get("conversationId"),
                created_ms=_opt_int(body.get("createdMs")),
            )
        except (KeyError, TypeError, ValueError) as e:
            raise ValueError(f"bad job message: {e!r}") from e


@dataclass
class UsageMeter:
    """Counters of one job, filled by ResilientLlmClient. One meter per job, never shared between jobs."""
    llm_calls: int = 0        # model calls that returned a completion (billed)
    retries: int = 0          # extra attempts after a failed one
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0


@dataclass
class JobResult:
    status: str                              # "done" (any readable answer, also degraded) | "failed" (no answer)
    answer: Optional[str] = None
    degraded: bool = False
    fallback_reason: Optional[str] = None    # "circuit_open" | "llm_timeout" | "rate_limited" | "llm_error" | "deadline"
    error: Optional[str] = None              # only when failed
    usage: UsageMeter = field(default_factory=UsageMeter)

    def to_message(self, job: Job) -> Dict[str, Any]:
        """The body sent to concierge.results (handshake section 5)."""
        return {
            "jobId": job.job_id, "kind": job.kind, "skierID": job.skier_id,
            "status": self.status, "answer": self.answer, "degraded": self.degraded,
            "fallbackReason": self.fallback_reason, "error": self.error,
            "llmCalls": self.usage.llm_calls, "retries": self.usage.retries,
            "tokensIn": self.usage.tokens_in, "tokensOut": self.usage.tokens_out,
            "costUsd": round(self.usage.cost_usd, 6),
        }


def _opt_int(v: Any) -> Optional[int]:
    return None if v is None else int(v)
"""The time budget of one job, passed down to every LLM and tool call.

Time chain (DESIGN_AND_OPTIMIZATIONS.md 5.4): one model call ~3 s < agent 12 s < server wait 15 s.
Every call uses timeout = min(its own cap, what is left), so no call can outlive the job.
"""
from __future__ import annotations

import time
from typing import Optional

AGENT_SLA_S = 12.0


class Deadline:
    def __init__(self, expires_at_monotonic: float):
        self._expires_at = expires_at_monotonic

    @staticmethod
    def after(seconds: float) -> "Deadline":
        return Deadline(time.monotonic() + seconds)

    @staticmethod
    def from_created_ms(created_ms: Optional[int], sla_s: float = AGENT_SLA_S) -> "Deadline":
        """Budget counted from when the server accepted the job, so the time it waited in the queue counts too.
        created_ms is wall-clock epoch ms (from another machine); it is converted once to a monotonic expiry."""
        if created_ms is None:
            return Deadline.after(sla_s)
        left = created_ms / 1000.0 + sla_s - time.time()
        return Deadline(time.monotonic() + left)

    def remaining(self) -> float:
        return max(0.0, self._expires_at - time.monotonic())

    def expired(self) -> bool:
        return self.remaining() <= 0.0

    def cap(self, per_call_timeout_s: float) -> float:
        """Timeout for the next call: never longer than what is left."""
        return min(per_call_timeout_s, self.remaining())
"""Retry with exponential backoff; honour Retry-After. Shared by the LLM client and the ski-server client.

Assignment: "Retry with exponential backoff on transient failures (500s); respect Retry-After on 429s."
The mock LLM sends Retry-After: 1 on every 429 and nothing on 500. ski-server sends Retry-After on 429 and 503.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Optional

from ski_agent.shared.errors import TransientError


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3          # first try + 2 retries
    base_delay_s: float = 0.2
    max_delay_s: float = 2.0
    jitter: float = 0.5            # +-50%, so many workers do not retry in lockstep
    rng: random.Random = field(default_factory=random.Random, compare=False, repr=False)

    def delay_for(self, attempt: int, error: TransientError) -> float:
        """Seconds to wait after failed attempt number `attempt` (counted from 1)."""
        if error.retry_after_s is not None:
            return max(0.0, float(error.retry_after_s))      # the server told us: no jitter, no shortening
        d = min(self.max_delay_s, self.base_delay_s * (2 ** (attempt - 1)))
        if self.jitter:
            d *= 1.0 + self.rng.uniform(-self.jitter, self.jitter)
        return max(0.0, d)

    def should_retry(self, attempt: int, error: TransientError, remaining_s: float) -> Optional[float]:
        """The delay to sleep before the next attempt, or None to give up.
        Gives up when the attempts are used, or when the wait would reach the job deadline (that only wastes a worker)."""
        if attempt >= self.max_attempts:
            return None
        d = self.delay_for(attempt, error)
        if d >= remaining_s:
            return None
        return d
"""One POST to an OpenAI-style /v1/chat/completions endpoint, no retry:

    200                         -> the parsed JSON body
    429                         -> RateLimited(Retry-After seconds, or None)
    other 4xx / 5xx             -> ServerError(status)
    no response in timeout_s    -> CallTimeout
    connection failed           -> ServerError(0)

LLM_API_KEY, if set, is sent as a Bearer token.
"""
from __future__ import annotations

import asyncio
import os
from typing import Any, Dict, List, Optional

import httpx

from ski_agent.shared.errors import CallTimeout, RateLimited, ServerError

DEFAULT_BASE_URL = "http://localhost:9000"
DEFAULT_MODEL = "mock-llm-1"


class LlmApi:
    """Holds one pooled async HTTP client."""

    def __init__(self, base_url: str = DEFAULT_BASE_URL, model: str = DEFAULT_MODEL, api_key: Optional[str] = None,
                 max_connections: int = 64, client: Optional[httpx.AsyncClient] = None):
        self._url = base_url.rstrip("/") + "/v1/chat/completions"
        self._model = model
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._client = client or httpx.AsyncClient(
            headers=headers, limits=httpx.Limits(max_connections=max_connections,
                                                 max_keepalive_connections=max_connections))

    @staticmethod
    def from_env() -> "LlmApi":
        return LlmApi(base_url=os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL),
                      model=os.environ.get("LLM_MODEL", DEFAULT_MODEL),
                      api_key=os.environ.get("LLM_API_KEY") or None,
                      max_connections=int(os.environ.get("LLM_MAX_CONNECTIONS", "64")))

    async def send_chat(self, messages: List[Dict[str, Any]], tools: Optional[List[Dict[str, Any]]],
                        timeout_s: float) -> Dict[str, Any]:
        body: Dict[str, Any] = {"model": self._model, "messages": messages}
        if tools:
            body["tools"] = tools
        try:
            # wait_for caps the whole call; httpx timeouts are per phase
            r = await asyncio.wait_for(self._client.post(self._url, json=body, timeout=timeout_s), timeout_s)
        except (asyncio.TimeoutError, httpx.TimeoutException):
            raise CallTimeout(f"no reply in {timeout_s:.2f}s")
        except httpx.TransportError as e:            # refused, reset, DNS
            raise ServerError(0) from e

        if r.status_code == 429:
            raise RateLimited(_retry_after_s(r.headers.get("Retry-After")))
        if r.status_code >= 400:
            raise ServerError(r.status_code, _retry_after_s(r.headers.get("Retry-After")))
        return r.json()

    __call__ = send_chat

    async def aclose(self) -> None:
        await self._client.aclose()


def _retry_after_s(value: Optional[str]) -> Optional[float]:
    """Retry-After in seconds; the HTTP-date form is treated as absent."""
    if value is None:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        return None
"""The only way the agents call the model: breaker + per-call timeout + retry + cost metering around ONE send_chat.

    agent (concierge agent loop, recap_handler)
        -> await ResilientLlmClient.chat(messages, deadline, meter, tools=None)
            -> await send_chat(messages, tools, timeout_s)     # llm_api: one attempt, no retry, no fallback

Async, like the rest of the job path: retry waits use asyncio.sleep, so a waiting job never blocks the event loop.
The breaker keeps its threading.Lock (nothing awaits while holding it), so it can still be shared across threads.

Mock LLM facts this relies on (course tools/mock-llm/mock_llm.py):
- response: choices[0].message {content, tool_calls}, usage {prompt_tokens, completion_tokens, estimated_cost_usd}
- 429 (Retry-After: 1) and 500 are returned at once, before any "generation", and cost nothing
- latency 0.8-1.2 s, 5% tail at 6 s by default: a 3 s timeout cuts about 5% of healthy calls (a stated tradeoff)
"""
from __future__ import annotations

import asyncio
import logging
import threading
from collections import Counter
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Dict, List, Optional

from ski_agent.shared.errors import (CallTimeout, LlmUnavailable, RateLimited, ServerError, TransientError)
from ski_agent.shared.job import UsageMeter
from ski_agent.shared.job_handler import SendChat
from ski_agent.gateway.circuit_breaker import CircuitBreaker
from ski_agent.shared.deadline import Deadline
from ski_agent.shared.retry_policy import RetryPolicy

log = logging.getLogger(__name__)

MIN_USEFUL_TIMEOUT_S = 0.3   # below this, a model call cannot finish: do not start it


@dataclass
class LlmReply:
    content: Optional[str]
    tool_calls: Optional[List[Dict[str, Any]]]
    finish_reason: Optional[str]


class ResilientLlmClient:
    def __init__(self, send_chat: SendChat, breaker: CircuitBreaker, retry: RetryPolicy = RetryPolicy(),
                 per_call_timeout_s: float = 3.0, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep):
        self._send = send_chat
        self._breaker = breaker
        self._retry = retry
        self._timeout = per_call_timeout_s
        self._sleep = sleep
        self._lock = threading.Lock()
        self._outcomes: Counter = Counter()   # process-wide: ok, llm_timeout, rate_limited, ... (per attempt)
        self._give_ups: Counter = Counter()   # process-wide: why chat() raised LlmUnavailable

    @property
    def breaker(self) -> CircuitBreaker:
        return self._breaker

    async def chat(self, messages: List[Dict[str, Any]], deadline: Deadline, meter: UsageMeter,
             tools: Optional[List[Dict[str, Any]]] = None) -> LlmReply:
        """One logical model call: a reply, or LlmUnavailable(reason). Never raises a transport error."""
        attempt = 0
        while True:
            attempt += 1
            if not self._breaker.allow():
                raise self._give_up("circuit_open")
            timeout = deadline.cap(self._timeout)
            if timeout < MIN_USEFUL_TIMEOUT_S:
                self._breaker.release()
                raise self._give_up("deadline")

            outcome = await self._attempt(messages, tools, timeout)
            if isinstance(outcome, _Success):
                meter.llm_calls += 1
                meter.tokens_in += int(outcome.usage.get("prompt_tokens") or 0)
                meter.tokens_out += int(outcome.usage.get("completion_tokens") or 0)
                meter.cost_usd += float(outcome.usage.get("estimated_cost_usd") or 0.0)
                return outcome.reply

            delay = self._retry.should_retry(attempt, outcome.error, deadline.remaining())
            if delay is None:
                raise self._give_up(outcome.reason)
            meter.retries += 1
            await self._sleep(delay)

    def stats(self) -> Dict[str, Any]:
        """For metrics: attempt outcomes, give-up reasons and the breaker state."""
        with self._lock:
            return {"attempts": dict(self._outcomes), "give_ups": dict(self._give_ups),
                    "breaker": self._breaker.snapshot()}

    # ---- internals ----
    async def _attempt(self, messages, tools, timeout) -> "_Success | _Failure":
        """One send. The breaker is always told the outcome (success, failure, or release for a 429 that does not count)."""
        try:
            resp = await self._send(messages, tools, timeout)
            reply, usage = _parse(resp)
        except CallTimeout as e:
            self._breaker.record_failure()
            return _Failure(self._count("llm_timeout"), e)
        except RateLimited as e:
            if self._breaker.cfg.count_rate_limit:
                self._breaker.record_failure()
            else:
                self._breaker.release()
            return _Failure(self._count("rate_limited"), e)
        except ServerError as e:
            self._breaker.record_failure()
            return _Failure(self._count("llm_error"), e)
        except (KeyError, IndexError, TypeError, ValueError) as e:   # a 200 we cannot read: a server fault
            self._breaker.record_failure()
            log.warning("unreadable model response: %r", e)
            return _Failure(self._count("llm_error"), ServerError(200))
        except BaseException:
            # A bug in send_chat, or the job was cancelled (CancelledError is not an Exception): either way, do not
            # leave a half-open probe slot taken, or the breaker would stay open for good.
            self._breaker.release()
            raise
        self._breaker.record_success()
        self._count("ok")
        return _Success(reply, usage)

    def _count(self, outcome: str) -> str:
        with self._lock:
            self._outcomes[outcome] += 1
        return outcome

    def _give_up(self, reason: str) -> LlmUnavailable:
        with self._lock:
            self._give_ups[reason] += 1
        return LlmUnavailable(reason)


@dataclass
class _Success:
    reply: LlmReply
    usage: Dict[str, Any]


@dataclass
class _Failure:
    reason: str
    error: TransientError


def _parse(resp: Dict[str, Any]):
    msg = resp["choices"][0]["message"]
    reply = LlmReply(content=msg.get("content"), tool_calls=msg.get("tool_calls"),
                     finish_reason=resp["choices"][0].get("finish_reason"))
    usage = resp.get("usage") or {}
    return reply, usage
"""Circuit breaker around the LLM call, based on the failure RATE in a sliding window.

Why a rate and not "N failures in a row": under the graded slow-model setting (MOCK_LLM_TAIL_RATE=0.4) a call fails
about 40% of the time; 5 failures in a row happen with probability 0.4**5 = 1%, so a consecutive-count breaker would
almost never open.

    CLOSED    -- failure rate >= threshold over the last `window` outcomes (at least min_calls) --> OPEN
    OPEN      -- open_s passed --> HALF_OPEN, which lets exactly ONE probe call through
    HALF_OPEN -- probe ok --> CLOSED (window cleared);  probe fails --> OPEN again

One breaker per process, shared by all worker threads and by concierge and recap (same model, same verdict).
"""
from __future__ import annotations

import logging
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, Deque, Dict

log = logging.getLogger(__name__)

CLOSED, OPEN, HALF_OPEN = "closed", "open", "half_open"


@dataclass(frozen=True)
class BreakerConfig:
    window: int = 20
    min_calls: int = 10
    failure_rate: float = 0.5
    open_s: float = 5.0
    count_rate_limit: bool = False   # does a 429 count as a failure? An experiment knob (see README).


class CircuitBreaker:
    def __init__(self, cfg: BreakerConfig = BreakerConfig(), clock: Callable[[], float] = time.monotonic):
        self.cfg = cfg
        self._clock = clock
        self._lock = threading.Lock()
        self._outcomes: Deque[bool] = deque(maxlen=cfg.window)   # True = failure
        self._state = CLOSED
        self._opened_at = 0.0
        self._probe_in_flight = False
        self._transitions = 0
        self._rejected = 0

    @property
    def state(self) -> str:
        with self._lock:
            self._maybe_half_open()
            return self._state

    def allow(self) -> bool:
        """May a call go out now? Every allowed call must end with record_success, record_failure or release."""
        with self._lock:
            self._maybe_half_open()
            if self._state == CLOSED:
                return True
            if self._state == HALF_OPEN and not self._probe_in_flight:
                self._probe_in_flight = True
                return True
            self._rejected += 1
            return False

    def record_success(self) -> None:
        with self._lock:
            if self._state == HALF_OPEN:
                self._outcomes.clear()
                self._move(CLOSED)
                return
            if self._state == CLOSED:
                self._outcomes.append(False)
            # OPEN: a late answer of a call started before the breaker opened; ignore

    def record_failure(self) -> None:
        with self._lock:
            if self._state == HALF_OPEN:
                self._open()
                return
            if self._state == OPEN:
                return
            self._outcomes.append(True)
            n = len(self._outcomes)
            if n >= self.cfg.min_calls and sum(self._outcomes) / n >= self.cfg.failure_rate:
                self._open()

    def release(self) -> None:
        """The call ended with an outcome that does not count (e.g. a 429 when count_rate_limit is False).
        Frees the half-open probe slot so another call can probe."""
        with self._lock:
            if self._state == HALF_OPEN:
                self._probe_in_flight = False

    def snapshot(self) -> Dict[str, object]:
        """For metrics: sampled over time to draw the breaker-state graph."""
        with self._lock:
            self._maybe_half_open()
            n = len(self._outcomes)
            return {
                "state": self._state,
                "failure_rate": round(sum(self._outcomes) / n, 3) if n else 0.0,
                "calls_in_window": n,
                "transitions": self._transitions,
                "rejected": self._rejected,
            }

    # ---- internals, called with the lock held ----
    def _maybe_half_open(self) -> None:
        if self._state == OPEN and self._clock() - self._opened_at >= self.cfg.open_s:
            self._move(HALF_OPEN)

    def _open(self) -> None:
        self._opened_at = self._clock()
        self._move(OPEN)

    def _move(self, new: str) -> None:
        if new != self._state:
            log.info("circuit breaker %s -> %s", self._state, new)
            self._state = new
            self._transitions += 1
        self._probe_in_flight = False
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the Concierge orchestrator and conversation history</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent/src/ski_agent/concierge-service && cat app/agent/orchestrator.py app/agent/context_builder.py app/agent/fallback.py app/memory/postgres_history.py app/models/schemas.py
```

Result:

*[The app saved this 54.7KB output to a file and showed Claude a 2 KB preview. The full output is reproduced here.]*

```text
"""Concierge Orchestrator: runs the whole LLM-driven agent loop for ONE job.

    load history (skier-owned; degraded to none if the store is down)
        -> initial messages + tool definitions
    repeat (<= max_llm_rounds):
        fit context -> LLM round
        final text?  -> done
        tool calls?  -> await registry.execute(...) for each (concurrently, each
                        under tool_timeout_s) -> append assistant tool-call message
                        and tool-result messages -> next round
    return the result (the loop never writes history: the worker saves the turn
    only after it has stored the job result, see ``ConciergeAdapter.after_finish``)

Time: when the tool context carries the worker's Deadline (``ctx.deadline``, the SLA
counted from when the job was created, so queue time included), the loop runs for
min(job_deadline_s, the worker's remaining time), so ``run()`` returns before the worker
cuts the job off.

The LLM decides which tools to call. Tools are the shared async ToolRegistry
(``ski_agent.tools.tool_registry``): it parses and validates arguments, caches
repeated calls per job (in the job's ToolContext), maps errors and records
metrics. Individual tool calls run inside this job; they are never separate
queue jobs. Provider-level timeouts, retries and circuit breaking are the shared
LLM Gateway's responsibility; this loop only enforces its own limits (rounds, tool calls, overall job deadline) plus two
backstop timeouts: per tool call and per history operation. Once the shared Tool
Layer enforces its own timeout, set ``tool_timeout_s`` slightly above it (or None).

Fallback: when the Gateway gives up on a model call (it raises ``LlmUnavailable``,
recognised here by its ``reason``: circuit_open, llm_timeout, rate_limited,
llm_error, deadline), the loop writes a facts-only answer (``app.agent.fallback``)
from the tool results this job already has; successful calls are not repeated.
If the model failed in round 1 (no tool results yet), the asking skier's stats are
fetched once through the registry, only when the worker's deadline leaves time for it. A reply with neither usable text nor
tool calls is handled the same way, with reason ``empty_llm_reply`` (as recap does).
Hitting an agent limit (``max_rounds_exceeded``, ``max_tool_calls_exceeded``, and
``context_over_budget`` when trimming cannot fit ``max_total_size``) uses the collected
facts too, with that limit as the reason, but never makes another tool call. An
over-budget request is never sent to the model.
The result is status ``degraded`` with
that answer and no error, and ``trace.fallback_used`` / ``trace.fallback_reason``;
the worker adapter sends it as a degraded "done". No facts at all -> ``llm_error`` as before.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Protocol

from app.agent.context_builder import AgentMessages, ContextBuilder, job_context
from app.agent.fallback import STATS_TOOL, ToolOutcome, fallback_answer
from app.agent.llm import AgentLLM, ChatMessage, ToolCall
from app.memory.history import ConversationHistory, HistoryUnavailableError, parse_skier_id
from app.retrieval.resort_rag import parse_resort_id
from app.models.schemas import (
    ConciergeJob,
    ConciergeJobResult,
    ExecutionTrace,
    JobOutcome,
    Message,
    ToolCallRecord,
)

log = logging.getLogger(__name__)

# Optional observer for live progress (e.g. SSE "progress" events). It is
# called after each tool round. It must not affect the loop: errors are logged
# and ignored. Note that it is awaited inside the job deadline.
ProgressCallback = Callable[[dict[str, Any]], Awaitable[None]]


class ToolExecutor(Protocol):
    """What the loop needs from the shared ToolRegistry (not imported here, so this
    module does not depend on the shared package being installed)."""

    def specs(self) -> list[dict[str, Any]]: ...

    async def execute(self, name: str, args: Any, ctx: Any) -> Any:
        """Returns a ToolResult (``ok``, ``error``, ``cached``, ``to_model_content()``); never raises."""
        ...


# Builds the shared ToolContext (its Job + Deadline) for ONE job: (job, job_deadline_s) -> ToolContext.
# It must return a fresh context per job: the registry's per-job cache lives in it.
# INTEGRATION POINT: supplied by the wiring that owns the shared Job / Deadline types.
ToolContextFactory = Callable[[ConciergeJob, float], Any]

# registry error codes caused by the model's call (rejected) rather than by the tool failing
_REJECTED = frozenset({"bad_args", "unknown_tool"})

# round-1 fallback stats fetch: started only with at least FALLBACK_MIN_S of worker time left, and
# bounded to end FALLBACK_MARGIN_S before the worker deadline
FALLBACK_MIN_S = 0.5
FALLBACK_MARGIN_S = 0.2


@dataclass(frozen=True)
class AgentLimits:
    max_llm_rounds: int = 4
    max_tool_calls: int = 6         # per job, across all rounds
    job_deadline_s: float = 30.0    # whole loop, measured from when the worker starts it
    # per tool execution; None = only the job deadline. On expiry the call is cancelled; a
    # built-in tool's blocking SkiApiClient request finishes in its worker thread, unused.
    tool_timeout_s: float | None = 5.0
    history_timeout_s: float | None = 3.0   # per history read (and the worker's save); None = no limit


def _remaining_fn(ctx: Any) -> Callable[[], float] | None:
    """``ctx.deadline.remaining`` (the worker's shared Deadline), or None if the context has none."""
    remaining = getattr(getattr(ctx, "deadline", None), "remaining", None)
    return remaining if callable(remaining) else None


def _unavailable_reason(exc: Exception) -> str | None:
    """The Gateway's give-up reason (``LlmUnavailable.reason``), or None for any other error."""
    reason = getattr(exc, "reason", None)
    return reason if isinstance(reason, str) and reason else None


def _args(arguments: str) -> dict[str, Any]:
    try:
        parsed = json.loads(arguments) if arguments and arguments.strip() else {}
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}


def _ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 3)


class ConciergeOrchestrator:
    def __init__(
        self,
        *,
        llm: AgentLLM,
        registry: ToolExecutor,
        tool_context: ToolContextFactory,
        history: ConversationHistory,
        context_builder: ContextBuilder,
        limits: AgentLimits | None = None,
    ) -> None:
        self.llm = llm
        self.registry = registry
        self.tool_context = tool_context
        self.history = history
        self.context_builder = context_builder
        self.limits = limits or AgentLimits()

    async def run(
        self, job: ConciergeJob, progress: ProgressCallback | None = None
    ) -> ConciergeJobResult:
        """Entry point for the (shared) worker: one call per job."""
        start = time.perf_counter()
        trace = ExecutionTrace()
        budget_s = self.limits.job_deadline_s
        deadline = None
        try:
            # history is keyed by the database INT; job.skier_id is the trusted id from the job
            skier_id = parse_skier_id(job.skier_id)
            # the job's resort id (str in the API) must be an int 1..10; invalid fails the job here,
            # before history, LLM or tools, like an invalid skier id
            parse_resort_id(job.resort_id)
            ctx = self.tool_context(job, self.limits.job_deadline_s)  # one per job: holds the tool cache
            worker_left = _remaining_fn(ctx)
            if worker_left is not None:
                budget_s = min(budget_s, worker_left())
            async with asyncio.timeout(budget_s) as deadline:
                status, answer, error = await self._loop(job, skier_id, ctx, trace, progress)
        except TimeoutError as exc:
            if deadline is not None and deadline.expired():
                status, answer, error = (
                    "deadline_exceeded", None,
                    f"job deadline of {round(budget_s, 3)}s exceeded",
                )
            else:
                status, answer, error = "internal_error", None, f"TimeoutError: {exc}"
        except Exception as exc:  # keep the trace for debugging failed jobs
            status, answer, error = "internal_error", None, f"{type(exc).__name__}: {exc}"

        trace.total_latency_ms = _ms(start)
        return ConciergeJobResult(
            job_id=job.job_id, conversation_id=job.conversation_id,
            status=status, answer=answer, error=error, trace=trace,
        )

    async def _loop(
        self, job: ConciergeJob, skier_id: int, ctx: Any, trace: ExecutionTrace,
        progress: ProgressCallback | None,
    ) -> tuple[JobOutcome, str | None, str | None]:
        limits = self.limits
        past = await self._load_history(job, skier_id, trace)
        state: AgentMessages = self.context_builder.initial(past, job.question, job_context(job))
        tool_defs = self.registry.specs()
        collected: list[ToolOutcome] = []   # this job's successful tool results, for a fallback answer

        for round_no in range(1, limits.max_llm_rounds + 1):
            messages = self.context_builder.fit(state, tool_defs)
            if state.over_budget:   # trimming could not reach max_total_size: never send it
                trace.context_over_budget = True
                size = self.context_builder.size(messages, tool_defs)
                log.warning("job %s: context of %d exceeds max_total_size %s after trimming; not sent",
                            job.job_id, size, self.context_builder.limits.max_total_size)
                answer = await self._fallback(job, ctx, collected, trace, "context_over_budget",
                                              round_no, tool_defs, fetch=False)
                if answer is not None:
                    return "degraded", answer, None
                return ("context_over_budget", None,
                        f"context of {size} exceeds max_total_size "
                        f"{self.context_builder.limits.max_total_size} after trimming")
            t0 = time.perf_counter()
            try:
                reply = await self.llm.complete(messages, tool_defs)
            except Exception as exc:
                reason = _unavailable_reason(exc)
                if reason is not None:   # the Gateway gave up: answer from the facts already collected
                    answer = await self._fallback(job, ctx, collected, trace, reason, round_no, tool_defs)
                    if answer is not None:
                        return "degraded", answer, None
                return "llm_error", None, f"{type(exc).__name__}: {exc}"
            trace.llm_rounds += 1
            trace.llm_latency_ms.append(_ms(t0))
            if reply.usage:
                trace.prompt_tokens += reply.usage.prompt_tokens
                trace.completion_tokens += reply.usage.completion_tokens

            if not reply.tool_calls:
                if not (reply.content or "").strip():   # like recap: no usable text -> "empty_llm_reply"
                    answer = await self._fallback(job, ctx, collected, trace, "empty_llm_reply",
                                                  round_no, tool_defs)
                    if answer is not None:
                        return "degraded", answer, None
                    return "llm_error", None, "LLM returned neither text nor tool calls"
                return "completed", reply.content, None

            if len(trace.tool_calls) + len(reply.tool_calls) > limits.max_tool_calls:
                answer = await self._fallback(job, ctx, collected, trace, "max_tool_calls_exceeded",
                                              round_no, tool_defs, fetch=False)
                if answer is not None:
                    return "degraded", answer, None
                return ("max_tool_calls_exceeded", None,
                        f"tool-call limit of {limits.max_tool_calls} per job reached")

            assistant, oversized = self.context_builder.assistant_message(reply.content, reply.tool_calls)
            state.turn.append(assistant)
            outcomes = await asyncio.gather(
                *(self._reject_oversized(call, round_no) if big else self._run_tool(call, ctx, round_no, collected)
                  for call, big in zip(reply.tool_calls, oversized)))
            for call, (content, record) in zip(reply.tool_calls, outcomes):
                trace.tool_calls.append(record)
                state.turn.append(self.context_builder.tool_message(call.id, content))
            await self._notify(progress, {
                "round": round_no,
                "tool_calls": [{"name": r.name, "status": r.status}
                               for r in trace.tool_calls if r.round == round_no],
            })

        answer = await self._fallback(job, ctx, collected, trace, "max_rounds_exceeded",
                                      limits.max_llm_rounds, tool_defs, fetch=False)
        if answer is not None:
            return "degraded", answer, None
        return ("max_rounds_exceeded", None,
                f"no final answer within {limits.max_llm_rounds} LLM rounds")

    async def _fallback(
        self, job: ConciergeJob, ctx: Any, collected: list[ToolOutcome], trace: ExecutionTrace,
        reason: str, round_no: int, tool_defs: list[dict[str, Any]], *, fetch: bool = True,
    ) -> str | None:
        """A facts-only answer (and trace.fallback_*), or None if this job has no facts.
        ``fetch=False``: only the facts already collected, no tool call."""
        if fetch and not collected and round_no == 1:
            await self._fetch_fallback_stats(job, ctx, collected, trace, round_no, tool_defs)
        answer = fallback_answer(job, collected)
        if answer is None:
            log.warning("job %s: no model answer (%s) and no facts for a fallback", job.job_id, reason)
            return None
        trace.fallback_used = True
        trace.fallback_reason = reason
        log.warning("job %s: no model answer (%s); facts-only answer", job.job_id, reason)
        return answer

    async def _fetch_fallback_stats(
        self, job: ConciergeJob, ctx: Any, collected: list[ToolOutcome], trace: ExecutionTrace,
        round_no: int, tool_defs: list[dict[str, Any]],
    ) -> None:
        """One get_skier_stats for the asking skier, if the registry has it and the worker deadline allows."""
        if not any(t.get("function", {}).get("name") == STATS_TOOL for t in tool_defs):
            return
        remaining = _remaining_fn(ctx)
        budget = self.limits.tool_timeout_s
        if remaining is not None:
            left = remaining()
            if left < FALLBACK_MIN_S:
                log.info("job %s: %.2fs left, no fallback stats fetch", job.job_id, left)
                return
            budget = left - FALLBACK_MARGIN_S if budget is None else min(budget, left - FALLBACK_MARGIN_S)
        skiers = [int(job.skier_id)]
        calls = [ToolCall(id=f"fallback-stats-{s}", name=STATS_TOOL, arguments=json.dumps({"skierID": s}))
                 for s in skiers]
        try:
            async with asyncio.timeout(budget):
                outcomes = await asyncio.gather(*(self._run_tool(c, ctx, round_no, collected) for c in calls))
        except TimeoutError:
            log.warning("job %s: fallback stats fetch timed out", job.job_id)
            return
        trace.tool_calls.extend(record for _, record in outcomes)

    async def _load_history(
        self, job: ConciergeJob, skier_id: int, trace: ExecutionTrace
    ) -> list[Message]:
        """Recent turns of this skier's conversation.

        Store unreachable or slower than ``history_timeout_s`` -> answer without
        history (``trace.history_degraded``). Ownership violations and other errors
        propagate and fail the job. The job deadline still applies on top: when it
        expires first, the cancellation propagates and the job is deadline_exceeded.
        """
        try:
            async with asyncio.timeout(self.limits.history_timeout_s):
                return await self.history.get_recent(
                    job.conversation_id, skier_id,
                    self.context_builder.limits.max_history_messages)
        except (HistoryUnavailableError, TimeoutError) as exc:
            log.warning("history unavailable for job %s; continuing without it: %s",
                        job.job_id, exc or type(exc).__name__)
            trace.history_degraded = True
            return []

    @staticmethod
    async def _notify(progress: ProgressCallback | None, data: dict[str, Any]) -> None:
        if progress is None:
            return
        try:
            await progress(data)
        except Exception:
            log.exception("progress callback failed; continuing")

    async def _reject_oversized(self, call: ToolCall, round_no: int) -> tuple[str, ToolCallRecord]:
        """The result of a call whose arguments exceed max_tool_call_args_chars: rejected, never run."""
        limit = self.context_builder.limits.max_tool_call_args_chars
        note = f"arguments longer than {limit} characters; not run"
        content = self.context_builder.tool_content({"ok": False, "error": "bad_args", "note": note})
        return content, ToolCallRecord(round=round_no, call_id=call.id, name=call.name, status="rejected",
                                       error=f"bad_args: {note}")

    async def _run_tool(
        self, call: ToolCall, ctx: Any, round_no: int, collected: list[ToolOutcome] | None = None,
    ) -> tuple[str, ToolCallRecord]:
        """One tool call through the shared registry, under ``tool_timeout_s``.

        A successful result is also appended to ``collected`` (for a fallback answer).

        Never raises except CancelledError (BaseException, deliberately not caught), so one
        bad call cannot abort gather() and discard the other calls' results. The registry
        itself validates, caches (ok results only) and maps tool errors to a ToolResult.
        """
        t0 = time.perf_counter()

        def failure(error: str, detail: str, note: str | None = None):
            body = {"ok": False, "error": error, **({"note": note} if note else {})}
            return self.context_builder.tool_content(body), ToolCallRecord(
                round=round_no, call_id=call.id, name=call.name, status="error",
                latency_ms=_ms(t0), error=detail)

        timeout = asyncio.timeout(self.limits.tool_timeout_s)
        try:
            async with timeout:
                result = await self.registry.execute(call.name, call.arguments, ctx)
            # the registry's own wire format, then bounded by the context builder (valid JSON)
            content = self.context_builder.tool_content(json.loads(result.to_model_content()))
        except TimeoutError as exc:
            if not timeout.expired():  # raised from inside, not our backstop
                return failure("tool_bug", f"TimeoutError: {exc}")
            # never reaches the registry's cache, so a later identical call runs again
            return failure("timeout", f"timeout after {self.limits.tool_timeout_s}s",
                           f"no response within {self.limits.tool_timeout_s}s")
        except Exception as exc:  # e.g. an unserializable result
            return failure("tool_bug", f"{type(exc).__name__}: {exc}")

        if result.ok and collected is not None:
            collected.append(ToolOutcome(call.name, _args(call.arguments), result.data, result.not_found))
        if result.cached:
            status = "cached"
        elif result.ok:
            status = "ok"
        else:
            status = "rejected" if result.error in _REJECTED else "error"
        error = None if result.ok else (
            f"{result.error}: {result.note}" if result.note else result.error)
        return content, ToolCallRecord(round=round_no, call_id=call.id, name=call.name,
                                       status=status, latency_ms=_ms(t0), error=error)
"""Concierge Context Builder: initial messages + per-round budget enforcement.

Limits are configuration (``ContextLimits``). Size is measured by an injectable
``size_fn`` (character count by default); a token counter from the shared LLM
infrastructure can be substituted later without changing callers. The overall
budget (``max_total_size``) is 32,000 characters by default (None = off); the other
limits always apply. Before anything enters the context: each loaded history message is
cut to ``max_history_message_chars`` (1,000; the stored history is not changed), the
question to ``max_question_chars`` (2,000), the model's text in a tool-call round to
``max_assistant_message_chars`` (1,000), and a tool call whose arguments exceed
``max_tool_call_args_chars`` (1,000) keeps its id but gets ``ARGS_OMITTED`` as arguments
(the orchestrator does not run it). When ``fit`` cannot reach the budget,
``over_budget`` is set and the orchestrator does not send the request.

History is handled in whole turns (a user question with its answer): an answer
is never kept without its question.

``fit`` runs before EVERY LLM round, because tool results accumulate. The size
it measures includes the tool definitions sent with the request. When
``max_total_size`` is exceeded it trims, in order:
  1. the oldest conversation-history turns;
  2. tool results from earlier rounds (content replaced by a short marker, so
     every tool_call keeps its matching tool message).
The system prompt, the current question, assistant tool-call messages and the
latest round's tool results are never trimmed. If the context is still over
budget after that, ``AgentMessages.over_budget`` is set (the orchestrator
records it in the trace) and the messages are sent anyway.

Tool results are bounded structurally (``tool_content``): long strings and
lists are shortened BEFORE serialization, so the LLM always gets valid JSON.

The job's trusted ids (skier, optional resort and day) are added to the
system prompt by ``job_context`` so the model can pass them to the tools; the
tools still check them against the job, whatever the model sends.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from app.agent.llm import ChatMessage, ToolCall
from app.models.schemas import ConciergeJob, Message

DEFAULT_SYSTEM_INSTRUCTIONS = (
    "You are the SkiTrak Concierge. Answer the skier's question about their skiing "
    "activity and the resort. Use the provided tools when you need the skier's stats, "
    "the leaderboard, or resort information. Base answers only on conversation history "
    "and tool results; if information is missing, say so instead of guessing."
)
TRIMMED_MARKER = '{"omitted": "tool result trimmed to fit context budget"}'
_MINIMAL_TRUNCATED = '{"truncated": true}'
MIN_TOOL_RESULT_CHARS = len(_MINIMAL_TRUNCATED)  # 19: below this no valid JSON result fits
HISTORY_TRUNCATED_MARKER = " ...[truncated]"     # ends a shortened history message (counted in the limit)
TRUNCATED_MARKER = HISTORY_TRUNCATED_MARKER        # the same marker for every shortened text
ARGS_OMITTED = '{"omitted": "arguments too long"}'  # valid JSON put in place of oversized tool-call arguments



def job_context(job: ConciergeJob) -> str:
    """The job's ids as a system-prompt line; fields the request did not send are left out."""
    parts = [f"skierID={job.skier_id} (the asking skier)"]
    if job.resort_id is not None:
        parts.append(f"resortID={job.resort_id}")
    if job.day_id is not None:
        parts.append(f"dayID={job.day_id} (the day the question is about)")
    return "Request context (from the request, not from the user's text): " + "; ".join(parts) + "."


# (max items per list/dict, max chars per string), tried in order until the result fits
_SHRINK_STEPS = ((20, 500), (10, 200), (5, 80), (2, 30))


@dataclass(frozen=True)
class ContextLimits:
    max_history_messages: int = 6       # most recent user/assistant messages loaded (whole turns)
    max_documents: int = 3              # cap on RAG top_k per search
    max_tool_result_chars: int = 2000   # per tool result, as serialized JSON
    max_history_message_chars: int | None = 1000  # per loaded history message, marker included; None = off
    max_question_chars: int | None = 2000          # the current question (ski-server already allows <= 500)
    max_assistant_message_chars: int | None = 1000  # the model's text in a tool-call round
    max_tool_call_args_chars: int | None = 1000    # one tool call's arguments; longer -> rejected, not run
    max_total_size: int | None = 32_000  # whole request (messages + tool definitions) in size_fn units; None = off

    def __post_init__(self) -> None:
        if self.max_tool_result_chars < MIN_TOOL_RESULT_CHARS:
            raise ValueError(f"max_tool_result_chars must be >= {MIN_TOOL_RESULT_CHARS} "
                             f"(the shortest valid truncated result)")
        for name in ("max_history_message_chars", "max_question_chars", "max_assistant_message_chars"):
            value = getattr(self, name)
            if value is not None and value <= len(TRUNCATED_MARKER):
                raise ValueError(f"{name} must be > {len(TRUNCATED_MARKER)} (the truncation marker) or None")
        if self.max_tool_call_args_chars is not None and self.max_tool_call_args_chars < len(ARGS_OMITTED):
            raise ValueError(f"max_tool_call_args_chars must be >= {len(ARGS_OMITTED)} (the placeholder) or None")


@dataclass
class AgentMessages:
    """The loop's message state, split so trimming knows what each part is."""

    system: ChatMessage
    history: list[ChatMessage]
    turn: list[ChatMessage] = field(default_factory=list)  # question + this job's tool traffic
    over_budget: bool = False  # set by fit() when trimming could not reach the budget

    def all(self) -> list[ChatMessage]:
        return [self.system, *self.history, *self.turn]


def _clip(text: str, limit: int | None) -> str:
    """At most ``limit`` characters, ending with ``TRUNCATED_MARKER`` when shortened; None = unchanged."""
    if limit is None or len(text) <= limit:
        return text
    return text[:limit - len(TRUNCATED_MARKER)].rstrip() + TRUNCATED_MARKER


def _drop_leading_answers(history: list[ChatMessage]) -> None:
    while history and history[0].role != "user":
        history.pop(0)


def _drop_oldest_turn(history: list[ChatMessage]) -> None:
    history.pop(0)                  # the oldest question ...
    _drop_leading_answers(history)  # ... and its answer


def _shrink(value: Any, max_items: int, max_chars: int) -> Any:
    if isinstance(value, str):
        return value if len(value) <= max_chars else value[:max_chars] + "...[truncated]"
    if isinstance(value, dict):
        items = list(value.items())
        out = {str(k): _shrink(v, max_items, max_chars) for k, v in items[:max_items]}
        if len(items) > max_items:
            out["_truncated_keys"] = len(items) - max_items
        return out
    if isinstance(value, (list, tuple)):
        out = [_shrink(v, max_items, max_chars) for v in value[:max_items]]
        if len(value) > max_items:
            out.append(f"...[{len(value) - max_items} more items]")
        return out
    return value


class ContextBuilder:
    def __init__(
        self,
        limits: ContextLimits | None = None,
        system_instructions: str = DEFAULT_SYSTEM_INSTRUCTIONS,
        size_fn: Callable[[str], int] = len,
    ) -> None:
        self.limits = limits or ContextLimits()
        self.system_instructions = system_instructions
        self.size_fn = size_fn

    def initial(self, history: list[Message], question: str, context: str | None = None) -> AgentMessages:
        """``context`` (e.g. ``job_context(job)``) is appended to the system prompt, which is never trimmed."""
        n = self.limits.max_history_messages
        recent = [ChatMessage(role=m.role, content=self._history_text(m.content))
                  for m in (history[-n:] if n > 0 else [])]
        _drop_leading_answers(recent)  # a cut that starts mid-turn drops the orphan answer
        return AgentMessages(
            system=ChatMessage(role="system", content=self.system_instructions if context is None
                               else f"{self.system_instructions}\n\n{context}"),
            history=recent,
            turn=[ChatMessage(role="user", content=_clip(question, self.limits.max_question_chars))],
        )

    def _history_text(self, text: str) -> str:
        """A past message as sent to the LLM: at most ``max_history_message_chars`` (stored text unchanged)."""
        return _clip(text, self.limits.max_history_message_chars)

    def assistant_message(self, content: str | None, tool_calls: list[ToolCall]) -> tuple[ChatMessage, list[bool]]:
        """The model's tool-call message as kept in the context, and per call whether it was too long to run.

        Text over ``max_assistant_message_chars`` is cut. Arguments over ``max_tool_call_args_chars`` are replaced
        by ``ARGS_OMITTED`` (valid JSON); the call keeps its id and name, so it still gets its one tool result.
        Calls within the limits are kept exactly as the model sent them.
        """
        limit = self.limits.max_tool_call_args_chars
        oversized = [limit is not None and len(c.arguments) > limit for c in tool_calls]
        calls = [c.model_copy(update={"arguments": ARGS_OMITTED}) if big else c
                 for c, big in zip(tool_calls, oversized)]
        text = None if content is None else _clip(content, self.limits.max_assistant_message_chars)
        return ChatMessage(role="assistant", content=text, tool_calls=calls), oversized

    def tool_content(self, result: Any) -> str:
        """Serialize a tool result (or error) to JSON of at most ``max_tool_result_chars``.

        Shortens strings and lists before serializing, so the output always parses.
        Raises if ``result`` cannot be serialized at all (the orchestrator reports it).
        """
        limit = self.limits.max_tool_result_chars
        text = json.dumps(result, default=str, ensure_ascii=False)
        if len(text) <= limit:
            return text
        for max_items, max_chars in _SHRINK_STEPS:
            short = json.dumps({"truncated": True, "result": _shrink(result, max_items, max_chars)},
                               default=str, ensure_ascii=False)
            if len(short) <= limit:
                return short
        keep = limit
        while keep > 0:  # last resort: a prefix of the JSON text, as a JSON string
            short = json.dumps({"truncated": True, "preview": text[:keep]}, ensure_ascii=False)
            if len(short) <= limit:
                return short
            keep //= 2
        return _MINIMAL_TRUNCATED

    def tool_message(self, call_id: str, content: str) -> ChatMessage:
        """``content`` comes from ``tool_content`` (already bounded, valid JSON)."""
        return ChatMessage(role="tool", tool_call_id=call_id, content=content)

    def size(self, messages: list[ChatMessage], tools: list[dict[str, Any]] | None = None) -> int:
        parts = []
        for m in messages:
            parts.append(f"{m.role}: {m.content or ''}")
            parts.extend(f"call {c.name} {c.arguments}" for c in m.tool_calls)
        if tools:
            parts.append(json.dumps(tools, separators=(",", ":")))
        return self.size_fn("\n".join(parts))

    def fit(self, state: AgentMessages, tools: list[dict[str, Any]] | None = None) -> list[ChatMessage]:
        """Trim ``state`` in place to the budget; return the messages to send.

        ``tools`` (the definitions sent with the request) count toward the budget.
        """
        budget = self.limits.max_total_size
        if budget is None:
            return state.all()

        def over() -> bool:
            return self.size(state.all(), tools) > budget

        while over() and state.history:
            _drop_oldest_turn(state.history)
        if over():
            last_call = max((i for i, m in enumerate(state.turn) if m.tool_calls), default=-1)
            for i, m in enumerate(state.turn[:last_call]):
                if m.role == "tool" and m.content != TRIMMED_MARKER:
                    state.turn[i] = m.model_copy(update={"content": TRIMMED_MARKER})
                    if not over():
                        break
        state.over_budget = over()
        return state.all()
"""Facts-only fallback answer, for when the model is unavailable (the assignment's "stats only, no narrative").

Written only from this job's SUCCESSFUL tool results, in the shapes ski-server returns
(ski_agent/tools/ski_api_client.py, ski-server StatsDao / ResortServlet) and search_resort_info returns:

    get_skier_stats          {skierID, totalRuns, totalVertical, favoriteLift, favoriteLiftRuns,
                              perResortDay: [{resortID, dayID, runs, vertical}]}   or not_found (no rides yet)
    get_resort_leaderboard   {resortID, dayID, top: [{rank, skierID, vertical, runs}]}
    search_resort_info       {documents: [{title, content, ...}]}

A field that is missing or not a number is left out, never guessed. No fact at all -> None (the caller keeps
the failure).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.models.schemas import ConciergeJob
from app.tools.resort_info_tool import SEARCH_RESORT_INFO

# the shared registry's built-in tool names (ski_agent/tools/tool_specs.py; checked by a test)
STATS_TOOL = "get_skier_stats"
LEADERBOARD_TOOL = "get_resort_leaderboard"
SEARCH_TOOL = SEARCH_RESORT_INFO

HEADER = ("The assistant cannot write a full answer right now. "
          "These are the facts found for your question (no model text):")
MAX_LEADERS = 3
MAX_DOCUMENTS = 2
MAX_SNIPPET_CHARS = 200


@dataclass(frozen=True)
class ToolOutcome:
    """One successful tool call of this job (``ToolResult.ok``)."""

    name: str
    args: dict[str, Any]
    data: dict[str, Any] | None
    not_found: bool = False


def fallback_answer(job: ConciergeJob, outcomes: list[ToolOutcome]) -> str | None:
    me = int(job.skier_id)
    lines: list[str] = []
    seen_skiers: set[int] = set()
    for o in outcomes:
        if o.name == STATS_TOOL:
            skier = _stats_skier(o, me)
            if skier is not None and skier not in seen_skiers:
                line = _stats_line(o, skier, me, job.day_id)
                if line:
                    seen_skiers.add(skier)
                    lines.append(line)
        elif o.name == LEADERBOARD_TOOL and o.data:
            line = _leaderboard_line(o.data, me)
            if line and line not in lines:
                lines.append(line)
        elif o.name == SEARCH_TOOL and o.data:
            lines.extend(x for x in _document_lines(o.data) if x not in lines)
    if not lines:
        return None
    return HEADER + "\n" + "\n".join(f"- {line}" for line in lines)


# ---- stats ---------------------------------------------------------------------------------------

def _stats_skier(o: ToolOutcome, me: int) -> int | None:
    """The skier the result belongs to: its skierID, else (404) the asking skier, the only skier the registry
    reads for this job."""
    if o.data is not None:
        return _int(o.data.get("skierID"))
    return me


def _who(skier: int, me: int) -> str:
    return "You" if skier == me else f"Skier {skier}"


def _stats_line(o: ToolOutcome, skier: int, me: int, day: int | None) -> str | None:
    who = _who(skier, me)
    if o.not_found:
        return f"{who}: no rides recorded yet."
    data = o.data or {}
    parts = []
    runs, vertical = _num(data.get("totalRuns")), _num(data.get("totalVertical"))
    if runs is not None:
        parts.append(f"{runs} runs")
    if vertical is not None:
        parts.append(f"{vertical} ft vertical")
    text = f"{who}: {' and '.join(parts)} in total" if parts else ""
    lift = _int(data.get("favoriteLift"))
    if lift is not None:
        lift_runs = _num(data.get("favoriteLiftRuns"))
        fav = f"favorite lift {lift}" + (f" ({lift_runs} runs)" if lift_runs is not None else "")
        text = f"{text}; {fav}" if text else f"{who}: {fav}"
    if day is not None and isinstance(data.get("perResortDay"), list):
        rows = [r for r in data["perResortDay"] if isinstance(r, dict) and _int(r.get("dayID")) == day]
        day_parts = []
        for r in rows:
            r_runs, r_vert, resort = _num(r.get("runs")), _num(r.get("vertical")), _int(r.get("resortID"))
            if r_runs is None or r_vert is None:
                continue
            day_parts.append(f"{r_runs} runs and {r_vert} ft" + (f" at resort {resort}" if resort is not None else ""))
        day_text = (f"on day {day}: " + "; ".join(day_parts)) if day_parts else (
            f"no rides recorded on day {day}" if not rows else "")
        if day_text:
            text = f"{text}; {day_text}" if text else f"{who}: {day_text}"
    return f"{text}." if text else None


# ---- leaderboard ---------------------------------------------------------------------------------

def _leaderboard_line(data: dict[str, Any], me: int) -> str | None:
    top = data.get("top")
    if not isinstance(top, list):
        return None
    resort, day = _int(data.get("resortID")), _int(data.get("dayID"))
    title = "Leaderboard" + (f" at resort {resort}" if resort is not None else "") + (
        f" on day {day}" if day is not None else "")
    entries = [e for e in top if isinstance(e, dict) and _int(e.get("rank")) is not None
               and _int(e.get("skierID")) is not None]
    if not entries:
        return f"{title}: no skiers recorded." if not top else None

    def entry(e: dict[str, Any]) -> str:
        skier, vertical = _int(e["skierID"]), _num(e.get("vertical"))
        name = "you" if skier == me else f"skier {skier}"
        return f"#{_int(e['rank'])} {name}" + (f" ({vertical} ft)" if vertical is not None else "")

    shown = entries[:MAX_LEADERS]
    shown += [e for e in entries[MAX_LEADERS:] if _int(e["skierID"]) == me]
    return f"{title}: " + ", ".join(entry(e) for e in shown) + "."


# ---- resort documents ----------------------------------------------------------------------------

def _document_lines(data: dict[str, Any]) -> list[str]:
    docs = data.get("documents")
    if not isinstance(docs, list):
        return []
    lines = []
    for d in docs[:MAX_DOCUMENTS]:
        if not isinstance(d, dict) or not isinstance(d.get("title"), str) or not d["title"].strip():
            continue
        content = d.get("content") if isinstance(d.get("content"), str) else ""
        snippet = " ".join(content.split())
        if len(snippet) > MAX_SNIPPET_CHARS:
            snippet = snippet[:MAX_SNIPPET_CHARS].rstrip() + "..."
        lines.append(f"Resort information, {d['title'].strip()}" + (f": {snippet}" if snippet else "."))
    return lines


# ---- values --------------------------------------------------------------------------------------

def _int(v: Any) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, int):
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return None


def _num(v: Any) -> str | None:
    """A whole number with thousands separators, or None if it is not one."""
    i = _int(v)
    return None if i is None else f"{i:,}"
"""PostgreSQL Conversation History (schema ``concierge`` in the group's ``ski`` database).

Configuration (environment, the group's names; never hardcoded):

    DB_URL                     postgresql://<host>:5432/ski, or keyword form "host=<host> dbname=ski"
                               (anything libpq accepts; a jdbc: URL or another scheme is rejected)
    DB_USER, DB_PASSWORD       optional if already in DB_URL
    HISTORY_DB_POOL_SIZE       max connections, default 3
    HISTORY_DB_TIMEOUT_S       wait for a connection / connect timeout, default 2.0
    HISTORY_MAX_MESSAGES       hard cap on messages returned by one read, default 100
    HISTORY_DB_STATEMENT_TIMEOUT_MS   server-side statement_timeout, default 2000 (0 = off)
    HISTORY_DB_LOCK_TIMEOUT_MS        server-side lock_timeout, default 1000 (0 = off)

Usage (worker side):

    history = PostgresConversationHistory.from_env()
    await history.open()          # opens the pool and creates the schema (IF NOT EXISTS)
    orchestrator = build_orchestrator(llm, history=history, retriever=retriever,
                                      registry=registry, tool_context=make_tool_context)
    ...
    await history.close()

Errors: an unreachable or too slow database (connection refused, pool timeout,
connection lost mid-query, statement_timeout / lock_timeout hit) raises
``HistoryUnavailableError``; other database errors raise
``HistoryError``. Ownership and partial-turn errors are as in ``history.py``.
Nothing here deletes old rows; see README "Retention".
"""

from __future__ import annotations

import logging
import math
import os
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import AsyncIterator, Mapping

import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from app.memory.history import (
    ConversationOwnershipError,
    HistoryConflictError,
    HistoryError,
    HistoryUnavailableError,
    parse_skier_id,
)
from app.models.schemas import Message

log = logging.getLogger(__name__)

SCHEMA_FILE = Path(__file__).with_name("concierge_schema.sql")


class HistoryConfigError(ValueError):
    """Missing or invalid PostgreSQL history configuration."""


@dataclass(frozen=True)
class PostgresHistoryConfig:
    url: str
    user: str | None = None
    password: str | None = field(default=None, repr=False)
    pool_size: int = 3
    timeout_s: float = 2.0
    max_messages: int = 100
    statement_timeout_ms: int = 2000
    lock_timeout_ms: int = 1000

    def __post_init__(self) -> None:
        _check_conninfo(self.url)
        if self.pool_size < 1 or self.timeout_s <= 0 or self.max_messages < 1:
            raise HistoryConfigError(
                "pool_size and max_messages must be >= 1 and timeout_s > 0")
        if self.statement_timeout_ms < 0 or self.lock_timeout_ms < 0:
            raise HistoryConfigError("statement/lock timeouts must be >= 0 (0 = off)")

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "PostgresHistoryConfig":
        env = os.environ if env is None else env
        url = env.get("DB_URL", "").strip()
        if not url:
            raise HistoryConfigError("DB_URL is not set (postgresql://<host>:5432/ski)")
        try:
            return cls(
                url=url,
                user=env.get("DB_USER") or None,
                password=env.get("DB_PASSWORD") or None,
                pool_size=int(env.get("HISTORY_DB_POOL_SIZE", "3")),
                timeout_s=float(env.get("HISTORY_DB_TIMEOUT_S", "2.0")),
                max_messages=int(env.get("HISTORY_MAX_MESSAGES", "100")),
                statement_timeout_ms=int(env.get("HISTORY_DB_STATEMENT_TIMEOUT_MS", "2000")),
                lock_timeout_ms=int(env.get("HISTORY_DB_LOCK_TIMEOUT_MS", "1000")),
            )
        except ValueError as exc:
            if isinstance(exc, HistoryConfigError):
                raise
            raise HistoryConfigError(f"invalid history setting: {exc}") from None

    def conninfo(self) -> str:
        extra = {k: v for k, v in (("user", self.user), ("password", self.password)) if v}
        # Server-side limits for every statement of these sessions: a stuck lock or a slow server
        # ends as QueryCanceled / LockNotAvailable (both OperationalError -> HistoryUnavailableError).
        options = (f"-c statement_timeout={self.statement_timeout_ms} "
                   f"-c lock_timeout={self.lock_timeout_ms}")
        # libpq takes whole seconds and treats 1 as 2
        return make_conninfo(self.url, connect_timeout=max(2, math.ceil(self.timeout_s)),
                             options=options, **extra)


_CONNINFO_FORMS = 'postgresql://<host>:5432/ski or "host=<host> dbname=ski"'


def _check_conninfo(url: str) -> None:
    """Accept what libpq accepts: a postgresql:// (or postgres://) URL or a keyword string.

    The messages never echo the value: it may contain a password.
    """
    text = url.strip()
    if not text:
        raise HistoryConfigError(f"database connection string is empty (use {_CONNINFO_FORMS})")
    if text.lower().startswith("jdbc:"):
        raise HistoryConfigError("database connection string is a JDBC URL; "
                                 f"the Python service needs {_CONNINFO_FORMS}")
    if "://" in text.split("=", 1)[0] and not text.startswith(("postgresql://", "postgres://")):
        raise HistoryConfigError(f"unsupported database URL scheme (use {_CONNINFO_FORMS})")
    try:
        conninfo_to_dict(text)
    except psycopg.ProgrammingError:     # the driver's message quotes the string: not passed on
        raise HistoryConfigError(f"invalid database connection string (use {_CONNINFO_FORMS})") from None


class PostgresConversationHistory:
    def __init__(self, config: PostgresHistoryConfig) -> None:
        self.config = config
        self._pool = AsyncConnectionPool(
            config.conninfo(),
            min_size=1,
            max_size=config.pool_size,
            timeout=config.timeout_s,
            check=AsyncConnectionPool.check_connection,  # drop connections broken by a DB restart
            open=False,
            name="concierge-history",
        )

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "PostgresConversationHistory":
        return cls(PostgresHistoryConfig.from_env(env))

    async def open(self, *, ensure_schema: bool = True) -> None:
        """Open the pool (without waiting for it) and create the schema if asked.

        Raises ``HistoryUnavailableError`` if the schema cannot be created; the
        pool is closed again in that case.
        """
        await self._pool.open(wait=False)
        if ensure_schema:
            try:
                await self.ensure_schema()
            except BaseException:
                await self._pool.close()
                raise

    async def close(self) -> None:
        await self._pool.close()

    @property
    def pool(self) -> AsyncConnectionPool:
        """The Concierge's PostgreSQL pool, shared with Resort RAG (``PgVectorResortRetriever``).

        This object opens and closes it; borrowers only take connections. One pool of
        ``HISTORY_DB_POOL_SIZE`` connections serves both, so the agent node's connection
        count to the shared database does not grow with RAG.
        """
        return self._pool

    async def __aenter__(self) -> "PostgresConversationHistory":
        await self.open()
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.close()

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[psycopg.AsyncConnection]:
        try:
            async with self._pool.connection() as conn, conn.transaction():
                yield conn
        # OperationalError includes QueryCanceled (statement_timeout) and LockNotAvailable (lock_timeout)
        except (PoolTimeout, psycopg.OperationalError) as exc:
            raise HistoryUnavailableError(f"conversation history store unavailable: {exc}") from exc
        except psycopg.Error as exc:
            raise HistoryError(f"conversation history database error: {exc}") from exc

    async def ensure_schema(self) -> None:
        sql = SCHEMA_FILE.read_text(encoding="utf-8")
        async with self._transaction() as conn:
            # replicas starting together must not race on CREATE ... IF NOT EXISTS
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext('concierge.schema'))")
            await conn.execute(sql)

    async def get_recent(self, conversation_id: str, skier_id: int, limit: int) -> list[Message]:
        skier_id = parse_skier_id(skier_id)
        if limit <= 0:
            return []
        limit = min(limit, self.config.max_messages)
        async with self._transaction() as conn:
            cur = await conn.execute(
                "SELECT skier_id FROM concierge.conversations WHERE id = %s", (conversation_id,))
            row = await cur.fetchone()
            if row is None:
                return []
            if row[0] != skier_id:
                raise ConversationOwnershipError(
                    "conversation does not belong to the requesting skier")
            cur = await conn.execute(
                "SELECT role, content, created_at FROM concierge.conversation_messages "
                "WHERE conversation_id = %s ORDER BY id DESC LIMIT %s",
                (conversation_id, limit))
            rows = await cur.fetchall()
        return [Message(role=r, content=c, created_at=t) for r, c, t in reversed(rows)]

    async def append_turn(
        self, conversation_id: str, skier_id: int, job_id: str, question: str, answer: str
    ) -> None:
        """One transaction: create/verify the conversation, insert both messages, touch updated_at.

        Concurrent writes to one conversation wait on its row lock; a concurrent retry
        of the same job then finds both rows (UNIQUE constraint) and does nothing.
        """
        skier_id = parse_skier_id(skier_id)
        async with self._transaction() as conn:
            await conn.execute(
                "INSERT INTO concierge.conversations (id, skier_id) VALUES (%s, %s) "
                "ON CONFLICT (id) DO NOTHING", (conversation_id, skier_id))
            # FOR UPDATE: the row lock (held until commit) keeps one turn's two message ids adjacent
            # when two jobs of one conversation write at once. Not job ordering: that is the queue's.
            cur = await conn.execute(
                "SELECT skier_id FROM concierge.conversations WHERE id = %s FOR UPDATE",
                (conversation_id,))
            (owner,) = await cur.fetchone()
            if owner != skier_id:
                raise ConversationOwnershipError(
                    "conversation does not belong to the requesting skier")

            inserted = []
            for role, content in (("user", question), ("assistant", answer)):
                cur = await conn.execute(
                    "INSERT INTO concierge.conversation_messages (conversation_id, job_id, role, content) "
                    "VALUES (%s, %s, %s, %s) "
                    "ON CONFLICT (conversation_id, job_id, role) DO NOTHING RETURNING id",
                    (conversation_id, job_id, role, content))
                if await cur.fetchone() is not None:
                    inserted.append(role)

            if not inserted:
                log.info("history turn of job %s already saved; retry is a no-op", job_id)
                return
            if len(inserted) == 1:  # raising rolls back the row inserted above
                raise HistoryConflictError(
                    f"job {job_id} has a partial turn in conversation {conversation_id}")
            await conn.execute(
                "UPDATE concierge.conversations SET updated_at = NOW() WHERE id = %s",
                (conversation_id,))
"""Concierge data contracts (jobs, module I/O, execution trace).

These are Concierge-internal models. They deliberately do NOT mirror the Java
Stats / Leaderboard response schemas, which have not been provided yet: tool
payloads are carried as an opaque ``data`` dict until those contracts exist.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------------ jobs


class ConciergeJob(BaseModel):
    """One user question = one job. The worker runs the whole agent loop for it."""

    job_id: str
    conversation_id: str
    question: str
    skier_id: str               # trusted context, never taken from the LLM
    resort_id: str | None = None
    # optional, as the Java job message sends it (Integer dayID 1..366, validated by ski-server); trusted
    # context like skier_id, never taken from the LLM
    day_id: int | None = None     # the day the question is about
    submitted_at: datetime = Field(default_factory=_now)


class ToolCallRecord(BaseModel):
    """Trace entry for one LLM-requested tool call (not user-facing history)."""

    round: int
    call_id: str
    name: str
    status: Literal["ok", "cached", "rejected", "error"]
    latency_ms: float = 0.0
    error: str | None = None
    ignored_args: list[str] = Field(default_factory=list)  # untrusted args dropped


class ExecutionTrace(BaseModel):
    llm_rounds: int = 0
    llm_latency_ms: list[float] = Field(default_factory=list)
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    prompt_tokens: int = 0      # summed from LLM usage, when reported
    completion_tokens: int = 0
    total_latency_ms: float = 0.0
    history_degraded: bool = False  # history store unreachable: job ran without past turns
    context_over_budget: bool = False  # context still above max_total_size after all trimming
    # set with status "degraded": the answer is the facts-only fallback (the model was unavailable, its reply
    # was empty, or an agent or context limit was reached)
    fallback_used: bool = False
    # the Gateway's reason (circuit_open, llm_timeout, ...), empty_llm_reply, or the limit reached:
    # max_rounds_exceeded, max_tool_calls_exceeded or context_over_budget
    fallback_reason: str | None = None


JobOutcome = Literal[
    "completed",
    "degraded",         # no model answer (model unavailable, empty reply, an agent or context limit);
                        # answer = facts-only fallback
    "max_rounds_exceeded",
    "max_tool_calls_exceeded",
    "context_over_budget",   # still above ContextLimits.max_total_size after trimming (the protected content or
                             # the latest round's tool traffic); nothing sent, no facts for a fallback
    "deadline_exceeded",
    "llm_error",
    "internal_error",   # unexpected Concierge-side failure; trace is still returned
]


class ConciergeJobResult(BaseModel):
    job_id: str
    conversation_id: str
    status: JobOutcome
    answer: str | None = None   # only set when status is "completed" or "degraded"
    error: str | None = None
    trace: ExecutionTrace = Field(default_factory=ExecutionTrace)


# ------------------------------------------------------------------ module I/O


class Message(BaseModel):
    """One user-facing conversation turn stored by Conversation History."""

    role: Literal["user", "assistant"]
    content: str
    created_at: datetime = Field(default_factory=_now)


class RetrievedDoc(BaseModel):
    """A resort-information snippet returned by Resort RAG."""

    doc_id: str
    title: str
    content: str
    score: float = 0.0
    source: str = "unknown"  # provenance, e.g. "synthetic-sample:resort_1.json"
    resort_id: int | None = None        # None: a global document
    document_type: str | None = None    # lift | trail | hours | general
    lift_id: int | None = None          # lift documents (always None for trails)
    lift_ids: list[int] = Field(default_factory=list)  # trail documents only: the lifts serving it
```

</details>

I'm still reading: I've covered the Java server and the worker, and I'm now on the Concierge agent loop and the teammates' analysis script, which expects certain row names from our JMeter results.

<details><summary>Tool call: Read — &lt;Claude Code project folder&gt;/&lt;session id&gt;/tool-results/&lt;local id&gt;.txt</summary>

Result:

```text
1	"""Concierge Orchestrator: runs the whole LLM-driven agent loop for ONE job.
2	
3	    load history (skier-owned; degraded to none if the store is down)
4	        -> initial messages + tool definitions
5	    repeat (<= max_llm_rounds):
6	        fit context -> LLM round
7	        final text?  -> done
8	        tool calls?  -> await registry.execute(...) for each (concurrently, each
9	                        under tool_timeout_s) -> append assistant tool-call message
10	                        and tool-result messages -> next round
11	    return the result (the loop never writes history: the worker saves the turn
12	    only after it has stored the job result, see ``ConciergeAdapter.after_finish``)
13	
14	Time: when the tool context carries the worker's Deadline (``ctx.deadline``, the SLA
15	counted from when the job was created, so queue time included), the loop runs for
16	min(job_deadline_s, the worker's remaining time), so ``run()`` returns before the worker
17	cuts the job off.
18	
19	The LLM decides which tools to call. Tools are the shared async ToolRegistry
20	(``ski_agent.tools.tool_registry``): it parses and validates arguments, caches
21	repeated calls per job (in the job's ToolContext), maps errors and records
22	metrics. Individual tool calls run inside this job; they are never separate
23	queue jobs. Provider-level timeouts, retries and circuit breaking are the shared
24	LLM Gateway's responsibility; this loop only enforces its own limits (rounds, tool calls, overall job deadline) plus two
25	backstop timeouts: per tool call and per history operation. Once the shared Tool
26	Layer enforces its own timeout, set ``tool_timeout_s`` slightly above it (or None).
27	
28	Fallback: when the Gateway gives up on a model call (it raises ``LlmUnavailable``,
29	recognised here by its ``reason``: circuit_open, llm_timeout, rate_limited,
30	llm_error, deadline), the loop writes a facts-only answer (``app.agent.fallback``)
31	from the tool results this job already has; successful calls are not repeated.
32	If the model failed in round 1 (no tool results yet), the asking skier's stats are
33	fetched once through the registry, only when the worker's deadline leaves time for it. A reply with neither usable text nor
34	tool calls is handled the same way, with reason ``empty_llm_reply`` (as recap does).
35	Hitting an agent limit (``max_rounds_exceeded``, ``max_tool_calls_exceeded``, and
36	``context_over_budget`` when trimming cannot fit ``max_total_size``) uses the collected
37	facts too, with that limit as the reason, but never makes another tool call. An
38	over-budget request is never sent to the model.
39	The result is status ``degraded`` with
40	that answer and no error, and ``trace.fallback_used`` / ``trace.fallback_reason``;
41	the worker adapter sends it as a degraded "done". No facts at all -> ``llm_error`` as before.
42	"""
43	
44	from __future__ import annotations
45	
46	import asyncio
47	import json
48	import logging
49	import time
50	from dataclasses import dataclass
51	from typing import Any, Awaitable, Callable, Protocol
52	
53	from app.agent.context_builder import AgentMessages, ContextBuilder, job_context
54	from app.agent.fallback import STATS_TOOL, ToolOutcome, fallback_answer
55	from app.agent.llm import AgentLLM, ChatMessage, ToolCall
56	from app.memory.history import ConversationHistory, HistoryUnavailableError, parse_skier_id
57	from app.retrieval.resort_rag import parse_resort_id
58	from app.models.schemas import (
59	    ConciergeJob,
60	    ConciergeJobResult,
61	    ExecutionTrace,
62	    JobOutcome,
63	    Message,
64	    ToolCallRecord,
65	)
66	
67	log = logging.getLogger(__name__)
68	
69	# Optional observer for live progress (e.g. SSE "progress" events). It is
70	# called after each tool round. It must not affect the loop: errors are logged
71	# and ignored. Note that it is awaited inside the job deadline.
72	ProgressCallback = Callable[[dict[str, Any]], Awaitable[None]]
73	
74	
75	class ToolExecutor(Protocol):
76	    """What the loop needs from the shared ToolRegistry (not imported here, so this
77	    module does not depend on the shared package being installed)."""
78	
79	    def specs(self) -> list[dict[str, Any]]: ...
80	
81	    async def execute(self, name: str, args: Any, ctx: Any) -> Any:
82	        """Returns a ToolResult (``ok``, ``error``, ``cached``, ``to_model_content()``); never raises."""
83	        ...
84	
85	
86	# Builds the shared ToolContext (its Job + Deadline) for ONE job: (job, job_deadline_s) -> ToolContext.
87	# It must return a fresh context per job: the registry's per-job cache lives in it.
88	# INTEGRATION POINT: supplied by the wiring that owns the shared Job / Deadline types.
89	ToolContextFactory = Callable[[ConciergeJob, float], Any]
90	
91	# registry error codes caused by the model's call (rejected) rather than by the tool failing
92	_REJECTED = frozenset({"bad_args", "unknown_tool"})
93	
94	# round-1 fallback stats fetch: started only with at least FALLBACK_MIN_S of worker time left, and
95	# bounded to end FALLBACK_MARGIN_S before the worker deadline
96	FALLBACK_MIN_S = 0.5
97	FALLBACK_MARGIN_S = 0.2
98	
99	
100	@dataclass(frozen=True)
101	class AgentLimits:
102	    max_llm_rounds: int = 4
103	    max_tool_calls: int = 6         # per job, across all rounds
104	    job_deadline_s: float = 30.0    # whole loop, measured from when the worker starts it
105	    # per tool execution; None = only the job deadline. On expiry the call is cancelled; a
106	    # built-in tool's blocking SkiApiClient request finishes in its worker thread, unused.
107	    tool_timeout_s: float | None = 5.0
108	    history_timeout_s: float | None = 3.0   # per history read (and the worker's save); None = no limit
109	
110	
111	def _remaining_fn(ctx: Any) -> Callable[[], float] | None:
112	    """``ctx.deadline.remaining`` (the worker's shared Deadline), or None if the context has none."""
113	    remaining = getattr(getattr(ctx, "deadline", None), "remaining", None)
114	    return remaining if callable(remaining) else None
115	
116	
117	def _unavailable_reason(exc: Exception) -> str | None:
118	    """The Gateway's give-up reason (``LlmUnavailable.reason``), or None for any other error."""
119	    reason = getattr(exc, "reason", None)
120	    return reason if isinstance(reason, str) and reason else None
121	
122	
123	def _args(arguments: str) -> dict[str, Any]:
124	    try:
125	        parsed = json.loads(arguments) if arguments and arguments.strip() else {}
126	    except ValueError:
127	        return {}
128	    return parsed if isinstance(parsed, dict) else {}
129	
130	
131	def _ms(start: float) -> float:
132	    return round((time.perf_counter() - start) * 1000, 3)
133	
134	
135	class ConciergeOrchestrator:
136	    def __init__(
137	        self,
138	        *,
139	        llm: AgentLLM,
140	        registry: ToolExecutor,
141	        tool_context: ToolContextFactory,
142	        history: ConversationHistory,
143	        context_builder: ContextBuilder,
144	        limits: AgentLimits | None = None,
145	    ) -> None:
146	        self.llm = llm
147	        self.registry = registry
148	        self.tool_context = tool_context
149	        self.history = history
150	        self.context_builder = context_builder
151	        self.limits = limits or AgentLimits()
152	
153	    async def run(
154	        self, job: ConciergeJob, progress: ProgressCallback | None = None
155	    ) -> ConciergeJobResult:
156	        """Entry point for the (shared) worker: one call per job."""
157	        start = time.perf_counter()
158	        trace = ExecutionTrace()
159	        budget_s = self.limits.job_deadline_s
160	        deadline = None
161	        try:
162	            # history is keyed by the database INT; job.skier_id is the trusted id from the job
163	            skier_id = parse_skier_id(job.skier_id)
164	            # the job's resort id (str in the API) must be an int 1..10; invalid fails the job here,
165	            # before history, LLM or tools, like an invalid skier id
166	            parse_resort_id(job.resort_id)
167	            ctx = self.tool_context(job, self.limits.job_deadline_s)  # one per job: holds the tool cache
168	            worker_left = _remaining_fn(ctx)
169	            if worker_left is not None:
170	                budget_s = min(budget_s, worker_left())
171	            async with asyncio.timeout(budget_s) as deadline:
172	                status, answer, error = await self._loop(job, skier_id, ctx, trace, progress)
173	        except TimeoutError as exc:
174	            if deadline is not None and deadline.expired():
175	                status, answer, error = (
176	                    "deadline_exceeded", None,
177	                    f"job deadline of {round(budget_s, 3)}s exceeded",
178	                )
179	            else:
180	                status, answer, error = "internal_error", None, f"TimeoutError: {exc}"
181	        except Exception as exc:  # keep the trace for debugging failed jobs
182	            status, answer, error = "internal_error", None, f"{type(exc).__name__}: {exc}"
183	
184	        trace.total_latency_ms = _ms(start)
185	        return ConciergeJobResult(
186	            job_id=job.job_id, conversation_id=job.conversation_id,
187	            status=status, answer=answer, error=error, trace=trace,
188	        )
189	
190	    async def _loop(
191	        self, job: ConciergeJob, skier_id: int, ctx: Any, trace: ExecutionTrace,
192	        progress: ProgressCallback | None,
193	    ) -> tuple[JobOutcome, str | None, str | None]:
194	        limits = self.limits
195	        past = await self._load_history(job, skier_id, trace)
196	        state: AgentMessages = self.context_builder.initial(past, job.question, job_context(job))
197	        tool_defs = self.registry.specs()
198	        collected: list[ToolOutcome] = []   # this job's successful tool results, for a fallback answer
199	
200	        for round_no in range(1, limits.max_llm_rounds + 1):
201	            messages = self.context_builder.fit(state, tool_defs)
202	            if state.over_budget:   # trimming could not reach max_total_size: never send it
203	                trace.context_over_budget = True
204	                size = self.context_builder.size(messages, tool_defs)
205	                log.warning("job %s: context of %d exceeds max_total_size %s after trimming; not sent",
206	                            job.job_id, size, self.context_builder.limits.max_total_size)
207	                answer = await self._fallback(job, ctx, collected, trace, "context_over_budget",
208	                                              round_no, tool_defs, fetch=False)
209	                if answer is not None:
210	                    return "degraded", answer, None
211	                return ("context_over_budget", None,
212	                        f"context of {size} exceeds max_total_size "
213	                        f"{self.context_builder.limits.max_total_size} after trimming")
214	            t0 = time.perf_counter()
215	            try:
216	                reply = await self.llm.complete(messages, tool_defs)
217	            except Exception as exc:
218	                reason = _unavailable_reason(exc)
219	                if reason is not None:   # the Gateway gave up: answer from the facts already collected
220	                    answer = await self._fallback(job, ctx, collected, trace, reason, round_no, tool_defs)
221	                    if answer is not None:
222	                        return "degraded", answer, None
223	                return "llm_error", None, f"{type(exc).__name__}: {exc}"
224	            trace.llm_rounds += 1
225	            trace.llm_latency_ms.append(_ms(t0))
226	            if reply.usage:
227	                trace.prompt_tokens += reply.usage.prompt_tokens
228	                trace.completion_tokens += reply.usage.completion_tokens
229	
230	            if not reply.tool_calls:
231	                if not (reply.content or "").strip():   # like recap: no usable text -> "empty_llm_reply"
232	                    answer = await self._fallback(job, ctx, collected, trace, "empty_llm_reply",
233	                                                  round_no, tool_defs)
234	                    if answer is not None:
235	                        return "degraded", answer, None
236	                    return "llm_error", None, "LLM returned neither text nor tool calls"
237	                return "completed", reply.content, None
238	
239	            if len(trace.tool_calls) + len(reply.tool_calls) > limits.max_tool_calls:
240	                answer = await self._fallback(job, ctx, collected, trace, "max_tool_calls_exceeded",
241	                                              round_no, tool_defs, fetch=False)
242	                if answer is not None:
243	                    return "degraded", answer, None
244	                return ("max_tool_calls_exceeded", None,
245	                        f"tool-call limit of {limits.max_tool_calls} per job reached")
246	
247	            assistant, oversized = self.context_builder.assistant_message(reply.content, reply.tool_calls)
248	            state.turn.append(assistant)
249	            outcomes = await asyncio.gather(
250	                *(self._reject_oversized(call, round_no) if big else self._run_tool(call, ctx, round_no, collected)
251	                  for call, big in zip(reply.tool_calls, oversized)))
252	            for call, (content, record) in zip(reply.tool_calls, outcomes):
253	                trace.tool_calls.append(record)
254	                state.turn.append(self.context_builder.tool_message(call.id, content))
255	            await self._notify(progress, {
256	                "round": round_no,
257	                "tool_calls": [{"name": r.name, "status": r.status}
258	                               for r in trace.tool_calls if r.round == round_no],
259	            })
260	
261	        answer = await self._fallback(job, ctx, collected, trace, "max_rounds_exceeded",
262	                                      limits.max_llm_rounds, tool_defs, fetch=False)
263	        if answer is not None:
264	            return "degraded", answer, None
265	        return ("max_rounds_exceeded", None,
266	                f"no final answer within {limits.max_llm_rounds} LLM rounds")
267	
268	    async def _fallback(
269	        self, job: ConciergeJob, ctx: Any, collected: list[ToolOutcome], trace: ExecutionTrace,
270	        reason: str, round_no: int, tool_defs: list[dict[str, Any]], *, fetch: bool = True,
271	    ) -> str | None:
272	        """A facts-only answer (and trace.fallback_*), or None if this job has no facts.
273	        ``fetch=False``: only the facts already collected, no tool call."""
274	        if fetch and not collected and round_no == 1:
275	            await self._fetch_fallback_stats(job, ctx, collected, trace, round_no, tool_defs)
276	        answer = fallback_answer(job, collected)
277	        if answer is None:
278	            log.warning("job %s: no model answer (%s) and no facts for a fallback", job.job_id, reason)
279	            return None
280	        trace.fallback_used = True
281	        trace.fallback_reason = reason
282	        log.warning("job %s: no model answer (%s); facts-only answer", job.job_id, reason)
283	        return answer
284	
285	    async def _fetch_fallback_stats(
286	        self, job: ConciergeJob, ctx: Any, collected: list[ToolOutcome], trace: ExecutionTrace,
287	        round_no: int, tool_defs: list[dict[str, Any]],
288	    ) -> None:
289	        """One get_skier_stats for the asking skier, if the registry has it and the worker deadline allows."""
290	        if not any(t.get("function", {}).get("name") == STATS_TOOL for t in tool_defs):
291	            return
292	        remaining = _remaining_fn(ctx)
293	        budget = self.limits.tool_timeout_s
294	        if remaining is not None:
295	            left = remaining()
296	            if left < FALLBACK_MIN_S:
297	                log.info("job %s: %.2fs left, no fallback stats fetch", job.job_id, left)
298	                return
299	            budget = left - FALLBACK_MARGIN_S if budget is None else min(budget, left - FALLBACK_MARGIN_S)
300	        skiers = [int(job.skier_id)]
301	        calls = [ToolCall(id=f"fallback-stats-{s}", name=STATS_TOOL, arguments=json.dumps({"skierID": s}))
302	                 for s in skiers]
303	        try:
304	            async with asyncio.timeout(budget):
305	                outcomes = await asyncio.gather(*(self._run_tool(c, ctx, round_no, collected) for c in calls))
306	        except TimeoutError:
307	            log.warning("job %s: fallback stats fetch timed out", job.job_id)
308	            return
309	        trace.tool_calls.extend(record for _, record in outcomes)
310	
311	    async def _load_history(
312	        self, job: ConciergeJob, skier_id: int, trace: ExecutionTrace
313	    ) -> list[Message]:
314	        """Recent turns of this skier's conversation.
315	
316	        Store unreachable or slower than ``history_timeout_s`` -> answer without
317	        history (``trace.history_degraded``). Ownership violations and other errors
318	        propagate and fail the job. The job deadline still applies on top: when it
319	        expires first, the cancellation propagates and the job is deadline_exceeded.
320	        """
321	        try:
322	            async with asyncio.timeout(self.limits.history_timeout_s):
323	                return await self.history.get_recent(
324	                    job.conversation_id, skier_id,
325	                    self.context_builder.limits.max_history_messages)
326	        except (HistoryUnavailableError, TimeoutError) as exc:
327	            log.warning("history unavailable for job %s; continuing without it: %s",
328	                        job.job_id, exc or type(exc).__name__)
329	            trace.history_degraded = True
330	            return []
331	
332	    @staticmethod
333	    async def _notify(progress: ProgressCallback | None, data: dict[str, Any]) -> None:
334	        if progress is None:
335	            return
336	        try:
337	            await progress(data)
338	        except Exception:
339	            log.exception("progress callback failed; continuing")
340	
341	    async def _reject_oversized(self, call: ToolCall, round_no: int) -> tuple[str, ToolCallRecord]:
342	        """The result of a call whose arguments exceed max_tool_call_args_chars: rejected, never run."""
343	        limit = self.context_builder.limits.max_tool_call_args_chars
344	        note = f"arguments longer than {limit} characters; not run"
345	        content = self.context_builder.tool_content({"ok": False, "error": "bad_args", "note": note})
346	        return content, ToolCallRecord(round=round_no, call_id=call.id, name=call.name, status="rejected",
347	                                       error=f"bad_args: {note}")
348	
349	    async def _run_tool(
350	        self, call: ToolCall, ctx: Any, round_no: int, collected: list[ToolOutcome] | None = None,
351	    ) -> tuple[str, ToolCallRecord]:
352	        """One tool call through the shared registry, under ``tool_timeout_s``.
353	
354	        A successful result is also appended to ``collected`` (for a fallback answer).
355	
356	        Never raises except CancelledError (BaseException, deliberately not caught), so one
357	        bad call cannot abort gather() and discard the other calls' results. The registry
358	        itself validates, caches (ok results only) and maps tool errors to a ToolResult.
359	        """
360	        t0 = time.perf_counter()
361	
362	        def failure(error: str, detail: str, note: str | None = None):
363	            body = {"ok": False, "error": error, **({"note": note} if note else {})}
364	            return self.context_builder.tool_content(body), ToolCallRecord(
365	                round=round_no, call_id=call.id, name=call.name, status="error",
366	                latency_ms=_ms(t0), error=detail)
367	
368	        timeout = asyncio.timeout(self.limits.tool_timeout_s)
369	        try:
370	            async with timeout:
371	                result = await self.registry.execute(call.name, call.arguments, ctx)
372	            # the registry's own wire format, then bounded by the context builder (valid JSON)
373	            content = self.context_builder.tool_content(json.loads(result.to_model_content()))
374	        except TimeoutError as exc:
375	            if not timeout.expired():  # raised from inside, not our backstop
376	                return failure("tool_bug", f"TimeoutError: {exc}")
377	            # never reaches the registry's cache, so a later identical call runs again
378	            return failure("timeout", f"timeout after {self.limits.tool_timeout_s}s",
379	                           f"no response within {self.limits.tool_timeout_s}s")
380	        except Exception as exc:  # e.g. an unserializable result
381	            return failure("tool_bug", f"{type(exc).__name__}: {exc}")
382	
383	        if result.ok and collected is not None:
384	            collected.append(ToolOutcome(call.name, _args(call.arguments), result.data, result.not_found))
385	        if result.cached:
386	            status = "cached"
387	        elif result.ok:
388	            status = "ok"
389	        else:
390	            status = "rejected" if result.error in _REJECTED else "error"
391	        error = None if result.ok else (
392	            f"{result.error}: {result.note}" if result.note else result.error)
393	        return content, ToolCallRecord(round=round_no, call_id=call.id, name=call.name,
394	                                       status=status, latency_ms=_ms(t0), error=error)
395	"""Concierge Context Builder: initial messages + per-round budget enforcement.
396	
397	Limits are configuration (``ContextLimits``). Size is measured by an injectable
398	``size_fn`` (character count by default); a token counter from the shared LLM
399	infrastructure can be substituted later without changing callers. The overall
400	budget (``max_total_size``) is 32,000 characters by default (None = off); the other
401	limits always apply. Before anything enters the context: each loaded history message is
402	cut to ``max_history_message_chars`` (1,000; the stored history is not changed), the
403	question to ``max_question_chars`` (2,000), the model's text in a tool-call round to
404	``max_assistant_message_chars`` (1,000), and a tool call whose arguments exceed
405	``max_tool_call_args_chars`` (1,000) keeps its id but gets ``ARGS_OMITTED`` as arguments
406	(the orchestrator does not run it). When ``fit`` cannot reach the budget,
407	``over_budget`` is set and the orchestrator does not send the request.
408	
409	History is handled in whole turns (a user question with its answer): an answer
410	is never kept without its question.
411	
412	``fit`` runs before EVERY LLM round, because tool results accumulate. The size
413	it measures includes the tool definitions sent with the request. When
414	``max_total_size`` is exceeded it trims, in order:
415	  1. the oldest conversation-history turns;
416	  2. tool results from earlier rounds (content replaced by a short marker, so
417	     every tool_call keeps its matching tool message).
418	The system prompt, the current question, assistant tool-call messages and the
419	latest round's tool results are never trimmed. If the context is still over
420	budget after that, ``AgentMessages.over_budget`` is set (the orchestrator
421	records it in the trace) and the messages are sent anyway.
422	
423	Tool results are bounded structurally (``tool_content``): long strings and
424	lists are shortened BEFORE serialization, so the LLM always gets valid JSON.
425	
426	The job's trusted ids (skier, optional resort and day) are added to the
427	system prompt by ``job_context`` so the model can pass them to the tools; the
428	tools still check them against the job, whatever the model sends.
429	"""
430	
431	from __future__ import annotations
432	
433	import json
434	from dataclasses import dataclass, field
435	from typing import Any, Callable
436	
437	from app.agent.llm import ChatMessage, ToolCall
438	from app.models.schemas import ConciergeJob, Message
439	
440	DEFAULT_SYSTEM_INSTRUCTIONS = (
441	    "You are the SkiTrak Concierge. Answer the skier's question about their skiing "
442	    "activity and the resort. Use the provided tools when you need the skier's stats, "
443	    "the leaderboard, or resort information. Base answers only on conversation history "
444	    "and tool results; if information is missing, say so instead of guessing."
445	)
446	TRIMMED_MARKER = '{"omitted": "tool result trimmed to fit context budget"}'
447	_MINIMAL_TRUNCATED = '{"truncated": true}'
448	MIN_TOOL_RESULT_CHARS = len(_MINIMAL_TRUNCATED)  # 19: below this no valid JSON result fits
449	HISTORY_TRUNCATED_MARKER = " ...[truncated]"     # ends a shortened history message (counted in the limit)
450	TRUNCATED_MARKER = HISTORY_TRUNCATED_MARKER        # the same marker for every shortened text
451	ARGS_OMITTED = '{"omitted": "arguments too long"}'  # valid JSON put in place of oversized tool-call arguments
452	
453	
454	
455	def job_context(job: ConciergeJob) -> str:
456	    """The job's ids as a system-prompt line; fields the request did not send are left out."""
457	    parts = [f"skierID={job.skier_id} (the asking skier)"]
458	    if job.resort_id is not None:
459	        parts.append(f"resortID={job.resort_id}")
460	    if job.day_id is not None:
461	        parts.append(f"dayID={job.day_id} (the day the question is about)")
462	    return "Request context (from the request, not from the user's text): " + "; ".join(parts) + "."
463	
464	
465	# (max items per list/dict, max chars per string), tried in order until the result fits
466	_SHRINK_STEPS = ((20, 500), (10, 200), (5, 80), (2, 30))
467	
468	
469	@dataclass(frozen=True)
470	class ContextLimits:
471	    max_history_messages: int = 6       # most recent user/assistant messages loaded (whole turns)
472	    max_documents: int = 3              # cap on RAG top_k per search
473	    max_tool_result_chars: int = 2000   # per tool result, as serialized JSON
474	    max_history_message_chars: int | None = 1000  # per loaded history message, marker included; None = off
475	    max_question_chars: int | None = 2000          # the current question (ski-server already allows <= 500)
476	    max_assistant_message_chars: int | None = 1000  # the model's text in a tool-call round
477	    max_tool_call_args_chars: int | None = 1000    # one tool call's arguments; longer -> rejected, not run
478	    max_total_size: int | None = 32_000  # whole request (messages + tool definitions) in size_fn units; None = off
479	
480	    def __post_init__(self) -> None:
481	        if self.max_tool_result_chars < MIN_TOOL_RESULT_CHARS:
482	            raise ValueError(f"max_tool_result_chars must be >= {MIN_TOOL_RESULT_CHARS} "
483	                             f"(the shortest valid truncated result)")
484	        for name in ("max_history_message_chars", "max_question_chars", "max_assistant_message_chars"):
485	            value = getattr(self, name)
486	            if value is not None and value <= len(TRUNCATED_MARKER):
487	                raise ValueError(f"{name} must be > {len(TRUNCATED_MARKER)} (the truncation marker) or None")
488	        if self.max_tool_call_args_chars is not None and self.max_tool_call_args_chars < len(ARGS_OMITTED):
489	            raise ValueError(f"max_tool_call_args_chars must be >= {len(ARGS_OMITTED)} (the placeholder) or None")
490	
491	
492	@dataclass
493	class AgentMessages:
494	    """The loop's message state, split so trimming knows what each part is."""
495	
496	    system: ChatMessage
497	    history: list[ChatMessage]
498	    turn: list[ChatMessage] = field(default_factory=list)  # question + this job's tool traffic
499	    over_budget: bool = False  # set by fit() when trimming could not reach the budget
500	
501	    def all(self) -> list[ChatMessage]:
502	        return [self.system, *self.history, *self.turn]
503	
504	
505	def _clip(text: str, limit: int | None) -> str:
506	    """At most ``limit`` characters, ending with ``TRUNCATED_MARKER`` when shortened; None = unchanged."""
507	    if limit is None or len(text) <= limit:
508	        return text
509	    return text[:limit - len(TRUNCATED_MARKER)].rstrip() + TRUNCATED_MARKER
510	
511	
512	def _drop_leading_answers(history: list[ChatMessage]) -> None:
513	    while history and history[0].role != "user":
514	        history.pop(0)
515	
516	
517	def _drop_oldest_turn(history: list[ChatMessage]) -> None:
518	    history.pop(0)                  # the oldest question ...
519	    _drop_leading_answers(history)  # ... and its answer
520	
521	
522	def _shrink(value: Any, max_items: int, max_chars: int) -> Any:
523	    if isinstance(value, str):
524	        return value if len(value) <= max_chars else value[:max_chars] + "...[truncated]"
525	    if isinstance(value, dict):
526	        items = list(value.items())
527	        out = {str(k): _shrink(v, max_items, max_chars) for k, v in items[:max_items]}
528	        if len(items) > max_items:
529	            out["_truncated_keys"] = len(items) - max_items
530	        return out
531	    if isinstance(value, (list, tuple)):
532	        out = [_shrink(v, max_items, max_chars) for v in value[:max_items]]
533	        if len(value) > max_items:
534	            out.append(f"...[{len(value) - max_items} more items]")
535	        return out
536	    return value
537	
538	
539	class ContextBuilder:
540	    def __init__(
541	        self,
542	        limits: ContextLimits | None = None,
543	        system_instructions: str = DEFAULT_SYSTEM_INSTRUCTIONS,
544	        size_fn: Callable[[str], int] = len,
545	    ) -> None:
546	        self.limits = limits or ContextLimits()
547	        self.system_instructions = system_instructions
548	        self.size_fn = size_fn
549	
550	    def initial(self, history: list[Message], question: str, context: str | None = None) -> AgentMessages:
551	        """``context`` (e.g. ``job_context(job)``) is appended to the system prompt, which is never trimmed."""
552	        n = self.limits.max_history_messages
553	        recent = [ChatMessage(role=m.role, content=self._history_text(m.content))
554	                  for m in (history[-n:] if n > 0 else [])]
555	        _drop_leading_answers(recent)  # a cut that starts mid-turn drops the orphan answer
556	        return AgentMessages(
557	            system=ChatMessage(role="system", content=self.system_instructions if context is None
558	                               else f"{self.system_instructions}\n\n{context}"),
559	            history=recent,
560	            turn=[ChatMessage(role="user", content=_clip(question, self.limits.max_question_chars))],
561	        )
562	
563	    def _history_text(self, text: str) -> str:
564	        """A past message as sent to the LLM: at most ``max_history_message_chars`` (stored text unchanged)."""
565	        return _clip(text, self.limits.max_history_message_chars)
566	
567	    def assistant_message(self, content: str | None, tool_calls: list[ToolCall]) -> tuple[ChatMessage, list[bool]]:
568	        """The model's tool-call message as kept in the context, and per call whether it was too long to run.
569	
570	        Text over ``max_assistant_message_chars`` is cut. Arguments over ``max_tool_call_args_chars`` are replaced
571	        by ``ARGS_OMITTED`` (valid JSON); the call keeps its id and name, so it still gets its one tool result.
572	        Calls within the limits are kept exactly as the model sent them.
573	        """
574	        limit = self.limits.max_tool_call_args_chars
575	        oversized = [limit is not None and len(c.arguments) > limit for c in tool_calls]
576	        calls = [c.model_copy(update={"arguments": ARGS_OMITTED}) if big else c
577	                 for c, big in zip(tool_calls, oversized)]
578	        text = None if content is None else _clip(content, self.limits.max_assistant_message_chars)
579	        return ChatMessage(role="assistant", content=text, tool_calls=calls), oversized
580	
581	    def tool_content(self, result: Any) -> str:
582	        """Serialize a tool result (or error) to JSON of at most ``max_tool_result_chars``.
583	
584	        Shortens strings and lists before serializing, so the output always parses.
585	        Raises if ``result`` cannot be serialized at all (the orchestrator reports it).
586	        """
587	        limit = self.limits.max_tool_result_chars
588	        text = json.dumps(result, default=str, ensure_ascii=False)
589	        if len(text) <= limit:
590	            return text
591	        for max_items, max_chars in _SHRINK_STEPS:
592	            short = json.dumps({"truncated": True, "result": _shrink(result, max_items, max_chars)},
593	                               default=str, ensure_ascii=False)
594	            if len(short) <= limit:
595	                return short
596	        keep = limit
597	        while keep > 0:  # last resort: a prefix of the JSON text, as a JSON string
598	            short = json.dumps({"truncated": True, "preview": text[:keep]}, ensure_ascii=False)
599	            if len(short) <= limit:
600	                return short
601	            keep //= 2
602	        return _MINIMAL_TRUNCATED
603	
604	    def tool_message(self, call_id: str, content: str) -> ChatMessage:
605	        """``content`` comes from ``tool_content`` (already bounded, valid JSON)."""
606	        return ChatMessage(role="tool", tool_call_id=call_id, content=content)
607	
608	    def size(self, messages: list[ChatMessage], tools: list[dict[str, Any]] | None = None) -> int:
609	        parts = []
610	        for m in messages:
611	            parts.append(f"{m.role}: {m.content or ''}")
612	            parts.extend(f"call {c.name} {c.arguments}" for c in m.tool_calls)
613	        if tools:
614	            parts.append(json.dumps(tools, separators=(",", ":")))
615	        return self.size_fn("\n".join(parts))
616	
617	    def fit(self, state: AgentMessages, tools: list[dict[str, Any]] | None = None) -> list[ChatMessage]:
618	        """Trim ``state`` in place to the budget; return the messages to send.
619	
620	        ``tools`` (the definitions sent with the request) count toward the budget.
621	        """
622	        budget = self.limits.max_total_size
623	        if budget is None:
624	            return state.all()
625	
626	        def over() -> bool:
627	            return self.size(state.all(), tools) > budget
628	
629	        while over() and state.history:
630	            _drop_oldest_turn(state.history)
631	        if over():
632	            last_call = max((i for i, m in enumerate(state.turn) if m.tool_calls), default=-1)
633	            for i, m in enumerate(state.turn[:last_call]):
634	                if m.role == "tool" and m.content != TRIMMED_MARKER:
635	                    state.turn[i] = m.model_copy(update={"content": TRIMMED_MARKER})
636	                    if not over():
637	                        break
638	        state.over_budget = over()
639	        return state.all()
640	"""Facts-only fallback answer, for when the model is unavailable (the assignment's "stats only, no narrative").
641	
642	Written only from this job's SUCCESSFUL tool results, in the shapes ski-server returns
643	(ski_agent/tools/ski_api_client.py, ski-server StatsDao / ResortServlet) and search_resort_info returns:
644	
645	    get_skier_stats          {skierID, totalRuns, totalVertical, favoriteLift, favoriteLiftRuns,
646	                              perResortDay: [{resortID, dayID, runs, vertical}]}   or not_found (no rides yet)
647	    get_resort_leaderboard   {resortID, dayID, top: [{rank, skierID, vertical, runs}]}
648	    search_resort_info       {documents: [{title, content, ...}]}
649	
650	A field that is missing or not a number is left out, never guessed. No fact at all -> None (the caller keeps
651	the failure).
652	"""
653	
654	from __future__ import annotations
655	
656	from dataclasses import dataclass
657	from typing import Any
658	
659	from app.models.schemas import ConciergeJob
660	from app.tools.resort_info_tool import SEARCH_RESORT_INFO
661	
662	# the shared registry's built-in tool names (ski_agent/tools/tool_specs.py; checked by a test)
663	STATS_TOOL = "get_skier_stats"
664	LEADERBOARD_TOOL = "get_resort_leaderboard"
665	SEARCH_TOOL = SEARCH_RESORT_INFO
666	
667	HEADER = ("The assistant cannot write a full answer right now. "
668	          "These are the facts found for your question (no model text):")
669	MAX_LEADERS = 3
670	MAX_DOCUMENTS = 2
671	MAX_SNIPPET_CHARS = 200
672	
673	
674	@dataclass(frozen=True)
675	class ToolOutcome:
676	    """One successful tool call of this job (``ToolResult.ok``)."""
677	
678	    name: str
679	    args: dict[str, Any]
680	    data: dict[str, Any] | None
681	    not_found: bool = False
682	
683	
684	def fallback_answer(job: ConciergeJob, outcomes: list[ToolOutcome]) -> str | None:
685	    me = int(job.skier_id)
686	    lines: list[str] = []
687	    seen_skiers: set[int] = set()
688	    for o in outcomes:
689	        if o.name == STATS_TOOL:
690	            skier = _stats_skier(o, me)
691	            if skier is not None and skier not in seen_skiers:
692	                line = _stats_line(o, skier, me, job.day_id)
693	                if line:
694	                    seen_skiers.add(skier)
695	                    lines.append(line)
696	        elif o.name == LEADERBOARD_TOOL and o.data:
697	            line = _leaderboard_line(o.data, me)
698	            if line and line not in lines:
699	                lines.append(line)
700	        elif o.name == SEARCH_TOOL and o.data:
701	            lines.extend(x for x in _document_lines(o.data) if x not in lines)
702	    if not lines:
703	        return None
704	    return HEADER + "\n" + "\n".join(f"- {line}" for line in lines)
705	
706	
707	# ---- stats ---------------------------------------------------------------------------------------
708	
709	def _stats_skier(o: ToolOutcome, me: int) -> int | None:
710	    """The skier the result belongs to: its skierID, else (404) the asking skier, the only skier the registry
711	    reads for this job."""
712	    if o.data is not None:
713	        return _int(o.data.get("skierID"))
714	    return me
715	
716	
717	def _who(skier: int, me: int) -> str:
718	    return "You" if skier == me else f"Skier {skier}"
719	
720	
721	def _stats_line(o: ToolOutcome, skier: int, me: int, day: int | None) -> str | None:
722	    who = _who(skier, me)
723	    if o.not_found:
724	        return f"{who}: no rides recorded yet."
725	    data = o.data or {}
726	    parts = []
727	    runs, vertical = _num(data.get("totalRuns")), _num(data.get("totalVertical"))
728	    if runs is not None:
729	        parts.append(f"{runs} runs")
730	    if vertical is not None:
731	        parts.append(f"{vertical} ft vertical")
732	    text = f"{who}: {' and '.join(parts)} in total" if parts else ""
733	    lift = _int(data.get("favoriteLift"))
734	    if lift is not None:
735	        lift_runs = _num(data.get("favoriteLiftRuns"))
736	        fav = f"favorite lift {lift}" + (f" ({lift_runs} runs)" if lift_runs is not None else "")
737	        text = f"{text}; {fav}" if text else f"{who}: {fav}"
738	    if day is not None and isinstance(data.get("perResortDay"), list):
739	        rows = [r for r in data["perResortDay"] if isinstance(r, dict) and _int(r.get("dayID")) == day]
740	        day_parts = []
741	        for r in rows:
742	            r_runs, r_vert, resort = _num(r.get("runs")), _num(r.get("vertical")), _int(r.get("resortID"))
743	            if r_runs is None or r_vert is None:
744	                continue
745	            day_parts.append(f"{r_runs} runs and {r_vert} ft" + (f" at resort {resort}" if resort is not None else ""))
746	        day_text = (f"on day {day}: " + "; ".join(day_parts)) if day_parts else (
747	            f"no rides recorded on day {day}" if not rows else "")
748	        if day_text:
749	            text = f"{text}; {day_text}" if text else f"{who}: {day_text}"
750	    return f"{text}." if text else None
751	
752	
753	# ---- leaderboard ---------------------------------------------------------------------------------
754	
755	def _leaderboard_line(data: dict[str, Any], me: int) -> str | None:
756	    top = data.get("top")
757	    if not isinstance(top, list):
758	        return None
759	    resort, day = _int(data.get("resortID")), _int(data.get("dayID"))
760	    title = "Leaderboard" + (f" at resort {resort}" if resort is not None else "") + (
761	        f" on day {day}" if day is not None else "")
762	    entries = [e for e in top if isinstance(e, dict) and _int(e.get("rank")) is not None
763	               and _int(e.get("skierID")) is not None]
764	    if not entries:
765	        return f"{title}: no skiers recorded." if not top else None
766	
767	    def entry(e: dict[str, Any]) -> str:
768	        skier, vertical = _int(e["skierID"]), _num(e.get("vertical"))
769	        name = "you" if skier == me else f"skier {skier}"
770	        return f"#{_int(e['rank'])} {name}" + (f" ({vertical} ft)" if vertical is not None else "")
771	
772	    shown = entries[:MAX_LEADERS]
773	    shown += [e for e in entries[MAX_LEADERS:] if _int(e["skierID"]) == me]
774	    return f"{title}: " + ", ".join(entry(e) for e in shown) + "."
775	
776	
777	# ---- resort documents ----------------------------------------------------------------------------
778	
779	def _document_lines(data: dict[str, Any]) -> list[str]:
780	    docs = data.get("documents")
781	    if not isinstance(docs, list):
782	        return []
783	    lines = []
784	    for d in docs[:MAX_DOCUMENTS]:
785	        if not isinstance(d, dict) or not isinstance(d.get("title"), str) or not d["title"].strip():
786	            continue
787	        content = d.get("content") if isinstance(d.get("content"), str) else ""
788	        snippet = " ".join(content.split())
789	        if len(snippet) > MAX_SNIPPET_CHARS:
790	            snippet = snippet[:MAX_SNIPPET_CHARS].rstrip() + "..."
791	        lines.append(f"Resort information, {d['title'].strip()}" + (f": {snippet}" if snippet else "."))
792	    return lines
793	
794	
795	# ---- values --------------------------------------------------------------------------------------
796	
797	def _int(v: Any) -> int | None:
798	    if isinstance(v, bool):
799	        return None
800	    if isinstance(v, int):
801	        return v
802	    if isinstance(v, float) and v.is_integer():
803	        return int(v)
804	    return None
805	
806	
807	def _num(v: Any) -> str | None:
808	    """A whole number with thousands separators, or None if it is not one."""
809	    i = _int(v)
810	    return None if i is None else f"{i:,}"
811	"""PostgreSQL Conversation History (schema ``concierge`` in the group's ``ski`` database).
812	
813	Configuration (environment, the group's names; never hardcoded):
814	
815	    DB_URL                     postgresql://<host>:5432/ski, or keyword form "host=<host> dbname=ski"
816	                               (anything libpq accepts; a jdbc: URL or another scheme is rejected)
817	    DB_USER, DB_PASSWORD       optional if already in DB_URL
818	    HISTORY_DB_POOL_SIZE       max connections, default 3
819	    HISTORY_DB_TIMEOUT_S       wait for a connection / connect timeout, default 2.0
820	    HISTORY_MAX_MESSAGES       hard cap on messages returned by one read, default 100
821	    HISTORY_DB_STATEMENT_TIMEOUT_MS   server-side statement_timeout, default 2000 (0 = off)
822	    HISTORY_DB_LOCK_TIMEOUT_MS        server-side lock_timeout, default 1000 (0 = off)
823	
824	Usage (worker side):
825	
826	    history = PostgresConversationHistory.from_env()
827	    await history.open()          # opens the pool and creates the schema (IF NOT EXISTS)
828	    orchestrator = build_orchestrator(llm, history=history, retriever=retriever,
829	                                      registry=registry, tool_context=make_tool_context)
830	    ...
831	    await history.close()
832	
833	Errors: an unreachable or too slow database (connection refused, pool timeout,
834	connection lost mid-query, statement_timeout / lock_timeout hit) raises
835	``HistoryUnavailableError``; other database errors raise
836	``HistoryError``. Ownership and partial-turn errors are as in ``history.py``.
837	Nothing here deletes old rows; see README "Retention".
838	"""
839	
840	from __future__ import annotations
841	
842	import logging
843	import math
844	import os
845	from contextlib import asynccontextmanager
846	from dataclasses import dataclass, field
847	from pathlib import Path
848	from typing import AsyncIterator, Mapping
849	
850	import psycopg
851	from psycopg.conninfo import conninfo_to_dict, make_conninfo
852	from psycopg_pool import AsyncConnectionPool, PoolTimeout
853	
854	from app.memory.history import (
855	    ConversationOwnershipError,
856	    HistoryConflictError,
857	    HistoryError,
858	    HistoryUnavailableError,
859	    parse_skier_id,
860	)
861	from app.models.schemas import Message
862	
863	log = logging.getLogger(__name__)
864	
865	SCHEMA_FILE = Path(__file__).with_name("concierge_schema.sql")
866	
867	
868	class HistoryConfigError(ValueError):
869	    """Missing or invalid PostgreSQL history configuration."""
870	
871	
872	@dataclass(frozen=True)
873	class PostgresHistoryConfig:
874	    url: str
875	    user: str | None = None
876	    password: str | None = field(default=None, repr=False)
877	    pool_size: int = 3
878	    timeout_s: float = 2.0
879	    max_messages: int = 100
880	    statement_timeout_ms: int = 2000
881	    lock_timeout_ms: int = 1000
882	
883	    def __post_init__(self) -> None:
884	        _check_conninfo(self.url)
885	        if self.pool_size < 1 or self.timeout_s <= 0 or self.max_messages < 1:
886	            raise HistoryConfigError(
887	                "pool_size and max_messages must be >= 1 and timeout_s > 0")
888	        if self.statement_timeout_ms < 0 or self.lock_timeout_ms < 0:
889	            raise HistoryConfigError("statement/lock timeouts must be >= 0 (0 = off)")
890	
891	    @classmethod
892	    def from_env(cls, env: Mapping[str, str] | None = None) -> "PostgresHistoryConfig":
893	        env = os.environ if env is None else env
894	        url = env.get("DB_URL", "").strip()
895	        if not url:
896	            raise HistoryConfigError("DB_URL is not set (postgresql://<host>:5432/ski)")
897	        try:
898	            return cls(
899	                url=url,
900	                user=env.get("DB_USER") or None,
901	                password=env.get("DB_PASSWORD") or None,
902	                pool_size=int(env.get("HISTORY_DB_POOL_SIZE", "3")),
903	                timeout_s=float(env.get("HISTORY_DB_TIMEOUT_S", "2.0")),
904	                max_messages=int(env.get("HISTORY_MAX_MESSAGES", "100")),
905	                statement_timeout_ms=int(env.get("HISTORY_DB_STATEMENT_TIMEOUT_MS", "2000")),
906	                lock_timeout_ms=int(env.get("HISTORY_DB_LOCK_TIMEOUT_MS", "1000")),
907	            )
908	        except ValueError as exc:
909	            if isinstance(exc, HistoryConfigError):
910	                raise
911	            raise HistoryConfigError(f"invalid history setting: {exc}") from None
912	
913	    def conninfo(self) -> str:
914	        extra = {k: v for k, v in (("user", self.user), ("password", self.password)) if v}
915	        # Server-side limits for every statement of these sessions: a stuck lock or a slow server
916	        # ends as QueryCanceled / LockNotAvailable (both OperationalError -> HistoryUnavailableError).
917	        options = (f"-c statement_timeout={self.statement_timeout_ms} "
918	                   f"-c lock_timeout={self.lock_timeout_ms}")
919	        # libpq takes whole seconds and treats 1 as 2
920	        return make_conninfo(self.url, connect_timeout=max(2, math.ceil(self.timeout_s)),
921	                             options=options, **extra)
922	
923	
924	_CONNINFO_FORMS = 'postgresql://<host>:5432/ski or "host=<host> dbname=ski"'
925	
926	
927	def _check_conninfo(url: str) -> None:
928	    """Accept what libpq accepts: a postgresql:// (or postgres://) URL or a keyword string.
929	
930	    The messages never echo the value: it may contain a password.
931	    """
932	    text = url.strip()
933	    if not text:
934	        raise HistoryConfigError(f"database connection string is empty (use {_CONNINFO_FORMS})")
935	    if text.lower().startswith("jdbc:"):
936	        raise HistoryConfigError("database connection string is a JDBC URL; "
937	                                 f"the Python service needs {_CONNINFO_FORMS}")
938	    if "://" in text.split("=", 1)[0] and not text.startswith(("postgresql://", "postgres://")):
939	        raise HistoryConfigError(f"unsupported database URL scheme (use {_CONNINFO_FORMS})")
940	    try:
941	        conninfo_to_dict(text)
942	    except psycopg.ProgrammingError:     # the driver's message quotes the string: not passed on
943	        raise HistoryConfigError(f"invalid database connection string (use {_CONNINFO_FORMS})") from None
944	
945	
946	class PostgresConversationHistory:
947	    def __init__(self, config: PostgresHistoryConfig) -> None:
948	        self.config = config
949	        self._pool = AsyncConnectionPool(
950	            config.conninfo(),
951	            min_size=1,
952	            max_size=config.pool_size,
953	            timeout=config.timeout_s,
954	            check=AsyncConnectionPool.check_connection,  # drop connections broken by a DB restart
955	            open=False,
956	            name="concierge-history",
957	        )
958	
959	    @classmethod
960	    def from_env(cls, env: Mapping[str, str] | None = None) -> "PostgresConversationHistory":
961	        return cls(PostgresHistoryConfig.from_env(env))
962	
963	    async def open(self, *, ensure_schema: bool = True) -> None:
964	        """Open the pool (without waiting for it) and create the schema if asked.
965	
966	        Raises ``HistoryUnavailableError`` if the schema cannot be created; the
967	        pool is closed again in that case.
968	        """
969	        await self._pool.open(wait=False)
970	        if ensure_schema:
971	            try:
972	                await self.ensure_schema()
973	            except BaseException:
974	                await self._pool.close()
975	                raise
976	
977	    async def close(self) -> None:
978	        await self._pool.close()
979	
980	    @property
981	    def pool(self) -> AsyncConnectionPool:
982	        """The Concierge's PostgreSQL pool, shared with Resort RAG (``PgVectorResortRetriever``).
983	
984	        This object opens and closes it; borrowers only take connections. One pool of
985	        ``HISTORY_DB_POOL_SIZE`` connections serves both, so the agent node's connection
986	        count to the shared database does not grow with RAG.
987	        """
988	        return self._pool
989	
990	    async def __aenter__(self) -> "PostgresConversationHistory":
991	        await self.open()
992	        return self
993	
994	    async def __aexit__(self, *exc_info) -> None:
995	        await self.close()
996	
997	    @asynccontextmanager
998	    async def _transaction(self) -> AsyncIterator[psycopg.AsyncConnection]:
999	        try:
1000	            async with self._pool.connection() as conn, conn.transaction():
1001	                yield conn
1002	        # OperationalError includes QueryCanceled (statement_timeout) and LockNotAvailable (lock_timeout)
1003	        except (PoolTimeout, psycopg.OperationalError) as exc:
1004	            raise HistoryUnavailableError(f"conversation history store unavailable: {exc}") from exc
1005	        except psycopg.Error as exc:
1006	            raise HistoryError(f"conversation history database error: {exc}") from exc
1007	
1008	    async def ensure_schema(self) -> None:
1009	        sql = SCHEMA_FILE.read_text(encoding="utf-8")
1010	        async with self._transaction() as conn:
1011	            # replicas starting together must not race on CREATE ... IF NOT EXISTS
1012	            await conn.execute("SELECT pg_advisory_xact_lock(hashtext('concierge.schema'))")
1013	            await conn.execute(sql)
1014	
1015	    async def get_recent(self, conversation_id: str, skier_id: int, limit: int) -> list[Message]:
1016	        skier_id = parse_skier_id(skier_id)
1017	        if limit <= 0:
1018	            return []
1019	        limit = min(limit, self.config.max_messages)
1020	        async with self._transaction() as conn:
1021	            cur = await conn.execute(
1022	                "SELECT skier_id FROM concierge.conversations WHERE id = %s", (conversation_id,))
1023	            row = await cur.fetchone()
1024	            if row is None:
1025	                return []
1026	            if row[0] != skier_id:
1027	                raise ConversationOwnershipError(
1028	                    "conversation does not belong to the requesting skier")
1029	            cur = await conn.execute(
1030	                "SELECT role, content, created_at FROM concierge.conversation_messages "
1031	                "WHERE conversation_id = %s ORDER BY id DESC LIMIT %s",
1032	                (conversation_id, limit))
1033	            rows = await cur.fetchall()
1034	        return [Message(role=r, content=c, created_at=t) for r, c, t in reversed(rows)]
1035	
1036	    async def append_turn(
1037	        self, conversation_id: str, skier_id: int, job_id: str, question: str, answer: str
1038	    ) -> None:
1039	        """One transaction: create/verify the conversation, insert both messages, touch updated_at.
1040	
1041	        Concurrent writes to one conversation wait on its row lock; a concurrent retry
1042	        of the same job then finds both rows (UNIQUE constraint) and does nothing.
1043	        """
1044	        skier_id = parse_skier_id(skier_id)
1045	        async with self._transaction() as conn:
1046	            await conn.execute(
1047	                "INSERT INTO concierge.conversations (id, skier_id) VALUES (%s, %s) "
1048	                "ON CONFLICT (id) DO NOTHING", (conversation_id, skier_id))
1049	            # FOR UPDATE: the row lock (held until commit) keeps one turn's two message ids adjacent
1050	            # when two jobs of one conversation write at once. Not job ordering: that is the queue's.
1051	            cur = await conn.execute(
1052	                "SELECT skier_id FROM concierge.conversations WHERE id = %s FOR UPDATE",
1053	                (conversation_id,))
1054	            (owner,) = await cur.fetchone()
1055	            if owner != skier_id:
1056	                raise ConversationOwnershipError(
1057	                    "conversation does not belong to the requesting skier")
1058	
1059	            inserted = []
1060	            for role, content in (("user", question), ("assistant", answer)):
1061	                cur = await conn.execute(
1062	                    "INSERT INTO concierge.conversation_messages (conversation_id, job_id, role, content) "
1063	                    "VALUES (%s, %s, %s, %s) "
1064	                    "ON CONFLICT (conversation_id, job_id, role) DO NOTHING RETURNING id",
1065	                    (conversation_id, job_id, role, content))
1066	                if await cur.fetchone() is not None:
1067	                    inserted.append(role)
1068	
1069	            if not inserted:
1070	                log.info("history turn of job %s already saved; retry is a no-op", job_id)
1071	                return
1072	            if len(inserted) == 1:  # raising rolls back the row inserted above
1073	                raise HistoryConflictError(
1074	                    f"job {job_id} has a partial turn in conversation {conversation_id}")
1075	            await conn.execute(
1076	                "UPDATE concierge.conversations SET updated_at = NOW() WHERE id = %s",
1077	                (conversation_id,))
1078	"""Concierge data contracts (jobs, module I/O, execution trace).
1079	
1080	These are Concierge-internal models. They deliberately do NOT mirror the Java
1081	Stats / Leaderboard response schemas, which have not been provided yet: tool
1082	payloads are carried as an opaque ``data`` dict until those contracts exist.
1083	"""
1084	
1085	from __future__ import annotations
1086	
1087	from datetime import datetime, timezone
1088	from typing import Literal
1089	
1090	from pydantic import BaseModel, Field
1091	
1092	
1093	def _now() -> datetime:
1094	    return datetime.now(timezone.utc)
1095	
1096	
1097	# ------------------------------------------------------------------------ jobs
1098	
1099	
1100	class ConciergeJob(BaseModel):
1101	    """One user question = one job. The worker runs the whole agent loop for it."""
1102	
1103	    job_id: str
1104	    conversation_id: str
1105	    question: str
1106	    skier_id: str               # trusted context, never taken from the LLM
1107	    resort_id: str | None = None
1108	    # optional, as the Java job message sends it (Integer dayID 1..366, validated by ski-server); trusted
1109	    # context like skier_id, never taken from the LLM
1110	    day_id: int | None = None     # the day the question is about
1111	    submitted_at: datetime = Field(default_factory=_now)
1112	
1113	
1114	class ToolCallRecord(BaseModel):
1115	    """Trace entry for one LLM-requested tool call (not user-facing history)."""
1116	
1117	    round: int
1118	    call_id: str
1119	    name: str
1120	    status: Literal["ok", "cached", "rejected", "error"]
1121	    latency_ms: float = 0.0
1122	    error: str | None = None
1123	    ignored_args: list[str] = Field(default_factory=list)  # untrusted args dropped
1124	
1125	
1126	class ExecutionTrace(BaseModel):
1127	    llm_rounds: int = 0
1128	    llm_latency_ms: list[float] = Field(default_factory=list)
1129	    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
1130	    prompt_tokens: int = 0      # summed from LLM usage, when reported
1131	    completion_tokens: int = 0
1132	    total_latency_ms: float = 0.0
1133	    history_degraded: bool = False  # history store unreachable: job ran without past turns
1134	    context_over_budget: bool = False  # context still above max_total_size after all trimming
1135	    # set with status "degraded": the answer is the facts-only fallback (the model was unavailable, its reply
1136	    # was empty, or an agent or context limit was reached)
1137	    fallback_used: bool = False
1138	    # the Gateway's reason (circuit_open, llm_timeout, ...), empty_llm_reply, or the limit reached:
1139	    # max_rounds_exceeded, max_tool_calls_exceeded or context_over_budget
1140	    fallback_reason: str | None = None
1141	
1142	
1143	JobOutcome = Literal[
1144	    "completed",
1145	    "degraded",         # no model answer (model unavailable, empty reply, an agent or context limit);
1146	                        # answer = facts-only fallback
1147	    "max_rounds_exceeded",
1148	    "max_tool_calls_exceeded",
1149	    "context_over_budget",   # still above ContextLimits.max_total_size after trimming (the protected content or
1150	                             # the latest round's tool traffic); nothing sent, no facts for a fallback
1151	    "deadline_exceeded",
1152	    "llm_error",
1153	    "internal_error",   # unexpected Concierge-side failure; trace is still returned
1154	]
1155	
1156	
1157	class ConciergeJobResult(BaseModel):
1158	    job_id: str
1159	    conversation_id: str
1160	    status: JobOutcome
1161	    answer: str | None = None   # only set when status is "completed" or "degraded"
1162	    error: str | None = None
1163	    trace: ExecutionTrace = Field(default_factory=ExecutionTrace)
1164	
1165	
1166	# ------------------------------------------------------------------ module I/O
1167	
1168	
1169	class Message(BaseModel):
1170	    """One user-facing conversation turn stored by Conversation History."""
1171	
1172	    role: Literal["user", "assistant"]
1173	    content: str
1174	    created_at: datetime = Field(default_factory=_now)
1175	
1176	
1177	class RetrievedDoc(BaseModel):
1178	    """A resort-information snippet returned by Resort RAG."""
1179	
1180	    doc_id: str
1181	    title: str
1182	    content: str
1183	    score: float = 0.0
1184	    source: str = "unknown"  # provenance, e.g. "synthetic-sample:resort_1.json"
1185	    resort_id: int | None = None        # None: a global document
1186	    document_type: str | None = None    # lift | trail | hours | general
1187	    lift_id: int | None = None          # lift documents (always None for trails)
1188	    lift_ids: list[int] = Field(default_factory=list)  # trail documents only: the lifts serving it
1189
```

</details>

<details><summary>Tool call: Bash — Search docs for the mock model, post_ rows and history notes</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && grep -n -i -E 'mock|MOCK_LLM|post_recap|post_|jmeter|history|two-turn|follow' ski-agent/src/ski_agent/concierge-service/README.md PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md DESIGN_AND_OPTIMIZATIONS.md ski-agent/tests/scripts/test_analyze.py | cut -c1-260 | head -120; grep -rn -i 'mock_llm\|mock-llm' --include='*' -l . 2>/dev/null | grep -v '^./.git/' | head
```

Result:

```text
ski-agent/src/ski_agent/concierge-service/README.md:24:   load history ─► [system, recent history, question] + tool definitions
ski-agent/src/ski_agent/concierge-service/README.md:30:   any outcome → ConciergeJobResult {status, answer, error, trace}  ─► adapter → JobResult   (the loop writes no history)
ski-agent/src/ski_agent/concierge-service/README.md:33:                    └─ save (question, answer) to Conversation History (≤ history_timeout_s = 3 s)
ski-agent/src/ski_agent/concierge-service/README.md:39:| Wiring | `app/agent/factory.py` | `build_orchestrator(llm, history=..., retriever=..., registry=..., tool_context=...)`, called by the worker (`worker/concierge_adapter.py`) |
ski-agent/src/ski_agent/concierge-service/README.md:41:| Orchestrator | `app/agent/orchestrator.py` | The agent loop, `AgentLimits`, execution trace; loads history, never writes it |
ski-agent/src/ski_agent/concierge-service/README.md:47:| Conversation History | `app/memory/history.py`, `app/memory/postgres_history.py` | PostgreSQL store (schema `concierge`); in-memory version for tests only |
ski-agent/src/ski_agent/concierge-service/README.md:67:- `AgentLimits(max_llm_rounds=4, max_tool_calls=6, job_deadline_s=30, tool_timeout_s=5, history_timeout_s=3)`
ski-agent/src/ski_agent/concierge-service/README.md:72:  - `history_timeout_s`: per history read, and the bound for the worker's history save after `finish()`. A slow
ski-agent/src/ski_agent/concierge-service/README.md:73:    read means the job runs without history (`history_degraded`); a slow save is logged and the stored result is
ski-agent/src/ski_agent/concierge-service/README.md:74:    still published (see *Conversation History*).
ski-agent/src/ski_agent/concierge-service/README.md:77:- `ContextLimits(max_history_messages=6, max_documents=3, max_tool_result_chars=2000,
ski-agent/src/ski_agent/concierge-service/README.md:78:  max_history_message_chars=1000, max_question_chars=2000, max_assistant_message_chars=1000,
ski-agent/src/ski_agent/concierge-service/README.md:90:(32,000 by default). The oldest history *turns* (question + answer) are dropped first, then tool results from
ski-agent/src/ski_agent/concierge-service/README.md:100:Each loaded history message (a past question or answer) is cut to `max_history_message_chars` (1,000,
ski-agent/src/ski_agent/concierge-service/README.md:101:marker ` ...[truncated]` included) before it enters the context. The stored history keeps the full text.
ski-agent/src/ski_agent/concierge-service/README.md:111:| History | `max_history_messages` × `max_history_message_chars` | 6 × 1,000 = 6,000 |
ski-agent/src/ski_agent/concierge-service/README.md:162:### History vs. trace
ski-agent/src/ski_agent/concierge-service/README.md:163:Conversation History stores only the user question and final answer. It is written by the worker, after the job
ski-agent/src/ski_agent/concierge-service/README.md:165:*Conversation History* below). The `ExecutionTrace` holds:
ski-agent/src/ski_agent/concierge-service/README.md:170:- `history_degraded` (history could not be loaded; the job ran without it) and `context_over_budget`;
ski-agent/src/ski_agent/concierge-service/README.md:176:## Conversation History (PostgreSQL)
ski-agent/src/ski_agent/concierge-service/README.md:180:Schema: `app/memory/concierge_schema.sql`. `PostgresConversationHistory.open()` runs it at startup
ski-agent/src/ski_agent/concierge-service/README.md:182:To create (or check) it before the first start: `bash setup_history_db.sh` from `ski-agent/`, which applies the same
ski-agent/src/ski_agent/concierge-service/README.md:195:| `HISTORY_DB_POOL_SIZE` | 3 | Max connections (psycopg 3 `AsyncConnectionPool`, min 1) |
ski-agent/src/ski_agent/concierge-service/README.md:196:| `HISTORY_DB_TIMEOUT_S` | 2.0 | Wait for a pooled connection, and connect timeout |
ski-agent/src/ski_agent/concierge-service/README.md:197:| `HISTORY_DB_STATEMENT_TIMEOUT_MS` | 2000 | Server-side `statement_timeout` per statement (0 = off) |
ski-agent/src/ski_agent/concierge-service/README.md:198:| `HISTORY_DB_LOCK_TIMEOUT_MS` | 1000 | Server-side `lock_timeout` (0 = off) |
ski-agent/src/ski_agent/concierge-service/README.md:199:| `HISTORY_MAX_MESSAGES` | 100 | Hard cap on messages returned by one read (`ContextLimits.max_history_messages`, 6, is lower) |
ski-agent/src/ski_agent/concierge-service/README.md:201:**Wiring (worker side):** `history = PostgresConversationHistory.from_env(); await history.open()`, then
ski-agent/src/ski_agent/concierge-service/README.md:202:`build_concierge_adapter(llm, tools, history, retriever)` (`worker/concierge_adapter.py`), which passes `history`
ski-agent/src/ski_agent/concierge-service/README.md:203:to `build_orchestrator` (for reads) and to `ConciergeAdapter` (for the save). `history` is required: there is no
ski-agent/src/ski_agent/concierge-service/README.md:206:**Save order.** The agent loop (`ConciergeOrchestrator.run`) only *reads* history; it returns the result and
ski-agent/src/ski_agent/concierge-service/README.md:220:- the save is bounded by `history_timeout_s` (3 s). A failed or timed-out save is logged (job id and error
ski-agent/src/ski_agent/concierge-service/README.md:224:**Known limitation.** If the worker crashes after `finish()` and before the history save, the job result is stored
ski-agent/src/ski_agent/concierge-service/README.md:225:but its history turn is missing. A redelivered message finds the row already finished and is acked without running
ski-agent/src/ski_agent/concierge-service/README.md:231:- Read: an unknown conversation gives no history. A conversation owned by another skier fails the job
ski-agent/src/ski_agent/concierge-service/README.md:233:  without history and `trace.history_degraded` is set (with a warning log).
ski-agent/src/ski_agent/concierge-service/README.md:239:  `HistoryConflictError` and writes nothing; fixing it needs a manual delete of the orphan row. Any save
ski-agent/src/ski_agent/concierge-service/README.md:248:**Tests.** `tests/test_history.py` and `tests/test_history_after_finish.py` (the save order, through the real
ski-agent/src/ski_agent/concierge-service/README.md:249:`JobProcessor` and `ConciergeAdapter`) run without a database. `tests/test_postgres_history_integration.py` and
ski-agent/src/ski_agent/concierge-service/README.md:250:`tests/test_history_db_setup.py` (`ski-agent/setup_history_db.sh`; also needs the `psql` client) are
ski-agent/src/ski_agent/concierge-service/README.md:325:| `DB_URL`, `DB_USER`, `DB_PASSWORD`, `HISTORY_DB_*` | see Conversation History | Same database and the **same pool** as history |
ski-agent/src/ski_agent/concierge-service/README.md:327:**Shared pool.** RAG does not open its own pool: `PgVectorResortRetriever(history.pool, embedder)` borrows
ski-agent/src/ski_agent/concierge-service/README.md:328:connections from the Conversation History pool (`HISTORY_DB_POOL_SIZE`, default 3), which also gives RAG
ski-agent/src/ski_agent/concierge-service/README.md:329:queries the same statement/lock timeouts. Raise `HISTORY_DB_POOL_SIZE` if both are busy.
ski-agent/src/ski_agent/concierge-service/README.md:333:history = PostgresConversationHistory.from_env(); await history.open()
ski-agent/src/ski_agent/concierge-service/README.md:334:retriever = await create_resort_retriever(RagConfig.from_env(), pool=history.pool)  # loads the model, verifies pgvector
ski-agent/src/ski_agent/concierge-service/README.md:336:orchestrator = build_orchestrator(llm, history=history, retriever=retriever,
PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md:7:- **Conversation ID:** Allow multiple Concierge Ask requests, including requests handled by different Worker instances, to share conversation history.
PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md:8:- **PostgreSQL with pgvector:** Persist conversation history and support resort-information retrieval.
PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md:17:- The Concierge uses this ID to load and save conversation history in PostgreSQL.
PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md:18:- History is isolated by `skier_id`.
PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md:35:6. Agent Orchestrator loads the conversation history from PostgreSQL, processes the request, and saves the completed conversation.
PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md:66:| `concierge` | Conversation history, resort documents, and vector embeddings | Python Concierge |
PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md:75:4. Run `setup_history_db.sh`.
PROPOSAL_CONCIERGE_CONVERSATION_ID_AND_DB.md:96:| Python Concierge | Manage conversation history and resort retrieval |
DESIGN_AND_OPTIMIZATIONS.md:5:covers their interface (section 5; the contract is `HANDSHAKE_AGENT.md`). The JMeter framework in `ski-client/jmeter/` is a teammate's; the runs of 2026-12-15 on a rebuilt AWS stack are summarized in 7.1.
DESIGN_AND_OPTIMIZATIONS.md:13:  (the JMeter runs of that day on the rebuilt AWS stack, results in `ski-client/jmeter/results/`, summarized in 7.1). Anything
DESIGN_AND_OPTIMIZATIONS.md:59:- **Measured on AWS (2026-12-15, one run so far).** The JMeter comparison workload (70% `GET /skiers/{id}/stats`, 30% `POST` swipes; 1,000 users; 333 requests/s for 5 minutes after a 60 s warm-up; the same laptop, data and server
DESIGN_AND_OPTIMIZATIONS.md:93:  - *Let the client cache.* `Cache-Control: max-age` and an `ETag` on the answer. Idea. Cost: staleness the server cannot control after sending; useless for clients that do not cache (JMeter does not by default).
DESIGN_AND_OPTIMIZATIONS.md:144:- **In the mixed JMeter workload the broker is not the limit** (2026-12-15): at 10,000 requests/s the broker node averaged about 51% CPU with a container memory of at most 408 MB, while the database reached 83%. The broker's CPU
DESIGN_AND_OPTIMIZATIONS.md:237:- **On the rebuilt stack (2026-12-15) the lab no longer allowed a t3.large:** a **t3.medium** (2 vCPU, 4 GB) was used with `ski-database/postgresql_tuning_4gb.sql`: `shared_buffers` 1,536 MB (40%), `effective_cache_size` 3 GB, `
DESIGN_AND_OPTIMIZATIONS.md:247:- **Cost:** per-swipe history is not kept.
DESIGN_AND_OPTIMIZATIONS.md:267:- **Scheduled backups to S3 (a teammate's feature, `ski-database/backup/`, deployed on 2026-12-15).** Every 6 hours (00:00, 06:00, 12:00, 18:00 UTC, a systemd timer; a run missed while the node was off happens at the next boot) 
DESIGN_AND_OPTIMIZATIONS.md:287:  - Its main benefit is not present. The model is a mock with fixed output and the agent returns the whole answer in one message, so there are no tokens to stream. The stream would carry `queued` and one `answer`, which the WebS
DESIGN_AND_OPTIMIZATIONS.md:320:- **The agent in the repository is not functional.** `ski-agent` (a teammate's) imports a package `ski_agent.contracts` that does not exist (11 imports), so nothing imports; it has no consumer for `concierge.jobs`, no reads or w
DESIGN_AND_OPTIMIZATIONS.md:343:- **Test tooling.** `ski-client/load-tests/monitor_run.sh <label> -- <command>` starts a sampler on every node and on the four servers (CPU, steal, memory, disk; plus the database's, consumer's and broker container's counters), 
DESIGN_AND_OPTIMIZATIONS.md:359:| 7 | Aggregate tables | database | small tables that fit in memory | no per-swipe history |
DESIGN_AND_OPTIMIZATIONS.md:379:Stack: 4 ingest servers (`t3.small`), RabbitMQ (`t3.small`, watermark 0.7), consumer, PostgreSQL on a `t3.medium`, Redis (new version only). Load from one laptop through the ALB (about 50 ms round trip); JMeter comparison worklo
DESIGN_AND_OPTIMIZATIONS.md:410:| **Agent feature** | the worker is missing (5.7): the `contracts` package, a consumer for `concierge.jobs`, the job-row reads and writes, the answer message, a model client, an entry point and deploy files; then the agent and m
ski-agent/tests/scripts/test_analyze.py:26:def make_run(tmp_path, post=True, post_ok=True):
ski-agent/tests/scripts/test_analyze.py:31:        jtl += jtl_row(T0 + 101, 2000, label="post_recap", success=post_ok)
ski-agent/tests/scripts/test_analyze.py:35:    jobs += [job(T0 + 101, 1500, kind="recap")]       # the post_recap job: after the load
ski-agent/tests/scripts/test_analyze.py:50:def test_post_rows_are_left_out_and_jobs_of_other_runs_too(tmp_path):
ski-agent/tests/scripts/test_analyze.py:52:    assert list(summary["jmeter"]) == ["ask"]
ski-agent/tests/scripts/test_analyze.py:53:    ask = summary["jmeter"]["ask"]
ski-agent/tests/scripts/test_analyze.py:56:    assert list(summary["agent"]) == ["ask"]                       # the post_recap job and the earlier run: not counted
ski-agent/tests/scripts/test_analyze.py:62:    assert summary["post"]["label"] == "post_recap" and "14,000" in recap
ski-agent/tests/scripts/test_analyze.py:66:def test_missing_or_failed_post_recap_is_an_error(tmp_path):
ski-agent/tests/scripts/test_analyze.py:67:    with pytest.raises(analyze.RunError, match="post_recap"):
ski-agent/tests/scripts/test_analyze.py:69:    with pytest.raises(analyze.RunError, match="post_recap"):
ski-agent/tests/scripts/test_analyze.py:70:        analyze.analyze(str(make_run(tmp_path, post_ok=False)))
ski-agent/tests/scripts/test_analyze.py:71:    summary, _, _ = analyze.analyze(str(tmp_path), post_check=False)
ski-agent/tests/scripts/test_analyze.py:75:def test_agent_only_run_without_jmeter(tmp_path):
ski-agent/tests/scripts/test_analyze.py:88:    assert "post_recap" in (report / "summary.md").read_text()
ski-agent/tests/scripts/test_analyze.py:91:def test_main_reports_an_error_without_post_recap(tmp_path, capsys):
ski-agent/tests/scripts/test_analyze.py:93:    assert "post_recap" in capsys.readouterr().err
ski-client/jmeter/concierge/README.md
ski-client/jmeter/concierge/run_concierge.sh
ski-client/jmeter/concierge/example/README.md
ski-client/jmeter/concierge/example/sample_jobs.py
ski-agent/src/ski_agent/tools/tool_specs.py
ski-agent/DEPLOYMENT.md
ski-agent/tests/gateway/test_llm_api.py
ski-agent/src/ski_agent/gateway/circuit_breaker.py
ski-agent/src/ski_agent/gateway/llm_api.py
ski-agent/src/ski_agent/gateway/resilient_llm_client.py
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the current Concierge test files and recent changes to them</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter && cat concierge/make_questions.py concierge/concierge.jmx concierge/concierge_reply.groovy concierge/run_concierge.sh; git diff f57b35a HEAD -- concierge README.md bench.env.example local | head -260
```

Result:

*[The app saved this 46.2KB output to a file and showed Claude a 2 KB preview. The full output is reproduced here.]*

````text
#!/usr/bin/env python3
"""
The questions for the concierge test: the same file for every run (fixed seed), so runs are comparable.

  python3 make_questions.py --profile local          # writes ../data/local/concierge_questions.csv
  python3 make_questions.py --profile aws

The skiers are the ones the JMeter test data loads on day 222 (profile local: skiers 1..1,000; aws: 1..50,000), so the
agent's tools (GET /skiers/{id}/stats, GET /resorts/{id}/leaderboard) find data. Each row is one message for the
WebSocket /concierge-ws, without its requestId (JMeter adds a unique one):
  kind|body       kind is ask or recap (the sample label); body is the rest of the JSON message
About 80% "ask" questions (half of them about a friend), 20% "recap" requests (see HANDSHAKE_AGENT.md, section 2b).
"""
import argparse
import hashlib
import json
import os
import random

PROFILES = {"local": 1_000, "aws": 50_000}   # read skiers of make_test_data.py, day 222
DAY = 222
ASK = [
    "How did I do today?",
    "How many runs and how much vertical did I ski today?",
    "Where do I rank on the leaderboard today?",
    "Which lift should I ride next to climb the leaderboard?",
    "What was my favorite lift?",
]
ASK_FRIEND = [
    "How did I do compared to my friend today?",
    "Did I ski more vertical than my friend today?",
    "Which lift should I hit next to beat my friend?",
    "Who had more runs today, me or my friend?",
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=sorted(PROFILES), required=True)
    ap.add_argument("--rows", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=6650)
    ap.add_argument("--recap-share", type=float, default=0.2)
    ap.add_argument("--friend-share", type=float, default=0.5, help="share of the ask questions that name a friend")
    a = ap.parse_args()
    skiers = PROFILES[a.profile]
    rnd = random.Random(a.seed)
    lines = []
    for _ in range(a.rows):
        skier = rnd.randint(1, skiers)
        if rnd.random() < a.recap_share:
            kind, msg = "recap", {"kind": "recap", "skierID": skier}
        else:
            kind, msg = "ask", {"kind": "ask", "skierID": skier, "resortID": rnd.randint(1, 10), "dayID": DAY}
            if rnd.random() < a.friend_share:
                friend = rnd.randint(1, skiers - 1)
                msg["friendID"] = friend if friend < skier else friend + 1   # never the same skier
                msg["question"] = rnd.choice(ASK_FRIEND)
            else:
                msg["question"] = rnd.choice(ASK)
        body = json.dumps(msg, separators=(",", ":"))[1:-1]   # without the braces: JMeter puts the requestId in front
        assert "|" not in body
        lines.append("%s|%s" % (kind, body))
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", a.profile)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "concierge_questions.csv")
    text = "\n".join(lines) + "\n"
    with open(path, "w") as f:
        f.write(text)
    kinds = [l.split("|", 1)[0] for l in lines]
    print("%s: %d questions (%d ask, %d recap), skiers 1..%d, sha256 %s" % (
        os.path.normpath(path), len(lines), kinds.count("ask"), kinds.count("recap"), skiers,
        hashlib.sha256(text.encode()).hexdigest()))


if __name__ == "__main__":
    main()
<?xml version="1.0" encoding="UTF-8"?>
<!--
  SkiTrak Concierge over the WebSocket /concierge-ws: how long from sending a question to its FINAL reply.
  Needs the plugin "WebSocket Samplers by Peter Doornbosch" (jmeter-websocket-samplers jar in JMeter's lib/ext).
  Each JMeter user is one WebSocket connection with one question open at a time:
    connect      open the connection, read {"event":"connected"} (again after a broken connection)
    ask, recap   send {"requestId":..., <a row of the questions file>}; a text frame filter discards the
                 {"event":"queued"} reply, so the sample's time runs from sending to the final reply:
                 answer (200, maybe degraded), timeout (504), failed (502) or error (refused: 400, 429, 503).
                 concierge_reply.groovy records the outcome (c_event, c_code, c_degraded, c_jobid).
  All users together send a fixed number of questions per second (Precise Throughput Timer, seed 6650) for send_s
  seconds after the test starts; then each user waits for its last reply and stops. Server pings are answered.
  Run it with run_concierge.sh (non-GUI). Properties (-Jname=value):
    host, port, context   where the server is (default localhost:8080, /ski-servlet)
    questions             the questions file (make_questions.py)
    connections, rampup   users (= connections) and the seconds to open them all
    rate, send_s          questions per second for all users together, and for how long
    readtimeout           ms to wait for a final reply (default 20000: longer than the server's 15 s wait)
    stop_s                a safety limit for the whole test (send_s + readtimeout + a margin)
    scriptdir             folder of concierge_reply.groovy
  No listeners: results go to the file given with -l.
-->
<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">
  <hashTree>
    <TestPlan guiclass="TestPlanGui" testclass="TestPlan" testname="SkiTrak Concierge: time to the final reply">
      <boolProp name="TestPlan.functional_mode">false</boolProp>
      <boolProp name="TestPlan.serialize_threadgroups">false</boolProp>
      <elementProp name="TestPlan.user_defined_variables" elementType="Arguments" guiclass="ArgumentsPanel" testclass="Arguments" testname="User Defined Variables">
        <collectionProp name="Arguments.arguments">
          <elementProp name="host" elementType="Argument">
            <stringProp name="Argument.name">host</stringProp>
            <stringProp name="Argument.value">${__P(host,localhost)}</stringProp>
            <stringProp name="Argument.metadata">=</stringProp>
          </elementProp>
          <elementProp name="port" elementType="Argument">
            <stringProp name="Argument.name">port</stringProp>
            <stringProp name="Argument.value">${__P(port,8080)}</stringProp>
            <stringProp name="Argument.metadata">=</stringProp>
          </elementProp>
          <elementProp name="context" elementType="Argument">
            <stringProp name="Argument.name">context</stringProp>
            <stringProp name="Argument.value">${__P(context,/ski-servlet)}</stringProp>
            <stringProp name="Argument.metadata">=</stringProp>
          </elementProp>
        </collectionProp>
      </elementProp>
    </TestPlan>
    <hashTree>
      <ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="Users">
        <stringProp name="ThreadGroup.num_threads">${__P(connections,10)}</stringProp>
        <stringProp name="ThreadGroup.ramp_time">${__P(rampup,5)}</stringProp>
        <boolProp name="ThreadGroup.same_user_on_next_iteration">true</boolProp>
        <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
        <boolProp name="ThreadGroup.scheduler">true</boolProp>
        <stringProp name="ThreadGroup.duration">${__P(stop_s,120)}</stringProp>
        <stringProp name="ThreadGroup.delay">0</stringProp>
        <elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControlPanel" testclass="LoopController" testname="Loop Controller">
          <stringProp name="LoopController.loops">-1</stringProp>
          <boolProp name="LoopController.continue_forever">false</boolProp>
        </elementProp>
      </ThreadGroup>
      <hashTree>
        <!-- the server pings every connection now and then: answer with a pong, and never hand a ping to a sampler -->
        <eu.luminis.jmeter.wssampler.PingFrameFilter guiclass="eu.luminis.jmeter.wssampler.PingFrameFilterGui" testclass="eu.luminis.jmeter.wssampler.PingFrameFilter" testname="answer server pings">
          <boolProp name="replyToPing">true</boolProp>
        </eu.luminis.jmeter.wssampler.PingFrameFilter>
        <hashTree/>

        <!-- all users read the one file in order (shareMode.all), so every run asks the same questions in the same order -->
        <CSVDataSet guiclass="TestBeanGUI" testclass="CSVDataSet" testname="Questions file">
          <stringProp name="filename">${__P(questions,data/local/concierge_questions.csv)}</stringProp>
          <stringProp name="fileEncoding">UTF-8</stringProp>
          <stringProp name="variableNames">kind,body</stringProp>
          <boolProp name="ignoreFirstLine">false</boolProp>
          <stringProp name="delimiter">|</stringProp>
          <boolProp name="quotedData">false</boolProp>
          <boolProp name="recycle">true</boolProp>
          <boolProp name="stopThread">false</boolProp>
          <stringProp name="shareMode">shareMode.all</stringProp>
        </CSVDataSet>
        <hashTree/>

        <!-- a new connection at the start, and after a broken one -->
        <IfController guiclass="IfControllerPanel" testclass="IfController" testname="no connection yet">
          <stringProp name="IfController.condition">${__groovy(vars.get('ws_ok') != 'true')}</stringProp>
          <boolProp name="IfController.evaluateAll">false</boolProp>
          <boolProp name="IfController.useExpression">true</boolProp>
        </IfController>
        <hashTree>
          <eu.luminis.jmeter.wssampler.OpenWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.OpenWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.OpenWebSocketSampler" testname="connect">
            <stringProp name="server">${host}</stringProp>
            <stringProp name="port">${port}</stringProp>
            <stringProp name="path">${context}/concierge-ws</stringProp>
            <stringProp name="connectTimeout">5000</stringProp>
            <stringProp name="readTimeout">5000</stringProp>
            <boolProp name="TLS">false</boolProp>
          </eu.luminis.jmeter.wssampler.OpenWebSocketSampler>
          <hashTree/>
          <eu.luminis.jmeter.wssampler.SingleReadWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.SingleReadWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.SingleReadWebSocketSampler" testname="connected">
            <boolProp name="TLS">false</boolProp>
            <stringProp name="server">${host}</stringProp>
            <stringProp name="port">${port}</stringProp>
            <stringProp name="path">${context}/concierge-ws</stringProp>
            <stringProp name="connectTimeout">5000</stringProp>
            <stringProp name="dataType">Text</stringProp>
            <boolProp name="createNewConnection">false</boolProp>
            <stringProp name="readTimeout">5000</stringProp>
            <boolProp name="optional">false</boolProp>
          </eu.luminis.jmeter.wssampler.SingleReadWebSocketSampler>
          <hashTree>
            <JSR223PostProcessor guiclass="TestBeanGUI" testclass="JSR223PostProcessor" testname="connection ready?">
              <stringProp name="scriptLanguage">groovy</stringProp>
              <stringProp name="parameters"></stringProp>
              <stringProp name="filename"></stringProp>
              <stringProp name="cacheKey">true</stringProp>
              <stringProp name="script">boolean ok = prev.isSuccessful() &amp;&amp; prev.getResponseDataAsString().contains('"event":"connected"')
if (!ok) {
    prev.setSuccessful(false)
}
vars.put('ws_ok', ok ? 'true' : 'false')</stringProp>
            </JSR223PostProcessor>
            <hashTree/>
          </hashTree>
          <IfController guiclass="IfControllerPanel" testclass="IfController" testname="connect failed">
            <stringProp name="IfController.condition">${__groovy(vars.get('ws_ok') != 'true')}</stringProp>
            <boolProp name="IfController.evaluateAll">false</boolProp>
            <boolProp name="IfController.useExpression">true</boolProp>
          </IfController>
          <hashTree>
            <TestAction guiclass="TestActionGui" testclass="TestAction" testname="wait 1 s before trying again">
              <intProp name="ActionProcessor.action">1</intProp>
              <intProp name="ActionProcessor.target">0</intProp>
              <stringProp name="ActionProcessor.duration">1000</stringProp>
            </TestAction>
            <hashTree/>
          </hashTree>
        </hashTree>

        <!-- wait for this user's next slot in one fixed question rate for all users together (as in mixed.jmx); the
             time check below comes AFTER the wait, so no question leaves after send_s -->
        <TestAction guiclass="TestActionGui" testclass="TestAction" testname="next question slot">
          <intProp name="ActionProcessor.action">1</intProp>
          <intProp name="ActionProcessor.target">0</intProp>
          <stringProp name="ActionProcessor.duration">0</stringProp>
        </TestAction>
        <hashTree>
          <PreciseThroughputTimer guiclass="TestBeanGUI" testclass="PreciseThroughputTimer" testname="Fixed question rate">
            <stringProp name="throughput">${__P(rate,1)}</stringProp>
            <intProp name="throughputPeriod">1</intProp>
            <stringProp name="duration">${__P(send_s,60)}</stringProp>
            <intProp name="batchSize">1</intProp>
            <intProp name="batchThreadDelay">0</intProp>
            <longProp name="randomSeed">6650</longProp>
          </PreciseThroughputTimer>
          <hashTree/>
        </hashTree>

        <!-- after send_s seconds no new questions: the user stops (its last question has had its reply) -->
        <IfController guiclass="IfControllerPanel" testclass="IfController" testname="sending time over">
          <stringProp name="IfController.condition">${__groovy(System.currentTimeMillis() &gt;= (props.get('TESTSTART.MS') as long) + 1000L * (props.get('send_s') as long))}</stringProp>
          <boolProp name="IfController.evaluateAll">false</boolProp>
          <boolProp name="IfController.useExpression">true</boolProp>
        </IfController>
        <hashTree>
          <TestAction guiclass="TestActionGui" testclass="TestAction" testname="stop this user">
            <intProp name="ActionProcessor.action">0</intProp>
            <intProp name="ActionProcessor.target">0</intProp>
            <stringProp name="ActionProcessor.duration">0</stringProp>
          </TestAction>
          <hashTree/>
        </hashTree>

        <IfController guiclass="IfControllerPanel" testclass="IfController" testname="connected">
          <stringProp name="IfController.condition">${__groovy(vars.get('ws_ok') == 'true')}</stringProp>
          <boolProp name="IfController.evaluateAll">false</boolProp>
          <boolProp name="IfController.useExpression">true</boolProp>
        </IfController>
        <hashTree>
          <eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.RequestResponseWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler" testname="${kind}">
            <boolProp name="createNewConnection">false</boolProp>
            <boolProp name="TLS">false</boolProp>
            <stringProp name="server">${host}</stringProp>
            <stringProp name="port">${port}</stringProp>
            <stringProp name="path">${context}/concierge-ws</stringProp>
            <stringProp name="connectTimeout">5000</stringProp>
            <stringProp name="requestData">{"requestId":"${rid}",${body}}</stringProp>
            <stringProp name="readTimeout">${__P(readtimeout,20000)}</stringProp>
            <boolProp name="loadDataFromFile">false</boolProp>
            <boolProp name="binaryPayload">false</boolProp>
          </eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler>
          <hashTree>
            <!-- a requestId unique in the whole run: u<user>-<question number of that user> -->
            <JSR223PreProcessor guiclass="TestBeanGUI" testclass="JSR223PreProcessor" testname="requestId">
              <stringProp name="scriptLanguage">groovy</stringProp>
              <stringProp name="parameters"></stringProp>
              <stringProp name="filename"></stringProp>
              <stringProp name="cacheKey">true</stringProp>
              <stringProp name="script">long n = ((vars.get('qn') ?: '0') as long) + 1
vars.put('qn', n as String)
vars.put('rid', 'u' + ctx.getThreadNum() + '-' + n)
// open questions of the whole test (concierge_reply.groovy counts the replies): the end-of-test user waits for 0
props.putIfAbsent('open_q', new java.util.concurrent.atomic.AtomicInteger())
props.get('open_q').incrementAndGet()</stringProp>
            </JSR223PreProcessor>
            <hashTree/>
            <!-- discard the "queued" reply: the sampler's response is the final reply -->
            <eu.luminis.jmeter.wssampler.TextFrameFilter guiclass="eu.luminis.jmeter.wssampler.TextFrameFilterGui" testclass="eu.luminis.jmeter.wssampler.TextFrameFilter" testname="skip the queued reply">
              <stringProp name="comparisonType">Contains</stringProp>
              <stringProp name="matchValue">"event":"queued"</stringProp>
            </eu.luminis.jmeter.wssampler.TextFrameFilter>
            <hashTree/>
            <JSR223PostProcessor guiclass="TestBeanGUI" testclass="JSR223PostProcessor" testname="record the outcome">
              <stringProp name="scriptLanguage">groovy</stringProp>
              <stringProp name="parameters"></stringProp>
              <stringProp name="filename">${__P(scriptdir,.)}/concierge_reply.groovy</stringProp>
              <stringProp name="cacheKey">true</stringProp>
              <stringProp name="script"></stringProp>
            </JSR223PostProcessor>
            <hashTree/>
          </hashTree>
        </hashTree>
      </hashTree>

      <!-- ends the test as soon as sending is over and every question has had its final reply: otherwise idle users wait
           in the rate timer, which goes on handing out slots, until stop_s; the runner then reads the job rows late -->
      <ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="End of test">
        <stringProp name="ThreadGroup.num_threads">1</stringProp>
        <stringProp name="ThreadGroup.ramp_time">0</stringProp>
        <boolProp name="ThreadGroup.same_user_on_next_iteration">true</boolProp>
        <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
        <boolProp name="ThreadGroup.scheduler">true</boolProp>
        <stringProp name="ThreadGroup.duration">${__P(stop_s,120)}</stringProp>
        <stringProp name="ThreadGroup.delay">0</stringProp>
        <elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControlPanel" testclass="LoopController" testname="Loop Controller">
          <stringProp name="LoopController.loops">1</stringProp>
          <boolProp name="LoopController.continue_forever">false</boolProp>
        </elementProp>
      </ThreadGroup>
      <hashTree>
        <TestAction guiclass="TestActionGui" testclass="TestAction" testname="end when every question has its reply">
          <intProp name="ActionProcessor.action">1</intProp>
          <intProp name="ActionProcessor.target">0</intProp>
          <stringProp name="ActionProcessor.duration">0</stringProp>
        </TestAction>
        <hashTree>
          <JSR223PreProcessor guiclass="TestBeanGUI" testclass="JSR223PreProcessor" testname="wait, then end the test">
            <stringProp name="scriptLanguage">groovy</stringProp>
            <stringProp name="parameters"></stringProp>
            <stringProp name="filename"></stringProp>
            <stringProp name="cacheKey">true</stringProp>
            <stringProp name="script">// 1 s after the sending time, and no open question in two checks 0.5 s apart: end the test NOW (the users left are
// idle in the rate timer, so no question is cut off; a graceful stop would wait for their next slots)
long until = (props.get('TESTSTART.MS') as long) + 1000L * (props.get('send_s') as long) + 1000L
int quiet = 0
while (quiet &lt; 2) {
    Thread.sleep(500)
    def open = props.get('open_q')
    quiet = (System.currentTimeMillis() &gt;= until &amp;&amp; (open == null || open.get() &lt;= 0)) ? quiet + 1 : 0
}
log.info('sending is over and every question has its final reply: ending the test')
ctx.getEngine().stopTest(true)</stringProp>
          </JSR223PreProcessor>
          <hashTree/>
        </hashTree>
      </hashTree>
    </hashTree>
  </hashTree>
</jmeterTestPlan>
// JSR223 PostProcessor of the question sampler (concierge.jmx). Its response is the FINAL reply to the question: the
// "queued" reply was discarded by the sampler's text frame filter, so the sample's time runs from sending the question to
// this reply. Records the outcome in variables that go into the results file (JMeter property sample_variables):
//   c_event     answer | timeout | failed | error (refused) | no-reply (no final reply in time, or the connection broke)
//               | wrong-reply (the reply carries another requestId)
//   c_code      the reply's code (200, 504, 502, 400, 429, 503), or empty
//   c_degraded  true/false for an answer
//   c_jobid     the job id (the key of the job row in PostgreSQL)
// The sample is successful only for an answer; its response code is the reply's code (or the event when there is none).
import groovy.json.JsonSlurper

String rid = vars.get("rid")
props.get('open_q')?.decrementAndGet()   // this question has its final reply (or none will come)
['event', 'code', 'degraded', 'jobid'].each { vars.put('c_' + it, '') }

void outcome(String event, String code, boolean ok, String message) {
    vars.put('c_event', event)
    vars.put('c_code', code ?: '')
    prev.setResponseCode(code ?: event)
    prev.setSuccessful(ok)
    prev.setResponseMessage(message)
}

String text = prev.getResponseDataAsString()
Map m = null
if (text) {
    try {
        def parsed = new JsonSlurper().parseText(text)
        m = parsed instanceof Map ? parsed : null
    } catch (Exception ignored) {
        m = null
    }
}
if (m == null) {
    // read timeout, a closed connection, or not JSON: open a new connection before the next question
    vars.put('ws_ok', 'false')
    outcome('no-reply', null, false, 'NO FINAL REPLY: ' + (prev.getResponseMessage() ?: '') + (text ? ' ' + text.take(200) : ''))
    return
}
if (m.requestId != rid) {
    // a late reply to an earlier question on this connection: start again on a new connection
    vars.put('ws_ok', 'false')
    outcome('wrong-reply', m.code?.toString(), false, 'WRONG REPLY: requestId ' + m.requestId + ', expected ' + rid)
    return
}
String event = m.event?.toString()
String code = m.code?.toString()
vars.put('c_jobid', m.jobId?.toString() ?: '')
switch (event) {
    case 'answer':
        if (code != '200' || !(m.answer instanceof String) || m.answer.trim().isEmpty()) {
            outcome('unexpected', code, false, 'INVALID ANSWER: expected code 200 and nonblank answer text')
            break
        }
        boolean degraded = m.degraded == true
        vars.put('c_degraded', degraded.toString())
        outcome('answer', code, true, degraded ? 'answer, degraded: ' + (m.fallbackReason ?: '') : 'answer')
        break
    case 'timeout':
        outcome('timeout', code, false, 'TIMEOUT: ' + (m.error ?: m.message ?: ''))
        break
    case 'failed':
        outcome('failed', code, false, 'FAILED: ' + (m.error ?: m.message ?: ''))
        break
    case 'error':
        outcome('error', code, false, 'REFUSED: ' + (m.message ?: ''))
        break
    default:
        outcome('unexpected', code, false, 'UNEXPECTED REPLY: ' + text.take(200))
}
#!/bin/bash
# The concierge test: how long from sending a question (WebSocket /concierge-ws) to its final reply, under one model
# condition. One run = one condition; compare runs with the same settings.
#
#   bash run_concierge.sh healthy_1 --condition healthy
#   bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000"
#   bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3"
#   bash run_concierge.sh check --condition no-agent -Jrate=1 -Jsend_s=40 -Jwarmup=10
#
# --condition names how the model behaves (healthy, slow, rate-limited, no-agent, ...); --model says how the mock model
# was started (its knobs). The test does not start or configure the model or the agent: start them for the condition,
# then run this. Both go into run.json and the summary.
# Settings: the same file as run_mixed.sh (../bench.env, or BENCH_ENV=/path): TARGET_*, PROFILE, CHECK_VIA, LOCAL_PSQL or
# SSH_KEY/DB_NODE, JMETER, JMETER_JAVA_HOME, APP_COMMIT (for a remote target); and for this test (defaults in brackets):
#   CONCIERGE_RATE [2]                  questions per second, all users together
#   CONCIERGE_SEND_S [150]              seconds of sending, warm-up included
#   CONCIERGE_WARMUP [30]               first seconds of sending not measured (their replies still come)
#   CONCIERGE_RAMPUP [10]               seconds to open the connections, inside the warm-up
#   CONCIERGE_READ_TIMEOUT_MS [20000]   how long a question waits for its final reply (the server replies by 15 s)
#   CONCIERGE_CONNECTIONS [rate x read timeout + 10]   users = WebSocket connections, one open question each: enough to
#                                       hold the rate even if every reply takes the whole wait
#   AGENT_COMMIT                        the agent's git commit (into run.json)
#   AGENT_HEALTH_URL                    the agent's health address, sampled with the queue depth (optional)
# -Jrate=, -Jsend_s=, -Jwarmup=, -Jrampup=, -Jconnections=, -Jreadtimeout= change them for one run.
# Needs the JMeter plugin "WebSocket Samplers by Peter Doornbosch" (README.md).
# Results: ../results/concierge_<label>_<UTC time>/ (or --out DIR): results.jtl, status.csv (queue depth), jobs.csv (the
# job rows), summary.md, checks.md, run.json. Exit: 0 checks passed, 1 a check failed, 2 could not run, 3 incomplete.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
JDIR="$(cd "$HERE/.." && pwd)"
die() { echo "ERROR: $*" >&2; exit 2; }
say() { echo "[$(date +%H:%M:%S)] $*"; }

LABEL="${1:-}"; shift || true
[ -n "$LABEL" ] && [ "${LABEL#-}" = "$LABEL" ] || die "usage: bash run_concierge.sh <label> --condition <name> [--model \"knobs\"] [--out DIR] [-Jname=value ...]"
ENV_FILE="${BENCH_ENV:-$JDIR/bench.env}"
[ -f "$ENV_FILE" ] || die "no settings file $ENV_FILE: copy ../bench.env.example to ../bench.env and fill it in"
# shellcheck disable=SC1090
source "$ENV_FILE"
CONDITION=""; MODEL=""; OUT=""
RATE="${CONCIERGE_RATE:-2}"; SEND_S="${CONCIERGE_SEND_S:-150}"; WARMUP="${CONCIERGE_WARMUP:-30}"; RAMPUP="${CONCIERGE_RAMPUP:-10}"
READ_MS="${CONCIERGE_READ_TIMEOUT_MS:-20000}"; CONNECTIONS="${CONCIERGE_CONNECTIONS:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --condition) CONDITION="${2:?--condition needs a name}"; shift ;;
    --model) MODEL="${2:?--model needs the knobs}"; shift ;;
    --out) OUT="${2:?--out needs a folder}"; shift ;;
    -Jrate=*) RATE="${1#*=}" ;;
    -Jsend_s=*) SEND_S="${1#*=}" ;;
    -Jwarmup=*) WARMUP="${1#*=}" ;;
    -Jrampup=*) RAMPUP="${1#*=}" ;;
    -Jconnections=*) CONNECTIONS="${1#*=}" ;;
    -Jreadtimeout=*) READ_MS="${1#*=}" ;;
    *) die "unknown argument: $1" ;;
  esac
  shift
done
[ -n "$CONDITION" ] || die "say which model condition this run is: --condition healthy|slow|rate-limited|no-agent|..."
: "${TARGET_HOST:?set TARGET_HOST in bench.env}" "${TARGET_PORT:?set TARGET_PORT}" "${TARGET_CONTEXT:?set TARGET_CONTEXT}"
: "${PROFILE:?set PROFILE}" "${CHECK_VIA:?set CHECK_VIA (local or ssh)}"
python3 -c 'import sys; r = float(sys.argv[1]); assert r > 0' "$RATE" 2> /dev/null || die "the rate must be a number above 0"
for v in SEND_S WARMUP RAMPUP READ_MS; do
  [ "${!v}" -ge 0 ] 2> /dev/null || die "$v must be a whole number"
done
[ "$WARMUP" -ge "$RAMPUP" ] || die "the warm-up (${WARMUP}s) must be at least the ramp-up (${RAMPUP}s)"
[ "$SEND_S" -gt "$WARMUP" ] || die "the sending time (${SEND_S}s) must be longer than the warm-up (${WARMUP}s)"
[ -n "$CONNECTIONS" ] || CONNECTIONS=$(python3 -c 'import math, sys; print(math.ceil(float(sys.argv[1]) * int(sys.argv[2]) / 1000) + 10)' "$RATE" "$READ_MS")
[ "$CONNECTIONS" -ge 1 ] 2> /dev/null || die "CONCIERGE_CONNECTIONS must be a whole number"
python3 -c 'import sys; sys.exit(0 if float(sys.argv[1]) <= 40 else 1)' "$RATE" ||
  say "WARNING: above 40 questions/s from one machine the server's per-client limit (CONCIERGE_RATE_PER_SEC, default 50) answers 429"
if [ "$(ulimit -n)" != unlimited ] && [ "$(ulimit -n)" -lt 10240 ]; then ulimit -n 10240 2> /dev/null; fi
BASE="http://$TARGET_HOST:$TARGET_PORT$TARGET_CONTEXT"
case "$TARGET_HOST" in
  localhost|127.0.0.1) ;;
  *) [ -n "${APP_COMMIT:-}" ] || die "set APP_COMMIT in bench.env to the git commit deployed on the target (it goes into run.json)" ;;
esac
JM="${JMETER:-jmeter}"
command -v "$JM" > /dev/null || die "JMeter not found ('$JM'): install it and set JMETER in bench.env"
ls "$(dirname "$(command -v "$JM")")/../lib/ext/" 2> /dev/null | grep -q jmeter-websocket-samplers ||
  die "the JMeter plugin 'WebSocket Samplers by Peter Doornbosch' is not in JMeter's lib/ext (see README.md)"

# ---- the questions: the same file for every run of this profile
QUESTIONS="$JDIR/data/$PROFILE/concierge_questions.csv"
[ -f "$QUESTIONS" ] || python3 "$HERE/make_questions.py" --profile "$PROFILE" > /dev/null || die "could not write $QUESTIONS"

# ---- how the job rows are read: directly (local stack) or over SSH (EC2), as in run_mixed.sh
if [ "$CHECK_VIA" = ssh ]; then
  : "${SSH_KEY:?set SSH_KEY}" "${DB_NODE:?set DB_NODE}"
  SSH_OPTS="-o BatchMode=yes -o StrictHostKeyChecking=accept-new -o LogLevel=ERROR -o ConnectTimeout=10 -i $SSH_KEY"
elif [ "$CHECK_VIA" != local ]; then
  die "CHECK_VIA must be local or ssh"
fi
psql_run() {   # psql_run "<sql>" -> psql's output (unaligned)
  if [ "$CHECK_VIA" = ssh ]; then
    # shellcheck disable=SC2086
    ssh -n $SSH_OPTS "${SSH_USER:-ec2-user}@$DB_NODE" "docker exec ${PG_CONTAINER:-pg} psql -U ski -d ski -At -c \"$1\""
  else
    # shellcheck disable=SC2086
    $LOCAL_PSQL -At -c "$1"
  fi
}

# ---- preflight: the server answers and its concierge is ready (database and queue configured)
code=$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$BASE/health") || code=000
[ "$code" = 200 ] || die "$BASE/health answered $code: is the target up and TARGET_* in bench.env right?"
curl -s -m 10 "$BASE/concierge/status" | grep -q '"queueDepth"' ||
  die "$BASE/concierge/status shows no queue: the server's concierge is not configured (DB_URL, RabbitMQ)"
DB_OK=yes
psql_run "SELECT count(*) FROM concierge_job" > /dev/null 2>&1 || { DB_OK=no; say "WARNING: cannot read concierge_job (CHECK_VIA=$CHECK_VIA): no job rows, server-side times or cost in the summary"; }

OUT="${OUT:-$JDIR/results/concierge_${LABEL}_$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$OUT" && OUT="$(cd "$OUT" && pwd)" || die "cannot create $OUT"
STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
say "run $LABEL -> $OUT"
say "condition: $CONDITION${MODEL:+ ($MODEL)}; $RATE questions/s for ${SEND_S}s (first ${WARMUP}s not measured), $CONNECTIONS connections"

JM_PID=""; SAMPLER_PID=""; STAGE="starting"
stop_sampler() {
  [ -n "$SAMPLER_PID" ] && kill -TERM "$SAMPLER_PID" 2> /dev/null && wait "$SAMPLER_PID" 2> /dev/null
  SAMPLER_PID=""
}
interrupted() {
  trap - INT TERM
  if [ -n "$JM_PID" ]; then
    pkill -TERM -P "$JM_PID" 2> /dev/null
    kill -TERM "$JM_PID" 2> /dev/null
  fi
  stop_sampler
  printf '# Checks: FAIL (INCOMPLETE)\n\nThe run was interrupted during: %s. Its numbers are not valid.\n' "$STAGE" > "$OUT/checks.md"
  printf '{"verdict": "FAIL", "incomplete": true, "checks": [{"name": "JMeter run complete", "result": "FAIL", "detail": "run interrupted during %s"}]}\n' \
    "$STAGE" > "$OUT/checks.json"
  echo "INTERRUPTED during $STAGE: $OUT is marked incomplete" >&2
  exit 3
}
trap interrupted INT TERM

# ---- queue depth during the run, then JMeter (in the background, so an interrupt can stop it)
STAGE="JMeter run"
python3 "$HERE/sample_status.py" --server "$BASE" --out "$OUT/status.csv" ${AGENT_HEALTH_URL:+--agent-health "$AGENT_HEALTH_URL"} &
SAMPLER_PID=$!
READ_S=$(( (READ_MS + 999) / 1000 ))
(
  [ -n "${JMETER_JAVA_HOME:-}" ] && export JAVA_HOME="$JMETER_JAVA_HOME"
  export HEAP="${JMETER_HEAP:--Xms1g -Xmx1g}"
  exec "$JM" -n -t "$HERE/concierge.jmx" \
    -Jhost="$TARGET_HOST" -Jport="$TARGET_PORT" -Jcontext="$TARGET_CONTEXT" -Jscriptdir="$HERE" -Jquestions="$QUESTIONS" \
    -Jconnections="$CONNECTIONS" -Jrampup="$RAMPUP" -Jrate="$RATE" -Jsend_s="$SEND_S" -Jreadtimeout="$READ_MS" \
    -Jstop_s=$((SEND_S + READ_S + 15)) -Jsample_variables=c_event,c_code,c_degraded,c_jobid \
    -Jjmeter.save.saveservice.subresults=false -Jsummariser.interval=10 -Jwebsocket.thread.stop.policy=wsClose \
    -l "$OUT/results.jtl" -j "$OUT/jmeter.log"
) > "$OUT/jmeter.out" 2>&1 &
JM_PID=$!
shown=0
show_progress() {
  local n
  n=$(grep -c -E "summary =|ERROR|Exception" "$OUT/jmeter.out" 2> /dev/null)
  if [ "${n:-0}" -gt "$shown" ]; then
    grep -E "summary =|ERROR|Exception" "$OUT/jmeter.out" | sed -n "$((shown + 1)),${n}p"
    shown=$n
  fi
}
while kill -0 "$JM_PID" 2> /dev/null; do sleep 2; show_progress; done
wait "$JM_PID"; rc=$?
JM_PID=""
show_progress
END=false; grep -q '^\.\.\. end of run' "$OUT/jmeter.out" && END=true
echo "{\"exit\": $rc, \"end_of_run\": $END, \"planned_s\": $((SEND_S + READ_S))}" > "$OUT/jmeter_status.json"
[ "$rc" = 0 ] && [ "$END" = true ] || say "WARNING: JMeter did not finish normally (exit $rc, end of run: $END): the run is incomplete"
[ -s "$OUT/results.jtl" ] || die "JMeter wrote no results (exit $rc): see $OUT/jmeter.out and $OUT/jmeter.log"
sleep 2
stop_sampler

# ---- the job rows of this run (created between JMeter's start and now)
STAGE="job rows"
JM_START=$(grep -o 'Running test ([0-9]*' "$OUT/jmeter.log" | grep -o '[0-9]*$' | head -1)
NOW_MS=$(python3 -c 'import time; print(int(time.time() * 1000))')
if [ "$DB_OK" = yes ] && [ -n "$JM_START" ]; then
  psql_run "COPY (SELECT job_id, kind, status, degraded, fallback_reason, error, llm_calls, retries, tokens_in, tokens_out, cost_usd, created_ms, started_ms, finished_ms FROM concierge_job WHERE created_ms BETWEEN $((JM_START - 5000)) AND $((NOW_MS + 5000))) TO STDOUT WITH CSV HEADER" \
    > "$OUT/jobs.csv" 2> "$OUT/jobs.err" || { say "WARNING: could not read the job rows (jobs.err)"; rm -f "$OUT/jobs.csv"; }
  JOBS_READ_MS=$NOW_MS   # jobs still queued or running at this moment make the cost provisional
  [ -s "$OUT/jobs.err" ] || rm -f "$OUT/jobs.err"
fi

# ---- what was run, on what version
STAGE="summary"
TOOLS_COMMIT=$(git -C "$HERE" rev-parse HEAD 2> /dev/null || echo unknown)
TOOLS_DIRTY=$([ -n "$(git -C "$HERE" status --porcelain -- . 2> /dev/null)" ] && echo True || echo False)
LOCAL_APP=$(git -C "$HERE" rev-parse --short=12 HEAD 2> /dev/null || echo unknown)
[ -n "$(git -C "$JDIR/../.." status --porcelain -- ski-server 2> /dev/null)" ] && LOCAL_APP="$LOCAL_APP with uncommitted changes in ski-server"
LABEL="$LABEL" CONDITION="$CONDITION" MODEL="$MODEL" RATE="$RATE" SEND_S="$SEND_S" WARMUP="$WARMUP" RAMPUP="$RAMPUP" \
CONNECTIONS="$CONNECTIONS" READ_MS="$READ_MS" JM_START="${JM_START:-0}" JOBS_READ_MS="${JOBS_READ_MS:-0}" STARTED="$STARTED" TOOLS_COMMIT="$TOOLS_COMMIT" \
TOOLS_DIRTY="$TOOLS_DIRTY" LOCAL_APP="$LOCAL_APP" QUESTIONS="$QUESTIONS" TARGET_HOST="$TARGET_HOST" TARGET_PORT="$TARGET_PORT" \
TARGET_CONTEXT="$TARGET_CONTEXT" TARGET_LABEL="${TARGET_LABEL:-unnamed}" APP_COMMIT="${APP_COMMIT:-}" AGENT_COMMIT="${AGENT_COMMIT:-}" \
LAPTOP_LABEL="${LAPTOP_LABEL:-unnamed}" CHECK_VIA="$CHECK_VIA" python3 - "$OUT" << 'EOF'
import hashlib, json, os, platform, re, sys
out, e = sys.argv[1], os.environ
params = {"label": e["LABEL"], "condition": e["CONDITION"], "model_settings": e["MODEL"] or None, "rate": float(e["RATE"]),
          "send_s": int(e["SEND_S"]), "warmup_s": int(e["WARMUP"]), "rampup_s": int(e["RAMPUP"]),
          "connections": int(e["CONNECTIONS"]), "read_timeout_ms": int(e["READ_MS"]), "jmeter_start_ms": int(e["JM_START"]) or None,
          "jobs_read_ms": int(e["JOBS_READ_MS"]) or None}
json.dump(params, open(os.path.join(out, "params.json"), "w"), indent=2)
log = open(os.path.join(out, "jmeter.log"), errors="replace").read()
jm = re.search(r"Version (\d[\w.\-]*)", log); jv = re.search(r"java\.version=(\S+)", log)
local = e["TARGET_HOST"] in ("localhost", "127.0.0.1")
run = {"label": e["LABEL"], "started_utc": e["STARTED"],
       "condition": e["CONDITION"], "model_settings": e["MODEL"] or "not stated (use --model)",
       "target": {"label": e.get("TARGET_LABEL", "unnamed"), "host": e["TARGET_HOST"] if local else "(not recorded)",
                  "port": int(e["TARGET_PORT"]), "context": e["TARGET_CONTEXT"]},
       "app_commit": e.get("APP_COMMIT") or ("local checkout " + e["LOCAL_APP"] if local else "NOT RECORDED: set APP_COMMIT"),
       "agent_commit": e.get("AGENT_COMMIT") or "NOT RECORDED: set AGENT_COMMIT",
       "tools_commit": e["TOOLS_COMMIT"], "tools_uncommitted_changes": e["TOOLS_DIRTY"] == "True",
       "workload": {k: params[k] for k in ("rate", "send_s", "warmup_s", "rampup_s", "connections", "read_timeout_ms")},
       "questions": {"file": os.path.basename(e["QUESTIONS"]), "sha256": hashlib.sha256(open(e["QUESTIONS"], "rb").read()).hexdigest()},
       "jmeter": {"version": jm.group(1) if jm else None, "java": jv.group(1) if jv else None},
       "load_generator": {"label": e.get("LAPTOP_LABEL", "unnamed"), "os": platform.system() + " " + platform.release(), "cpus": os.cpu_count()},
       "checks_via": e["CHECK_VIA"]}
json.dump(run, open(os.path.join(out, "run.json"), "w"), indent=2)
EOF
echo
TARGET_HOST="$TARGET_HOST" python3 "$HERE/summarize_concierge.py" "$OUT"
rc=$?
echo "saved: $OUT"
exit $rc
diff --git a/ski-client/jmeter/README.md b/ski-client/jmeter/README.md
index 2b6586b..e48185c 100644
--- a/ski-client/jmeter/README.md
+++ b/ski-client/jmeter/README.md
@@ -1,11 +1,10 @@
 # JMeter tests
 
-One mixed workload against the existing APIs, with data checks, runnable the same way on a laptop stack and on EC2:
+The default workload compares the Assignment 3 baseline with Assignment 4 using the endpoints both deployments support.
 
 | share | request | must answer |
 |---|---|---|
-| 50% | `GET /skiers/{id}/stats` | 200, and `totalRuns`, `totalVertical`, `favoriteLift`, `favoriteLiftRuns` and the number of resort-days exactly as the starting data implies |
-| 20% | `GET /resorts/{r}/leaderboard?day=222&top=10` | 200, and exactly the expected top 10 (skier, vertical, runs, in the server's order) |
+| 70% | `GET /skiers/{id}/stats` | 200, and `totalRuns`, `totalVertical`, `favoriteLift`, `favoriteLiftRuns` and the number of resort-days exactly as the starting data implies |
 | 30% | `POST /skiers/{r}/seasons/2026/days/223/skiers/{id}` | 201 |
 
 The reads only ask about skiers 1..N on day 222 (the starting data); the swipes only go to skiers 50,001..100,000 on day
@@ -13,6 +12,21 @@ The reads only ask about skiers 1..N on day 222 (the starting data); the swipes
 After each run the script waits until the consumer is idle and checks that PostgreSQL holds **every** swipe that got a
 201, warm-up included.
 
+**Already loaded the 500,000 starting swipes?** Keep your existing `bench.env` and run the following from
+`ski-client/jmeter` on your laptop against the baseline, then the optimized deployment:
+
+```bash
+bash run_mixed.sh common_smoke -Jthreads=10 -Jrate=20 -Jduration=30 -Jwarmup=10
+```
+
+Both `run_mixed.sh` and `run_steps.sh` select the 70/30 mix automatically, including with older generated
+files. They reuse the original seed and preload, and check the starting totals in PostgreSQL. Check for
+`PASS` in `checks.md` and the same request-file SHA-256 in both versions' `run.json`.
+
+For an A4-only run that includes the Agent's HTTP leaderboard, add `--use-profile-mix` to either command.
+It uses the generated profile's `requests.csv` directly (the generator's original mix is 50% stats, 20%
+leaderboard and 30% swipes). Use separate run labels for this workload.
+
 | file | what it is |
 |---|---|
 | `make_test_data.py` | makes `data/<profile>/` (fixed seed): `preload.csv` (the starting data), `requests.csv` (the mixed requests with their expected answers), `manifest.json` |
@@ -78,20 +92,21 @@ bash run_steps.sh steps --rates "100 200 400 800" -Jthreads=400 -Jduration=120 -
 Each step is a full checked run (the consumer drains between steps); `steps.md` lists target and achieved rate, errors,
 p50/p95/p99 (and p95 per request type) for every step, and the capacity: the highest step that kept up (achieved at least
 95% of the target, errors at most 1%, p99 at most `STEP_MAX_P99_MS`) with all checks passed. It stops after the first
-step that did not keep up.
+step that did not keep up. A completed step can find the capacity limit and exit normally. If a step fails its
+checks, cannot start, or is interrupted, the runner writes the available summary and returns a nonzero exit status.
 
 ## Formal runs on EC2: baseline version against final version
 
 Before the runs:
-1. Raise the read rate limits on **every** server, the same for both versions (all JMeter traffic comes from one laptop
+1. Raise the stats read rate limit on **every** server, the same for both versions (all JMeter traffic comes from one laptop
    address, and the default is 50 requests/s per address per server): in `setenv.sh` add
-   `export STATS_RATE_PER_SEC=100000 STATS_RATE_BURST=100000 RESORT_RATE_PER_SEC=100000 RESORT_RATE_BURST=100000`,
+   `export STATS_RATE_PER_SEC=100000 STATS_RATE_BURST=100000`,
    then restart Tomcat. A run with any 429 fails its checks.
 2. In `bench.env`: the EC2 block (load balancer name, `PROFILE=aws`, `CHECK_VIA=ssh`, the SSH key and the database and
    consumer nodes), `APP_COMMIT` = the git commit deployed (the script refuses to run without it), and for 1,000 users
    `JMETER_HEAP="-Xms2g -Xmx2g"`.
-3. Once per deployment: `bash run_mixed.sh load --reset -Jthreads=20 -Jrate=50 -Jduration=30 -Jwarmup=10` (empties the
-   database and loads the 500,000 starting swipes).
+3. For a test database that still needs its initial data, `bash run_mixed.sh load --reset -Jthreads=20 -Jrate=50 -Jduration=30 -Jwarmup=10`
+   empties the swipe tables and loads the 500,000 starting swipes. For an already-loaded database use the smoke command above.
 
 The same commands for both versions, from the same laptop and network:
 
diff --git a/ski-client/jmeter/bench.env.example b/ski-client/jmeter/bench.env.example
index d3af7b8..c022e0f 100644
--- a/ski-client/jmeter/bench.env.example
+++ b/ski-client/jmeter/bench.env.example
@@ -6,7 +6,7 @@ TARGET_HOST=localhost
 TARGET_PORT=8080
 TARGET_CONTEXT=/ski-servlet
 TARGET_LABEL=local            # written into run.json; for EC2 use a name, the load balancer's address is not recorded
-PROFILE=local                 # test data: data/<profile>/ from  python3 make_test_data.py --profile local
+PROFILE=local                 # dataset size and preload; the comparison runs 70% stats and 30% swipes
 CHECK_VIA=local               # how the checks reach PostgreSQL and the consumer: local, or ssh (EC2)
 LOCAL_PSQL="psql -h localhost -p 55432 -U ski -d ski"
 LOCAL_CONSUMER=http://localhost:8081
diff --git a/ski-client/jmeter/concierge/README.md b/ski-client/jmeter/concierge/README.md
index 95a5f7a..931d49e 100644
--- a/ski-client/jmeter/concierge/README.md
+++ b/ski-client/jmeter/concierge/README.md
@@ -19,7 +19,7 @@ model condition (healthy, slow, rate-limited) with the same settings, and compar
 |---|---|
 | `make_questions.py` | the questions (fixed seed): about 80% `ask` (half of them about a friend), 20% `recap`, for the skiers of the test data on day 222 |
 | `concierge.jmx` | the JMeter test: one WebSocket connection per user, one open question each, a fixed question rate |
-| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id |
+| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id. A normal or degraded answer requires code 200 and nonblank text in `answer`. |
 | `sample_status.py` | the queue depth of `concierge.jobs` every second (the server's `GET /concierge/status`), and the agent's health if given |
 | `run_concierge.sh` | one run: JMeter, queue depth, the job rows from PostgreSQL, summary and checks, all in one folder |
 | `summarize_concierge.py` | the summary and the checks (called by the script) |
diff --git a/ski-client/jmeter/concierge/concierge_reply.groovy b/ski-client/jmeter/concierge/concierge_reply.groovy
index 0d8b39f..53e00d0 100644
--- a/ski-client/jmeter/concierge/concierge_reply.groovy
+++ b/ski-client/jmeter/concierge/concierge_reply.groovy
@@ -48,6 +48,10 @@ String code = m.code?.toString()
 vars.put('c_jobid', m.jobId?.toString() ?: '')
 switch (event) {
     case 'answer':
+        if (code != '200' || !(m.answer instanceof String) || m.answer.trim().isEmpty()) {
+            outcome('unexpected', code, false, 'INVALID ANSWER: expected code 200 and nonblank answer text')
+            break
+        }
         boolean degraded = m.degraded == true
         vars.put('c_degraded', degraded.toString())
         outcome('answer', code, true, degraded ? 'answer, degraded: ' + (m.fallbackReason ?: '') : 'answer')
diff --git a/ski-client/jmeter/concierge/test_reply.groovy b/ski-client/jmeter/concierge/test_reply.groovy
new file mode 100644
index 0000000..9deb2fd
--- /dev/null
+++ b/ski-client/jmeter/concierge/test_reply.groovy
@@ -0,0 +1,24 @@
+// From this directory: java -cp "$JMETER_HOME/lib/*:$JMETER_HOME/lib/ext/*" groovy.ui.GroovyMain test_reply.groovy "$JMETER_HOME"
+import groovy.json.JsonOutput
+import org.apache.jmeter.samplers.SampleResult
+import org.apache.jmeter.threads.JMeterVariables
+import org.apache.jmeter.util.JMeterUtils
+
+JMeterUtils.setJMeterHome(args[0])
+JMeterUtils.loadJMeterProperties(args[0] + '/bin/jmeter.properties')
+def shell = new GroovyShell()
+def processor = shell.parse(new File('concierge_reply.groovy'))
+def check = { Map fields, boolean valid ->
+    def variables = new JMeterVariables()
+    variables.put('rid', 'question-1')
+    def sample = new SampleResult()
+    sample.setResponseData(JsonOutput.toJson([requestId: 'question-1', event: 'answer', code: 200] + fields), 'UTF-8')
+    processor.binding = new Binding([vars: variables, prev: sample, props: new Properties()])
+    processor.run()
+    assert sample.successful == valid : fields
+    assert variables.get('c_event') == (valid ? 'answer' : 'unexpected') : fields
+}
+check([answer: '20 runs'], true)
+check([answer: '20 runs (cached)', degraded: true], true)
+[[:], [answer: null], [answer: '  '], [answer: 123], [answer: '20 runs', code: 502]].each { check(it, false) }
+println 'PASS: normal and degraded text accepted; five malformed answers rejected'
````

</details>

<details><summary>Tool call: Read — &lt;Claude Code project folder&gt;/&lt;session id&gt;/tool-results/&lt;local id&gt;.txt (offset 45)</summary>

Result:

````text
45	    skiers = PROFILES[a.profile]
46	    rnd = random.Random(a.seed)
47	    lines = []
48	    for _ in range(a.rows):
49	        skier = rnd.randint(1, skiers)
50	        if rnd.random() < a.recap_share:
51	            kind, msg = "recap", {"kind": "recap", "skierID": skier}
52	        else:
53	            kind, msg = "ask", {"kind": "ask", "skierID": skier, "resortID": rnd.randint(1, 10), "dayID": DAY}
54	            if rnd.random() < a.friend_share:
55	                friend = rnd.randint(1, skiers - 1)
56	                msg["friendID"] = friend if friend < skier else friend + 1   # never the same skier
57	                msg["question"] = rnd.choice(ASK_FRIEND)
58	            else:
59	                msg["question"] = rnd.choice(ASK)
60	        body = json.dumps(msg, separators=(",", ":"))[1:-1]   # without the braces: JMeter puts the requestId in front
61	        assert "|" not in body
62	        lines.append("%s|%s" % (kind, body))
63	    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", a.profile)
64	    os.makedirs(out_dir, exist_ok=True)
65	    path = os.path.join(out_dir, "concierge_questions.csv")
66	    text = "\n".join(lines) + "\n"
67	    with open(path, "w") as f:
68	        f.write(text)
69	    kinds = [l.split("|", 1)[0] for l in lines]
70	    print("%s: %d questions (%d ask, %d recap), skiers 1..%d, sha256 %s" % (
71	        os.path.normpath(path), len(lines), kinds.count("ask"), kinds.count("recap"), skiers,
72	        hashlib.sha256(text.encode()).hexdigest()))
73	
74	
75	if __name__ == "__main__":
76	    main()
77	<?xml version="1.0" encoding="UTF-8"?>
78	<!--
79	  SkiTrak Concierge over the WebSocket /concierge-ws: how long from sending a question to its FINAL reply.
80	  Needs the plugin "WebSocket Samplers by Peter Doornbosch" (jmeter-websocket-samplers jar in JMeter's lib/ext).
81	  Each JMeter user is one WebSocket connection with one question open at a time:
82	    connect      open the connection, read {"event":"connected"} (again after a broken connection)
83	    ask, recap   send {"requestId":..., <a row of the questions file>}; a text frame filter discards the
84	                 {"event":"queued"} reply, so the sample's time runs from sending to the final reply:
85	                 answer (200, maybe degraded), timeout (504), failed (502) or error (refused: 400, 429, 503).
86	                 concierge_reply.groovy records the outcome (c_event, c_code, c_degraded, c_jobid).
87	  All users together send a fixed number of questions per second (Precise Throughput Timer, seed 6650) for send_s
88	  seconds after the test starts; then each user waits for its last reply and stops. Server pings are answered.
89	  Run it with run_concierge.sh (non-GUI). Properties (-Jname=value):
90	    host, port, context   where the server is (default localhost:8080, /ski-servlet)
91	    questions             the questions file (make_questions.py)
92	    connections, rampup   users (= connections) and the seconds to open them all
93	    rate, send_s          questions per second for all users together, and for how long
94	    readtimeout           ms to wait for a final reply (default 20000: longer than the server's 15 s wait)
95	    stop_s                a safety limit for the whole test (send_s + readtimeout + a margin)
96	    scriptdir             folder of concierge_reply.groovy
97	  No listeners: results go to the file given with -l.
98	-->
99	<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">
100	  <hashTree>
101	    <TestPlan guiclass="TestPlanGui" testclass="TestPlan" testname="SkiTrak Concierge: time to the final reply">
102	      <boolProp name="TestPlan.functional_mode">false</boolProp>
103	      <boolProp name="TestPlan.serialize_threadgroups">false</boolProp>
104	      <elementProp name="TestPlan.user_defined_variables" elementType="Arguments" guiclass="ArgumentsPanel" testclass="Arguments" testname="User Defined Variables">
105	        <collectionProp name="Arguments.arguments">
106	          <elementProp name="host" elementType="Argument">
107	            <stringProp name="Argument.name">host</stringProp>
108	            <stringProp name="Argument.value">${__P(host,localhost)}</stringProp>
109	            <stringProp name="Argument.metadata">=</stringProp>
110	          </elementProp>
111	          <elementProp name="port" elementType="Argument">
112	            <stringProp name="Argument.name">port</stringProp>
113	            <stringProp name="Argument.value">${__P(port,8080)}</stringProp>
114	            <stringProp name="Argument.metadata">=</stringProp>
115	          </elementProp>
116	          <elementProp name="context" elementType="Argument">
117	            <stringProp name="Argument.name">context</stringProp>
118	            <stringProp name="Argument.value">${__P(context,/ski-servlet)}</stringProp>
119	            <stringProp name="Argument.metadata">=</stringProp>
120	          </elementProp>
121	        </collectionProp>
122	      </elementProp>
123	    </TestPlan>
124	    <hashTree>
125	      <ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="Users">
126	        <stringProp name="ThreadGroup.num_threads">${__P(connections,10)}</stringProp>
127	        <stringProp name="ThreadGroup.ramp_time">${__P(rampup,5)}</stringProp>
128	        <boolProp name="ThreadGroup.same_user_on_next_iteration">true</boolProp>
129	        <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
130	        <boolProp name="ThreadGroup.scheduler">true</boolProp>
131	        <stringProp name="ThreadGroup.duration">${__P(stop_s,120)}</stringProp>
132	        <stringProp name="ThreadGroup.delay">0</stringProp>
133	        <elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControlPanel" testclass="LoopController" testname="Loop Controller">
134	          <stringProp name="LoopController.loops">-1</stringProp>
135	          <boolProp name="LoopController.continue_forever">false</boolProp>
136	        </elementProp>
137	      </ThreadGroup>
138	      <hashTree>
139	        <!-- the server pings every connection now and then: answer with a pong, and never hand a ping to a sampler -->
140	        <eu.luminis.jmeter.wssampler.PingFrameFilter guiclass="eu.luminis.jmeter.wssampler.PingFrameFilterGui" testclass="eu.luminis.jmeter.wssampler.PingFrameFilter" testname="answer server pings">
141	          <boolProp name="replyToPing">true</boolProp>
142	        </eu.luminis.jmeter.wssampler.PingFrameFilter>
143	        <hashTree/>
144	
145	        <!-- all users read the one file in order (shareMode.all), so every run asks the same questions in the same order -->
146	        <CSVDataSet guiclass="TestBeanGUI" testclass="CSVDataSet" testname="Questions file">
147	          <stringProp name="filename">${__P(questions,data/local/concierge_questions.csv)}</stringProp>
148	          <stringProp name="fileEncoding">UTF-8</stringProp>
149	          <stringProp name="variableNames">kind,body</stringProp>
150	          <boolProp name="ignoreFirstLine">false</boolProp>
151	          <stringProp name="delimiter">|</stringProp>
152	          <boolProp name="quotedData">false</boolProp>
153	          <boolProp name="recycle">true</boolProp>
154	          <boolProp name="stopThread">false</boolProp>
155	          <stringProp name="shareMode">shareMode.all</stringProp>
156	        </CSVDataSet>
157	        <hashTree/>
158	
159	        <!-- a new connection at the start, and after a broken one -->
160	        <IfController guiclass="IfControllerPanel" testclass="IfController" testname="no connection yet">
161	          <stringProp name="IfController.condition">${__groovy(vars.get('ws_ok') != 'true')}</stringProp>
162	          <boolProp name="IfController.evaluateAll">false</boolProp>
163	          <boolProp name="IfController.useExpression">true</boolProp>
164	        </IfController>
165	        <hashTree>
166	          <eu.luminis.jmeter.wssampler.OpenWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.OpenWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.OpenWebSocketSampler" testname="connect">
167	            <stringProp name="server">${host}</stringProp>
168	            <stringProp name="port">${port}</stringProp>
169	            <stringProp name="path">${context}/concierge-ws</stringProp>
170	            <stringProp name="connectTimeout">5000</stringProp>
171	            <stringProp name="readTimeout">5000</stringProp>
172	            <boolProp name="TLS">false</boolProp>
173	          </eu.luminis.jmeter.wssampler.OpenWebSocketSampler>
174	          <hashTree/>
175	          <eu.luminis.jmeter.wssampler.SingleReadWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.SingleReadWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.SingleReadWebSocketSampler" testname="connected">
176	            <boolProp name="TLS">false</boolProp>
177	            <stringProp name="server">${host}</stringProp>
178	            <stringProp name="port">${port}</stringProp>
179	            <stringProp name="path">${context}/concierge-ws</stringProp>
180	            <stringProp name="connectTimeout">5000</stringProp>
181	            <stringProp name="dataType">Text</stringProp>
182	            <boolProp name="createNewConnection">false</boolProp>
183	            <stringProp name="readTimeout">5000</stringProp>
184	            <boolProp name="optional">false</boolProp>
185	          </eu.luminis.jmeter.wssampler.SingleReadWebSocketSampler>
186	          <hashTree>
187	            <JSR223PostProcessor guiclass="TestBeanGUI" testclass="JSR223PostProcessor" testname="connection ready?">
188	              <stringProp name="scriptLanguage">groovy</stringProp>
189	              <stringProp name="parameters"></stringProp>
190	              <stringProp name="filename"></stringProp>
191	              <stringProp name="cacheKey">true</stringProp>
192	              <stringProp name="script">boolean ok = prev.isSuccessful() &amp;&amp; prev.getResponseDataAsString().contains('"event":"connected"')
193	if (!ok) {
194	    prev.setSuccessful(false)
195	}
196	vars.put('ws_ok', ok ? 'true' : 'false')</stringProp>
197	            </JSR223PostProcessor>
198	            <hashTree/>
199	          </hashTree>
200	          <IfController guiclass="IfControllerPanel" testclass="IfController" testname="connect failed">
201	            <stringProp name="IfController.condition">${__groovy(vars.get('ws_ok') != 'true')}</stringProp>
202	            <boolProp name="IfController.evaluateAll">false</boolProp>
203	            <boolProp name="IfController.useExpression">true</boolProp>
204	          </IfController>
205	          <hashTree>
206	            <TestAction guiclass="TestActionGui" testclass="TestAction" testname="wait 1 s before trying again">
207	              <intProp name="ActionProcessor.action">1</intProp>
208	              <intProp name="ActionProcessor.target">0</intProp>
209	              <stringProp name="ActionProcessor.duration">1000</stringProp>
210	            </TestAction>
211	            <hashTree/>
212	          </hashTree>
213	        </hashTree>
214	
215	        <!-- wait for this user's next slot in one fixed question rate for all users together (as in mixed.jmx); the
216	             time check below comes AFTER the wait, so no question leaves after send_s -->
217	        <TestAction guiclass="TestActionGui" testclass="TestAction" testname="next question slot">
218	          <intProp name="ActionProcessor.action">1</intProp>
219	          <intProp name="ActionProcessor.target">0</intProp>
220	          <stringProp name="ActionProcessor.duration">0</stringProp>
221	        </TestAction>
222	        <hashTree>
223	          <PreciseThroughputTimer guiclass="TestBeanGUI" testclass="PreciseThroughputTimer" testname="Fixed question rate">
224	            <stringProp name="throughput">${__P(rate,1)}</stringProp>
225	            <intProp name="throughputPeriod">1</intProp>
226	            <stringProp name="duration">${__P(send_s,60)}</stringProp>
227	            <intProp name="batchSize">1</intProp>
228	            <intProp name="batchThreadDelay">0</intProp>
229	            <longProp name="randomSeed">6650</longProp>
230	          </PreciseThroughputTimer>
231	          <hashTree/>
232	        </hashTree>
233	
234	        <!-- after send_s seconds no new questions: the user stops (its last question has had its reply) -->
235	        <IfController guiclass="IfControllerPanel" testclass="IfController" testname="sending time over">
236	          <stringProp name="IfController.condition">${__groovy(System.currentTimeMillis() &gt;= (props.get('TESTSTART.MS') as long) + 1000L * (props.get('send_s') as long))}</stringProp>
237	          <boolProp name="IfController.evaluateAll">false</boolProp>
238	          <boolProp name="IfController.useExpression">true</boolProp>
239	        </IfController>
240	        <hashTree>
241	          <TestAction guiclass="TestActionGui" testclass="TestAction" testname="stop this user">
242	            <intProp name="ActionProcessor.action">0</intProp>
243	            <intProp name="ActionProcessor.target">0</intProp>
244	            <stringProp name="ActionProcessor.duration">0</stringProp>
245	          </TestAction>
246	          <hashTree/>
247	        </hashTree>
248	
249	        <IfController guiclass="IfControllerPanel" testclass="IfController" testname="connected">
250	          <stringProp name="IfController.condition">${__groovy(vars.get('ws_ok') == 'true')}</stringProp>
251	          <boolProp name="IfController.evaluateAll">false</boolProp>
252	          <boolProp name="IfController.useExpression">true</boolProp>
253	        </IfController>
254	        <hashTree>
255	          <eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.RequestResponseWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler" testname="${kind}">
256	            <boolProp name="createNewConnection">false</boolProp>
257	            <boolProp name="TLS">false</boolProp>
258	            <stringProp name="server">${host}</stringProp>
259	            <stringProp name="port">${port}</stringProp>
260	            <stringProp name="path">${context}/concierge-ws</stringProp>
261	            <stringProp name="connectTimeout">5000</stringProp>
262	            <stringProp name="requestData">{"requestId":"${rid}",${body}}</stringProp>
263	            <stringProp name="readTimeout">${__P(readtimeout,20000)}</stringProp>
264	            <boolProp name="loadDataFromFile">false</boolProp>
265	            <boolProp name="binaryPayload">false</boolProp>
266	          </eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler>
267	          <hashTree>
268	            <!-- a requestId unique in the whole run: u<user>-<question number of that user> -->
269	            <JSR223PreProcessor guiclass="TestBeanGUI" testclass="JSR223PreProcessor" testname="requestId">
270	              <stringProp name="scriptLanguage">groovy</stringProp>
271	              <stringProp name="parameters"></stringProp>
272	              <stringProp name="filename"></stringProp>
273	              <stringProp name="cacheKey">true</stringProp>
274	              <stringProp name="script">long n = ((vars.get('qn') ?: '0') as long) + 1
275	vars.put('qn', n as String)
276	vars.put('rid', 'u' + ctx.getThreadNum() + '-' + n)
277	// open questions of the whole test (concierge_reply.groovy counts the replies): the end-of-test user waits for 0
278	props.putIfAbsent('open_q', new java.util.concurrent.atomic.AtomicInteger())
279	props.get('open_q').incrementAndGet()</stringProp>
280	            </JSR223PreProcessor>
281	            <hashTree/>
282	            <!-- discard the "queued" reply: the sampler's response is the final reply -->
283	            <eu.luminis.jmeter.wssampler.TextFrameFilter guiclass="eu.luminis.jmeter.wssampler.TextFrameFilterGui" testclass="eu.luminis.jmeter.wssampler.TextFrameFilter" testname="skip the queued reply">
284	              <stringProp name="comparisonType">Contains</stringProp>
285	              <stringProp name="matchValue">"event":"queued"</stringProp>
286	            </eu.luminis.jmeter.wssampler.TextFrameFilter>
287	            <hashTree/>
288	            <JSR223PostProcessor guiclass="TestBeanGUI" testclass="JSR223PostProcessor" testname="record the outcome">
289	              <stringProp name="scriptLanguage">groovy</stringProp>
290	              <stringProp name="parameters"></stringProp>
291	              <stringProp name="filename">${__P(scriptdir,.)}/concierge_reply.groovy</stringProp>
292	              <stringProp name="cacheKey">true</stringProp>
293	              <stringProp name="script"></stringProp>
294	            </JSR223PostProcessor>
295	            <hashTree/>
296	          </hashTree>
297	        </hashTree>
298	      </hashTree>
299	
300	      <!-- ends the test as soon as sending is over and every question has had its final reply: otherwise idle users wait
301	           in the rate timer, which goes on handing out slots, until stop_s; the runner then reads the job rows late -->
302	      <ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="End of test">
303	        <stringProp name="ThreadGroup.num_threads">1</stringProp>
304	        <stringProp name="ThreadGroup.ramp_time">0</stringProp>
305	        <boolProp name="ThreadGroup.same_user_on_next_iteration">true</boolProp>
306	        <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
307	        <boolProp name="ThreadGroup.scheduler">true</boolProp>
308	        <stringProp name="ThreadGroup.duration">${__P(stop_s,120)}</stringProp>
309	        <stringProp name="ThreadGroup.delay">0</stringProp>
310	        <elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControlPanel" testclass="LoopController" testname="Loop Controller">
311	          <stringProp name="LoopController.loops">1</stringProp>
312	          <boolProp name="LoopController.continue_forever">false</boolProp>
313	        </elementProp>
314	      </ThreadGroup>
315	      <hashTree>
316	        <TestAction guiclass="TestActionGui" testclass="TestAction" testname="end when every question has its reply">
317	          <intProp name="ActionProcessor.action">1</intProp>
318	          <intProp name="ActionProcessor.target">0</intProp>
319	          <stringProp name="ActionProcessor.duration">0</stringProp>
320	        </TestAction>
321	        <hashTree>
322	          <JSR223PreProcessor guiclass="TestBeanGUI" testclass="JSR223PreProcessor" testname="wait, then end the test">
323	            <stringProp name="scriptLanguage">groovy</stringProp>
324	            <stringProp name="parameters"></stringProp>
325	            <stringProp name="filename"></stringProp>
326	            <stringProp name="cacheKey">true</stringProp>
327	            <stringProp name="script">// 1 s after the sending time, and no open question in two checks 0.5 s apart: end the test NOW (the users left are
328	// idle in the rate timer, so no question is cut off; a graceful stop would wait for their next slots)
329	long until = (props.get('TESTSTART.MS') as long) + 1000L * (props.get('send_s') as long) + 1000L
330	int quiet = 0
331	while (quiet &lt; 2) {
332	    Thread.sleep(500)
333	    def open = props.get('open_q')
334	    quiet = (System.currentTimeMillis() &gt;= until &amp;&amp; (open == null || open.get() &lt;= 0)) ? quiet + 1 : 0
335	}
336	log.info('sending is over and every question has its final reply: ending the test')
337	ctx.getEngine().stopTest(true)</stringProp>
338	          </JSR223PreProcessor>
339	          <hashTree/>
340	        </hashTree>
341	      </hashTree>
342	    </hashTree>
343	  </hashTree>
344	</jmeterTestPlan>
345	// JSR223 PostProcessor of the question sampler (concierge.jmx). Its response is the FINAL reply to the question: the
346	// "queued" reply was discarded by the sampler's text frame filter, so the sample's time runs from sending the question to
347	// this reply. Records the outcome in variables that go into the results file (JMeter property sample_variables):
348	//   c_event     answer | timeout | failed | error (refused) | no-reply (no final reply in time, or the connection broke)
349	//               | wrong-reply (the reply carries another requestId)
350	//   c_code      the reply's code (200, 504, 502, 400, 429, 503), or empty
351	//   c_degraded  true/false for an answer
352	//   c_jobid     the job id (the key of the job row in PostgreSQL)
353	// The sample is successful only for an answer; its response code is the reply's code (or the event when there is none).
354	import groovy.json.JsonSlurper
355	
356	String rid = vars.get("rid")
357	props.get('open_q')?.decrementAndGet()   // this question has its final reply (or none will come)
358	['event', 'code', 'degraded', 'jobid'].each { vars.put('c_' + it, '') }
359	
360	void outcome(String event, String code, boolean ok, String message) {
361	    vars.put('c_event', event)
362	    vars.put('c_code', code ?: '')
363	    prev.setResponseCode(code ?: event)
364	    prev.setSuccessful(ok)
365	    prev.setResponseMessage(message)
366	}
367	
368	String text = prev.getResponseDataAsString()
369	Map m = null
370	if (text) {
371	    try {
372	        def parsed = new JsonSlurper().parseText(text)
373	        m = parsed instanceof Map ? parsed : null
374	    } catch (Exception ignored) {
375	        m = null
376	    }
377	}
378	if (m == null) {
379	    // read timeout, a closed connection, or not JSON: open a new connection before the next question
380	    vars.put('ws_ok', 'false')
381	    outcome('no-reply', null, false, 'NO FINAL REPLY: ' + (prev.getResponseMessage() ?: '') + (text ? ' ' + text.take(200) : ''))
382	    return
383	}
384	if (m.requestId != rid) {
385	    // a late reply to an earlier question on this connection: start again on a new connection
386	    vars.put('ws_ok', 'false')
387	    outcome('wrong-reply', m.code?.toString(), false, 'WRONG REPLY: requestId ' + m.requestId + ', expected ' + rid)
388	    return
389	}
390	String event = m.event?.toString()
391	String code = m.code?.toString()
392	vars.put('c_jobid', m.jobId?.toString() ?: '')
393	switch (event) {
394	    case 'answer':
395	        if (code != '200' || !(m.answer instanceof String) || m.answer.trim().isEmpty()) {
396	            outcome('unexpected', code, false, 'INVALID ANSWER: expected code 200 and nonblank answer text')
397	            break
398	        }
399	        boolean degraded = m.degraded == true
400	        vars.put('c_degraded', degraded.toString())
401	        outcome('answer', code, true, degraded ? 'answer, degraded: ' + (m.fallbackReason ?: '') : 'answer')
402	        break
403	    case 'timeout':
404	        outcome('timeout', code, false, 'TIMEOUT: ' + (m.error ?: m.message ?: ''))
405	        break
406	    case 'failed':
407	        outcome('failed', code, false, 'FAILED: ' + (m.error ?: m.message ?: ''))
408	        break
409	    case 'error':
410	        outcome('error', code, false, 'REFUSED: ' + (m.message ?: ''))
411	        break
412	    default:
413	        outcome('unexpected', code, false, 'UNEXPECTED REPLY: ' + text.take(200))
414	}
415	#!/bin/bash
416	# The concierge test: how long from sending a question (WebSocket /concierge-ws) to its final reply, under one model
417	# condition. One run = one condition; compare runs with the same settings.
418	#
419	#   bash run_concierge.sh healthy_1 --condition healthy
420	#   bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000"
421	#   bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3"
422	#   bash run_concierge.sh check --condition no-agent -Jrate=1 -Jsend_s=40 -Jwarmup=10
423	#
424	# --condition names how the model behaves (healthy, slow, rate-limited, no-agent, ...); --model says how the mock model
425	# was started (its knobs). The test does not start or configure the model or the agent: start them for the condition,
426	# then run this. Both go into run.json and the summary.
427	# Settings: the same file as run_mixed.sh (../bench.env, or BENCH_ENV=/path): TARGET_*, PROFILE, CHECK_VIA, LOCAL_PSQL or
428	# SSH_KEY/DB_NODE, JMETER, JMETER_JAVA_HOME, APP_COMMIT (for a remote target); and for this test (defaults in brackets):
429	#   CONCIERGE_RATE [2]                  questions per second, all users together
430	#   CONCIERGE_SEND_S [150]              seconds of sending, warm-up included
431	#   CONCIERGE_WARMUP [30]               first seconds of sending not measured (their replies still come)
432	#   CONCIERGE_RAMPUP [10]               seconds to open the connections, inside the warm-up
433	#   CONCIERGE_READ_TIMEOUT_MS [20000]   how long a question waits for its final reply (the server replies by 15 s)
434	#   CONCIERGE_CONNECTIONS [rate x read timeout + 10]   users = WebSocket connections, one open question each: enough to
435	#                                       hold the rate even if every reply takes the whole wait
436	#   AGENT_COMMIT                        the agent's git commit (into run.json)
437	#   AGENT_HEALTH_URL                    the agent's health address, sampled with the queue depth (optional)
438	# -Jrate=, -Jsend_s=, -Jwarmup=, -Jrampup=, -Jconnections=, -Jreadtimeout= change them for one run.
439	# Needs the JMeter plugin "WebSocket Samplers by Peter Doornbosch" (README.md).
440	# Results: ../results/concierge_<label>_<UTC time>/ (or --out DIR): results.jtl, status.csv (queue depth), jobs.csv (the
441	# job rows), summary.md, checks.md, run.json. Exit: 0 checks passed, 1 a check failed, 2 could not run, 3 incomplete.
442	set -uo pipefail
443	HERE="$(cd "$(dirname "$0")" && pwd)"
444	JDIR="$(cd "$HERE/.." && pwd)"
445	die() { echo "ERROR: $*" >&2; exit 2; }
446	say() { echo "[$(date +%H:%M:%S)] $*"; }
447	
448	LABEL="${1:-}"; shift || true
449	[ -n "$LABEL" ] && [ "${LABEL#-}" = "$LABEL" ] || die "usage: bash run_concierge.sh <label> --condition <name> [--model \"knobs\"] [--out DIR] [-Jname=value ...]"
450	ENV_FILE="${BENCH_ENV:-$JDIR/bench.env}"
451	[ -f "$ENV_FILE" ] || die "no settings file $ENV_FILE: copy ../bench.env.example to ../bench.env and fill it in"
452	# shellcheck disable=SC1090
453	source "$ENV_FILE"
454	CONDITION=""; MODEL=""; OUT=""
455	RATE="${CONCIERGE_RATE:-2}"; SEND_S="${CONCIERGE_SEND_S:-150}"; WARMUP="${CONCIERGE_WARMUP:-30}"; RAMPUP="${CONCIERGE_RAMPUP:-10}"
456	READ_MS="${CONCIERGE_READ_TIMEOUT_MS:-20000}"; CONNECTIONS="${CONCIERGE_CONNECTIONS:-}"
457	while [ $# -gt 0 ]; do
458	  case "$1" in
459	    --condition) CONDITION="${2:?--condition needs a name}"; shift ;;
460	    --model) MODEL="${2:?--model needs the knobs}"; shift ;;
461	    --out) OUT="${2:?--out needs a folder}"; shift ;;
462	    -Jrate=*) RATE="${1#*=}" ;;
463	    -Jsend_s=*) SEND_S="${1#*=}" ;;
464	    -Jwarmup=*) WARMUP="${1#*=}" ;;
465	    -Jrampup=*) RAMPUP="${1#*=}" ;;
466	    -Jconnections=*) CONNECTIONS="${1#*=}" ;;
467	    -Jreadtimeout=*) READ_MS="${1#*=}" ;;
468	    *) die "unknown argument: $1" ;;
469	  esac
470	  shift
471	done
472	[ -n "$CONDITION" ] || die "say which model condition this run is: --condition healthy|slow|rate-limited|no-agent|..."
473	: "${TARGET_HOST:?set TARGET_HOST in bench.env}" "${TARGET_PORT:?set TARGET_PORT}" "${TARGET_CONTEXT:?set TARGET_CONTEXT}"
474	: "${PROFILE:?set PROFILE}" "${CHECK_VIA:?set CHECK_VIA (local or ssh)}"
475	python3 -c 'import sys; r = float(sys.argv[1]); assert r > 0' "$RATE" 2> /dev/null || die "the rate must be a number above 0"
476	for v in SEND_S WARMUP RAMPUP READ_MS; do
477	  [ "${!v}" -ge 0 ] 2> /dev/null || die "$v must be a whole number"
478	done
479	[ "$WARMUP" -ge "$RAMPUP" ] || die "the warm-up (${WARMUP}s) must be at least the ramp-up (${RAMPUP}s)"
480	[ "$SEND_S" -gt "$WARMUP" ] || die "the sending time (${SEND_S}s) must be longer than the warm-up (${WARMUP}s)"
481	[ -n "$CONNECTIONS" ] || CONNECTIONS=$(python3 -c 'import math, sys; print(math.ceil(float(sys.argv[1]) * int(sys.argv[2]) / 1000) + 10)' "$RATE" "$READ_MS")
482	[ "$CONNECTIONS" -ge 1 ] 2> /dev/null || die "CONCIERGE_CONNECTIONS must be a whole number"
483	python3 -c 'import sys; sys.exit(0 if float(sys.argv[1]) <= 40 else 1)' "$RATE" ||
484	  say "WARNING: above 40 questions/s from one machine the server's per-client limit (CONCIERGE_RATE_PER_SEC, default 50) answers 429"
485	if [ "$(ulimit -n)" != unlimited ] && [ "$(ulimit -n)" -lt 10240 ]; then ulimit -n 10240 2> /dev/null; fi
486	BASE="http://$TARGET_HOST:$TARGET_PORT$TARGET_CONTEXT"
487	case "$TARGET_HOST" in
488	  localhost|127.0.0.1) ;;
489	  *) [ -n "${APP_COMMIT:-}" ] || die "set APP_COMMIT in bench.env to the git commit deployed on the target (it goes into run.json)" ;;
490	esac
491	JM="${JMETER:-jmeter}"
492	command -v "$JM" > /dev/null || die "JMeter not found ('$JM'): install it and set JMETER in bench.env"
493	ls "$(dirname "$(command -v "$JM")")/../lib/ext/" 2> /dev/null | grep -q jmeter-websocket-samplers ||
494	  die "the JMeter plugin 'WebSocket Samplers by Peter Doornbosch' is not in JMeter's lib/ext (see README.md)"
495	
496	# ---- the questions: the same file for every run of this profile
497	QUESTIONS="$JDIR/data/$PROFILE/concierge_questions.csv"
498	[ -f "$QUESTIONS" ] || python3 "$HERE/make_questions.py" --profile "$PROFILE" > /dev/null || die "could not write $QUESTIONS"
499	
500	# ---- how the job rows are read: directly (local stack) or over SSH (EC2), as in run_mixed.sh
501	if [ "$CHECK_VIA" = ssh ]; then
502	  : "${SSH_KEY:?set SSH_KEY}" "${DB_NODE:?set DB_NODE}"
503	  SSH_OPTS="-o BatchMode=yes -o StrictHostKeyChecking=accept-new -o LogLevel=ERROR -o ConnectTimeout=10 -i $SSH_KEY"
504	elif [ "$CHECK_VIA" != local ]; then
505	  die "CHECK_VIA must be local or ssh"
506	fi
507	psql_run() {   # psql_run "<sql>" -> psql's output (unaligned)
508	  if [ "$CHECK_VIA" = ssh ]; then
509	    # shellcheck disable=SC2086
510	    ssh -n $SSH_OPTS "${SSH_USER:-ec2-user}@$DB_NODE" "docker exec ${PG_CONTAINER:-pg} psql -U ski -d ski -At -c \"$1\""
511	  else
512	    # shellcheck disable=SC2086
513	    $LOCAL_PSQL -At -c "$1"
514	  fi
515	}
516	
517	# ---- preflight: the server answers and its concierge is ready (database and queue configured)
518	code=$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$BASE/health") || code=000
519	[ "$code" = 200 ] || die "$BASE/health answered $code: is the target up and TARGET_* in bench.env right?"
520	curl -s -m 10 "$BASE/concierge/status" | grep -q '"queueDepth"' ||
521	  die "$BASE/concierge/status shows no queue: the server's concierge is not configured (DB_URL, RabbitMQ)"
522	DB_OK=yes
523	psql_run "SELECT count(*) FROM concierge_job" > /dev/null 2>&1 || { DB_OK=no; say "WARNING: cannot read concierge_job (CHECK_VIA=$CHECK_VIA): no job rows, server-side times or cost in the summary"; }
524	
525	OUT="${OUT:-$JDIR/results/concierge_${LABEL}_$(date -u +%Y%m%dT%H%M%SZ)}"
526	mkdir -p "$OUT" && OUT="$(cd "$OUT" && pwd)" || die "cannot create $OUT"
527	STARTED=$(date -u +%Y-%m-%dT%H:%M:%SZ)
528	say "run $LABEL -> $OUT"
529	say "condition: $CONDITION${MODEL:+ ($MODEL)}; $RATE questions/s for ${SEND_S}s (first ${WARMUP}s not measured), $CONNECTIONS connections"
530	
531	JM_PID=""; SAMPLER_PID=""; STAGE="starting"
532	stop_sampler() {
533	  [ -n "$SAMPLER_PID" ] && kill -TERM "$SAMPLER_PID" 2> /dev/null && wait "$SAMPLER_PID" 2> /dev/null
534	  SAMPLER_PID=""
535	}
536	interrupted() {
537	  trap - INT TERM
538	  if [ -n "$JM_PID" ]; then
539	    pkill -TERM -P "$JM_PID" 2> /dev/null
540	    kill -TERM "$JM_PID" 2> /dev/null
541	  fi
542	  stop_sampler
543	  printf '# Checks: FAIL (INCOMPLETE)\n\nThe run was interrupted during: %s. Its numbers are not valid.\n' "$STAGE" > "$OUT/checks.md"
544	  printf '{"verdict": "FAIL", "incomplete": true, "checks": [{"name": "JMeter run complete", "result": "FAIL", "detail": "run interrupted during %s"}]}\n' \
545	    "$STAGE" > "$OUT/checks.json"
546	  echo "INTERRUPTED during $STAGE: $OUT is marked incomplete" >&2
547	  exit 3
548	}
549	trap interrupted INT TERM
550	
551	# ---- queue depth during the run, then JMeter (in the background, so an interrupt can stop it)
552	STAGE="JMeter run"
553	python3 "$HERE/sample_status.py" --server "$BASE" --out "$OUT/status.csv" ${AGENT_HEALTH_URL:+--agent-health "$AGENT_HEALTH_URL"} &
554	SAMPLER_PID=$!
555	READ_S=$(( (READ_MS + 999) / 1000 ))
556	(
557	  [ -n "${JMETER_JAVA_HOME:-}" ] && export JAVA_HOME="$JMETER_JAVA_HOME"
558	  export HEAP="${JMETER_HEAP:--Xms1g -Xmx1g}"
559	  exec "$JM" -n -t "$HERE/concierge.jmx" \
560	    -Jhost="$TARGET_HOST" -Jport="$TARGET_PORT" -Jcontext="$TARGET_CONTEXT" -Jscriptdir="$HERE" -Jquestions="$QUESTIONS" \
561	    -Jconnections="$CONNECTIONS" -Jrampup="$RAMPUP" -Jrate="$RATE" -Jsend_s="$SEND_S" -Jreadtimeout="$READ_MS" \
562	    -Jstop_s=$((SEND_S + READ_S + 15)) -Jsample_variables=c_event,c_code,c_degraded,c_jobid \
563	    -Jjmeter.save.saveservice.subresults=false -Jsummariser.interval=10 -Jwebsocket.thread.stop.policy=wsClose \
564	    -l "$OUT/results.jtl" -j "$OUT/jmeter.log"
565	) > "$OUT/jmeter.out" 2>&1 &
566	JM_PID=$!
567	shown=0
568	show_progress() {
569	  local n
570	  n=$(grep -c -E "summary =|ERROR|Exception" "$OUT/jmeter.out" 2> /dev/null)
571	  if [ "${n:-0}" -gt "$shown" ]; then
572	    grep -E "summary =|ERROR|Exception" "$OUT/jmeter.out" | sed -n "$((shown + 1)),${n}p"
573	    shown=$n
574	  fi
575	}
576	while kill -0 "$JM_PID" 2> /dev/null; do sleep 2; show_progress; done
577	wait "$JM_PID"; rc=$?
578	JM_PID=""
579	show_progress
580	END=false; grep -q '^\.\.\. end of run' "$OUT/jmeter.out" && END=true
581	echo "{\"exit\": $rc, \"end_of_run\": $END, \"planned_s\": $((SEND_S + READ_S))}" > "$OUT/jmeter_status.json"
582	[ "$rc" = 0 ] && [ "$END" = true ] || say "WARNING: JMeter did not finish normally (exit $rc, end of run: $END): the run is incomplete"
583	[ -s "$OUT/results.jtl" ] || die "JMeter wrote no results (exit $rc): see $OUT/jmeter.out and $OUT/jmeter.log"
584	sleep 2
585	stop_sampler
586	
587	# ---- the job rows of this run (created between JMeter's start and now)
588	STAGE="job rows"
589	JM_START=$(grep -o 'Running test ([0-9]*' "$OUT/jmeter.log" | grep -o '[0-9]*$' | head -1)
590	NOW_MS=$(python3 -c 'import time; print(int(time.time() * 1000))')
591	if [ "$DB_OK" = yes ] && [ -n "$JM_START" ]; then
592	  psql_run "COPY (SELECT job_id, kind, status, degraded, fallback_reason, error, llm_calls, retries, tokens_in, tokens_out, cost_usd, created_ms, started_ms, finished_ms FROM concierge_job WHERE created_ms BETWEEN $((JM_START - 5000)) AND $((NOW_MS + 5000))) TO STDOUT WITH CSV HEADER" \
593	    > "$OUT/jobs.csv" 2> "$OUT/jobs.err" || { say "WARNING: could not read the job rows (jobs.err)"; rm -f "$OUT/jobs.csv"; }
594	  JOBS_READ_MS=$NOW_MS   # jobs still queued or running at this moment make the cost provisional
595	  [ -s "$OUT/jobs.err" ] || rm -f "$OUT/jobs.err"
596	fi
597	
598	# ---- what was run, on what version
599	STAGE="summary"
600	TOOLS_COMMIT=$(git -C "$HERE" rev-parse HEAD 2> /dev/null || echo unknown)
601	TOOLS_DIRTY=$([ -n "$(git -C "$HERE" status --porcelain -- . 2> /dev/null)" ] && echo True || echo False)
602	LOCAL_APP=$(git -C "$HERE" rev-parse --short=12 HEAD 2> /dev/null || echo unknown)
603	[ -n "$(git -C "$JDIR/../.." status --porcelain -- ski-server 2> /dev/null)" ] && LOCAL_APP="$LOCAL_APP with uncommitted changes in ski-server"
604	LABEL="$LABEL" CONDITION="$CONDITION" MODEL="$MODEL" RATE="$RATE" SEND_S="$SEND_S" WARMUP="$WARMUP" RAMPUP="$RAMPUP" \
605	CONNECTIONS="$CONNECTIONS" READ_MS="$READ_MS" JM_START="${JM_START:-0}" JOBS_READ_MS="${JOBS_READ_MS:-0}" STARTED="$STARTED" TOOLS_COMMIT="$TOOLS_COMMIT" \
606	TOOLS_DIRTY="$TOOLS_DIRTY" LOCAL_APP="$LOCAL_APP" QUESTIONS="$QUESTIONS" TARGET_HOST="$TARGET_HOST" TARGET_PORT="$TARGET_PORT" \
607	TARGET_CONTEXT="$TARGET_CONTEXT" TARGET_LABEL="${TARGET_LABEL:-unnamed}" APP_COMMIT="${APP_COMMIT:-}" AGENT_COMMIT="${AGENT_COMMIT:-}" \
608	LAPTOP_LABEL="${LAPTOP_LABEL:-unnamed}" CHECK_VIA="$CHECK_VIA" python3 - "$OUT" << 'EOF'
609	import hashlib, json, os, platform, re, sys
610	out, e = sys.argv[1], os.environ
611	params = {"label": e["LABEL"], "condition": e["CONDITION"], "model_settings": e["MODEL"] or None, "rate": float(e["RATE"]),
612	          "send_s": int(e["SEND_S"]), "warmup_s": int(e["WARMUP"]), "rampup_s": int(e["RAMPUP"]),
613	          "connections": int(e["CONNECTIONS"]), "read_timeout_ms": int(e["READ_MS"]), "jmeter_start_ms": int(e["JM_START"]) or None,
614	          "jobs_read_ms": int(e["JOBS_READ_MS"]) or None}
615	json.dump(params, open(os.path.join(out, "params.json"), "w"), indent=2)
616	log = open(os.path.join(out, "jmeter.log"), errors="replace").read()
617	jm = re.search(r"Version (\d[\w.\-]*)", log); jv = re.search(r"java\.version=(\S+)", log)
618	local = e["TARGET_HOST"] in ("localhost", "127.0.0.1")
619	run = {"label": e["LABEL"], "started_utc": e["STARTED"],
620	       "condition": e["CONDITION"], "model_settings": e["MODEL"] or "not stated (use --model)",
621	       "target": {"label": e.get("TARGET_LABEL", "unnamed"), "host": e["TARGET_HOST"] if local else "(not recorded)",
622	                  "port": int(e["TARGET_PORT"]), "context": e["TARGET_CONTEXT"]},
623	       "app_commit": e.get("APP_COMMIT") or ("local checkout " + e["LOCAL_APP"] if local else "NOT RECORDED: set APP_COMMIT"),
624	       "agent_commit": e.get("AGENT_COMMIT") or "NOT RECORDED: set AGENT_COMMIT",
625	       "tools_commit": e["TOOLS_COMMIT"], "tools_uncommitted_changes": e["TOOLS_DIRTY"] == "True",
626	       "workload": {k: params[k] for k in ("rate", "send_s", "warmup_s", "rampup_s", "connections", "read_timeout_ms")},
627	       "questions": {"file": os.path.basename(e["QUESTIONS"]), "sha256": hashlib.sha256(open(e["QUESTIONS"], "rb").read()).hexdigest()},
628	       "jmeter": {"version": jm.group(1) if jm else None, "java": jv.group(1) if jv else None},
629	       "load_generator": {"label": e.get("LAPTOP_LABEL", "unnamed"), "os": platform.system() + " " + platform.release(), "cpus": os.cpu_count()},
630	       "checks_via": e["CHECK_VIA"]}
631	json.dump(run, open(os.path.join(out, "run.json"), "w"), indent=2)
632	EOF
633	echo
634	TARGET_HOST="$TARGET_HOST" python3 "$HERE/summarize_concierge.py" "$OUT"
635	rc=$?
636	echo "saved: $OUT"
637	exit $rc
638	diff --git a/ski-client/jmeter/README.md b/ski-client/jmeter/README.md
639	index 2b6586b..e48185c 100644
640	--- a/ski-client/jmeter/README.md
641	+++ b/ski-client/jmeter/README.md
642	@@ -1,11 +1,10 @@
643	 # JMeter tests
644	 
645	-One mixed workload against the existing APIs, with data checks, runnable the same way on a laptop stack and on EC2:
646	+The default workload compares the Assignment 3 baseline with Assignment 4 using the endpoints both deployments support.
647	 
648	 | share | request | must answer |
649	 |---|---|---|
650	-| 50% | `GET /skiers/{id}/stats` | 200, and `totalRuns`, `totalVertical`, `favoriteLift`, `favoriteLiftRuns` and the number of resort-days exactly as the starting data implies |
651	-| 20% | `GET /resorts/{r}/leaderboard?day=222&top=10` | 200, and exactly the expected top 10 (skier, vertical, runs, in the server's order) |
652	+| 70% | `GET /skiers/{id}/stats` | 200, and `totalRuns`, `totalVertical`, `favoriteLift`, `favoriteLiftRuns` and the number of resort-days exactly as the starting data implies |
653	 | 30% | `POST /skiers/{r}/seasons/2026/days/223/skiers/{id}` | 201 |
654	 
655	 The reads only ask about skiers 1..N on day 222 (the starting data); the swipes only go to skiers 50,001..100,000 on day
656	@@ -13,6 +12,21 @@ The reads only ask about skiers 1..N on day 222 (the starting data); the swipes
657	 After each run the script waits until the consumer is idle and checks that PostgreSQL holds **every** swipe that got a
658	 201, warm-up included.
659	 
660	+**Already loaded the 500,000 starting swipes?** Keep your existing `bench.env` and run the following from
661	+`ski-client/jmeter` on your laptop against the baseline, then the optimized deployment:
662	+
663	+```bash
664	+bash run_mixed.sh common_smoke -Jthreads=10 -Jrate=20 -Jduration=30 -Jwarmup=10
665	+```
666	+
667	+Both `run_mixed.sh` and `run_steps.sh` select the 70/30 mix automatically, including with older generated
668	+files. They reuse the original seed and preload, and check the starting totals in PostgreSQL. Check for
669	+`PASS` in `checks.md` and the same request-file SHA-256 in both versions' `run.json`.
670	+
671	+For an A4-only run that includes the Agent's HTTP leaderboard, add `--use-profile-mix` to either command.
672	+It uses the generated profile's `requests.csv` directly (the generator's original mix is 50% stats, 20%
673	+leaderboard and 30% swipes). Use separate run labels for this workload.
674	+
675	 | file | what it is |
676	 |---|---|
677	 | `make_test_data.py` | makes `data/<profile>/` (fixed seed): `preload.csv` (the starting data), `requests.csv` (the mixed requests with their expected answers), `manifest.json` |
678	@@ -78,20 +92,21 @@ bash run_steps.sh steps --rates "100 200 400 800" -Jthreads=400 -Jduration=120 -
679	 Each step is a full checked run (the consumer drains between steps); `steps.md` lists target and achieved rate, errors,
680	 p50/p95/p99 (and p95 per request type) for every step, and the capacity: the highest step that kept up (achieved at least
681	 95% of the target, errors at most 1%, p99 at most `STEP_MAX_P99_MS`) with all checks passed. It stops after the first
682	-step that did not keep up.
683	+step that did not keep up. A completed step can find the capacity limit and exit normally. If a step fails its
684	+checks, cannot start, or is interrupted, the runner writes the available summary and returns a nonzero exit status.
685	 
686	 ## Formal runs on EC2: baseline version against final version
687	 
688	 Before the runs:
689	-1. Raise the read rate limits on **every** server, the same for both versions (all JMeter traffic comes from one laptop
690	+1. Raise the stats read rate limit on **every** server, the same for both versions (all JMeter traffic comes from one laptop
691	    address, and the default is 50 requests/s per address per server): in `setenv.sh` add
692	-   `export STATS_RATE_PER_SEC=100000 STATS_RATE_BURST=100000 RESORT_RATE_PER_SEC=100000 RESORT_RATE_BURST=100000`,
693	+   `export STATS_RATE_PER_SEC=100000 STATS_RATE_BURST=100000`,
694	    then restart Tomcat. A run with any 429 fails its checks.
695	 2. In `bench.env`: the EC2 block (load balancer name, `PROFILE=aws`, `CHECK_VIA=ssh`, the SSH key and the database and
696	    consumer nodes), `APP_COMMIT` = the git commit deployed (the script refuses to run without it), and for 1,000 users
697	    `JMETER_HEAP="-Xms2g -Xmx2g"`.
698	-3. Once per deployment: `bash run_mixed.sh load --reset -Jthreads=20 -Jrate=50 -Jduration=30 -Jwarmup=10` (empties the
699	-   database and loads the 500,000 starting swipes).
700	+3. For a test database that still needs its initial data, `bash run_mixed.sh load --reset -Jthreads=20 -Jrate=50 -Jduration=30 -Jwarmup=10`
701	+   empties the swipe tables and loads the 500,000 starting swipes. For an already-loaded database use the smoke command above.
702	 
703	 The same commands for both versions, from the same laptop and network:
704	 
705	diff --git a/ski-client/jmeter/bench.env.example b/ski-client/jmeter/bench.env.example
706	index d3af7b8..c022e0f 100644
707	--- a/ski-client/jmeter/bench.env.example
708	+++ b/ski-client/jmeter/bench.env.example
709	@@ -6,7 +6,7 @@ TARGET_HOST=localhost
710	 TARGET_PORT=8080
711	 TARGET_CONTEXT=/ski-servlet
712	 TARGET_LABEL=local            # written into run.json; for EC2 use a name, the load balancer's address is not recorded
713	-PROFILE=local                 # test data: data/<profile>/ from  python3 make_test_data.py --profile local
714	+PROFILE=local                 # dataset size and preload; the comparison runs 70% stats and 30% swipes
715	 CHECK_VIA=local               # how the checks reach PostgreSQL and the consumer: local, or ssh (EC2)
716	 LOCAL_PSQL="psql -h localhost -p 55432 -U ski -d ski"
717	 LOCAL_CONSUMER=http://localhost:8081
718	diff --git a/ski-client/jmeter/concierge/README.md b/ski-client/jmeter/concierge/README.md
719	index 95a5f7a..931d49e 100644
720	--- a/ski-client/jmeter/concierge/README.md
721	+++ b/ski-client/jmeter/concierge/README.md
722	@@ -19,7 +19,7 @@ model condition (healthy, slow, rate-limited) with the same settings, and compar
723	 |---|---|
724	 | `make_questions.py` | the questions (fixed seed): about 80% `ask` (half of them about a friend), 20% `recap`, for the skiers of the test data on day 222 |
725	 | `concierge.jmx` | the JMeter test: one WebSocket connection per user, one open question each, a fixed question rate |
726	-| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id |
727	+| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id. A normal or degraded answer requires code 200 and nonblank text in `answer`. |
728	 | `sample_status.py` | the queue depth of `concierge.jobs` every second (the server's `GET /concierge/status`), and the agent's health if given |
729	 | `run_concierge.sh` | one run: JMeter, queue depth, the job rows from PostgreSQL, summary and checks, all in one folder |
730	 | `summarize_concierge.py` | the summary and the checks (called by the script) |
731	diff --git a/ski-client/jmeter/concierge/concierge_reply.groovy b/ski-client/jmeter/concierge/concierge_reply.groovy
732	index 0d8b39f..53e00d0 100644
733	--- a/ski-client/jmeter/concierge/concierge_reply.groovy
734	+++ b/ski-client/jmeter/concierge/concierge_reply.groovy
735	@@ -48,6 +48,10 @@ String code = m.code?.toString()
736	 vars.put('c_jobid', m.jobId?.toString() ?: '')
737	 switch (event) {
738	     case 'answer':
739	+        if (code != '200' || !(m.answer instanceof String) || m.answer.trim().isEmpty()) {
740	+            outcome('unexpected', code, false, 'INVALID ANSWER: expected code 200 and nonblank answer text')
741	+            break
742	+        }
743	         boolean degraded = m.degraded == true
744	         vars.put('c_degraded', degraded.toString())
745	         outcome('answer', code, true, degraded ? 'answer, degraded: ' + (m.fallbackReason ?: '') : 'answer')
746	diff --git a/ski-client/jmeter/concierge/test_reply.groovy b/ski-client/jmeter/concierge/test_reply.groovy
747	new file mode 100644
748	index 0000000..9deb2fd
749	--- /dev/null
750	+++ b/ski-client/jmeter/concierge/test_reply.groovy
751	@@ -0,0 +1,24 @@
752	+// From this directory: java -cp "$JMETER_HOME/lib/*:$JMETER_HOME/lib/ext/*" groovy.ui.GroovyMain test_reply.groovy "$JMETER_HOME"
753	+import groovy.json.JsonOutput
754	+import org.apache.jmeter.samplers.SampleResult
755	+import org.apache.jmeter.threads.JMeterVariables
756	+import org.apache.jmeter.util.JMeterUtils
757	+
758	+JMeterUtils.setJMeterHome(args[0])
759	+JMeterUtils.loadJMeterProperties(args[0] + '/bin/jmeter.properties')
760	+def shell = new GroovyShell()
761	+def processor = shell.parse(new File('concierge_reply.groovy'))
762	+def check = { Map fields, boolean valid ->
763	+    def variables = new JMeterVariables()
764	+    variables.put('rid', 'question-1')
765	+    def sample = new SampleResult()
766	+    sample.setResponseData(JsonOutput.toJson([requestId: 'question-1', event: 'answer', code: 200] + fields), 'UTF-8')
767	+    processor.binding = new Binding([vars: variables, prev: sample, props: new Properties()])
768	+    processor.run()
769	+    assert sample.successful == valid : fields
770	+    assert variables.get('c_event') == (valid ? 'answer' : 'unexpected') : fields
771	+}
772	+check([answer: '20 runs'], true)
773	+check([answer: '20 runs (cached)', degraded: true], true)
774	+[[:], [answer: null], [answer: '  '], [answer: 123], [answer: '20 runs', code: 502]].each { check(it, false) }
775	+println 'PASS: normal and degraded text accepted; five malformed answers rejected'
776
````

</details>

<details><summary>Tool call: Bash — Read the Concierge summary script</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter && cat concierge/summarize_concierge.py
```

Result:

```text
#!/usr/bin/env python3
"""
Summary and checks of one concierge run (a folder of run_concierge.sh):

  python3 summarize_concierge.py RUN_DIR

Reads results.jtl (one sample per question: its time from sending to the final reply, and the outcome recorded by
concierge_reply.groovy), params.json, jmeter_status.json, status.csv (queue depth over time) and jobs.csv (the job rows
from PostgreSQL), and writes summary.md/.json and checks.md/.json.

Measured: the questions SENT after the warm-up and before the end of the sending time; their replies may come later.
  outcomes      answer (degraded or not), timeout (504: no answer within the server's wait), failed (502), refused (an
                error reply: 400, 429, 503), no final reply (none within the read timeout, or the connection broke)
  time          from sending the question to its final reply, in ms: p50/p95/p99 (nearest rank), mean, max
  queue depth   messages waiting in concierge.jobs, sampled every second
  job rows      server-side times (queue wait = started - created, agent work = finished - started) and the cost
                (cost per 1,000 questions = the cost of the measured questions' jobs / their number x 1,000)
Checks (is the run valid?): JMeter finished; every question got its final reply; nothing refused by the server's own
limits (400, 429); the target rate was reached (warn); the queue was empty at the start (warn); every expected job row
was found (warn) and finished (warn): otherwise the cost is PROVISIONAL (a lower bound), or unknown with no rows at all.
Exit status 0 if the checks pass, 1 if one fails, 3 if the run is incomplete.
"""
import csv
import json
import math
import os
import sys


def pct(v, p):
    return v[max(0, math.ceil(p / 100 * len(v)) - 1)] if v else None


def dist(values):
    v = sorted(values)
    return {"n": len(v), "mean": round(sum(v) / len(v), 1) if v else None, "p50": pct(v, 50), "p95": pct(v, 95),
            "p99": pct(v, 99), "max": v[-1] if v else None}


def num(x):
    try:
        v = float(x)
        return int(v) if v.is_integer() else v
    except (TypeError, ValueError):
        return None


def missing_text(jobs):
    m = jobs["missing"]
    how = []
    if m["no_job_id"]:
        how.append("%d questions without a job id in their reply" % m["no_job_id"])
    if m["not_in_job_rows"]:
        how.append(("%d job ids not among the rows read" if jobs["rows_read"] else "%d job ids, but no job rows were read") % m["not_in_job_rows"])
    return "%d of %d expected job rows missing (%s)" % (m["total"], jobs["expected"], ", ".join(how))


def unfinished_text(jobs):
    u = jobs["unfinished"]
    after = jobs.get("rows_read_after_last_reply_s")
    return "%d of %d found jobs not finished when the rows were read%s (queued %d, running %d)" % (
        u["total"], jobs["found"], ", %g s after the last reply" % after if after is not None else "", u["queued"], u["running"])


def main():
    run = sys.argv[1]
    P = json.load(open(os.path.join(run, "params.json")))
    status = json.load(open(os.path.join(run, "jmeter_status.json"))) if os.path.exists(os.path.join(run, "jmeter_status.json")) else {}
    rows, bad = [], 0
    with open(os.path.join(run, "results.jtl"), newline="") as f:
        for r in csv.DictReader(f):
            if None in r or None in r.values() or r.get("success") not in ("true", "false"):
                bad += 1
                continue
            rows.append(r)
    start = P.get("jmeter_start_ms") or (min(int(r["timeStamp"]) for r in rows) if rows else 0)
    w0, w1 = start + P["warmup_s"] * 1000, start + P["send_s"] * 1000
    questions = [r for r in rows if r["label"] in ("ask", "recap")]
    measured = [r for r in questions if w0 <= int(r["timeStamp"]) < w1]

    def outcome(r):
        e = r.get("c_event") or "no-reply"
        if e == "answer":
            return "answer, degraded" if r.get("c_degraded") == "true" else "answer"
        if e == "error":
            return "refused %s" % (r.get("c_code") or "?")
        return {"no-reply": "no final reply", "wrong-reply": "wrong reply", "unexpected": "unexpected reply"}.get(e, e)

    counts = {}
    for r in measured:
        counts[outcome(r)] = counts.get(outcome(r), 0) + 1
    n = len(measured)
    el = lambda rs: [int(r["elapsed"]) for r in rs]
    replied = [r for r in measured if outcome(r) not in ("no final reply", "wrong reply", "unexpected reply")]
    times = {
        "all final replies": dist(el(replied)),
        "answers": dist(el([r for r in measured if outcome(r).startswith("answer")])),
        "answers, not degraded": dist(el([r for r in measured if outcome(r) == "answer"])),
        "answers, degraded": dist(el([r for r in measured if outcome(r) == "answer, degraded"])),
        "timeouts": dist(el([r for r in measured if outcome(r) == "timeout"])),
    }
    by_kind = {k: {"questions": len(rs), "answers": sum(1 for r in rs if outcome(r).startswith("answer")), "time_ms": dist(el(rs))}
               for k, rs in (("ask", [r for r in measured if r["label"] == "ask"]), ("recap", [r for r in measured if r["label"] == "recap"]))}
    window_s = (w1 - w0) / 1000
    rate = round(n / window_s, 2) if window_s > 0 else None

    # queue depth over time
    qd = {"samples": 0}
    sp = os.path.join(run, "status.csv")
    if os.path.exists(sp):
        st = list(csv.DictReader(open(sp)))
        depth = [(int(s["epoch_ms"]), num(s["queue_depth"])) for s in st if num(s["queue_depth"]) is not None]
        waiting = [num(s["waiting"]) for s in st if num(s["waiting"]) is not None and w0 <= int(s["epoch_ms"]) < w1]
        inwin = [d for t, d in depth if w0 <= t < w1]
        qd = {"samples": len(depth), "at_start": depth[0][1] if depth else None,
              "measured_max": max(inwin) if inwin else None, "measured_mean": round(sum(inwin) / len(inwin), 1) if inwin else None,
              "run_max": max(d for _, d in depth) if depth else None, "at_end": depth[-1][1] if depth else None,
              "server_waiting_max": max(waiting) if waiting else None}

    # job rows of the measured questions. EXPECTED: one per measured question the server accepted (a refused question
    # has no job). MISSING: an expected row that is not among the rows read, because the reply carried no job id (no
    # final reply) or the id is not in jobs.csv (or no rows were read at all). UNFINISHED: a row still queued or running.
    # Missing or unfinished rows make the cost PROVISIONAL: their cost is not in the sum yet, so it is a lower bound,
    # and the cost per 1,000 is that sum over all EXPECTED jobs (also a lower bound). No row at all: the cost is unknown.
    jp = os.path.join(run, "jobs.csv")
    rows_read = os.path.exists(jp)
    by_id = {j["job_id"]: j for j in csv.DictReader(open(jp))} if rows_read else {}
    expected = [r for r in measured if not outcome(r).startswith("refused")]
    with_id = [r for r in expected if r.get("c_jobid")]
    mine = [by_id[r["c_jobid"]] for r in with_id if r["c_jobid"] in by_id]
    missing = {"no_job_id": len(expected) - len(with_id), "not_in_job_rows": len(with_id) - len(mine)}
    missing["total"] = missing["no_job_id"] + missing["not_in_job_rows"]
    stat = {}
    for j in mine:
        stat[j["status"]] = stat.get(j["status"], 0) + 1
    unfinished = {s: stat.get(s, 0) for s in ("queued", "running")}
    unfinished["total"] = unfinished["queued"] + unfinished["running"]
    qwait = [num(j["started_ms"]) - num(j["created_ms"]) for j in mine if num(j["started_ms"]) and num(j["created_ms"])]
    work = [num(j["finished_ms"]) - num(j["started_ms"]) for j in mine if num(j["finished_ms"]) and num(j["started_ms"])]
    cost = sum(num(j["cost_usd"]) or 0 for j in mine)
    last_reply = max((int(r["timeStamp"]) + int(r["elapsed"]) for r in questions), default=None)
    read_ms = P.get("jobs_read_ms")
    jobs = {"rows_read": rows_read, "expected": len(expected), "found": len(mine), "missing": missing, "unfinished": unfinished,
            "cost_provisional": bool(missing["total"] or unfinished["total"]),
            "rows_read_after_last_reply_s": round((read_ms - last_reply) / 1000, 1) if rows_read and read_ms and last_reply else None,
            "status": stat, "degraded": sum(1 for j in mine if j["degraded"] in ("t", "true")),
            "llm_calls": sum(int(num(j["llm_calls"]) or 0) for j in mine), "retries": sum(int(num(j["retries"]) or 0) for j in mine),
            "tokens_in": sum(int(num(j["tokens_in"]) or 0) for j in mine), "tokens_out": sum(int(num(j["tokens_out"]) or 0) for j in mine),
            "cost_usd": round(cost, 6) if mine else None,
            "cost_per_1000_questions_usd": round(cost / len(expected) * 1000, 4) if mine and expected else None,
            "queue_wait_ms": dist([int(x) for x in qwait]), "agent_work_ms": dist([int(x) for x in work])}

    S = {"condition": P["condition"], "model_settings": P.get("model_settings"), "rate_target": P["rate"],
         "rate_sent": rate, "measured_s": window_s, "questions": n, "outcomes": counts, "time_to_final_reply_ms": times,
         "by_kind": by_kind, "queue_depth": qd, "jobs": jobs, "bad_rows": bad}

    # ---- checks
    incomplete = []
    if status.get("exit") != 0 or not status.get("end_of_run"):
        incomplete.append("JMeter exit %s, end of run: %s" % (status.get("exit"), status.get("end_of_run")))
    if bad:
        incomplete.append("%d damaged lines in results.jtl" % bad)
    checks = [("JMeter run complete", "FAIL" if incomplete else "PASS",
               "; ".join(incomplete) if incomplete else "exit 0, end of run, %d questions sent in all" % len(questions))]
    lost = sum(v for k, v in counts.items() if k in ("no final reply", "wrong reply", "unexpected reply"))
    checks.append(("every question got its final reply", "FAIL" if lost or n == 0 else "PASS",
                   "%d of %d measured questions without one (%s)" % (lost, n, ", ".join("%s %d" % (k, v) for k, v in counts.items()
                   if k in ("no final reply", "wrong reply", "unexpected reply")) or "none") if n else "no questions measured"))
    own = {k: v for k, v in counts.items() if k in ("refused 400", "refused 429")}
    checks.append(("nothing refused by the server's own limits", "FAIL" if own else "PASS",
                   "; ".join("%s: %d" % (k, v) for k, v in own.items()) + " (400: a bad question; 429: the server's per-client "
                   "limit CONCIERGE_RATE_PER_SEC or 5 open questions per connection)" if own else "no 400 or 429 replies"))
    if counts.get("refused 503"):
        checks.append(("load shed by the server (503)", "WARN", "%d questions refused with 503 (queue full, or the server's "
                       "waiting limit CONCIERGE_MAX_WAITING): part of the result, say so" % counts["refused 503"]))
    # the timer sends exactly rate x send_s questions, at random (Poisson) moments: a part of the run holds about
    # rate x its length, give or take a few standard deviations (sqrt of that), so compare the whole run with the plan
    planned = round(P["rate"] * P["send_s"])
    expected = P["rate"] * window_s
    low = expected - 3 * math.sqrt(expected)
    held = len(questions) >= 0.98 * planned and n >= low
    checks.append(("target rate reached", "PASS" if held else "WARN",
                   "%d of %d planned questions sent; %d in the measured %g s (expected about %.0f at %g/s, at least %.0f "
                   "with random arrival times)%s" % (len(questions), planned, n, window_s, expected, P["rate"], max(low, 0),
                   "" if held else ": too few connections for the reply times? raise CONCIERGE_CONNECTIONS")))
    checks.append(("queue empty at the start", "PASS" if qd.get("at_start") == 0 else "WARN",
                   "queue depth %s when the run started%s" % (qd.get("at_start"), "" if qd.get("at_start") == 0 else
                   ": older jobs were waiting and come before this run's")))
    m, u = jobs["missing"], jobs["unfinished"]
    checks.append(("every expected job row found", "WARN" if m["total"] else "PASS",
                   missing_text(jobs) + (": the cost is provisional" if jobs["found"] else ": the cost is unknown (provisional)")
                   if m["total"] else "%d of %d (one per measured question the server accepted)" % (jobs["found"], jobs["expected"])))
    if jobs["found"]:
        checks.append(("jobs finished when their rows were read", "WARN" if u["total"] else "PASS",
                       unfinished_text(jobs) + ": the cost is provisional" if u["total"] else "all %d found jobs done or failed" % jobs["found"]))
    verdict ="FAIL" if any(c[1] == "FAIL" for c in checks) else "PASS"

    # ---- write
    f = lambda v: "-" if v is None else v
    md = ["# Concierge run: %s" % P["label"], "",
          "Model condition: **%s**%s. Questions: %d sent in the measured %g s (%s/s, target %g/s), %d users (WebSocket connections)." % (
              P["condition"], " (%s)" % P["model_settings"] if P.get("model_settings") else "", n, window_s, f(rate), P["rate"], P["connections"]),
          "", "## Outcomes", "", "| outcome | questions | share |", "|---|---|---|"]
    for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
        md.append("| %s | %d | %.1f%% |" % (k, v, 100 * v / n))
    md += ["", "## Time from sending a question to its final reply (ms)", "",
           "| questions | n | mean | p50 | p95 | p99 | max |", "|---|---|---|---|---|---|---|"]
    for k, d in times.items():
        md.append("| %s | %d | %s | %s | %s | %s | %s |" % (k, d["n"], f(d["mean"]), f(d["p50"]), f(d["p95"]), f(d["p99"]), f(d["max"])))
    for k, d in by_kind.items():
        t = d["time_ms"]
        md.append("| %s (%d answered) | %d | %s | %s | %s | %s | %s |" % (k, d["answers"], t["n"], f(t["mean"]), f(t["p50"]), f(t["p95"]), f(t["p99"]), f(t["max"])))
    md += ["", "## Queue depth (concierge.jobs, sampled every second)", "",
           "At the start %s; during the measured window max %s, mean %s; highest in the run %s; at the end %s. Questions the "
           "server held for an answer: at most %s." % (f(qd.get("at_start")), f(qd.get("measured_max")), f(qd.get("measured_mean")),
                                                      f(qd.get("run_max")), f(qd.get("at_end")), f(qd.get("server_waiting_max")))]
    md += ["", "## Job rows (PostgreSQL)", ""]
    if jobs["found"]:
        qw, aw = jobs["queue_wait_ms"], jobs["agent_work_ms"]
        if jobs["cost_provisional"]:
            cost_text = ("cost so far $%s: **$%s per 1,000 questions, PROVISIONAL**: %s. Their cost is not in it yet, so the "
                         "final cost is at least this (the cost per 1,000 is over all %d expected jobs)" % (
                             jobs["cost_usd"], f(jobs["cost_per_1000_questions_usd"]),
                             "; ".join(t for t in (missing_text(jobs) if m["total"] else "", unfinished_text(jobs) if u["total"] else "") if t),
                             jobs["expected"]))
        else:
            cost_text = "cost $%s: **$%s per 1,000 questions** (all %d expected jobs found and finished)" % (
                jobs["cost_usd"], f(jobs["cost_per_1000_questions_usd"]), jobs["expected"])
        md += ["%d of %d expected job rows found: %s; %d degraded. Model calls %d (retries %d), tokens %d in / %d out, %s." % (
                   jobs["found"], jobs["expected"], ", ".join("%s %d" % kv for kv in sorted(jobs["status"].items())), jobs["degraded"],
                   jobs["llm_calls"], jobs["retries"], jobs["tokens_in"], jobs["tokens_out"], cost_text), "",
               "| server side (ms) | n | mean | p50 | p95 | p99 | max |", "|---|---|---|---|---|---|---|",
               "| queue wait (picked up - created) | %d | %s | %s | %s | %s | %s |" % (qw["n"], f(qw["mean"]), f(qw["p50"]), f(qw["p95"]), f(qw["p99"]), f(qw["max"])),
               "| agent work (finished - picked up) | %d | %s | %s | %s | %s | %s |" % (aw["n"], f(aw["mean"]), f(aw["p50"]), f(aw["p95"]), f(aw["p99"]), f(aw["max"]))]
        if jobs["status"].get("queued") == jobs["found"]:
            md += ["", "No job was picked up (all still `queued`): no agent was taking jobs from concierge.jobs."]
    elif jobs["expected"]:
        md.append("No job rows: %s. **Cost unknown, PROVISIONAL**: %s." % (
            "they could not be read (the database was not reachable)" if not jobs["rows_read"] else "none matched the questions' job ids",
            missing_text(jobs)))
    else:
        md.append("No job rows expected (no measured question was accepted).")
    open(os.path.join(run, "summary.md"), "w").write("\n".join(md) + "\n")
    json.dump(S, open(os.path.join(run, "summary.json"), "w"), indent=2)
    cm = ["# Checks: %s%s" % (verdict, " (INCOMPLETE)" if incomplete else ""), "", "| check | result | detail |", "|---|---|---|"]
    cm += ["| %s | %s | %s |" % c for c in checks]
    open(os.path.join(run, "checks.md"), "w").write("\n".join(cm) + "\n")
    json.dump({"verdict": verdict, "incomplete": bool(incomplete), "checks": [{"name": a, "result": b, "detail": c} for a, b, c in checks]},
              open(os.path.join(run, "checks.json"), "w"), indent=2)
    print("\n".join(md) + "\n\n" + "\n".join(cm))
    return 3 if incomplete else (1 if verdict == "FAIL" else 0)


if __name__ == "__main__":
    sys.exit(main())
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the Concierge tests, comparison and status sampler</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter && cat concierge/test_summarize_concierge.py concierge/test_reply.groovy concierge/compare_concierge.py concierge/sample_status.py
```

Result:

```text
#!/usr/bin/env python3
"""
Regression test of the job-row accounting in summarize_concierge.py and compare_concierge.py (a few seconds; no JMeter,
server or database needed):

  python3 test_summarize_concierge.py

Builds small run folders by hand (results.jtl, job rows, settings) and checks the summary: the cost is final only when
every expected job row (one per measured question the server accepted) was found and finished. Missing rows (no job id
in the reply, a job id not among the rows read, or no rows read at all) and unfinished jobs make it PROVISIONAL, with
the counts; with no rows at all the cost is unknown. Exit status 0 if every case passes.
"""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
START = 1_800_000_000_000          # the run's JMeter start (ms); warm-up 10 s, sending 40 s
COST = 0.0004                      # each finished job's cost


def make_run(root, name, questions, jobs):
    """questions: (event, code, jobid) per measured question; jobs: (jobid, status) per row, or None for no jobs.csv"""
    d = os.path.join(root, name)
    os.makedirs(d)
    json.dump({"label": name, "condition": "test", "model_settings": None, "rate": 1.0, "send_s": 40, "warmup_s": 10,
               "rampup_s": 2, "connections": 30, "read_timeout_ms": 20000, "jmeter_start_ms": START,
               "jobs_read_ms": START + 60_000}, open(os.path.join(d, "params.json"), "w"))
    json.dump({"exit": 0, "end_of_run": True, "planned_s": 60}, open(os.path.join(d, "jmeter_status.json"), "w"))
    with open(os.path.join(d, "results.jtl"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["timeStamp", "elapsed", "label", "responseCode", "success", "c_event", "c_code", "c_degraded", "c_jobid"])
        for i, (event, code, jobid) in enumerate(questions):
            w.writerow([START + 15_000 + i * 500, 1500, "ask", code or event, "true" if event == "answer" else "false",
                        event, code, "false" if event == "answer" else "", jobid or ""])
    if jobs is not None:
        with open(os.path.join(d, "jobs.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["job_id", "kind", "status", "degraded", "fallback_reason", "error", "llm_calls", "retries", "tokens_in",
                        "tokens_out", "cost_usd", "created_ms", "started_ms", "finished_ms"])
            for jobid, status in jobs:
                done = status in ("done", "failed")
                w.writerow([jobid, "ask", status, "f", "", "", 1 if done else 0, 0, 400 if done else 0, 80 if done else 0,
                            COST if done else 0, START + 15_000, START + 15_100 if status != "queued" else "",
                            START + 16_400 if done else ""])
    return d


def summarize(d):
    subprocess.run([sys.executable, os.path.join(HERE, "summarize_concierge.py"), d], capture_output=True, text=True)
    p = os.path.join(d, "summary.json")
    s = json.load(open(p)) if os.path.exists(p) else {}
    return s, open(os.path.join(d, "summary.md")).read() if os.path.exists(os.path.join(d, "summary.md")) else ""


def main():
    root = tempfile.mkdtemp(prefix="concierge_summary_test_")
    answered = [("answer", "200", "job-%d" % i) for i in range(4)]
    cases = [
        # name, measured questions, job rows, expected (provisional, missing, unfinished, cost per 1,000 or None)
        ("complete", answered, [("job-%d" % i, "done") for i in range(4)], (False, 0, 0, 0.4)),
        ("one_row_missing", answered, [("job-%d" % i, "done") for i in range(3)], (True, 1, 0, 0.3)),
        ("no_job_rows_read", answered, None, (True, 4, 0, None)),
        ("one_job_running", answered, [("job-0", "done"), ("job-1", "done"), ("job-2", "done"), ("job-3", "running")], (True, 0, 1, 0.3)),
        ("no_final_reply", answered[:3] + [("no-reply", "", None)], [("job-%d" % i, "done") for i in range(3)], (True, 1, 0, 0.3)),
        ("refused_is_not_expected", answered[:3] + [("error", "503", None)], [("job-%d" % i, "done") for i in range(3)], (False, 0, 0, 0.4)),
    ]
    passed = 0
    dirs = {}
    for name, questions, jobs, (want_prov, want_missing, want_unfinished, want_cost) in cases:
        d = make_run(root, name, questions, jobs)
        dirs[name] = d
        s, md = summarize(d)
        j = s.get("jobs", {})
        got = (j.get("cost_provisional"), (j.get("missing") or {}).get("total"), (j.get("unfinished") or {}).get("total", 0),
               j.get("cost_per_1000_questions_usd"))
        want = (want_prov, want_missing, want_unfinished, want_cost)
        text_ok = ("PROVISIONAL" in md) == want_prov and (not want_missing or ("%d of" % want_missing) in md and "missing" in md)
        if got == want and text_ok:
            passed += 1
            print("PASS  %s" % name)
        else:
            print("FAIL  %s: got provisional/missing/unfinished/cost %s, want %s%s" % (name, got, want, "" if text_ok else "; summary.md text wrong"))
    # the comparison marks the provisional cost and shows the missing rows
    out = subprocess.run([sys.executable, os.path.join(HERE, "compare_concierge.py"), dirs["complete"], dirs["one_row_missing"]],
                         capture_output=True, text=True).stdout
    cost_line = next((l for l in out.splitlines() if l.startswith("| cost per 1,000 questions")), "")
    missing_line = next((l for l in out.splitlines() if l.startswith("| job rows missing")), "")
    ok = "PROVISIONAL" in cost_line and "1 missing" in cost_line and cost_line.count("PROVISIONAL") == 1 and "| 0 | 1 |" in missing_line
    passed += ok
    print("%s  comparison marks it" % ("PASS" if ok else "FAIL"))
    total = len(cases) + 1
    print("%d of %d cases passed (test folders in %s)" % (passed, total, root))
    if passed == total:
        subprocess.run(["rm", "-rf", root])
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
// From this directory: java -cp "$JMETER_HOME/lib/*:$JMETER_HOME/lib/ext/*" groovy.ui.GroovyMain test_reply.groovy "$JMETER_HOME"
import groovy.json.JsonOutput
import org.apache.jmeter.samplers.SampleResult
import org.apache.jmeter.threads.JMeterVariables
import org.apache.jmeter.util.JMeterUtils

JMeterUtils.setJMeterHome(args[0])
JMeterUtils.loadJMeterProperties(args[0] + '/bin/jmeter.properties')
def shell = new GroovyShell()
def processor = shell.parse(new File('concierge_reply.groovy'))
def check = { Map fields, boolean valid ->
    def variables = new JMeterVariables()
    variables.put('rid', 'question-1')
    def sample = new SampleResult()
    sample.setResponseData(JsonOutput.toJson([requestId: 'question-1', event: 'answer', code: 200] + fields), 'UTF-8')
    processor.binding = new Binding([vars: variables, prev: sample, props: new Properties()])
    processor.run()
    assert sample.successful == valid : fields
    assert variables.get('c_event') == (valid ? 'answer' : 'unexpected') : fields
}
check([answer: '20 runs'], true)
check([answer: '20 runs (cached)', degraded: true], true)
[[:], [answer: null], [answer: '  '], [answer: 123], [answer: '20 runs', code: 502]].each { check(it, false) }
println 'PASS: normal and degraded text accepted; five malformed answers rejected'
#!/usr/bin/env python3
"""
Side-by-side comparison of concierge runs (folders of run_concierge.sh), one column per run, e.g. the healthy, slow and
rate-limited model conditions:

  python3 compare_concierge.py ../results/concierge_healthy_1_* ../results/concierge_slow_1_* ../results/concierge_limited_1_* \
      --out-md comparison.md --out-json comparison.json

Rows: the outcomes; the time from sending a question to its final reply (all replies, and answers only); the queue
depth; the server-side queue wait and agent work; model calls, retries and cost per 1,000 questions. A cost is marked
PROVISIONAL when expected job rows were missing or some jobs were still queued or running when the run read its job rows
(the final cost is at least that), and unknown when no job row was read.
The runs should differ only in the model condition: a warning lists any other setting that differs (rate, length,
connections, read timeout, the questions file, the app or agent version, the target).
--example puts a banner on top: the runs were made from sample data, not measured on the agent and the mock model.
"""
import argparse
import json
import os
import sys


def load(run):
    def j(name):
        p = os.path.join(run, name)
        return json.load(open(p)) if os.path.exists(p) else {}
    return {"dir": run, "params": j("params.json"), "summary": j("summary.json"), "checks": j("checks.json"), "run": j("run.json")}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--title", default="Concierge: model conditions side by side")
    ap.add_argument("--example", action="store_true", help="label the comparison as an example made from sample data")
    ap.add_argument("--out-md")
    ap.add_argument("--out-json")
    a = ap.parse_args()
    runs = [load(r.rstrip("/")) for r in a.runs]
    for r in runs:
        if not r["summary"] or not r["params"]:
            sys.exit("%s: no summary.json/params.json (not a finished run_concierge.sh folder)" % r["dir"])

    # ---- are the runs comparable?
    same = {"rate (questions/s)": lambda r: r["params"].get("rate"), "sending time (s)": lambda r: r["params"].get("send_s"),
            "warm-up (s)": lambda r: r["params"].get("warmup_s"), "connections": lambda r: r["params"].get("connections"),
            "read timeout (ms)": lambda r: r["params"].get("read_timeout_ms"),
            "questions file": lambda r: (r["run"].get("questions") or {}).get("sha256"),
            "app version": lambda r: r["run"].get("app_commit"), "agent version": lambda r: r["run"].get("agent_commit"),
            "target": lambda r: (r["run"].get("target") or {}).get("label")}
    differ = [k for k, get in same.items() if len({json.dumps(get(r)) for r in runs}) > 1]

    def pct(part, whole):
        return "%.1f%%" % (100.0 * part / whole) if whole else "-"

    def ms(d, *keys):
        return " / ".join("-" if not d or d.get(k) is None else "{:,}".format(int(d[k])) for k in keys)

    rows = []

    def row(name, get):
        rows.append([name] + [get(r) for r in runs])

    S = lambda r: r["summary"]
    oc = lambda r, *names: sum(v for k, v in S(r)["outcomes"].items() if k in names or any(k.startswith(n + " ") for n in names))
    row("model condition", lambda r: "**%s**" % S(r)["condition"])
    row("model settings", lambda r: S(r).get("model_settings") or "-")
    row("questions measured (sent/s, target)", lambda r: "%d (%s/s, %g)" % (S(r)["questions"], S(r)["rate_sent"], S(r)["rate_target"]))
    row("answered", lambda r: pct(oc(r, "answer", "answer, degraded"), S(r)["questions"]))
    row("of all: degraded answers", lambda r: pct(oc(r, "answer, degraded"), S(r)["questions"]))
    row("of all: timeouts (504)", lambda r: pct(oc(r, "timeout"), S(r)["questions"]))
    row("of all: failed (502)", lambda r: pct(oc(r, "failed"), S(r)["questions"]))
    row("of all: refused (400/429/503)", lambda r: pct(oc(r, "refused"), S(r)["questions"]))
    row("of all: no final reply", lambda r: pct(oc(r, "no final reply", "wrong reply", "unexpected reply"), S(r)["questions"]))
    row("time to final reply, all (ms) p50 / p95 / p99", lambda r: ms(S(r)["time_to_final_reply_ms"]["all final replies"], "p50", "p95", "p99"))
    row("time to final reply, answers (ms) p50 / p95 / p99", lambda r: ms(S(r)["time_to_final_reply_ms"]["answers"], "p50", "p95", "p99"))
    row("time to final reply, max (ms)", lambda r: ms(S(r)["time_to_final_reply_ms"]["all final replies"], "max"))
    row("queue depth, measured window: max / mean", lambda r: "%s / %s" % (S(r)["queue_depth"].get("measured_max", "-"), S(r)["queue_depth"].get("measured_mean", "-")))
    row("queue depth at the end", lambda r: str(S(r)["queue_depth"].get("at_end", "-")))
    J = lambda r: S(r)["jobs"]
    row("queue wait (ms) p50 / p95", lambda r: ms(J(r).get("queue_wait_ms"), "p50", "p95") if J(r).get("found") else "-")
    row("agent work (ms) p50 / p95", lambda r: ms(J(r).get("agent_work_ms"), "p50", "p95") if J(r).get("found") else "-")
    row("job rows: degraded (incl. answers that came after the user's timeout)",
        lambda r: pct(J(r)["degraded"], J(r)["found"]) if J(r).get("found") else "-")
    row("model calls per question (retries)", lambda r: "%.2f (%.2f)" % (J(r)["llm_calls"] / J(r)["found"], J(r)["retries"] / J(r)["found"]) if J(r).get("found") else "-")

    def cost(r):
        j = J(r)
        missing = (j.get("missing") or {}).get("total", 0)
        unfinished = (j.get("unfinished") or {}).get("total", 0)
        if j.get("cost_per_1000_questions_usd") is None:
            return "unknown (%d expected job rows missing)" % missing if missing else "-"
        c = "$%.4f" % j["cost_per_1000_questions_usd"]
        if not (missing or unfinished or j.get("cost_provisional")):
            return c
        why = ", ".join(t for t in ("%d missing" % missing if missing else "", "%d unfinished" % unfinished if unfinished else "") if t)
        return "%s **PROVISIONAL** (at least; %s)" % (c, why or "see the run's summary")
    row("cost per 1,000 questions", cost)
    row("job rows expected / found", lambda r: "%s / %s" % (J(r).get("expected", "-"), J(r).get("found", "-")))
    row("job rows missing", lambda r: str((J(r).get("missing") or {}).get("total", "-")))
    row("jobs unfinished when read (queued / running)",
        lambda r: "%d / %d" % (J(r)["unfinished"]["queued"], J(r)["unfinished"]["running"]) if J(r).get("unfinished") else "-")
    row("checks (warnings)", lambda r: "%s (%d)" % (r["checks"].get("verdict", "?"),
                                                  sum(1 for c in r["checks"].get("checks", []) if c["result"] == "WARN")))

    md = ["# %s" % a.title, ""]
    if a.example:
        md += ["> **EXAMPLE, made from local SAMPLE DATA.** The test ran for real (JMeter, the WebSocket, the server, the queue and",
               "> the job rows), but the job results came from `example/sample_jobs.py`, which finishes jobs after made-up delays",
               "> that imitate the three conditions. No agent and no model ran: the numbers show the layout of the comparison, not",
               "> the concierge's performance.", ""]
    if differ:
        md += ["**Not directly comparable:** the runs differ in %s, not only in the model condition." % ", ".join(differ), ""]
    else:
        md += ["Same settings in every run (rate, length, connections, read timeout, questions, versions, target); only the "
               "model condition differs: %g questions/s for %g s, the first %g s not measured." % (
                   runs[0]["params"]["rate"], runs[0]["params"]["send_s"], runs[0]["params"]["warmup_s"]), ""]
    md += ["| | " + " | ".join(os.path.basename(r["dir"]) for r in runs) + " |", "|---" * (len(runs) + 1) + "|"]
    md += ["| %s |" % " | ".join(x) for x in rows]
    md += ["", "Shares are of the questions sent in the measured window; times run from sending a question to its final reply "
           "(nearest-rank percentiles). Queue wait = picked up - created, agent work = finished - picked up (job rows). A "
           "PROVISIONAL cost leaves out jobs whose rows were missing (no job id in the reply, or not among the rows read) or "
           "still queued or running when the run read its rows: the final cost is at least that."]
    text = "\n".join(md) + "\n"
    if a.out_md:
        open(a.out_md, "w").write(text)
    if a.out_json:
        json.dump({"title": a.title, "example": a.example, "not_comparable": differ, "runs": [r["dir"] for r in runs],
                   "rows": rows}, open(a.out_json, "w"), indent=2)
    print(text)


if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""
Samples the concierge once per interval during a run (standard library only); run_concierge.sh starts and stops it.

  python3 sample_status.py --server http://localhost:8080/ski-servlet --out status.csv
  python3 sample_status.py --server http://localhost:8080/ski-servlet --agent-health http://localhost:8090/health --out status.csv

Columns: epoch_ms; queue_depth (messages in concierge.jobs, from the server's GET /concierge/status); waiting,
completed, timed_out, poll_errors (that server's waiter: questions it holds for an answer, and its counters);
agent_health (the agent's health answer as compact JSON, with --agent-health; its fields are the agent team's).
Behind the load balancer each sample comes from one of the servers: the queue depth is the shared queue's, the waiter
columns are that one server's. An unanswered poll leaves the row's values empty. Stops on SIGTERM or Ctrl-C.
"""
import argparse
import csv
import json
import signal
import sys
import time
import urllib.request

stop = False


def on_signal(*_):
    global stop
    stop = True


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=2) as r:
            return json.loads(r.read())
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--server", required=True, help="base address, e.g. http://localhost:8080/ski-servlet")
    ap.add_argument("--agent-health")
    ap.add_argument("--out", required=True)
    ap.add_argument("--interval", type=float, default=1.0)
    a = ap.parse_args()
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["epoch_ms", "queue_depth", "waiting", "completed", "timed_out", "poll_errors", "agent_health"])
        while not stop:
            t = time.time()
            s = get(a.server.rstrip("/") + "/concierge/status") or {}
            waiter = s.get("waiter") or {}
            agent = get(a.agent_health) if a.agent_health else None
            w.writerow([int(t * 1000), s.get("queueDepth", ""), waiter.get("waiting", ""), waiter.get("completed", ""),
                        waiter.get("timedOut", ""), waiter.get("pollErrors", ""),
                        json.dumps(agent, separators=(",", ":")) if agent is not None else ""])
            f.flush()
            while not stop and time.time() - t < a.interval:
                time.sleep(0.05)
    return 0


if __name__ == "__main__":
    sys.exit(main())
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the Concierge docs, sample data script and local stack</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter && cat concierge/README.md concierge/example/README.md concierge/example/sample_jobs.py; cat bench.env.example local/local_stack.sh; grep -n -i concierge README.md; ls concierge/example/runs/*
```

Result:

*[The app saved this 35.8KB output to a file and showed Claude a 2 KB preview. The full output is reproduced here.]*

````text
# Concierge test: time from a question to its final reply

JMeter users ask the concierge questions over the WebSocket `/ski-servlet/concierge-ws` at a fixed rate. Each sample is
one question, timed from sending it to its **final** reply: the `queued` reply in between is skipped. Run it once per
model condition (healthy, slow, rate-limited) with the same settings, and compare the runs.

    question --WebSocket--> server --concierge.jobs--> agent --> mock model
    final reply <--------- server <-- job row / result -- agent          (HANDSHAKE_AGENT.md)

| final reply | meaning |
|---|---|
| `answer` (200) | an answer; `degraded: true` when it is the fallback (no model text) |
| `timeout` (504) | no answer within the server's 15 s wait (`CONCIERGE_WAIT_MS`); the job goes on |
| `failed` (502) | the agent closed the job as failed |
| `error` (400, 429, 503) | refused: a bad question, the server's per-client limit, or load shedding (queue full) |
| no final reply | nothing within the read timeout (20 s), or the connection broke: a test problem |

| file | what it is |
|---|---|
| `make_questions.py` | the questions (fixed seed): about 80% `ask` (half of them about a friend), 20% `recap`, for the skiers of the test data on day 222 |
| `concierge.jmx` | the JMeter test: one WebSocket connection per user, one open question each, a fixed question rate |
| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id. A normal or degraded answer requires code 200 and nonblank text in `answer`. |
| `sample_status.py` | the queue depth of `concierge.jobs` every second (the server's `GET /concierge/status`), and the agent's health if given |
| `run_concierge.sh` | one run: JMeter, queue depth, the job rows from PostgreSQL, summary and checks, all in one folder |
| `summarize_concierge.py` | the summary and the checks (called by the script) |
| `compare_concierge.py` | several runs side by side, one column each (the three model conditions) |
| `test_summarize_concierge.py` | regression test of the job-row accounting: missing and unfinished rows make the cost provisional (`python3 test_summarize_concierge.py`) |
| `example/` | an EXAMPLE comparison made from local sample data, and `sample_jobs.py`, which made the sample job results (not an agent) |

## Setup (once per laptop)

The JMeter setup of `../README.md`, plus the WebSocket plugin the assignment names ("WebSocket Samplers by Peter
Doornbosch"): one jar from Maven Central into JMeter's `lib/ext`, checked against its published SHA-1:

```bash
cd ~/skitrak-local/apache-jmeter-5.6.3/lib/ext
curl -fO https://repo1.maven.org/maven2/net/luminis/jmeter/jmeter-websocket-samplers/1.2.10/jmeter-websocket-samplers-1.2.10.jar
curl -fs https://repo1.maven.org/maven2/net/luminis/jmeter/jmeter-websocket-samplers/1.2.10/jmeter-websocket-samplers-1.2.10.jar.sha1; echo
shasum -a 1 jmeter-websocket-samplers-1.2.10.jar
```

The two checksums printed must be equal. The settings are the `../bench.env` of the mixed test, with the `CONCIERGE_*`
lines of `../bench.env.example` (defaults: 2 questions/s for 150 s, the first 30 s not measured). The questions file
(`../data/<profile>/concierge_questions.csv`) is written on the first run.

## A run

Start the mock model with the knobs of the condition, start the agent against it, then, from this folder
(`ski-client/jmeter/concierge`):

```bash
bash run_concierge.sh healthy_1 --condition healthy --model "mock defaults"
bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000"
bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3"
```

The test does not start or configure the model or the agent: `--condition` and `--model` only record what you started
(in `run.json` and the summary). Set `AGENT_COMMIT` in `bench.env` so the agent's version is recorded too, and
`AGENT_HEALTH_URL` to sample the agent's own counters with the queue depth. Use the same rate and length for all three
conditions. Between runs, the queue should be empty (the summary warns if it was not).

Results: `../results/concierge_<label>_<UTC time>/`

- `summary.md`: the outcomes; the time from sending to the final reply (p50/p95/p99, mean, max) for all replies,
  answers, degraded answers and timeouts, and per kind; the queue depth; from the job rows, the queue wait (picked up -
  created) and agent work (finished - picked up), the model calls, tokens and **cost per 1,000 questions**. Every
  measured question the server accepted should have one job row. The cost is marked **PROVISIONAL** (a lower bound:
  what is missing can only add to it), with the counts and a warning in the checks, when expected rows are **missing**
  (the reply carried no job id, or the id is not among the rows read), even if every row found is complete, or when
  found jobs were still `queued` or `running` when the runner read the rows (right after the last reply). With no rows
  at all the cost is unknown. The cost per 1,000 is over all expected jobs.
- `checks.md`: is the run valid? JMeter finished; every question got its final reply; nothing was refused by the
  server's own limits (400, 429); the planned questions were all sent; the queue was empty at the start; job rows were found.
- `results.jtl` (one row per question, with `c_event`, `c_code`, `c_degraded`, `c_jobid`), `status.csv` (queue depth per
  second, for the queue-depth graph), `jobs.csv` (the job rows), `run.json` (condition, settings, versions).

Compare the three conditions, one column per run (it warns when the runs differ in anything but the model condition):

```bash
python3 compare_concierge.py ../results/concierge_healthy_1_* ../results/concierge_slow_1_* ../results/concierge_limited_1_* \
    --out-md ../results/concierge_comparison.md
```

Exit status: 0 the checks passed, 1 a check failed, 2 the run could not start, 3 incomplete (interrupted, or JMeter did not
finish). A run's checks say whether its numbers are valid, not whether the concierge did well: timeouts and degraded
answers are results.

Server limits that shape a run: 50 questions/s per client (`CONCIERGE_RATE_PER_SEC`; all of a laptop's connections are
one client), 5 open questions per connection (the test keeps one), and at most 200 questions waiting per server
(`CONCIERGE_MAX_WAITING`; beyond that, 503). The number of connections defaults to rate x read timeout + 10, enough to
hold the rate even if every reply takes the whole wait.

## Checked locally (2026-12-13)

On the laptop stack (`LOCAL_PG=docker bash ../local/local_stack.sh start`), with no agent running:

| run | result |
|---|---|
| 2 questions/s for 40 s | every question queued, then `timeout` (504) after 15.0-15.2 s (p50 15,086 ms); the queue grew to 80 messages; all 54 job rows still `queued`; checks PASS |
| read timeout 5 s (shorter than the server's wait) | 15 of 15 questions without a final reply: check FAIL, exit 1; each user reconnected, so no late reply was taken for the next question |
| runner interrupted after 12 s | exit 3, checks marked INCOMPLETE, no JMeter or sampler left running |
| job rows finished by SQL 2 s after creation (a check of the test, not an agent) | answers in 2.26 s (p50), degraded and failed replies recorded as such, $0.40 per 1,000 questions from the rows' cost |
| the end of a run, with the sample jobs of `example/` | the test ends as soon as sending is over and every question has its reply (an end-of-test user stops JMeter; before, idle users waited in the rate timer for up to 35 s more), so the job rows are read 5-6 s after the last reply |
| no agent: the job rows read while all jobs were still `queued` | the summary counts them (54 of 54 unfinished) and marks the cost PROVISIONAL, with a warning in the checks |
| a copy of the healthy example run with 5 of its 140 job rows removed (the 135 left all `done`) | cost PROVISIONAL, "5 of 140 expected job rows missing", a warning in the checks; the comparison shows "PROVISIONAL (at least; 5 missing)" next to the original's final $0.3584 |
| `test_summarize_concierge.py` | 7 cases (complete; one row missing; no rows read; one job running; a question with no final reply; a refused question, which has no job) and the comparison: all pass |

Not run yet: the agent and the mock model (the three conditions).
# EXAMPLE: the three model conditions side by side, from local sample data

> **Not a measurement of the concierge.** The test ran for real on the laptop stack (JMeter, the WebSocket, the server,
> the queue, the job rows, the summary and the comparison), but no agent and no model ran: the job results came from
> `sample_jobs.py`, which takes jobs off the queue and finishes them after **made-up** delays. What this shows is the
> layout of the comparison and what each row means. Its numbers follow from the made-up rules below, not from the agent
> or the mock model.

`comparison.md` is the side-by-side table (made with `../compare_concierge.py --example`). `runs/<condition>/` holds each
run's summary, checks, settings and run record. The raw results stay on the laptop.

## How the sample job results were made (`sample_jobs.py`)

8 workers take jobs off `concierge.jobs` and write the job rows as `HANDSHAKE_AGENT.md` asks: `running`, then `done` or
`failed`. A job already older than 12 s when picked up is closed as `failed` (`sla_expired_in_queue`). Per condition:

| condition | made-up rule | imitates (the assignment's mock knobs) |
|---|---|---|
| healthy | one model call of about 1.2 s | the mock's defaults |
| slow | 40% of the calls stall; the call is given up after 10 s and the answer is the degraded "facts only" fallback | `MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000` |
| rate-limited | 30% of the call attempts get 429; retry after 0.5-1 s, at most 3 attempts, then the degraded fallback | `MOCK_LLM_RATE_LIMIT_RATE=0.3` |

Made-up prices: $0.50 per million tokens in and $1.50 per million out, counted only for calls that returned.

The runs: laptop stack with PostgreSQL 16 in Docker, 2 questions/s for 90 s, the first 20 s not measured, 50
connections. The settings and the questions file were the same in all three runs.

## Reading the table (in this sample data)

- **healthy:** every question answered, p50 1.5 s and p99 3.1 s from sending to the final reply; the queue never held more than 1 job.
- **slow:** the 10 s stalls are more than 8 workers can serve at 2 questions/s. A queue formed (up to 32 jobs; queue
  wait p50 11.2 s), 31% of the users got a timeout (504) and 19% a failure (jobs too old to start). Users saw no
  degraded answers, but the job rows have 31% degraded: those answers came after the user's 15 s timeout. Cost per
  1,000 questions is about half of healthy's, because the stalled calls and the expired jobs returned no tokens.
- **rate-limited:** every question answered, 6.4% degraded (3 refusals in a row), 0.5 retries per question, about 0.26 s
  more at p50 than healthy.

These differences come from the made-up rules, so they say nothing about how the agent will behave. With the real
agent and mock model, the same table shows that.

## A provisional cost (`runs/no-agent-provisional/`)

When expected job rows are missing (a reply without a job id, or an id not among the rows read), or found jobs are
still `queued` or `running` when a run reads its rows, the summary counts them and marks the cost **PROVISIONAL**
(their cost is not in it yet: the final cost is at least that). The three runs above had all 140 expected rows each,
all finished when the rows were read (5-6 s after the last reply). The check run with no agent shows the case: its
54 jobs were all still `queued`:

> 54 of 54 expected job rows found: queued 54; ... cost so far $0: **$0.0 per 1,000 questions, PROVISIONAL**: 54 of 54
> found jobs not finished when the rows were read (queued 54, running 0). Their cost is not in it yet, so the final cost
> is at least this.

Its settings differ from the three runs above (40 s of sending, 10 s warm-up), so it is not a column of the table.

## Making it again

On the laptop stack (`LOCAL_PG=docker bash ../../local/local_stack.sh start`), from `ski-client/jmeter/concierge`, for
each condition in turn (an empty queue first, the sample jobs in the background, then the test):

```bash
docker exec skitrak-rabbit rabbitmqctl -q purge_queue concierge.jobs
python3 example/sample_jobs.py --condition slow --seconds 300 --psql "psql -h localhost -p 55434 -U ski -d ski" --rabbit-env ~/skitrak-local/local.env &
bash run_concierge.sh example_slow --condition slow --model "EXAMPLE: sample data from example/sample_jobs.py --condition slow (no agent, no model)" -Jrate=2 -Jsend_s=90 -Jwarmup=20 -Jrampup=5
kill %1
```

Then, after the healthy, slow and rate-limited runs:

```bash
python3 compare_concierge.py ../results/concierge_example_healthy_* ../results/concierge_example_slow_* ../results/concierge_example_rate-limited_* --example --out-md ../results/concierge_example_comparison.md
```
#!/usr/bin/env python3
"""
SAMPLE DATA for the example comparison. NOT the agent: it calls no model and no tools, and its answers are placeholders.

  python3 sample_jobs.py --condition healthy --seconds 140 \
      --psql "psql -h localhost -p 55434 -U ski -d ski" --rabbit-env ~/skitrak-local/local.env

For the local stack only. Like an agent it takes job messages off concierge.jobs (WORKERS at a time, through RabbitMQ's
management API) and writes the job rows the way HANDSHAKE_AGENT.md says (running, then done or failed; a job older than
12 s when picked up is closed as failed with sla_expired_in_queue). The time it "spends" on a job and the outcome are
MADE UP, to imitate the three conditions of the assignment's mock model:
  healthy       one model call of about 1.2 s (log-normal, 0.4-4 s)
  slow          as healthy, but 40% of the calls stall (MOCK_LLM_TAIL_RATE=0.4, 15 s): the call is given up after 10 s,
                and the answer is the degraded "facts only" fallback (llm_timeout)
  rate-limited  30% of the call attempts get 429 (MOCK_LLM_RATE_LIMIT_RATE=0.3): retry after 0.5-1 s, at most 3
                attempts; after 3 refusals the degraded fallback (llm_rate_limited)
Tokens: ask 380-520 in / 60-140 out, recap 220-320 in / 80-160 out, only for calls that returned. Price (made up):
$0.50 per million tokens in, $1.50 per million out. No answer message is published (the local server reads the row).
On SIGTERM, or after --seconds, it stops taking jobs; jobs it was working on stay `running`.
"""
import argparse
import base64
import json
import math
import random
import re
import shlex
import signal
import subprocess
import threading
import time
import urllib.request

AGENT_LIMIT_MS = 12_000      # HANDSHAKE_AGENT.md: answer within 12 s; older than that when picked up -> failed
CALL_TIMEOUT_S = 10.0
PRICE_IN, PRICE_OUT = 0.50e-6, 1.50e-6
stop = threading.Event()


def now_ms():
    return int(time.time() * 1000)


class Db:
    def __init__(self, psql):
        self.cmd = shlex.split(psql) + ["-X", "-q", "-At", "-v", "ON_ERROR_STOP=1", "-c"]

    def run(self, sql):
        p = subprocess.run(self.cmd + [sql], capture_output=True, text=True)
        if p.returncode != 0:
            print("psql failed: %s" % p.stderr.strip()[:200])
            return None
        return p.stdout.strip()


class Queue:
    def __init__(self, url, user, password):
        self.url = url.rstrip("/") + "/api/queues/%2F/concierge.jobs/get"
        self.auth = "Basic " + base64.b64encode(("%s:%s" % (user, password)).encode()).decode()

    def take_one(self):
        body = json.dumps({"count": 1, "ackmode": "ack_requeue_false", "encoding": "auto"}).encode()
        req = urllib.request.Request(self.url, data=body, headers={"Authorization": self.auth, "content-type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                msgs = json.loads(r.read())
        except Exception as e:
            print("queue: %s" % e)
            return None
        return json.loads(msgs[0]["payload"]) if msgs else None


def model_call(rnd, condition):
    """One made-up model call: (seconds it takes, 'ok' | 'timeout' | '429')."""
    if condition == "rate-limited" and rnd.random() < 0.3:
        return 0.05, "429"
    if condition == "slow" and rnd.random() < 0.4:
        return CALL_TIMEOUT_S, "timeout"        # the 15 s tail, given up at the call timeout
    return min(4.0, max(0.4, rnd.lognormvariate(math.log(1.2), 0.35))), "ok"


def work(job, db, condition, seed):
    jid = str(job.get("jobId", ""))
    if not re.fullmatch(r"[0-9a-f-]{36}", jid):
        print("skipping a message without a job id")
        return
    rnd = random.Random("%s:%s:%s" % (seed, condition, jid))
    created = db.run("UPDATE concierge_job SET status='running', started_ms=%d WHERE job_id='%s' AND status='queued' "
                     "RETURNING created_ms" % (now_ms(), jid))
    if not created:
        return                                   # already finished (a second delivery) or not found
    if now_ms() - int(created) > AGENT_LIMIT_MS:
        db.run("UPDATE concierge_job SET status='failed', error='sla_expired_in_queue', llm_calls=0, retries=0, tokens_in=0, "
               "tokens_out=0, cost_usd=0, finished_ms=%d WHERE job_id='%s' AND status IN ('queued','running')" % (now_ms(), jid))
        return
    recap = job.get("kind") == "recap"
    time.sleep(rnd.uniform(0.06, 0.12))          # the two tool calls (stats, leaderboard)
    calls = retries = tin = tout = 0
    reason = None
    while True:
        calls += 1
        secs, result = model_call(rnd, condition)
        if stop.wait(secs):
            return                               # stopped while working: the row stays running
        if result == "ok":
            tin += rnd.randint(220, 320) if recap else rnd.randint(380, 520)
            tout += rnd.randint(80, 160) if recap else rnd.randint(60, 140)
            break
        if result == "timeout":
            reason = "llm_timeout"
            break
        if calls == 3:                           # 429 three times
            reason = "llm_rate_limited"
            break
        retries += 1
        if stop.wait(rnd.uniform(0.5, 1.0)):     # back off, then retry
            return
    cost = tin * PRICE_IN + tout * PRICE_OUT
    answer = "SAMPLE ANSWER (facts only, no model text)" if reason else "SAMPLE ANSWER (model text)"
    db.run("UPDATE concierge_job SET status='done', answer='%s', degraded=%s, fallback_reason=%s, error=NULL, llm_calls=%d, "
           "retries=%d, tokens_in=%d, tokens_out=%d, cost_usd=%.8f, finished_ms=%d WHERE job_id='%s' AND status IN "
           "('queued','running')" % (answer, "true" if reason else "false", "'%s'" % reason if reason else "NULL", calls,
                                     retries, tin, tout, cost, now_ms(), jid))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--condition", choices=["healthy", "slow", "rate-limited"], required=True)
    ap.add_argument("--psql", required=True, help='e.g. "psql -h localhost -p 55434 -U ski -d ski"')
    ap.add_argument("--rabbit-url", default="http://localhost:15672")
    ap.add_argument("--rabbit-user", default="ski")
    ap.add_argument("--rabbit-env", required=True, help="the file with RABBIT_PASSWORD= (local_stack.sh's local.env)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--seconds", type=float, default=600)
    ap.add_argument("--seed", type=int, default=6650)
    a = ap.parse_args()
    password = None
    with open(a.rabbit_env) as f:
        for line in f:
            if line.startswith("RABBIT_PASSWORD="):
                password = line.strip().split("=", 1)[1]
    if not password:
        raise SystemExit("no RABBIT_PASSWORD in %s" % a.rabbit_env)
    db, queue = Db(a.psql), Queue(a.rabbit_url, a.rabbit_user, password)
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    free = threading.Semaphore(a.workers)
    end = time.time() + a.seconds
    taken = 0
    print("sample jobs (%s): %d workers, for %g s" % (a.condition, a.workers, a.seconds))
    while not stop.is_set() and time.time() < end:
        if not free.acquire(timeout=0.2):
            continue
        job = queue.take_one()
        if job is None:
            free.release()
            stop.wait(0.1)
            continue
        taken += 1

        def run(job=job):
            try:
                work(job, db, a.condition, a.seed)
            finally:
                free.release()
        threading.Thread(target=run, daemon=True).start()
    stop.set()
    print("sample jobs (%s): took %d jobs; stopped" % (a.condition, taken))


if __name__ == "__main__":
    main()
# Copy to bench.env (not committed) and fill in. run_mixed.sh and run_steps.sh read it.
# Two ready-made setups: the local stack (as is), and EC2 (comment out the local block, fill in the EC2 block).

# ---------------- local stack (local/local_stack.sh) ----------------
TARGET_HOST=localhost
TARGET_PORT=8080
TARGET_CONTEXT=/ski-servlet
TARGET_LABEL=local            # written into run.json; for EC2 use a name, the load balancer's address is not recorded
PROFILE=local                 # dataset size and preload; the comparison runs 70% stats and 30% swipes
CHECK_VIA=local               # how the checks reach PostgreSQL and the consumer: local, or ssh (EC2)
LOCAL_PSQL="psql -h localhost -p 55432 -U ski -d ski"
LOCAL_CONSUMER=http://localhost:8081

# ---------------- EC2 (formal runs): remove the "# " and fill in the empty values ----------------
# TARGET_HOST=                      # the load balancer's DNS name, without http://
# TARGET_PORT=80
# TARGET_CONTEXT=/ski-servlet
# TARGET_LABEL=team-ec2
# PROFILE=aws
# CHECK_VIA=ssh
# SSH_KEY=                          # path of the .pem key that opens the database and consumer nodes
# SSH_USER=ec2-user
# DB_NODE=                          # public IP or DNS name of the database node
# CONSUMER_NODE=                    # public IP or DNS name of the consumer node
# PG_CONTAINER=pg                   # the PostgreSQL container on the database node
# APP_COMMIT=                       # git commit of the version deployed on EC2 (required: it goes into run.json)

# ---------------- JMeter ----------------
JMETER=jmeter                 # or the full path, e.g. $HOME/tools/apache-jmeter-5.6.3/bin/jmeter
JMETER_JAVA_HOME=             # optional: a Java 17 or 21 for JMeter (macOS: $(/usr/libexec/java_home -v 21))
JMETER_HEAP="-Xms1g -Xmx1g"   # 1,000 users: use "-Xms2g -Xmx2g"
LAPTOP_LABEL=                 # who/which machine ran it, e.g. "xl-mbp-wired"; goes into run.json

# ---------------- defaults for a run (override with -Jthreads= -Jrate= -Jduration= -Jwarmup= -Jrampup=) ----------------
THREADS=10
RATE=50                       # requests/s, all users together
DURATION=60                   # measured seconds, after the warm-up
WARMUP=10                     # seconds dropped from the response-time numbers (its swipes are still checked)
RAMPUP=5
PRELOAD_THREADS=20            # used by --reset to load data/<profile>/preload.csv
PRELOAD_RATE=500
SETTLE_TIMEOUT=300            # at most this long to wait for PostgreSQL to hold every accepted swipe
STEP_MAX_P99_MS=1000          # run_steps.sh: a step with a higher p99 is over capacity

# ---------------- the concierge test (concierge/run_concierge.sh; override with -Jrate= -Jsend_s= -Jwarmup= ...) -------
CONCIERGE_RATE=2              # questions/s, all users together (one machine: stay under the server's 50/s per client)
CONCIERGE_SEND_S=150          # seconds of sending, warm-up included
CONCIERGE_WARMUP=30           # first seconds of sending not measured
CONCIERGE_RAMPUP=10
CONCIERGE_READ_TIMEOUT_MS=20000   # how long a question waits for its final reply (the server replies by 15 s)
# CONCIERGE_CONNECTIONS=50    # default: rate x read timeout + 10
AGENT_COMMIT=                 # the agent's git commit, into run.json
AGENT_HEALTH_URL=             # optional: the agent's health address, e.g. http://localhost:8090/health
#!/bin/bash
# The whole system on one laptop, for trying the JMeter test before EC2 (numbers from it are not for the report).
#
#   bash local_stack.sh build     # mvn package: ski-server (WAR) and ski-consumer (jar)
#   bash local_stack.sh start     # PostgreSQL :55432, RabbitMQ :5672 (Docker), consumer :8081, Tomcat :8080
#   bash local_stack.sh status
#   bash local_stack.sh stop
#
#   LOCAL_PG=docker bash local_stack.sh start   # the database in Docker instead, set up as on EC2: postgres:16, user and
#                                               # database ski, ski-database/postgresql_tuning.sql; port 55434
# Switching database: run stop first (the consumer and the servers keep the database they were started with).
#
# Everything lives in $SKI_LOCAL (default ~/skitrak-local): the PostgreSQL data folder, logs, and local.env with the
# generated local RabbitMQ password (mode 600, never printed). Ports are bound to 127.0.0.1 only.
# Needs: Java 17 or 21, Maven, PostgreSQL server binaries (initdb, pg_ctl; any version 14+), Docker running, and
# Tomcat 9 unpacked in $TOMCAT_HOME (default $SKI_LOCAL/apache-tomcat-9.0.125).
# The servers get very high read rate limits here, so the test is never answered 429.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
SKI_LOCAL="${SKI_LOCAL:-$HOME/skitrak-local}"
TOMCAT_HOME="${TOMCAT_HOME:-$SKI_LOCAL/apache-tomcat-9.0.125}"
RABBIT_NAME=skitrak-rabbit
PG_CONTAINER=skitrak-pg16
die() { echo "ERROR: $*" >&2; exit 1; }
say() { echo "[$(date +%H:%M:%S)] $*"; }
LOCAL_PG="${LOCAL_PG:-brew}"
case "$LOCAL_PG" in
  brew) PG_PORT="${PG_PORT:-55432}" ;;      # a PostgreSQL cluster from the Homebrew (or other local) binaries
  docker) PG_PORT="${PG_PORT:-55434}" ;;    # PostgreSQL 16 in Docker, as on EC2
  *) die "LOCAL_PG must be brew or docker" ;;
esac

if [ -z "${APP_JAVA_HOME:-}" ]; then
  APP_JAVA_HOME=$(/usr/libexec/java_home -v 21 2> /dev/null || /usr/libexec/java_home -v 17 2> /dev/null || echo "${JAVA_HOME:-}")
fi
[ -x "$APP_JAVA_HOME/bin/java" ] || die "no Java 17/21 found: set APP_JAVA_HOME"
if [ -z "${PG_BIN:-}" ]; then
  for d in /opt/homebrew/opt/postgresql@17/bin /opt/homebrew/opt/postgresql@16/bin /usr/lib/postgresql/16/bin; do
    [ -x "$d/pg_ctl" ] && { PG_BIN=$d; break; }
  done
  [ -n "${PG_BIN:-}" ] || PG_BIN=$(dirname "$(command -v pg_ctl 2> /dev/null || echo /missing/pg_ctl)")
fi
PGDATA="$SKI_LOCAL/pgdata"
WAR="$REPO/ski-server/target/ski-servlet-1.0-SNAPSHOT.war"
JAR="$REPO/ski-consumer/target/ski-consumer.jar"
mkdir -p "$SKI_LOCAL/logs"

wait_for() {   # wait_for <seconds> <description> <command...>
  local n=$1 what=$2; shift 2
  for _ in $(seq 1 "$n"); do "$@" > /dev/null 2>&1 && return 0; sleep 1; done
  die "$what did not come up within $n s"
}

secrets() {   # creates local.env once: a random local password for RabbitMQ (PostgreSQL uses trust on localhost)
  if [ ! -f "$SKI_LOCAL/local.env" ]; then
    (umask 077; echo "RABBIT_PASSWORD=$(openssl rand -hex 16)" > "$SKI_LOCAL/local.env")
  fi
  # shellcheck disable=SC1091
  source "$SKI_LOCAL/local.env"
}

build() {
  for m in ski-server ski-consumer; do
    say "building $m"
    (cd "$REPO/$m" && JAVA_HOME="$APP_JAVA_HOME" mvn -q -DskipTests package) || die "build of $m failed"
  done
  ls -l "$WAR" "$JAR"
}

start_pg() {
  [ -x "$PG_BIN/pg_ctl" ] || die "pg_ctl not found: set PG_BIN"
  if [ ! -f "$PGDATA/PG_VERSION" ]; then
    say "creating a PostgreSQL cluster in $PGDATA (local connections trusted, localhost only)"
    # LC_ALL=C: on macOS initdb and the server refuse to start when the shell's locale settings are not a valid locale
    LC_ALL=C "$PG_BIN/initdb" -D "$PGDATA" -U postgres --auth=trust --locale=C --encoding=UTF8 > "$SKI_LOCAL/logs/initdb.log" || die "initdb failed"
  fi
  if ! "$PG_BIN/pg_ctl" -D "$PGDATA" status > /dev/null 2>&1; then
    LC_ALL=C "$PG_BIN/pg_ctl" -D "$PGDATA" -l "$SKI_LOCAL/logs/postgres.log" -w \
      -o "-p $PG_PORT -k $PGDATA -c listen_addresses=localhost" start > /dev/null || die "PostgreSQL did not start (logs/postgres.log)"
  fi
  local psql=("$PG_BIN/psql" -h localhost -p "$PG_PORT" -U postgres -d postgres -At)
  [ "$("${psql[@]}" -c "SELECT 1 FROM pg_roles WHERE rolname='ski'")" = 1 ] || "${psql[@]}" -c "CREATE ROLE ski LOGIN" > /dev/null
  [ "$("${psql[@]}" -c "SELECT 1 FROM pg_database WHERE datname='ski'")" = 1 ] || "${psql[@]}" -c "CREATE DATABASE ski OWNER ski" > /dev/null
  say "PostgreSQL up on localhost:$PG_PORT (database ski)"
}

start_pg_docker() {   # what ski-database/setup_postgres.sh does on EC2, but trust on 127.0.0.1 instead of a password
  docker info > /dev/null 2>&1 || die "Docker is not running: start Docker Desktop"
  if docker container inspect "$PG_CONTAINER" > /dev/null 2>&1; then
    docker start "$PG_CONTAINER" > /dev/null || die "docker start $PG_CONTAINER failed"
  else
    say "creating the PostgreSQL 16 container $PG_CONTAINER (data in the Docker volume skitrak-pg16-data)"
    docker run -d --name "$PG_CONTAINER" -p "127.0.0.1:$PG_PORT:5432" -v skitrak-pg16-data:/var/lib/postgresql/data \
      -e POSTGRES_USER=ski -e POSTGRES_DB=ski -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16 > /dev/null || die "docker run failed"
    # the image's first start runs a temporary server on the socket only; TCP answers once the real server is up
    wait_for 90 "PostgreSQL 16 (docker logs $PG_CONTAINER)" docker exec "$PG_CONTAINER" pg_isready -h 127.0.0.1 -U ski -d ski
    docker exec -i "$PG_CONTAINER" psql -X -q -U ski -d ski -v ON_ERROR_STOP=1 < "$REPO/ski-database/postgresql_tuning.sql" ||
      die "the EC2 tuning (ski-database/postgresql_tuning.sql) failed"
    docker restart "$PG_CONTAINER" > /dev/null   # shared_buffers takes effect only after a restart
  fi
  wait_for 90 "PostgreSQL 16 (docker logs $PG_CONTAINER)" docker exec "$PG_CONTAINER" pg_isready -h 127.0.0.1 -U ski -d ski
  say "PostgreSQL $(docker exec "$PG_CONTAINER" psql -X -At -U ski -d ski -c 'SHOW server_version' | cut -d' ' -f1) in Docker" \
    "($PG_CONTAINER, shared_buffers $(docker exec "$PG_CONTAINER" psql -X -At -U ski -d ski -c 'SHOW shared_buffers')) on localhost:$PG_PORT (database ski)"
}

# the consumer and the servers keep the database they were started with: refuse to mix two databases
check_same_db() {
  local want="jdbc:postgresql://localhost:$PG_PORT/ski" have
  have=$(grep -h '^DB_URL=' "$SKI_LOCAL/consumer.env" 2> /dev/null | cut -d= -f2)
  if [ -n "$have" ] && [ "$have" != "$want" ] && { curl -s -m 2 localhost:8081/health > /dev/null ||
       curl -s -m 2 -o /dev/null localhost:8080/ski-servlet/health; }; then
    die "the consumer/servers are running against $have, not $want: run  bash local_stack.sh stop  first"
  fi
}

start_rabbit() {
  docker info > /dev/null 2>&1 || die "Docker is not running: start Docker Desktop"
  if docker container inspect "$RABBIT_NAME" > /dev/null 2>&1; then
    docker start "$RABBIT_NAME" > /dev/null
  else
    # --user 999 (the image's rabbitmq user): as root, Docker Desktop on macOS could not read the Erlang cookie (eacces)
    docker run -d --name "$RABBIT_NAME" --user 999:999 -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 \
      -e RABBITMQ_DEFAULT_USER=ski -e RABBITMQ_DEFAULT_PASS="$RABBIT_PASSWORD" rabbitmq:3-management > /dev/null || die "docker run failed"
  fi
  wait_for 90 "RabbitMQ" docker exec "$RABBIT_NAME" rabbitmq-diagnostics -q check_port_connectivity
  say "RabbitMQ up on localhost:5672 (management UI http://localhost:15672, user ski)"
}

app_env() {   # the settings shared by the consumer and the servers (local values)
  cat << EOF
RABBITMQ_HOST=localhost
RABBITMQ_PORT=5672
RABBITMQ_USER=ski
RABBITMQ_PASSWORD=$RABBIT_PASSWORD
DB_URL=jdbc:postgresql://localhost:$PG_PORT/ski
DB_USER=ski
DB_PASSWORD=unused-local-trust
EOF
}

start_consumer() {
  [ -f "$JAR" ] || die "no $JAR: run  bash local_stack.sh build"
  if curl -s -m 2 localhost:8081/health > /dev/null; then say "consumer already running"; return; fi
  # the deployment's consumer settings, with local addresses and the local password
  (umask 077; { grep -v -E '^(#|$|RABBITMQ_|DB_URL|DB_USER|DB_PASSWORD)' "$REPO/ski-consumer/deploy/ski-consumer.env.example"; app_env; } > "$SKI_LOCAL/consumer.env")
  (
    set -a; source "$SKI_LOCAL/consumer.env"; set +a
    exec nohup "$APP_JAVA_HOME/bin/java" -jar "$JAR"
  ) >> "$SKI_LOCAL/logs/consumer.log" 2>&1 < /dev/null &   # appended: a restart keeps the earlier log
  echo $! > "$SKI_LOCAL/consumer.pid"
  wait_for 60 "the consumer (logs/consumer.log)" curl -sf -m 2 localhost:8081/health
  say "consumer up (health http://localhost:8081/health)"
}

start_tomcat() {
  [ -x "$TOMCAT_HOME/bin/catalina.sh" ] || die "Tomcat 9 not found in $TOMCAT_HOME: set TOMCAT_HOME"
  [ -f "$WAR" ] || die "no $WAR: run  bash local_stack.sh build"
  if curl -s -m 2 -o /dev/null localhost:8080/ski-servlet/health; then say "Tomcat already running"; return; fi
  (umask 077; {
    echo "# written by local_stack.sh (local values only)"
    app_env | sed 's/^/export /'
    echo "export STATS_RATE_PER_SEC=100000 STATS_RATE_BURST=100000 RESORT_RATE_PER_SEC=100000 RESORT_RATE_BURST=100000"
    echo "export CATALINA_PID=\"$SKI_LOCAL/tomcat.pid\""
  } > "$TOMCAT_HOME/bin/setenv.sh")
  # no access log: one line per request filled 587 MB in an afternoon of load tests (and the disk with it)
  python3 - "$TOMCAT_HOME/conf/server.xml" << 'PY'
import re, sys
p = sys.argv[1]; s = open(p).read()
t = re.sub(r'<Valve className="org\.apache\.catalina\.valves\.AccessLogValve"[^>]*/>', '<!-- access log off (local_stack.sh) -->', s)
if t != s:
    open(p, "w").write(t)
PY
  rm -rf "$TOMCAT_HOME/webapps/ski-servlet"
  cp "$WAR" "$TOMCAT_HOME/webapps/ski-servlet.war"
  JAVA_HOME="$APP_JAVA_HOME" CATALINA_OUT="$SKI_LOCAL/logs/catalina.out" "$TOMCAT_HOME/bin/catalina.sh" start > /dev/null
  wait_for 90 "Tomcat (logs/catalina.out)" curl -sf -m 2 localhost:8080/ski-servlet/health
  say "server up: http://localhost:8080/ski-servlet"
}

stop_all() {
  if [ -x "$TOMCAT_HOME/bin/catalina.sh" ] && [ -f "$SKI_LOCAL/tomcat.pid" ]; then
    JAVA_HOME="$APP_JAVA_HOME" CATALINA_PID="$SKI_LOCAL/tomcat.pid" "$TOMCAT_HOME/bin/catalina.sh" stop 20 -force > /dev/null 2>&1
    rm -f "$SKI_LOCAL/tomcat.pid"
  fi
  if [ -f "$SKI_LOCAL/consumer.pid" ]; then kill "$(cat "$SKI_LOCAL/consumer.pid")" 2> /dev/null; rm -f "$SKI_LOCAL/consumer.pid"; fi
  docker stop "$RABBIT_NAME" > /dev/null 2>&1
  docker stop "$PG_CONTAINER" > /dev/null 2>&1
  LC_ALL=C "$PG_BIN/pg_ctl" -D "$PGDATA" stop -m fast > /dev/null 2>&1
  say "stopped (data kept in $SKI_LOCAL and the Docker volume skitrak-pg16-data)"
}

status() {
  local brew_state docker_state
  brew_state=$("$PG_BIN/pg_ctl" -D "$PGDATA" status > /dev/null 2>&1 && echo up || echo down)
  docker_state=$(docker container inspect -f '{{.State.Status}}' "$PG_CONTAINER" 2> /dev/null | tr -d '\n')
  printf "%-12s %s\n" PostgreSQL "Homebrew cluster $brew_state; Docker $PG_CONTAINER ${docker_state:-absent}"
  printf "%-12s %s\n" "app uses" "$(grep -h '^DB_URL=' "$SKI_LOCAL/consumer.env" 2> /dev/null | cut -d= -f2)"
  printf "%-12s %s\n" RabbitMQ "$(docker inspect -f '{{.State.Status}}' "$RABBIT_NAME" 2> /dev/null || echo 'down (or Docker not running)')"
  printf "%-12s %s\n" consumer "$(curl -s -m 2 localhost:8081/health > /dev/null && echo 'up :8081' || echo down)"
  printf "%-12s %s\n" server "$(curl -sf -m 2 -o /dev/null localhost:8080/ski-servlet/health && echo 'up :8080/ski-servlet' || echo down)"
}

case "${1:-}" in
  build) build ;;
  start)
    secrets; check_same_db
    if [ "$LOCAL_PG" = docker ]; then start_pg_docker; else start_pg; fi
    start_rabbit; start_consumer; start_tomcat ;;
  stop) stop_all ;;
  status) status ;;
  *) die "usage: bash local_stack.sh build|start|status|stop" ;;
esac
39:| `concierge/` | the concierge test: time from sending a question over the WebSocket to its final reply, per model condition (`concierge/README.md`) |
concierge/example/runs/healthy:
checks.json
checks.md
params.json
run.json
summary.json
summary.md

concierge/example/runs/no-agent-provisional:
checks.json
checks.md
params.json
run.json
summary.json
summary.md

concierge/example/runs/rate-limited:
checks.json
checks.md
params.json
run.json
summary.json
summary.md

concierge/example/runs/slow:
checks.json
checks.md
params.json
run.json
summary.json
summary.md
````

</details>

<details><summary>Tool call: Read — &lt;Claude Code project folder&gt;/&lt;session id&gt;/tool-results/&lt;local id&gt;.txt (offset 30)</summary>

Result:

````text
30	## Setup (once per laptop)
31	
32	The JMeter setup of `../README.md`, plus the WebSocket plugin the assignment names ("WebSocket Samplers by Peter
33	Doornbosch"): one jar from Maven Central into JMeter's `lib/ext`, checked against its published SHA-1:
34	
35	```bash
36	cd ~/skitrak-local/apache-jmeter-5.6.3/lib/ext
37	curl -fO https://repo1.maven.org/maven2/net/luminis/jmeter/jmeter-websocket-samplers/1.2.10/jmeter-websocket-samplers-1.2.10.jar
38	curl -fs https://repo1.maven.org/maven2/net/luminis/jmeter/jmeter-websocket-samplers/1.2.10/jmeter-websocket-samplers-1.2.10.jar.sha1; echo
39	shasum -a 1 jmeter-websocket-samplers-1.2.10.jar
40	```
41	
42	The two checksums printed must be equal. The settings are the `../bench.env` of the mixed test, with the `CONCIERGE_*`
43	lines of `../bench.env.example` (defaults: 2 questions/s for 150 s, the first 30 s not measured). The questions file
44	(`../data/<profile>/concierge_questions.csv`) is written on the first run.
45	
46	## A run
47	
48	Start the mock model with the knobs of the condition, start the agent against it, then, from this folder
49	(`ski-client/jmeter/concierge`):
50	
51	```bash
52	bash run_concierge.sh healthy_1 --condition healthy --model "mock defaults"
53	bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000"
54	bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3"
55	```
56	
57	The test does not start or configure the model or the agent: `--condition` and `--model` only record what you started
58	(in `run.json` and the summary). Set `AGENT_COMMIT` in `bench.env` so the agent's version is recorded too, and
59	`AGENT_HEALTH_URL` to sample the agent's own counters with the queue depth. Use the same rate and length for all three
60	conditions. Between runs, the queue should be empty (the summary warns if it was not).
61	
62	Results: `../results/concierge_<label>_<UTC time>/`
63	
64	- `summary.md`: the outcomes; the time from sending to the final reply (p50/p95/p99, mean, max) for all replies,
65	  answers, degraded answers and timeouts, and per kind; the queue depth; from the job rows, the queue wait (picked up -
66	  created) and agent work (finished - picked up), the model calls, tokens and **cost per 1,000 questions**. Every
67	  measured question the server accepted should have one job row. The cost is marked **PROVISIONAL** (a lower bound:
68	  what is missing can only add to it), with the counts and a warning in the checks, when expected rows are **missing**
69	  (the reply carried no job id, or the id is not among the rows read), even if every row found is complete, or when
70	  found jobs were still `queued` or `running` when the runner read the rows (right after the last reply). With no rows
71	  at all the cost is unknown. The cost per 1,000 is over all expected jobs.
72	- `checks.md`: is the run valid? JMeter finished; every question got its final reply; nothing was refused by the
73	  server's own limits (400, 429); the planned questions were all sent; the queue was empty at the start; job rows were found.
74	- `results.jtl` (one row per question, with `c_event`, `c_code`, `c_degraded`, `c_jobid`), `status.csv` (queue depth per
75	  second, for the queue-depth graph), `jobs.csv` (the job rows), `run.json` (condition, settings, versions).
76	
77	Compare the three conditions, one column per run (it warns when the runs differ in anything but the model condition):
78	
79	```bash
80	python3 compare_concierge.py ../results/concierge_healthy_1_* ../results/concierge_slow_1_* ../results/concierge_limited_1_* \
81	    --out-md ../results/concierge_comparison.md
82	```
83	
84	Exit status: 0 the checks passed, 1 a check failed, 2 the run could not start, 3 incomplete (interrupted, or JMeter did not
85	finish). A run's checks say whether its numbers are valid, not whether the concierge did well: timeouts and degraded
86	answers are results.
87	
88	Server limits that shape a run: 50 questions/s per client (`CONCIERGE_RATE_PER_SEC`; all of a laptop's connections are
89	one client), 5 open questions per connection (the test keeps one), and at most 200 questions waiting per server
90	(`CONCIERGE_MAX_WAITING`; beyond that, 503). The number of connections defaults to rate x read timeout + 10, enough to
91	hold the rate even if every reply takes the whole wait.
92	
93	## Checked locally (2026-12-13)
94	
95	On the laptop stack (`LOCAL_PG=docker bash ../local/local_stack.sh start`), with no agent running:
96	
97	| run | result |
98	|---|---|
99	| 2 questions/s for 40 s | every question queued, then `timeout` (504) after 15.0-15.2 s (p50 15,086 ms); the queue grew to 80 messages; all 54 job rows still `queued`; checks PASS |
100	| read timeout 5 s (shorter than the server's wait) | 15 of 15 questions without a final reply: check FAIL, exit 1; each user reconnected, so no late reply was taken for the next question |
101	| runner interrupted after 12 s | exit 3, checks marked INCOMPLETE, no JMeter or sampler left running |
102	| job rows finished by SQL 2 s after creation (a check of the test, not an agent) | answers in 2.26 s (p50), degraded and failed replies recorded as such, $0.40 per 1,000 questions from the rows' cost |
103	| the end of a run, with the sample jobs of `example/` | the test ends as soon as sending is over and every question has its reply (an end-of-test user stops JMeter; before, idle users waited in the rate timer for up to 35 s more), so the job rows are read 5-6 s after the last reply |
104	| no agent: the job rows read while all jobs were still `queued` | the summary counts them (54 of 54 unfinished) and marks the cost PROVISIONAL, with a warning in the checks |
105	| a copy of the healthy example run with 5 of its 140 job rows removed (the 135 left all `done`) | cost PROVISIONAL, "5 of 140 expected job rows missing", a warning in the checks; the comparison shows "PROVISIONAL (at least; 5 missing)" next to the original's final $0.3584 |
106	| `test_summarize_concierge.py` | 7 cases (complete; one row missing; no rows read; one job running; a question with no final reply; a refused question, which has no job) and the comparison: all pass |
107	
108	Not run yet: the agent and the mock model (the three conditions).
109	# EXAMPLE: the three model conditions side by side, from local sample data
110	
111	> **Not a measurement of the concierge.** The test ran for real on the laptop stack (JMeter, the WebSocket, the server,
112	> the queue, the job rows, the summary and the comparison), but no agent and no model ran: the job results came from
113	> `sample_jobs.py`, which takes jobs off the queue and finishes them after **made-up** delays. What this shows is the
114	> layout of the comparison and what each row means. Its numbers follow from the made-up rules below, not from the agent
115	> or the mock model.
116	
117	`comparison.md` is the side-by-side table (made with `../compare_concierge.py --example`). `runs/<condition>/` holds each
118	run's summary, checks, settings and run record. The raw results stay on the laptop.
119	
120	## How the sample job results were made (`sample_jobs.py`)
121	
122	8 workers take jobs off `concierge.jobs` and write the job rows as `HANDSHAKE_AGENT.md` asks: `running`, then `done` or
123	`failed`. A job already older than 12 s when picked up is closed as `failed` (`sla_expired_in_queue`). Per condition:
124	
125	| condition | made-up rule | imitates (the assignment's mock knobs) |
126	|---|---|---|
127	| healthy | one model call of about 1.2 s | the mock's defaults |
128	| slow | 40% of the calls stall; the call is given up after 10 s and the answer is the degraded "facts only" fallback | `MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000` |
129	| rate-limited | 30% of the call attempts get 429; retry after 0.5-1 s, at most 3 attempts, then the degraded fallback | `MOCK_LLM_RATE_LIMIT_RATE=0.3` |
130	
131	Made-up prices: $0.50 per million tokens in and $1.50 per million out, counted only for calls that returned.
132	
133	The runs: laptop stack with PostgreSQL 16 in Docker, 2 questions/s for 90 s, the first 20 s not measured, 50
134	connections. The settings and the questions file were the same in all three runs.
135	
136	## Reading the table (in this sample data)
137	
138	- **healthy:** every question answered, p50 1.5 s and p99 3.1 s from sending to the final reply; the queue never held more than 1 job.
139	- **slow:** the 10 s stalls are more than 8 workers can serve at 2 questions/s. A queue formed (up to 32 jobs; queue
140	  wait p50 11.2 s), 31% of the users got a timeout (504) and 19% a failure (jobs too old to start). Users saw no
141	  degraded answers, but the job rows have 31% degraded: those answers came after the user's 15 s timeout. Cost per
142	  1,000 questions is about half of healthy's, because the stalled calls and the expired jobs returned no tokens.
143	- **rate-limited:** every question answered, 6.4% degraded (3 refusals in a row), 0.5 retries per question, about 0.26 s
144	  more at p50 than healthy.
145	
146	These differences come from the made-up rules, so they say nothing about how the agent will behave. With the real
147	agent and mock model, the same table shows that.
148	
149	## A provisional cost (`runs/no-agent-provisional/`)
150	
151	When expected job rows are missing (a reply without a job id, or an id not among the rows read), or found jobs are
152	still `queued` or `running` when a run reads its rows, the summary counts them and marks the cost **PROVISIONAL**
153	(their cost is not in it yet: the final cost is at least that). The three runs above had all 140 expected rows each,
154	all finished when the rows were read (5-6 s after the last reply). The check run with no agent shows the case: its
155	54 jobs were all still `queued`:
156	
157	> 54 of 54 expected job rows found: queued 54; ... cost so far $0: **$0.0 per 1,000 questions, PROVISIONAL**: 54 of 54
158	> found jobs not finished when the rows were read (queued 54, running 0). Their cost is not in it yet, so the final cost
159	> is at least this.
160	
161	Its settings differ from the three runs above (40 s of sending, 10 s warm-up), so it is not a column of the table.
162	
163	## Making it again
164	
165	On the laptop stack (`LOCAL_PG=docker bash ../../local/local_stack.sh start`), from `ski-client/jmeter/concierge`, for
166	each condition in turn (an empty queue first, the sample jobs in the background, then the test):
167	
168	```bash
169	docker exec skitrak-rabbit rabbitmqctl -q purge_queue concierge.jobs
170	python3 example/sample_jobs.py --condition slow --seconds 300 --psql "psql -h localhost -p 55434 -U ski -d ski" --rabbit-env ~/skitrak-local/local.env &
171	bash run_concierge.sh example_slow --condition slow --model "EXAMPLE: sample data from example/sample_jobs.py --condition slow (no agent, no model)" -Jrate=2 -Jsend_s=90 -Jwarmup=20 -Jrampup=5
172	kill %1
173	```
174	
175	Then, after the healthy, slow and rate-limited runs:
176	
177	```bash
178	python3 compare_concierge.py ../results/concierge_example_healthy_* ../results/concierge_example_slow_* ../results/concierge_example_rate-limited_* --example --out-md ../results/concierge_example_comparison.md
179	```
180	#!/usr/bin/env python3
181	"""
182	SAMPLE DATA for the example comparison. NOT the agent: it calls no model and no tools, and its answers are placeholders.
183	
184	  python3 sample_jobs.py --condition healthy --seconds 140 \
185	      --psql "psql -h localhost -p 55434 -U ski -d ski" --rabbit-env ~/skitrak-local/local.env
186	
187	For the local stack only. Like an agent it takes job messages off concierge.jobs (WORKERS at a time, through RabbitMQ's
188	management API) and writes the job rows the way HANDSHAKE_AGENT.md says (running, then done or failed; a job older than
189	12 s when picked up is closed as failed with sla_expired_in_queue). The time it "spends" on a job and the outcome are
190	MADE UP, to imitate the three conditions of the assignment's mock model:
191	  healthy       one model call of about 1.2 s (log-normal, 0.4-4 s)
192	  slow          as healthy, but 40% of the calls stall (MOCK_LLM_TAIL_RATE=0.4, 15 s): the call is given up after 10 s,
193	                and the answer is the degraded "facts only" fallback (llm_timeout)
194	  rate-limited  30% of the call attempts get 429 (MOCK_LLM_RATE_LIMIT_RATE=0.3): retry after 0.5-1 s, at most 3
195	                attempts; after 3 refusals the degraded fallback (llm_rate_limited)
196	Tokens: ask 380-520 in / 60-140 out, recap 220-320 in / 80-160 out, only for calls that returned. Price (made up):
197	$0.50 per million tokens in, $1.50 per million out. No answer message is published (the local server reads the row).
198	On SIGTERM, or after --seconds, it stops taking jobs; jobs it was working on stay `running`.
199	"""
200	import argparse
201	import base64
202	import json
203	import math
204	import random
205	import re
206	import shlex
207	import signal
208	import subprocess
209	import threading
210	import time
211	import urllib.request
212	
213	AGENT_LIMIT_MS = 12_000      # HANDSHAKE_AGENT.md: answer within 12 s; older than that when picked up -> failed
214	CALL_TIMEOUT_S = 10.0
215	PRICE_IN, PRICE_OUT = 0.50e-6, 1.50e-6
216	stop = threading.Event()
217	
218	
219	def now_ms():
220	    return int(time.time() * 1000)
221	
222	
223	class Db:
224	    def __init__(self, psql):
225	        self.cmd = shlex.split(psql) + ["-X", "-q", "-At", "-v", "ON_ERROR_STOP=1", "-c"]
226	
227	    def run(self, sql):
228	        p = subprocess.run(self.cmd + [sql], capture_output=True, text=True)
229	        if p.returncode != 0:
230	            print("psql failed: %s" % p.stderr.strip()[:200])
231	            return None
232	        return p.stdout.strip()
233	
234	
235	class Queue:
236	    def __init__(self, url, user, password):
237	        self.url = url.rstrip("/") + "/api/queues/%2F/concierge.jobs/get"
238	        self.auth = "Basic " + base64.b64encode(("%s:%s" % (user, password)).encode()).decode()
239	
240	    def take_one(self):
241	        body = json.dumps({"count": 1, "ackmode": "ack_requeue_false", "encoding": "auto"}).encode()
242	        req = urllib.request.Request(self.url, data=body, headers={"Authorization": self.auth, "content-type": "application/json"})
243	        try:
244	            with urllib.request.urlopen(req, timeout=5) as r:
245	                msgs = json.loads(r.read())
246	        except Exception as e:
247	            print("queue: %s" % e)
248	            return None
249	        return json.loads(msgs[0]["payload"]) if msgs else None
250	
251	
252	def model_call(rnd, condition):
253	    """One made-up model call: (seconds it takes, 'ok' | 'timeout' | '429')."""
254	    if condition == "rate-limited" and rnd.random() < 0.3:
255	        return 0.05, "429"
256	    if condition == "slow" and rnd.random() < 0.4:
257	        return CALL_TIMEOUT_S, "timeout"        # the 15 s tail, given up at the call timeout
258	    return min(4.0, max(0.4, rnd.lognormvariate(math.log(1.2), 0.35))), "ok"
259	
260	
261	def work(job, db, condition, seed):
262	    jid = str(job.get("jobId", ""))
263	    if not re.fullmatch(r"[0-9a-f-]{36}", jid):
264	        print("skipping a message without a job id")
265	        return
266	    rnd = random.Random("%s:%s:%s" % (seed, condition, jid))
267	    created = db.run("UPDATE concierge_job SET status='running', started_ms=%d WHERE job_id='%s' AND status='queued' "
268	                     "RETURNING created_ms" % (now_ms(), jid))
269	    if not created:
270	        return                                   # already finished (a second delivery) or not found
271	    if now_ms() - int(created) > AGENT_LIMIT_MS:
272	        db.run("UPDATE concierge_job SET status='failed', error='sla_expired_in_queue', llm_calls=0, retries=0, tokens_in=0, "
273	               "tokens_out=0, cost_usd=0, finished_ms=%d WHERE job_id='%s' AND status IN ('queued','running')" % (now_ms(), jid))
274	        return
275	    recap = job.get("kind") == "recap"
276	    time.sleep(rnd.uniform(0.06, 0.12))          # the two tool calls (stats, leaderboard)
277	    calls = retries = tin = tout = 0
278	    reason = None
279	    while True:
280	        calls += 1
281	        secs, result = model_call(rnd, condition)
282	        if stop.wait(secs):
283	            return                               # stopped while working: the row stays running
284	        if result == "ok":
285	            tin += rnd.randint(220, 320) if recap else rnd.randint(380, 520)
286	            tout += rnd.randint(80, 160) if recap else rnd.randint(60, 140)
287	            break
288	        if result == "timeout":
289	            reason = "llm_timeout"
290	            break
291	        if calls == 3:                           # 429 three times
292	            reason = "llm_rate_limited"
293	            break
294	        retries += 1
295	        if stop.wait(rnd.uniform(0.5, 1.0)):     # back off, then retry
296	            return
297	    cost = tin * PRICE_IN + tout * PRICE_OUT
298	    answer = "SAMPLE ANSWER (facts only, no model text)" if reason else "SAMPLE ANSWER (model text)"
299	    db.run("UPDATE concierge_job SET status='done', answer='%s', degraded=%s, fallback_reason=%s, error=NULL, llm_calls=%d, "
300	           "retries=%d, tokens_in=%d, tokens_out=%d, cost_usd=%.8f, finished_ms=%d WHERE job_id='%s' AND status IN "
301	           "('queued','running')" % (answer, "true" if reason else "false", "'%s'" % reason if reason else "NULL", calls,
302	                                     retries, tin, tout, cost, now_ms(), jid))
303	
304	
305	def main():
306	    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
307	    ap.add_argument("--condition", choices=["healthy", "slow", "rate-limited"], required=True)
308	    ap.add_argument("--psql", required=True, help='e.g. "psql -h localhost -p 55434 -U ski -d ski"')
309	    ap.add_argument("--rabbit-url", default="http://localhost:15672")
310	    ap.add_argument("--rabbit-user", default="ski")
311	    ap.add_argument("--rabbit-env", required=True, help="the file with RABBIT_PASSWORD= (local_stack.sh's local.env)")
312	    ap.add_argument("--workers", type=int, default=8)
313	    ap.add_argument("--seconds", type=float, default=600)
314	    ap.add_argument("--seed", type=int, default=6650)
315	    a = ap.parse_args()
316	    password = None
317	    with open(a.rabbit_env) as f:
318	        for line in f:
319	            if line.startswith("RABBIT_PASSWORD="):
320	                password = line.strip().split("=", 1)[1]
321	    if not password:
322	        raise SystemExit("no RABBIT_PASSWORD in %s" % a.rabbit_env)
323	    db, queue = Db(a.psql), Queue(a.rabbit_url, a.rabbit_user, password)
324	    signal.signal(signal.SIGTERM, lambda *_: stop.set())
325	    signal.signal(signal.SIGINT, lambda *_: stop.set())
326	    free = threading.Semaphore(a.workers)
327	    end = time.time() + a.seconds
328	    taken = 0
329	    print("sample jobs (%s): %d workers, for %g s" % (a.condition, a.workers, a.seconds))
330	    while not stop.is_set() and time.time() < end:
331	        if not free.acquire(timeout=0.2):
332	            continue
333	        job = queue.take_one()
334	        if job is None:
335	            free.release()
336	            stop.wait(0.1)
337	            continue
338	        taken += 1
339	
340	        def run(job=job):
341	            try:
342	                work(job, db, a.condition, a.seed)
343	            finally:
344	                free.release()
345	        threading.Thread(target=run, daemon=True).start()
346	    stop.set()
347	    print("sample jobs (%s): took %d jobs; stopped" % (a.condition, taken))
348	
349	
350	if __name__ == "__main__":
351	    main()
352	# Copy to bench.env (not committed) and fill in. run_mixed.sh and run_steps.sh read it.
353	# Two ready-made setups: the local stack (as is), and EC2 (comment out the local block, fill in the EC2 block).
354	
355	# ---------------- local stack (local/local_stack.sh) ----------------
356	TARGET_HOST=localhost
357	TARGET_PORT=8080
358	TARGET_CONTEXT=/ski-servlet
359	TARGET_LABEL=local            # written into run.json; for EC2 use a name, the load balancer's address is not recorded
360	PROFILE=local                 # dataset size and preload; the comparison runs 70% stats and 30% swipes
361	CHECK_VIA=local               # how the checks reach PostgreSQL and the consumer: local, or ssh (EC2)
362	LOCAL_PSQL="psql -h localhost -p 55432 -U ski -d ski"
363	LOCAL_CONSUMER=http://localhost:8081
364	
365	# ---------------- EC2 (formal runs): remove the "# " and fill in the empty values ----------------
366	# TARGET_HOST=                      # the load balancer's DNS name, without http://
367	# TARGET_PORT=80
368	# TARGET_CONTEXT=/ski-servlet
369	# TARGET_LABEL=team-ec2
370	# PROFILE=aws
371	# CHECK_VIA=ssh
372	# SSH_KEY=                          # path of the .pem key that opens the database and consumer nodes
373	# SSH_USER=ec2-user
374	# DB_NODE=                          # public IP or DNS name of the database node
375	# CONSUMER_NODE=                    # public IP or DNS name of the consumer node
376	# PG_CONTAINER=pg                   # the PostgreSQL container on the database node
377	# APP_COMMIT=                       # git commit of the version deployed on EC2 (required: it goes into run.json)
378	
379	# ---------------- JMeter ----------------
380	JMETER=jmeter                 # or the full path, e.g. $HOME/tools/apache-jmeter-5.6.3/bin/jmeter
381	JMETER_JAVA_HOME=             # optional: a Java 17 or 21 for JMeter (macOS: $(/usr/libexec/java_home -v 21))
382	JMETER_HEAP="-Xms1g -Xmx1g"   # 1,000 users: use "-Xms2g -Xmx2g"
383	LAPTOP_LABEL=                 # who/which machine ran it, e.g. "xl-mbp-wired"; goes into run.json
384	
385	# ---------------- defaults for a run (override with -Jthreads= -Jrate= -Jduration= -Jwarmup= -Jrampup=) ----------------
386	THREADS=10
387	RATE=50                       # requests/s, all users together
388	DURATION=60                   # measured seconds, after the warm-up
389	WARMUP=10                     # seconds dropped from the response-time numbers (its swipes are still checked)
390	RAMPUP=5
391	PRELOAD_THREADS=20            # used by --reset to load data/<profile>/preload.csv
392	PRELOAD_RATE=500
393	SETTLE_TIMEOUT=300            # at most this long to wait for PostgreSQL to hold every accepted swipe
394	STEP_MAX_P99_MS=1000          # run_steps.sh: a step with a higher p99 is over capacity
395	
396	# ---------------- the concierge test (concierge/run_concierge.sh; override with -Jrate= -Jsend_s= -Jwarmup= ...) -------
397	CONCIERGE_RATE=2              # questions/s, all users together (one machine: stay under the server's 50/s per client)
398	CONCIERGE_SEND_S=150          # seconds of sending, warm-up included
399	CONCIERGE_WARMUP=30           # first seconds of sending not measured
400	CONCIERGE_RAMPUP=10
401	CONCIERGE_READ_TIMEOUT_MS=20000   # how long a question waits for its final reply (the server replies by 15 s)
402	# CONCIERGE_CONNECTIONS=50    # default: rate x read timeout + 10
403	AGENT_COMMIT=                 # the agent's git commit, into run.json
404	AGENT_HEALTH_URL=             # optional: the agent's health address, e.g. http://localhost:8090/health
405	#!/bin/bash
406	# The whole system on one laptop, for trying the JMeter test before EC2 (numbers from it are not for the report).
407	#
408	#   bash local_stack.sh build     # mvn package: ski-server (WAR) and ski-consumer (jar)
409	#   bash local_stack.sh start     # PostgreSQL :55432, RabbitMQ :5672 (Docker), consumer :8081, Tomcat :8080
410	#   bash local_stack.sh status
411	#   bash local_stack.sh stop
412	#
413	#   LOCAL_PG=docker bash local_stack.sh start   # the database in Docker instead, set up as on EC2: postgres:16, user and
414	#                                               # database ski, ski-database/postgresql_tuning.sql; port 55434
415	# Switching database: run stop first (the consumer and the servers keep the database they were started with).
416	#
417	# Everything lives in $SKI_LOCAL (default ~/skitrak-local): the PostgreSQL data folder, logs, and local.env with the
418	# generated local RabbitMQ password (mode 600, never printed). Ports are bound to 127.0.0.1 only.
419	# Needs: Java 17 or 21, Maven, PostgreSQL server binaries (initdb, pg_ctl; any version 14+), Docker running, and
420	# Tomcat 9 unpacked in $TOMCAT_HOME (default $SKI_LOCAL/apache-tomcat-9.0.125).
421	# The servers get very high read rate limits here, so the test is never answered 429.
422	set -uo pipefail
423	HERE="$(cd "$(dirname "$0")" && pwd)"
424	REPO="$(cd "$HERE/../../.." && pwd)"
425	SKI_LOCAL="${SKI_LOCAL:-$HOME/skitrak-local}"
426	TOMCAT_HOME="${TOMCAT_HOME:-$SKI_LOCAL/apache-tomcat-9.0.125}"
427	RABBIT_NAME=skitrak-rabbit
428	PG_CONTAINER=skitrak-pg16
429	die() { echo "ERROR: $*" >&2; exit 1; }
430	say() { echo "[$(date +%H:%M:%S)] $*"; }
431	LOCAL_PG="${LOCAL_PG:-brew}"
432	case "$LOCAL_PG" in
433	  brew) PG_PORT="${PG_PORT:-55432}" ;;      # a PostgreSQL cluster from the Homebrew (or other local) binaries
434	  docker) PG_PORT="${PG_PORT:-55434}" ;;    # PostgreSQL 16 in Docker, as on EC2
435	  *) die "LOCAL_PG must be brew or docker" ;;
436	esac
437	
438	if [ -z "${APP_JAVA_HOME:-}" ]; then
439	  APP_JAVA_HOME=$(/usr/libexec/java_home -v 21 2> /dev/null || /usr/libexec/java_home -v 17 2> /dev/null || echo "${JAVA_HOME:-}")
440	fi
441	[ -x "$APP_JAVA_HOME/bin/java" ] || die "no Java 17/21 found: set APP_JAVA_HOME"
442	if [ -z "${PG_BIN:-}" ]; then
443	  for d in /opt/homebrew/opt/postgresql@17/bin /opt/homebrew/opt/postgresql@16/bin /usr/lib/postgresql/16/bin; do
444	    [ -x "$d/pg_ctl" ] && { PG_BIN=$d; break; }
445	  done
446	  [ -n "${PG_BIN:-}" ] || PG_BIN=$(dirname "$(command -v pg_ctl 2> /dev/null || echo /missing/pg_ctl)")
447	fi
448	PGDATA="$SKI_LOCAL/pgdata"
449	WAR="$REPO/ski-server/target/ski-servlet-1.0-SNAPSHOT.war"
450	JAR="$REPO/ski-consumer/target/ski-consumer.jar"
451	mkdir -p "$SKI_LOCAL/logs"
452	
453	wait_for() {   # wait_for <seconds> <description> <command...>
454	  local n=$1 what=$2; shift 2
455	  for _ in $(seq 1 "$n"); do "$@" > /dev/null 2>&1 && return 0; sleep 1; done
456	  die "$what did not come up within $n s"
457	}
458	
459	secrets() {   # creates local.env once: a random local password for RabbitMQ (PostgreSQL uses trust on localhost)
460	  if [ ! -f "$SKI_LOCAL/local.env" ]; then
461	    (umask 077; echo "RABBIT_PASSWORD=$(openssl rand -hex 16)" > "$SKI_LOCAL/local.env")
462	  fi
463	  # shellcheck disable=SC1091
464	  source "$SKI_LOCAL/local.env"
465	}
466	
467	build() {
468	  for m in ski-server ski-consumer; do
469	    say "building $m"
470	    (cd "$REPO/$m" && JAVA_HOME="$APP_JAVA_HOME" mvn -q -DskipTests package) || die "build of $m failed"
471	  done
472	  ls -l "$WAR" "$JAR"
473	}
474	
475	start_pg() {
476	  [ -x "$PG_BIN/pg_ctl" ] || die "pg_ctl not found: set PG_BIN"
477	  if [ ! -f "$PGDATA/PG_VERSION" ]; then
478	    say "creating a PostgreSQL cluster in $PGDATA (local connections trusted, localhost only)"
479	    # LC_ALL=C: on macOS initdb and the server refuse to start when the shell's locale settings are not a valid locale
480	    LC_ALL=C "$PG_BIN/initdb" -D "$PGDATA" -U postgres --auth=trust --locale=C --encoding=UTF8 > "$SKI_LOCAL/logs/initdb.log" || die "initdb failed"
481	  fi
482	  if ! "$PG_BIN/pg_ctl" -D "$PGDATA" status > /dev/null 2>&1; then
483	    LC_ALL=C "$PG_BIN/pg_ctl" -D "$PGDATA" -l "$SKI_LOCAL/logs/postgres.log" -w \
484	      -o "-p $PG_PORT -k $PGDATA -c listen_addresses=localhost" start > /dev/null || die "PostgreSQL did not start (logs/postgres.log)"
485	  fi
486	  local psql=("$PG_BIN/psql" -h localhost -p "$PG_PORT" -U postgres -d postgres -At)
487	  [ "$("${psql[@]}" -c "SELECT 1 FROM pg_roles WHERE rolname='ski'")" = 1 ] || "${psql[@]}" -c "CREATE ROLE ski LOGIN" > /dev/null
488	  [ "$("${psql[@]}" -c "SELECT 1 FROM pg_database WHERE datname='ski'")" = 1 ] || "${psql[@]}" -c "CREATE DATABASE ski OWNER ski" > /dev/null
489	  say "PostgreSQL up on localhost:$PG_PORT (database ski)"
490	}
491	
492	start_pg_docker() {   # what ski-database/setup_postgres.sh does on EC2, but trust on 127.0.0.1 instead of a password
493	  docker info > /dev/null 2>&1 || die "Docker is not running: start Docker Desktop"
494	  if docker container inspect "$PG_CONTAINER" > /dev/null 2>&1; then
495	    docker start "$PG_CONTAINER" > /dev/null || die "docker start $PG_CONTAINER failed"
496	  else
497	    say "creating the PostgreSQL 16 container $PG_CONTAINER (data in the Docker volume skitrak-pg16-data)"
498	    docker run -d --name "$PG_CONTAINER" -p "127.0.0.1:$PG_PORT:5432" -v skitrak-pg16-data:/var/lib/postgresql/data \
499	      -e POSTGRES_USER=ski -e POSTGRES_DB=ski -e POSTGRES_HOST_AUTH_METHOD=trust postgres:16 > /dev/null || die "docker run failed"
500	    # the image's first start runs a temporary server on the socket only; TCP answers once the real server is up
501	    wait_for 90 "PostgreSQL 16 (docker logs $PG_CONTAINER)" docker exec "$PG_CONTAINER" pg_isready -h 127.0.0.1 -U ski -d ski
502	    docker exec -i "$PG_CONTAINER" psql -X -q -U ski -d ski -v ON_ERROR_STOP=1 < "$REPO/ski-database/postgresql_tuning.sql" ||
503	      die "the EC2 tuning (ski-database/postgresql_tuning.sql) failed"
504	    docker restart "$PG_CONTAINER" > /dev/null   # shared_buffers takes effect only after a restart
505	  fi
506	  wait_for 90 "PostgreSQL 16 (docker logs $PG_CONTAINER)" docker exec "$PG_CONTAINER" pg_isready -h 127.0.0.1 -U ski -d ski
507	  say "PostgreSQL $(docker exec "$PG_CONTAINER" psql -X -At -U ski -d ski -c 'SHOW server_version' | cut -d' ' -f1) in Docker" \
508	    "($PG_CONTAINER, shared_buffers $(docker exec "$PG_CONTAINER" psql -X -At -U ski -d ski -c 'SHOW shared_buffers')) on localhost:$PG_PORT (database ski)"
509	}
510	
511	# the consumer and the servers keep the database they were started with: refuse to mix two databases
512	check_same_db() {
513	  local want="jdbc:postgresql://localhost:$PG_PORT/ski" have
514	  have=$(grep -h '^DB_URL=' "$SKI_LOCAL/consumer.env" 2> /dev/null | cut -d= -f2)
515	  if [ -n "$have" ] && [ "$have" != "$want" ] && { curl -s -m 2 localhost:8081/health > /dev/null ||
516	       curl -s -m 2 -o /dev/null localhost:8080/ski-servlet/health; }; then
517	    die "the consumer/servers are running against $have, not $want: run  bash local_stack.sh stop  first"
518	  fi
519	}
520	
521	start_rabbit() {
522	  docker info > /dev/null 2>&1 || die "Docker is not running: start Docker Desktop"
523	  if docker container inspect "$RABBIT_NAME" > /dev/null 2>&1; then
524	    docker start "$RABBIT_NAME" > /dev/null
525	  else
526	    # --user 999 (the image's rabbitmq user): as root, Docker Desktop on macOS could not read the Erlang cookie (eacces)
527	    docker run -d --name "$RABBIT_NAME" --user 999:999 -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 \
528	      -e RABBITMQ_DEFAULT_USER=ski -e RABBITMQ_DEFAULT_PASS="$RABBIT_PASSWORD" rabbitmq:3-management > /dev/null || die "docker run failed"
529	  fi
530	  wait_for 90 "RabbitMQ" docker exec "$RABBIT_NAME" rabbitmq-diagnostics -q check_port_connectivity
531	  say "RabbitMQ up on localhost:5672 (management UI http://localhost:15672, user ski)"
532	}
533	
534	app_env() {   # the settings shared by the consumer and the servers (local values)
535	  cat << EOF
536	RABBITMQ_HOST=localhost
537	RABBITMQ_PORT=5672
538	RABBITMQ_USER=ski
539	RABBITMQ_PASSWORD=$RABBIT_PASSWORD
540	DB_URL=jdbc:postgresql://localhost:$PG_PORT/ski
541	DB_USER=ski
542	DB_PASSWORD=unused-local-trust
543	EOF
544	}
545	
546	start_consumer() {
547	  [ -f "$JAR" ] || die "no $JAR: run  bash local_stack.sh build"
548	  if curl -s -m 2 localhost:8081/health > /dev/null; then say "consumer already running"; return; fi
549	  # the deployment's consumer settings, with local addresses and the local password
550	  (umask 077; { grep -v -E '^(#|$|RABBITMQ_|DB_URL|DB_USER|DB_PASSWORD)' "$REPO/ski-consumer/deploy/ski-consumer.env.example"; app_env; } > "$SKI_LOCAL/consumer.env")
551	  (
552	    set -a; source "$SKI_LOCAL/consumer.env"; set +a
553	    exec nohup "$APP_JAVA_HOME/bin/java" -jar "$JAR"
554	  ) >> "$SKI_LOCAL/logs/consumer.log" 2>&1 < /dev/null &   # appended: a restart keeps the earlier log
555	  echo $! > "$SKI_LOCAL/consumer.pid"
556	  wait_for 60 "the consumer (logs/consumer.log)" curl -sf -m 2 localhost:8081/health
557	  say "consumer up (health http://localhost:8081/health)"
558	}
559	
560	start_tomcat() {
561	  [ -x "$TOMCAT_HOME/bin/catalina.sh" ] || die "Tomcat 9 not found in $TOMCAT_HOME: set TOMCAT_HOME"
562	  [ -f "$WAR" ] || die "no $WAR: run  bash local_stack.sh build"
563	  if curl -s -m 2 -o /dev/null localhost:8080/ski-servlet/health; then say "Tomcat already running"; return; fi
564	  (umask 077; {
565	    echo "# written by local_stack.sh (local values only)"
566	    app_env | sed 's/^/export /'
567	    echo "export STATS_RATE_PER_SEC=100000 STATS_RATE_BURST=100000 RESORT_RATE_PER_SEC=100000 RESORT_RATE_BURST=100000"
568	    echo "export CATALINA_PID=\"$SKI_LOCAL/tomcat.pid\""
569	  } > "$TOMCAT_HOME/bin/setenv.sh")
570	  # no access log: one line per request filled 587 MB in an afternoon of load tests (and the disk with it)
571	  python3 - "$TOMCAT_HOME/conf/server.xml" << 'PY'
572	import re, sys
573	p = sys.argv[1]; s = open(p).read()
574	t = re.sub(r'<Valve className="org\.apache\.catalina\.valves\.AccessLogValve"[^>]*/>', '<!-- access log off (local_stack.sh) -->', s)
575	if t != s:
576	    open(p, "w").write(t)
577	PY
578	  rm -rf "$TOMCAT_HOME/webapps/ski-servlet"
579	  cp "$WAR" "$TOMCAT_HOME/webapps/ski-servlet.war"
580	  JAVA_HOME="$APP_JAVA_HOME" CATALINA_OUT="$SKI_LOCAL/logs/catalina.out" "$TOMCAT_HOME/bin/catalina.sh" start > /dev/null
581	  wait_for 90 "Tomcat (logs/catalina.out)" curl -sf -m 2 localhost:8080/ski-servlet/health
582	  say "server up: http://localhost:8080/ski-servlet"
583	}
584	
585	stop_all() {
586	  if [ -x "$TOMCAT_HOME/bin/catalina.sh" ] && [ -f "$SKI_LOCAL/tomcat.pid" ]; then
587	    JAVA_HOME="$APP_JAVA_HOME" CATALINA_PID="$SKI_LOCAL/tomcat.pid" "$TOMCAT_HOME/bin/catalina.sh" stop 20 -force > /dev/null 2>&1
588	    rm -f "$SKI_LOCAL/tomcat.pid"
589	  fi
590	  if [ -f "$SKI_LOCAL/consumer.pid" ]; then kill "$(cat "$SKI_LOCAL/consumer.pid")" 2> /dev/null; rm -f "$SKI_LOCAL/consumer.pid"; fi
591	  docker stop "$RABBIT_NAME" > /dev/null 2>&1
592	  docker stop "$PG_CONTAINER" > /dev/null 2>&1
593	  LC_ALL=C "$PG_BIN/pg_ctl" -D "$PGDATA" stop -m fast > /dev/null 2>&1
594	  say "stopped (data kept in $SKI_LOCAL and the Docker volume skitrak-pg16-data)"
595	}
596	
597	status() {
598	  local brew_state docker_state
599	  brew_state=$("$PG_BIN/pg_ctl" -D "$PGDATA" status > /dev/null 2>&1 && echo up || echo down)
600	  docker_state=$(docker container inspect -f '{{.State.Status}}' "$PG_CONTAINER" 2> /dev/null | tr -d '\n')
601	  printf "%-12s %s\n" PostgreSQL "Homebrew cluster $brew_state; Docker $PG_CONTAINER ${docker_state:-absent}"
602	  printf "%-12s %s\n" "app uses" "$(grep -h '^DB_URL=' "$SKI_LOCAL/consumer.env" 2> /dev/null | cut -d= -f2)"
603	  printf "%-12s %s\n" RabbitMQ "$(docker inspect -f '{{.State.Status}}' "$RABBIT_NAME" 2> /dev/null || echo 'down (or Docker not running)')"
604	  printf "%-12s %s\n" consumer "$(curl -s -m 2 localhost:8081/health > /dev/null && echo 'up :8081' || echo down)"
605	  printf "%-12s %s\n" server "$(curl -sf -m 2 -o /dev/null localhost:8080/ski-servlet/health && echo 'up :8080/ski-servlet' || echo down)"
606	}
607	
608	case "${1:-}" in
609	  build) build ;;
610	  start)
611	    secrets; check_same_db
612	    if [ "$LOCAL_PG" = docker ]; then start_pg_docker; else start_pg; fi
613	    start_rabbit; start_consumer; start_tomcat ;;
614	  stop) stop_all ;;
615	  status) status ;;
616	  *) die "usage: bash local_stack.sh build|start|status|stop" ;;
617	esac
618	39:| `concierge/` | the concierge test: time from sending a question over the WebSocket to its final reply, per model condition (`concierge/README.md`) |
619	concierge/example/runs/healthy:
620	checks.json
621	checks.md
622	params.json
623	run.json
624	summary.json
625	summary.md
626	
627	concierge/example/runs/no-agent-provisional:
628	checks.json
629	checks.md
630	params.json
631	run.json
632	summary.json
633	summary.md
634	
635	concierge/example/runs/rate-limited:
636	checks.json
637	checks.md
638	params.json
639	run.json
640	summary.json
641	summary.md
642	
643	concierge/example/runs/slow:
644	checks.json
645	checks.md
646	params.json
647	run.json
648	summary.json
649	summary.md
650
````

</details>

<details><summary>Tool call: Bash — Read the agent&#x27;s tool layer and the recap store</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && sed -n 1,200p ski-agent/src/ski_agent/tools/tool_registry.py; sed -n 1,140p ski-agent/src/ski_agent/tools/ski_api_client.py; cat ski-agent/src/ski_agent/tools/tool_specs.py; cat ski-agent/src/ski_agent/recap/recap_store.py ski-agent/src/ski_agent/recap/daily_recap_schema.sql
```

Result:

```text
"""Tool execution: what the agent loop calls when the model returns a tool_call. Layer 2 of the tool layer.

    concierge agent loop:  tools=registry.specs() -> model -> tool_call(name, arguments)
                           -> await registry.execute(name, arguments, ctx)
    recap:                 await registry.execute("get_skier_stats", {"skierID": job.skier_id}, ctx)   (no model in between)

Async only: execute() is a coroutine and every tool fn is an async def. The built-in tools run the (blocking)
SkiApiClient calls in a worker thread (asyncio.to_thread), so they never block the event loop.

execute() never raises: it returns a ToolResult, so the caller can show the error to the model or fall back.
(Cancellation, e.g. a caller's timeout, still propagates.)
"""
from __future__ import annotations

import asyncio
import inspect
import json
import logging
import threading
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional, Set, Tuple

from ski_agent.shared.errors import ToolError
from ski_agent.shared.job import Job
from ski_agent.shared.deadline import Deadline
from ski_agent.tools.ski_api_client import SkiApiClient
from ski_agent.tools.tool_specs import (BUILTIN_SPECS, GET_RESORT_LEADERBOARD, GET_SKIER_STATS)

log = logging.getLogger(__name__)


@dataclass
class ToolResult:
    ok: bool
    data: Optional[Dict[str, Any]] = None
    not_found: bool = False          # 404: a normal answer ("no rides yet")
    error: Optional[str] = None      # timeout | rate_limited | server_error | bad_args | deadline | unknown_tool | tool_bug
    latency_ms: float = 0.0
    attempts: int = 0
    cached: bool = False             # a repeated call in the same job, answered from the job's cache
    note: Optional[str] = None       # e.g. "skierID 12345 not allowed, used 7"

    def to_model_content(self) -> str:
        """Text for the {"role": "tool", "tool_call_id": ..., "content": ...} message."""
        if self.ok and self.not_found:
            body: Dict[str, Any] = {"ok": True, "not_found": True}
        elif self.ok:
            body = {"ok": True, "data": self.data}
        else:
            body = {"ok": False, "error": self.error}
        if self.note:
            body["note"] = self.note
        return json.dumps(body, separators=(",", ":"))


@dataclass
class ToolContext:
    """One per job: created by the handler and passed to every execute() of that job."""
    job: Job
    deadline: Deadline
    cache: Dict[Tuple[str, str], ToolResult] = field(default_factory=dict)

    def allowed_skiers(self) -> Set[int]:
        """A tool may read only the asking skier, whatever the model asks for."""
        return {self.job.skier_id}


ToolFn = Callable[[Dict[str, Any], ToolContext], Awaitable[ToolResult]]   # an async def


class ToolRegistry:
    def __init__(self, api: SkiApiClient):
        self._api = api
        self._specs: List[Dict[str, Any]] = list(BUILTIN_SPECS)
        self._fns: Dict[str, ToolFn] = {GET_SKIER_STATS: self._get_skier_stats,
                                        GET_RESORT_LEADERBOARD: self._get_resort_leaderboard}
        self._lock = threading.Lock()
        self._metrics: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"calls": 0, "errors": 0, "cache_hits": 0,
                                                                         "latency_ms": []})

    def specs(self) -> List[Dict[str, Any]]:
        return list(self._specs)

    def register(self, spec: Dict[str, Any], fn: ToolFn) -> None:
        """Register an extra tool, e.g. the concierge's search_resort_info (RAG).
        Appended after the built-ins, so get_skier_stats stays first."""
        name = spec["function"]["name"]
        if name in self._fns:
            raise ValueError(f"tool {name} already registered")
        if not inspect.iscoroutinefunction(fn):      # a sync fn would only fail later, at its first call
            raise TypeError(f"tool {name}: fn must be an async def")
        self._specs.append(spec)
        self._fns[name] = fn

    async def execute(self, name: str, args: Any, ctx: ToolContext) -> ToolResult:
        if isinstance(args, str):                    # tool_call.function.arguments is a JSON string
            try:
                args = json.loads(args) if args.strip() else {}
            except ValueError:
                return self._record(name, ToolResult(ok=False, error="bad_args"))
        if not isinstance(args, dict):
            return self._record(name, ToolResult(ok=False, error="bad_args"))
        fn = self._fns.get(name)
        if fn is None:
            return self._record(name, ToolResult(ok=False, error="unknown_tool"))

        key = (name, json.dumps(args, sort_keys=True))
        hit = ctx.cache.get(key)
        if hit is not None:                          # same call twice in one job: same answer, no second request
            return self._record(name, _copy_cached(hit))

        start = time.monotonic()
        try:
            result = await fn(args, ctx)
        except ToolError as e:
            result = ToolResult(ok=False, error=e.reason)
        except Exception:                            # a bug in a tool must not kill the job
            log.exception("tool %s failed", name)
            result = ToolResult(ok=False, error="tool_bug")
        if not result.latency_ms:
            result.latency_ms = (time.monotonic() - start) * 1000.0
        if result.ok:                                # cache answers only; an error may succeed on a later try
            ctx.cache[key] = result
        return self._record(name, result)

    def metrics(self) -> Dict[str, Dict[str, Any]]:
        """Per tool: calls, errors, cache hits, latency p50/p95/p99 (for the tool-latency experiment)."""
        with self._lock:
            out = {}
            for name, m in self._metrics.items():
                lat = sorted(m["latency_ms"])
                out[name] = {"calls": m["calls"], "errors": m["errors"], "cache_hits": m["cache_hits"],
                             "p50_ms": _pct(lat, 50), "p95_ms": _pct(lat, 95), "p99_ms": _pct(lat, 99)}
            return out

    # ---- built-in tools ----
    # SkiApiClient is synchronous: its calls run in a worker thread (interim, until an async client exists).
    async def _get_skier_stats(self, args: Dict[str, Any], ctx: ToolContext) -> ToolResult:
        skier, note = self._allowed_skier(args.get("skierID"), ctx)
        r = await asyncio.to_thread(self._api.get_skier_stats, skier, ctx.deadline)
        return ToolResult(ok=True, data=r.data, not_found=r.data is None, latency_ms=r.latency_ms,
                          attempts=r.attempts, note=note)

    async def _get_resort_leaderboard(self, args: Dict[str, Any], ctx: ToolContext) -> ToolResult:
        resort = _int_in(args.get("resortID", ctx.job.resort_id), 1, 10)
        top = _int_in(args.get("top", 10), 1, 100)
        raw_day = args.get("dayID", ctx.job.day_id)          # optional: None = the resort's busiest day
        day = None if raw_day is None else _int_in(raw_day, 1, 366)
        if resort is None or top is None or (raw_day is not None and day is None):
            raise ToolError(GET_RESORT_LEADERBOARD, "bad_args")
        r = await asyncio.to_thread(self._api.get_resort_leaderboard, resort, ctx.deadline, day_id=day, top=top)
        return ToolResult(ok=True, data=r.data, not_found=r.data is None, latency_ms=r.latency_ms,
                          attempts=r.attempts)

    @staticmethod
    def _allowed_skier(requested: Any, ctx: ToolContext) -> Tuple[int, Optional[str]]:
        """The model's skierID if the job allows it, else the asking skier. The mock always asks for 12345."""
        allowed = ctx.allowed_skiers()
        try:
            s = int(requested)
        except (TypeError, ValueError):
            s = None
        if s in allowed:
            return s, None
        log.info("job %s: skierID %r not allowed, using %s", ctx.job.job_id, requested, ctx.job.skier_id)
        return ctx.job.skier_id, f"skierID {requested} not allowed, used {ctx.job.skier_id}"

    def _record(self, name: str, result: ToolResult) -> ToolResult:
        with self._lock:
            m = self._metrics[name]
            m["calls"] += 1
            if result.cached:
                m["cache_hits"] += 1
            elif not result.ok:
                m["errors"] += 1
            else:
                m["latency_ms"].append(result.latency_ms)
                if len(m["latency_ms"]) > 50_000:      # bounded memory in long runs
                    del m["latency_ms"][:10_000]
        return result


def _copy_cached(r: ToolResult) -> ToolResult:
    return ToolResult(ok=r.ok, data=r.data, not_found=r.not_found, error=r.error, latency_ms=0.0,
                      attempts=0, cached=True, note=r.note)


def _int_in(v: Any, lo: int, hi: int) -> Optional[int]:
    try:
        i = int(v)
    except (TypeError, ValueError):
        return None
    return i if lo <= i <= hi else None


def _pct(sorted_vals: List[float], p: int) -> Optional[float]:
    if not sorted_vals:
        return None
"""HTTP calls to ski-server's two read endpoints (HANDSHAKE_AGENT.md section 3). Layer 3 of the tool layer.

    GET {base}/skiers/{skierID}/stats
        200 {skierID, totalRuns, totalVertical, favoriteLift, favoriteLiftRuns,
             perResortDay: [{resortID, dayID, runs, vertical}, ...]}
        404 the skier has no rides yet -> a normal answer: data=None
    GET {base}/resorts/{resortID}/leaderboard?day=D&top=N
        200 {resortID, dayID, top: [{rank, skierID, vertical, runs}, ...]}
        404 unknown resort -> data=None;  400 bad parameter -> ToolError("bad_args"), no retry;
        429 / 503 carry Retry-After

Assignment rules met here: a timeout on every call; backoff on 5xx; Retry-After on 429; idempotent (plain GETs, so a
retried call can never double-count). base is http://<ALB_DNS>/ski-servlet.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

import requests

from ski_agent.shared.errors import CallTimeout, RateLimited, ServerError, ToolError, TransientError
from ski_agent.shared.deadline import Deadline
from ski_agent.shared.retry_policy import RetryPolicy

MIN_USEFUL_TIMEOUT_S = 0.05


@dataclass
class ApiResponse:
    data: Optional[Dict[str, Any]]   # None = 404 (a normal answer)
    attempts: int
    latency_ms: float                # the whole logical call, retries and waits included


class SkiApiClient:
    def __init__(self, base_url: str, retry: RetryPolicy = RetryPolicy(), per_call_timeout_s: float = 2.0,
                 sleep: Callable[[float], None] = time.sleep):
        self._base = base_url.rstrip("/")
        self._retry = retry
        self._timeout = per_call_timeout_s
        self._sleep = sleep
        self._local = threading.local()   # one Session per thread: keep-alive, and Sessions are not thread-safe

    def get_skier_stats(self, skier_id: int, deadline: Deadline) -> ApiResponse:
        return self._get("get_skier_stats", f"/skiers/{int(skier_id)}/stats", None, deadline)

    def get_resort_leaderboard(self, resort_id: int, deadline: Deadline,
                               day_id: Optional[int] = None, top: int = 10) -> ApiResponse:
        params: Dict[str, Any] = {"top": int(top)}
        if day_id is not None:
            params["day"] = int(day_id)
        return self._get("get_resort_leaderboard", f"/resorts/{int(resort_id)}/leaderboard", params, deadline)

    def _session(self) -> requests.Session:
        s = getattr(self._local, "session", None)
        if s is None:
            s = requests.Session()
            self._local.session = s
        return s

    def _get(self, tool: str, path: str, params: Optional[Dict[str, Any]], deadline: Deadline) -> ApiResponse:
        start = time.monotonic()
        attempt = 0
        while True:
            attempt += 1
            timeout = deadline.cap(self._timeout)
            if timeout < MIN_USEFUL_TIMEOUT_S:
                raise ToolError(tool, "deadline")
            try:
                r = self._session().get(self._base + path, params=params, timeout=timeout)
            except (requests.Timeout, requests.ConnectionError):
                err: TransientError = CallTimeout()
                reason = "timeout"
            else:
                if r.status_code == 200:
                    try:
                        return ApiResponse(r.json(), attempt, _ms_since(start))
                    except ValueError:
                        err, reason = ServerError(200), "server_error"
                elif r.status_code == 404:
                    return ApiResponse(None, attempt, _ms_since(start))
                elif r.status_code == 429:
                    err, reason = RateLimited(_retry_after(r)), "rate_limited"
                elif r.status_code >= 500:
                    err, reason = ServerError(r.status_code, _retry_after(r)), "server_error"
                else:
                    raise ToolError(tool, "bad_args")   # 400 and other 4xx: retrying cannot help
            delay = self._retry.should_retry(attempt, err, deadline.remaining())
            if delay is None:
                raise ToolError(tool, reason)
            self._sleep(delay)


def _retry_after(r: requests.Response) -> Optional[float]:
    v = r.headers.get("Retry-After")
    try:
        return float(v) if v is not None else None
    except ValueError:
        return None   # an HTTP-date form; ski-server and the mock only send seconds


def _ms_since(start: float) -> float:
    return (time.monotonic() - start) * 1000.0
"""Tool definitions the model sees (OpenAI "tools" format). Layer 1 of the tool layer.

Order matters with the mock: when MOCK_LLM_TOOL_CALL_RATE > 0 it always calls tools[0] with {"skierID": 12345}, so
get_skier_stats goes first and its argument is named skierID (the same name as in ski-server's JSON).
A registers search_resort_info (RAG) with ToolRegistry.register(); it is not defined here.
"""
from __future__ import annotations

from typing import Any, Dict, List

GET_SKIER_STATS = "get_skier_stats"
GET_RESORT_LEADERBOARD = "get_resort_leaderboard"

SKIER_STATS_SPEC: Dict[str, Any] = {
    "type": "function",
    "function": {
        "name": GET_SKIER_STATS,
        "description": "Totals, runs and vertical per resort and day, and the favorite lift of one skier.",
        "parameters": {
            "type": "object",
            "properties": {"skierID": {"type": "integer", "minimum": 1, "maximum": 100000}},
            "required": ["skierID"],
        },
    },
}

RESORT_LEADERBOARD_SPEC: Dict[str, Any] = {
    "type": "function",
    "function": {
        "name": GET_RESORT_LEADERBOARD,
        "description": "Top skiers by vertical at a resort on a day (default: the resort's busiest day).",
        "parameters": {
            "type": "object",
            "properties": {
                "resortID": {"type": "integer", "minimum": 1, "maximum": 10},
                "dayID": {"type": "integer", "minimum": 1, "maximum": 366},
                "top": {"type": "integer", "minimum": 1, "maximum": 100},
            },
            "required": ["resortID"],
        },
    },
}

BUILTIN_SPECS: List[Dict[str, Any]] = [SKIER_STATS_SPEC, RESORT_LEADERBOARD_SPEC]   # keep get_skier_stats first
"""Save each (skier, day) recap once. Table: daily_recap_schema.sql.

Why: the batch can be triggered twice and a job can be delivered twice (crash before the ack). The primary key makes
the save idempotent, and a stored full recap is returned without calling the model again (cost 0).

Upgrade rule: a degraded recap (written while the model was down) may be replaced by a full one later, never the
other way round.
"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

from typing_extensions import Protocol

from ski_agent.shared.job import UsageMeter


@dataclass(frozen=True)
class StoredRecap:
    skier_id: int
    day_id: int
    answer: str
    degraded: bool
    fallback_reason: Optional[str] = None


class RecapStore(Protocol):
    def get(self, skier_id: int, day_id: int) -> Optional[StoredRecap]: ...

    def save(self, recap: StoredRecap, usage: UsageMeter) -> bool:
        """True if this call inserted or upgraded the row; False if a recap at least as good was there already."""
        ...


class InMemoryRecapStore:
    """For tests and local runs without PostgreSQL. Same rules as the SQL version."""

    def __init__(self) -> None:
        self._rows: Dict[Tuple[int, int], StoredRecap] = {}
        self._lock = threading.Lock()

    def get(self, skier_id: int, day_id: int) -> Optional[StoredRecap]:
        with self._lock:
            return self._rows.get((skier_id, day_id))

    def save(self, recap: StoredRecap, usage: UsageMeter) -> bool:
        key = (recap.skier_id, recap.day_id)
        with self._lock:
            old = self._rows.get(key)
            if old is None or (old.degraded and not recap.degraded):
                self._rows[key] = recap
                return True
            return False


_UPSERT = """
INSERT INTO daily_recap (skier_id, day_id, answer, degraded, fallback_reason,
                         llm_calls, tokens_in, tokens_out, cost_usd, created_ms)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (skier_id, day_id) DO UPDATE
   SET answer = EXCLUDED.answer, degraded = EXCLUDED.degraded, fallback_reason = EXCLUDED.fallback_reason,
       llm_calls = EXCLUDED.llm_calls, tokens_in = EXCLUDED.tokens_in, tokens_out = EXCLUDED.tokens_out,
       cost_usd = EXCLUDED.cost_usd, created_ms = EXCLUDED.created_ms
 WHERE daily_recap.degraded AND NOT EXCLUDED.degraded
"""

_SELECT = "SELECT answer, degraded, fallback_reason FROM daily_recap WHERE skier_id = %s AND day_id = %s"

DAILY_RECAP_SQL = Path(__file__).resolve().parent / "daily_recap_schema.sql"


class PostgresRecapStore:
    """psycopg2 with a small thread-safe pool. dsn like "host=[REDACTED: private IP] dbname=ski user=... password=..."."""

    def __init__(self, dsn: str, max_conn: int = 4):
        from psycopg2.pool import ThreadedConnectionPool   # imported here so tests do not need psycopg2
        self._pool = ThreadedConnectionPool(1, max_conn, dsn)

    def create_table(self) -> None:
        """Create daily_recap if it does not exist (daily_recap_schema.sql)."""
        from psycopg2 import IntegrityError
        conn = self._pool.getconn()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(DAILY_RECAP_SQL.read_text())
        except IntegrityError:
            pass                               # created at the same moment by another worker
        finally:
            self._pool.putconn(conn)

    def get(self, skier_id: int, day_id: int) -> Optional[StoredRecap]:
        conn = self._pool.getconn()
        try:
            with conn, conn.cursor() as cur:
                cur.execute(_SELECT, (skier_id, day_id))
                row = cur.fetchone()
        finally:
            self._pool.putconn(conn)
        return None if row is None else StoredRecap(skier_id, day_id, row[0], row[1], row[2])

    def save(self, recap: StoredRecap, usage: UsageMeter) -> bool:
        conn = self._pool.getconn()
        try:
            with conn, conn.cursor() as cur:   # `with conn` commits, or rolls back on an exception
                cur.execute(_UPSERT, (recap.skier_id, recap.day_id, recap.answer, recap.degraded,
                                      recap.fallback_reason, usage.llm_calls, usage.tokens_in, usage.tokens_out,
                                      usage.cost_usd, int(time.time() * 1000)))
                return cur.rowcount == 1
        finally:
            self._pool.putconn(conn)

    def close(self) -> None:
        self._pool.closeall()
-- One recap per skier per day. Owned by ski-agent (recap). Database "ski", same PostgreSQL as concierge_job.
-- The save statement (an idempotent upsert that only upgrades degraded -> full) is in recap_store.py.

CREATE TABLE IF NOT EXISTS daily_recap (
    skier_id        INT     NOT NULL,
    day_id          INT     NOT NULL,
    answer          TEXT    NOT NULL,
    degraded        BOOLEAN NOT NULL,
    fallback_reason TEXT,
    llm_calls       INT     NOT NULL DEFAULT 0,
    tokens_in       INT     NOT NULL DEFAULT 0,
    tokens_out      INT     NOT NULL DEFAULT 0,
    cost_usd        DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_ms      BIGINT  NOT NULL,
    PRIMARY KEY (skier_id, day_id)
);
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Read the test data generator, stats endpoint and design notes</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && cat ski-client/jmeter/make_test_data.py | sed -n 1,140p; sed -n 222,300p ski-server/src/main/java/SkierServlet.java; git log --format='%h %an %s' -5 -- ski-server/src/main/java/util/ConciergeService.java; grep -n -i 'concierge' ski-server/src/main/webapp/WEB-INF/web.xml ski-server/web/WEB-INF/web.xml 2>/dev/null; ls ski-server/src/main/java; sed -n 280,330p DESIGN_AND_OPTIMIZATIONS.md | cut -c1-900
```

Result:

```text
#!/usr/bin/env python3
"""
Makes the data for the mixed JMeter test. The seed is fixed, so every run and every laptop gets the same files
(run.json records their SHA-256, so two runs can be checked to have used the same data).

  python3 make_test_data.py --profile local     # small, for a laptop stack: 1,000 read skiers, 10,000 preload swipes
  python3 make_test_data.py --profile aws       # 50,000 read skiers, 500,000 preload swipes

Writes data/<profile>/:
  preload.csv     the starting swipes: skiers 1..N on day 222. Sent once after a database reset (run_mixed.sh --reset).
  requests.csv    the mixed requests: 50% GET stats, 20% GET leaderboard, 30% POST swipe. Every read row carries the
                  answer it must get, computed from preload.csv.
  manifest.json   the settings, the totals the database must hold after the preload, and the SHA-256 of both files.

The reads only ask about skiers 1..N on day 222; the writes only go to skiers 50,001..100,000 on day 223. So the writes
never change what is read, and the expected answers stay exact for the whole run, with or without a cache.

Only random.Random.random() is used (its sequence for a seed is stable across Python versions); the shuffles and picks
are done here, not with random.shuffle/sample/choices, whose algorithms have changed between versions.
"""
import argparse
import csv
import hashlib
import json
import os
import random
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SEASON = 2026          # recorded only; the URL carries it, the server does not store it
READ_DAY = 222         # the preload's day: what the reads ask about
WRITE_DAY = 223        # the mixed test's swipes go here, so they never change a read's answer
WRITE_SKIERS = (50_001, 100_000)
TOP = 10               # leaderboard size asked for (?top=10)

PROFILES = {
    "local": dict(read_skiers=1_000, preload=10_000, hot=50, requests=20_000),
    "aws": dict(read_skiers=50_000, preload=500_000, hot=500, requests=300_000),
}
COLUMNS = ["op", "resort", "day", "skier", "lift", "time",
           "exp_runs", "exp_vertical", "exp_fav_lift", "exp_fav_runs", "exp_resorts", "exp_top"]


class Rng:
    """Deterministic picks built on random() only."""

    def __init__(self, seed):
        self.r = random.Random(seed)

    def random(self):
        return self.r.random()

    def below(self, n):                   # 0 .. n-1
        return int(self.r.random() * n)

    def between(self, lo, hi):            # lo .. hi, both included
        return lo + self.below(hi - lo + 1)

    def shuffle(self, items):             # Fisher-Yates
        for i in range(len(items) - 1, 0, -1):
            j = self.below(i + 1)
            items[i], items[j] = items[j], items[i]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def swipe_row(resort, day, skier, lift, time):
    return {"op": "swipe", "resort": resort, "day": day, "skier": skier, "lift": lift, "time": time}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=sorted(PROFILES), required=True)
    ap.add_argument("--seed", type=int, default=6650)
    ap.add_argument("--read-skiers", type=int, help="skiers 1..N get preload swipes and are read")
    ap.add_argument("--preload", type=int, help="number of preload swipes (at least --read-skiers)")
    ap.add_argument("--hot", type=int, help="80%% of the stats reads go to this many 'hot' skiers")
    ap.add_argument("--requests", type=int, help="rows in requests.csv (the file is reused from the top when a run needs more)")
    ap.add_argument("--mix", default="50,20,30", help="percent of stats, leaderboard, swipe (default 50,20,30)")
    ap.add_argument("--lifts", default=os.path.join(HERE, "..", "..", "ski-server", "src", "main", "resources", "lift_vertical.json"),
                    help="the server's liftID -> vertical table")
    ap.add_argument("--out", help="output folder (default data/<profile>)")
    a = ap.parse_args()

    p = dict(PROFILES[a.profile])
    for key in ("read_skiers", "preload", "hot", "requests"):
        if getattr(a, key) is not None:
            p[key] = getattr(a, key)
    n_read, n_preload, n_hot, n_requests = p["read_skiers"], p["preload"], p["hot"], p["requests"]
    mix = [int(x) for x in a.mix.split(",")]
    if len(mix) != 3 or sum(mix) != 100:
        raise SystemExit("--mix needs three percentages that add up to 100")
    if not 1 <= n_read < WRITE_SKIERS[0]:
        raise SystemExit("--read-skiers must be between 1 and %d (the writes use %d..%d)" % (WRITE_SKIERS[0] - 1, *WRITE_SKIERS))
    if n_preload < n_read:
        raise SystemExit("--preload must be at least --read-skiers (every read skier gets at least one ride)")
    if not 1 <= n_hot <= n_read:
        raise SystemExit("--hot must be between 1 and --read-skiers")

    with open(a.lifts) as f:
        vertical = {int(k): int(v) for k, v in json.load(f)["lifts"].items()}
    if sorted(vertical) != list(range(1, 41)):
        raise SystemExit("expected verticals for lifts 1..40 in " + a.lifts)

    out = a.out or os.path.join(HERE, "data", a.profile)
    os.makedirs(out, exist_ok=True)
    rng = Rng(a.seed)

    # --- preload: every read skier once, the rest at random; then shuffled so the order looks like real traffic
    skiers = list(range(1, n_read + 1)) + [rng.between(1, n_read) for _ in range(n_preload - n_read)]
    preload = [swipe_row(rng.between(1, 10), READ_DAY, s, rng.between(1, 40), rng.between(1, 360)) for s in skiers]
    rng.shuffle(preload)

    # --- the answers the server must give after the preload (same rules as the server's queries)
    runs, vert, resorts = Counter(), Counter(), defaultdict(set)
    lift_runs = defaultdict(Counter)                     # skier -> lift -> runs        (table skier_lift)
    board = defaultdict(lambda: defaultdict(lambda: [0, 0]))   # resort -> skier -> [vertical, runs] (skier_day, day 222)
    for r in preload:
        s, v = r["skier"], vertical[r["lift"]]
        runs[s] += 1
        vert[s] += v
        resorts[s].add(r["resort"])
        lift_runs[s][r["lift"]] += 1
        b = board[r["resort"]][s]
        b[0] += v
        b[1] += 1
    expected_stats = {}
    for s in range(1, n_read + 1):
        # favorite lift: most runs, ties to the lowest lift id (ORDER BY runs DESC, lift_id)
        fav_lift, fav_runs = min(lift_runs[s].items(), key=lambda kv: (-kv[1], kv[0]))
        expected_stats[s] = (runs[s], vert[s], fav_lift, fav_runs, len(resorts[s]))
    expected_top = {}
    for resort in range(1, 11):
        # leaderboard: ORDER BY vertical DESC, skier_id LIMIT 10
    // ---------------------------------------------------------------- stats API (read from PostgreSQL)

    // GET /skiers/{skierID}/stats: the skier's totals from the persisted data.
    // Read-your-own-writes: the consumer writes in batches about once a second, so a ride from the last
    // second or so may not be in this answer yet (documented tradeoff: durable and simple, slightly stale).
    private void handleSkierStats(String urlPath, HttpServletRequest req, HttpServletResponse res) throws IOException {
        if (tooManyRequests(statsLimiter, req, res)) {
            return;
        }
        String[] parts = urlPath.split("/"); // ["", "123", "stats"]
        int skierId;
        try {
            if (parts.length != 3) {
                throw new NumberFormatException();
            }
            skierId = Integer.parseInt(parts[1]);
            if (skierId < 1 || skierId > 100_000) {
                throw new NumberFormatException();
            }
        } catch (NumberFormatException e) {
            res.setStatus(HttpServletResponse.SC_BAD_REQUEST); // 400
            res.getWriter().write(gson.toJson(new ResponseMsg("invalid url")));
            return;
        }
        if (statsDao == null) {
            res.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE); // 503
            res.getWriter().write(gson.toJson(new ResponseMsg("database not configured")));
            return;
        }
        try {
            Map<String, Object> stats = statsDao.skierStats(skierId);
            if (stats == null) {
                res.setStatus(HttpServletResponse.SC_NOT_FOUND); // 404
                res.getWriter().write(gson.toJson(new ResponseMsg("no rides recorded for skier " + skierId)));
                return;
            }
            res.setStatus(HttpServletResponse.SC_OK);
            res.getWriter().write(gson.toJson(stats));
        } catch (SQLException e) {
            res.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            res.setHeader("Retry-After", "5");
            res.getWriter().write(gson.toJson(new ResponseMsg("database unavailable")));
        }
    }

    // GET /metrics: runs the four core queries and the analytics queries, with the time each one took.
    // Optional parameters: skierID, resortID, dayID, start, end (ISO-8601 or epoch seconds), top (default 10).
    // Defaults: the skier with the most vertical, resort 1, its busiest day, the whole activity range.
    private void handleMetrics(HttpServletRequest req, HttpServletResponse res) throws IOException {
        if (tooManyRequests(metricsLimiter, req, res)) {
            return;
        }
        if (statsDao == null) {
            res.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            res.getWriter().write(gson.toJson(new ResponseMsg("database not configured")));
            return;
        }
        try {
            long begin = System.nanoTime();
            int resortId = intParam(req, "resortID", 1);
            int top = Math.max(1, Math.min(intParam(req, "top", 10), 1000));
            int skierId = intParam(req, "skierID", statsDao.topSkierId());
            int dayId = intParam(req, "dayID", statsDao.busiestDay(resortId));
            Instant[] range = statsDao.activityRange();
            Instant start = req.getParameter("start") != null ? StatsDao.parseInstant(req.getParameter("start"))
                    : (range == null ? Instant.EPOCH : range[0]);
            Instant end = req.getParameter("end") != null ? StatsDao.parseInstant(req.getParameter("end"))
                    : (range == null ? Instant.now() : range[1]);

            Map<String, Object> parameters = new LinkedHashMap<>();
            parameters.put("skierID", skierId);
            parameters.put("resortID", resortId);
            parameters.put("dayID", dayId);
            parameters.put("start", start.toString());
            parameters.put("end", end.toString());
            parameters.put("top", top);

            final int skier = skierId;
            Map<String, Object> core = new LinkedHashMap<>();
88c8412 boyanglineu-prog add conversationID, remove friendID
2a2b153 boyanglineu-prog add handshake file for server and agent team
b321a51 boyanglineu-prog init commit
25:    <!-- Assignment 4, Part B: the concierge (async: a waiting request holds no thread) and the leaderboard tool endpoint -->
27:        <servlet-name>ConciergeServlet</servlet-name>
28:        <servlet-class>ConciergeServlet</servlet-class>
33:        <servlet-name>ConciergeServlet</servlet-name>
34:        <url-pattern>/concierge/*</url-pattern>
ConciergeServlet.java
ConciergeSocket.java
EchoEndpoint.java
LeaderboardBackplane.java
LeaderboardEndpoint.java
ResortServlet.java
SkierServlet.java
model
util
- **Not chosen:** a second queue between agent and model (the queue in front of the agent already decouples; a queue in the middle only adds a second wait and hides a slow model).

### 5.2 Front door: WebSocket only
- **Done.** The user talks to the server over `/concierge-ws`; the server talks to the agent through the queue. Events: `connected`, `queued`, `answer`, `timeout` (504 with job id), `error` (400, 429, 503). Up to 5 open questions per connection; a message over 8 KB closes the connection; a bounded outbox of 200 per connection (a slow client is closed, not waited for); a ping every 55 s against the ALB idle timeout; the rate limiter uses `X-Forwarded-For`.
- **The HTTP `POST /concierge` was removed.** Two read-only GETs stay: `GET /concierge/{jobId}` (a late answer) and `GET /concierge/status` (counters).
- **Not chosen:** a WebSocket from the server to the agent (couples the servers to the agent's address, no buffer for bursts, loses the request if the agent crashes, breaks every connection on an agent restart); a WebSocket from the user to the agent (no queue, a public agent node, authentication and abuse protection needed there).
- **Not chosen: Server-Sent Events (SSE) instead of the WebSocket.** SSE is the usual transport for streamed LLM output: one plain HTTP response that stays open while the server writes events, with reconnect built in. It was considered and rejected for these reasons:
  - Its main benefit is not present. The model is a mock with fixed output and the agent returns the whole answer in one message, so there are no tokens to stream. The stream would carry `queued` and one `answer`, which the WebSocket already does.
  - The question needs a request body, and `EventSource` can only send a `GET`. SSE would need either a `POST /concierge` answered with a stream (the route we removed, read with `fetch` and a hand-written parser) or two requests (`POST`, then `GET .../events`).
  - Two requests break routing. The waiting list and the answer notification (routing key = `serverId`) assume the answer returns to the server that holds the question; a stream that lands on another server has no waiting entry and would fall back to reading the database, which `CONCIERGE_NOTIFY=only` removes.
  - One WebSocket carries up to 5 open questions tagged by `requestId`. With SSE every question is its own connection: more open sockets, and the per-connection limit changes meaning.
  - The leaderboard uses a WebSocket anyway, so the system would have two push mechanisms, and the WebSocket handler, the load tool, the load plan and the handshake text would all be reworked.
  - **Revisit if:** a real model streams tokens, or a client cannot use a WebSocket. Then the cleanest form is one `POST /concierge` whose response is the event stream; the agent would send chunk messages (`delta`, then `done`) to `concierge.results` and the final text would still be written to the job row.

### 5.3 Tools: two plain GET endpoints, no key
- **Done.** The agent reads `GET /skiers/{id}/stats` and `GET /resorts/{id}/leaderboard`. GETs are idempotent, so a retried call cannot double-count.
- **The `X-Agent-Key` was removed:** it only exempted the agent from the rate limiter and never protected data. The agent's calls are now rate limited like any client's, so raise the limits for a load test.

### 5.4 Time limits as one chain
- **Done.** Model call 3 s < agent limit 12 s < server wait 15 s < ALB idle timeout 120 s. The server's 15 s wait is the backstop if the agent is down: the user gets 504 with the job id.
- **Not chosen:** a client-chosen wait (abuse risk, more cases to test).

### 5.5 Return path: the agent writes the row, then sends the answer
- **Done, toggle** `CONCIERGE_NOTIFY=off|on|only`.
  - `off`: the server polls the job table every 150 ms (one query for all its waiting questions): about 27 light queries a second across four servers, and up to 150 ms of delay.
  - `on`: the answer is carried in a message to the server that holds the question (direct exchange `concierge.results`, routing key = server id); the poll is a slow 1 s fallback. Local test: median 470 ms (poll) vs 348 ms (notify).
  - `only`: like `on`, but the server never reads the job table to find answers: no polling. If the message is lost, one read of that job's row at the 15 s deadline answers from the database if the agent finished; else 504 with the job id.
- **Order rule:** write the row first, then send the message, then ack. Writing the row and pushing at the same time was rejected: two writes cannot be made atomic, so one can succeed while the other fails.
- **Cost of `only`:** a lost message costs up to the full 15 s of waiting, not 1 s. Local figures only; not measured on AWS.
- **Not chosen:** fanout of every result to all servers (each result delivered N times); Redis for results (a new node and failure point).
- **Next:** `LISTEN/NOTIFY` is the usual alternative to a result message; not needed now that `only` removes the polling.

### 5.6 Admission control and the job table
- **Done.** Rate limit (429 with `Retry-After`), a cap on waiting questions per server (200) and on the queue length (2,000), both answered with 503. The job row is inserted before the message is published, so the agent always finds it. The agent's finish update is `WHERE status IN ('queued','running')`, so a redelivered job is written once.
- **Estimated load** at 25 jobs/s: about 75 small writes and 130 small reads a second against about 35,000 row writes a second from swipes, so about 0.2% of the rows (an estimate, not measured).
- **Next, delete old `concierge_job` rows (a real, growing problem).** No code deletes them, and each row is updated twice, so dead rows accumulate. A scheduled delete of rows older than a day (or an hourly partition), optionally `UNLOGGED`. Cost: a late `GET /concierge/{jobId}` for a deleted job gives 404; `UNLOGGED` loses the rows on a database crash and they are absent from a replica. Measure: table size after a concierge load run and `n_dead_tup`. Also possible: drop the agent's `running` update, one write per job less.

### 5.7 The contract checked against the code, and the state of the agent (2026-12-15)
- **The server provides what `HANDSHAKE_AGENT.md` promises**, checked against the code: the durable queue `concierge.jobs` (durable, not exclusive, no arguments, persistent messages), the job message fields, `serverId` only with `CONCIERGE_NOTIFY` on or only, the row inserted as `queued` before the publish (a failed publish marks it failed and answers 503), the table's 20 columns, the direct exchange `concierge.results` with a private queue per server (30 s message TTL), 200 for `done` and 502 for `failed`, the 15 s wait, the shapes of both tool endpoints with their 404, 400, 429 and 503 answers. One bug was found (the busiest-day query, 1.8). Two small gaps: the user sees a WebSocket event `failed` (code 502) that section 6 of the handshake does not list, and a recap is forwarded with whatever question and ids the client sent although the handshake says they are ignored.
- **Deployed:** `CONCIERGE_NOTIFY=on` on all four servers; the queue and one result queue per server exist in RabbitMQ.
- **The agent in the repository is not functional.** `ski-agent` (a teammate's) imports a package `ski_agent.contracts` that does not exist (11 imports), so nothing imports; it has no consumer for `concierge.jobs`, no reads or writes of `concierge_job`, no answer message to `concierge.results`, no client for the model, no entry point and no deploy files. What exists is good work on the pieces around them: the tool client and registry (paths match the server), retries, a circuit breaker and deadlines, an LLM tool-calling loop with a context builder, conversation history, resort-information retrieval and a recap handler, with unit tests against fakes. It also describes its own `POST /concierge/jobs` with an event stream, which duplicates the server's front door. Until a worker is written, a question over `/concierge-ws` times out after 15 s. The agent and model nodes do not exist yet; the 

---

## 6. Cross-cutting

### 6.1 Consistency model
Write-behind, so reads are eventually consistent: a lag of 0.2 to 0.5 s normally and tens of seconds in a stall (1.2). Decided and documented.

### 6.2 Where a swipe can be lost
Broker restart or drop-head (2.2), consumer crash between ack and flush (3.1), database crash with `synchronous_commit = off` (4.2). Each has a reason and a stated cost; the broker case is argued in 2.6.
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

I now have the full picture. Before changing anything, I'm checking what can run locally: the real agent code is in `main` now, so I'd like to test against it instead of my sample data.

<details><summary>Tool call: Bash — Check Python versions, agent packages and local stack pieces</summary>

```bash
bash <<'EOF'
for p in python3 python3.11 python3.12 python3.13 python3.14 /opt/homebrew/bin/python3 /opt/homebrew/bin/python3.1?; do command -v $p >/dev/null && echo "$p $($p -V 2>&1) $(command -v $p)"; done | sort -u
echo "--- agent packages per interpreter"
for p in $(ls /opt/homebrew/bin/python3.1? /usr/bin/python3 /usr/local/bin/python3* ~/.pyenv/versions/*/bin/python3 ~/miniconda3/bin/python ~/anaconda3/bin/python 2>/dev/null | grep -v config); do
 echo "$p: $($p - <<'PY' 2>/dev/null
import importlib.util as u
print({m: bool(u.find_spec(m)) for m in ["aio_pika","psycopg","psycopg_pool","psycopg2","httpx","pydantic","requests","fastembed","pytest","websockets","fastapi","numpy"]})
PY
)"; done
which uv pipx; ls ~/.cache/fastembed ~/Library/Caches/pip ~/.cache/uv 2>/dev/null | head
find ~/Desktop/NEU_CSA -maxdepth 6 -name pyvenv.cfg 2>/dev/null | head
ls ~/.m2/repository 2>/dev/null | head -3; ls ~/skitrak-local
docker info --format '{{.ServerVersion}}' 2>&1 | head -1
ls ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/data/aws ~/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter/data/* | head -20
EOF
```

Result:

```text
/opt/homebrew/bin/python3 Python 3.15.2 /opt/homebrew/bin/python3
/opt/homebrew/bin/python3.13 Python 3.13.1 /opt/homebrew/bin/python3.13
/opt/homebrew/bin/python3.15 Python 3.15.2 /opt/homebrew/bin/python3.15
python3 Python 3.15.2 /opt/homebrew/bin/python3
python3.12 Python 3.12.8 /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12
python3.13 Python 3.13.1 /opt/homebrew/bin/python3.13
--- agent packages per interpreter
/opt/homebrew/bin/python3.13: {'aio_pika': False, 'psycopg': False, 'psycopg_pool': False, 'psycopg2': False, 'httpx': False, 'pydantic': False, 'requests': False, 'fastembed': False, 'pytest': False, 'websockets': False, 'fastapi': False, 'numpy': True}
/opt/homebrew/bin/python3.15: {'aio_pika': False, 'psycopg': False, 'psycopg_pool': False, 'psycopg2': False, 'httpx': False, 'pydantic': False, 'requests': False, 'fastembed': False, 'pytest': False, 'websockets': False, 'fastapi': False, 'numpy': False}
/usr/bin/python3: {'aio_pika': False, 'psycopg': False, 'psycopg_pool': False, 'psycopg2': False, 'httpx': False, 'pydantic': False, 'requests': False, 'fastembed': False, 'pytest': False, 'websockets': False, 'fastapi': False, 'numpy': False}
/usr/local/bin/python3: {'aio_pika': False, 'psycopg': False, 'psycopg_pool': False, 'psycopg2': False, 'httpx': False, 'pydantic': False, 'requests': False, 'fastembed': False, 'pytest': True, 'websockets': False, 'fastapi': False, 'numpy': True}
/usr/local/bin/python3-intel64: {'aio_pika': False, 'psycopg': False, 'psycopg_pool': False, 'psycopg2': False, 'httpx': False, 'pydantic': False, 'requests': False, 'fastembed': False, 'pytest': True, 'websockets': False, 'fastapi': False, 'numpy': True}
/usr/local/bin/python3.12: {'aio_pika': False, 'psycopg': False, 'psycopg_pool': False, 'psycopg2': False, 'httpx': False, 'pydantic': False, 'requests': False, 'fastembed': False, 'pytest': False, 'websockets': False, 'fastapi': False, 'numpy': False}
/usr/local/bin/python3.12-intel64: {'aio_pika': False, 'psycopg': False, 'psycopg_pool': False, 'psycopg2': False, 'httpx': False, 'pydantic': False, 'requests': False, 'fastembed': False, 'pytest': False, 'websockets': False, 'fastapi': False, 'numpy': False}
/usr/local/bin/python3.13: {'aio_pika': False, 'psycopg': False, 'psycopg_pool': False, 'psycopg2': False, 'httpx': False, 'pydantic': False, 'requests': False, 'fastembed': False, 'pytest': True, 'websockets': False, 'fastapi': False, 'numpy': True}
/usr/local/bin/python3.13-intel64: {'aio_pika': False, 'psycopg': False, 'psycopg_pool': False, 'psycopg2': False, 'httpx': False, 'pydantic': False, 'requests': False, 'fastembed': False, 'pytest': True, 'websockets': False, 'fastapi': False, 'numpy': True}
/usr/local/bin/python3.13t: 
/usr/local/bin/python3.13t-intel64: 
/usr/local/bin/python3t: 
/usr/local/bin/python3t-intel64: 
~/.local/bin/uv
~/.cache/uv:
CACHEDIR.TAG
archive-v0
builds-v0
environments-v2
interpreter-v4
sdists-v9
simple-v21
wheels-v6

~/Desktop/NEU_CSA/cs6140/Assignment/Assignment_1/.venv/pyvenv.cfg
~/Desktop/NEU_CSA/cs6140/6140_final_project/.venv/pyvenv.cfg
~/Desktop/NEU_CSA/NEU CSA 24 Fall/CS5001 Sarita/Final Project/Final_Project_free move version/.venv/pyvenv.cfg
~/Desktop/NEU_CSA/cs6180/.venv/pyvenv.cfg
~/Desktop/NEU_CSA/cs6650/Assignment_1/docs/.venv/pyvenv.cfg
~/Desktop/NEU_CSA/cs6650/Assignment_1/.venv/pyvenv.cfg
~/Desktop/NEU_CSA/cs6650/Assignment_3/docs/.venv/pyvenv.cfg
~/Desktop/NEU_CSA/cs6650/assignment_1_copy/Assignment_1_personal_copy/docs/.venv/pyvenv.cfg
~/Desktop/NEU_CSA/cs6650/assignment_1_copy/Assignment_1_personal_copy/.venv/pyvenv.cfg
antlr
aopalliance
asm
apache-jmeter-5.6.3
apache-tomcat-9.0.125
backup-local-aws.env
backup-local.env
backup-pg16.env
backups
backups-pg16
consumer.env
downloads
fake-s3
local.env
logs
pgdata
restore-results
restore-results-pg16

~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/data/aws:
concierge_questions.csv

~/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter/data/aws:
manifest.json
preload.csv
requests.csv

~/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter/data/local:
manifest.json
preload.csv
requests.csv
```

</details>

<details><summary>Tool call: Bash — Read server settings, the job endpoint, test fakes and the assignment&#x27;s agent section</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && cat ski-server/deploy/setenv.sh.example | grep -v -i -E 'password' ; cat ski-server/src/main/java/ConciergeServlet.java | sed -n 1,140p; cat ski-agent/src/ski_agent/concierge-service/tests/fakes.py | head -120; cat ski-agent/src/ski_agent/concierge-service/app/memory/concierge_schema.sql; git status --short | head; grep -n -i -E 'concierge|agent|recap|p50|p95|queue depth|friend|follow|mock' ~/Downloads/assignment4.md | cut -c1-400 | head -80
```

Result:

```text
#!/bin/bash
# Copy to /opt/tomcat9/bin/setenv.sh on every ingest node and `chmod +x` it.
# catalina.sh runs it at startup, so Tomcat (and the servlet) read these variables.

# broker (use the broker's PRIVATE ip)
export RABBITMQ_HOST=<BROKER_PRIVATE_IP>
export RABBITMQ_USER=ski
# optional: channels in the publishing pool of this server (default 200)
# export CHANNEL_POOL_SIZE=200

# database, used only by the READ endpoints (GET /skiers/{id}/stats, GET /metrics); ingest never touches it
export DB_URL=jdbc:postgresql://<DB_PRIVATE_IP>:5432/ski
export DB_USER=ski
# connection pool per node. Chosen by the pool experiment: 2/5/10 gave 1744/2365/2755 reads/s, but at 10 the consumer fell
# 21 s behind (reads and writes share one small database). 5 per node + 3 in the consumer = 23 connections.
# export DB_POOL_SIZE=5       # default 5

# rate limits per client address (token bucket, per node); exceeding gives 429 + Retry-After
# export STATS_RATE_PER_SEC=50 ; export STATS_RATE_BURST=100       # GET /skiers/{id}/stats
# export METRICS_RATE_PER_SEC=2 ; export METRICS_RATE_BURST=5      # GET /metrics (about ten queries per call)

# read-path circuit breaker (constants in util/StatsDao.java): opens after 5 failed connection attempts in a row,
# stays open 5 s (503 + Retry-After: 5), then one trial; connection timeout 2 s.
# result cache TTLs (util/StatsDao.java): leaderboard 1 s, active skiers 5 s.

# Shared result cache in Redis (the ski-redis node), use its PRIVATE ip. Set the same on every ingest node.
#   With REDIS_HOST set, the three caches (stats, leaderboard 1 s, active skiers 5 s) live in Redis: one shared copy for all nodes, and a
#   Tomcat restart does not empty it. Without it each node keeps its own in-memory copy (the old behavior).
#   Redis is only a cache: if it is down or slow (200 ms timeout, breaker after 3 failures) the server reads PostgreSQL as before.
#   GET /metrics -> cache shows "backend", "redisBreaker", "redisErrors" and "redisSkipped".
export REDIS_HOST=<REDIS_PRIVATE_IP>
# export REDIS_PORT=6379
# export REDIS_POOL_SIZE=16     # connections to Redis per node

# Switch: cache of GET /skiers/{id}/stats (per node, keyed by skier id).
#   0 (default) = off: every request reads PostgreSQL.   5000 = an answer is reused for 5 s (it may be up to 5 s old).
# Set it the same on every ingest node, then restart Tomcat. The counters are in GET /metrics -> cache.skierStatsHits / Misses.
# export STATS_CACHE_TTL_MS=0
# export STATS_CACHE_MAX=20000   # entries per node; when full the cache is emptied (about 20,000 x a few KB)
# The other two result caches have their own switches, in milliseconds, 0 = off (they are on by default):
#   LEADERBOARD_CACHE_TTL_MS  GET /resorts/{id}/leaderboard (and the leaderboard in /metrics); default 1000
#   ACTIVE_CACHE_TTL_MS       the "active skiers" count in /metrics; default 5000
# A longer value means fewer database queries and an answer that is up to that old. Set the same on every ingest node, then restart Tomcat.
# export LEADERBOARD_CACHE_TTL_MS=1000
# export ACTIVE_CACHE_TTL_MS=5000

# ---------------------------------------------------------------------------------------------------------
# The concierge (questions over /concierge-ws; read-only GET /concierge/{jobId}) and the leaderboard tool
# ---------------------------------------------------------------------------------------------------------
# the servers only accept jobs, hold the waiting requests and read the results; the agent node protects the model call.
# how long a waiting request is held before it answers 504 (with the job id). Keep it above the agent's AGENT_SLA_MS (12000) and below the
# load balancer idle timeout (120 s in deploy/alb_setup.md; 60 s is the default).
# export CONCIERGE_WAIT_MS=15000
# how often this server looks for finished jobs (one query for all its waiting requests)
# export CONCIERGE_POLL_MS=150
# Optimization switch: the agent sends the finished answer to the server that holds the request ("job done" notification).
#   off (default): the server finds the answer by polling the job table (CONCIERGE_POLL_MS).
#   on: the server puts its id in the job message, listens on its own result queue, and answers the moment the agent's message
#       arrives; the poll becomes a slow fallback (CONCIERGE_FALLBACK_POLL_MS). A lost message costs only that delay.
#   only: like on, but the server NEVER reads the job table: the answer is the agent's message, the poll is off. If the message is
#       lost (broker down, server restarted, message older than 30 s) the server reads that ONE job row when the wait runs out
#       (CONCIERGE_WAIT_MS) and answers from it if the agent has finished; otherwise 504 with the job id, and GET /concierge/{jobId} later. The agent writes the row first, then sends the message,
#       and the message carries the whole answer.
# Set it the same on every ingest node, then restart Tomcat. GET /concierge/status shows "notify" and the counters.
export CONCIERGE_NOTIFY=on   # chosen for the deployment; the code default is off
# export CONCIERGE_FALLBACK_POLL_MS=1000
# at most this many requests may wait at once on one server (WebSocket questions); more get 503 + Retry-After
# export CONCIERGE_MAX_WAITING=200
# the WebSocket front door ws://<host>/ski-servlet/concierge-ws: at most this many open questions per connection (more get an error 429),
# and the server pings every connection this often, in seconds, so the load balancer's idle timeout does not close it (0 = no pings)
# export CONCIERGE_WS_MAX_INFLIGHT=5
# export CONCIERGE_WS_PING_SEC=55
# a full job queue (messages in concierge.jobs) gets 503 + Retry-After
# export CONCIERGE_QUEUE_MAX=2000
# per client address and node: 429 above this (raise it for the load test, the whole test comes from one address)
# export CONCIERGE_RATE_PER_SEC=50 ; export CONCIERGE_RATE_BURST=100
# own small pools, separate from the stats pool and from the swipe channels: a flood of concierge requests cannot starve them
# export CONCIERGE_DB_POOL=3 ; export CONCIERGE_CHANNELS=10
# GET /resorts/{id}/leaderboard
# export RESORT_RATE_PER_SEC=50 ; export RESORT_RATE_BURST=100
import com.google.gson.Gson;
import model.ResponseMsg;
import util.ConciergeService;

import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.SQLException;
import java.util.Map;

/**
 * Read-only HTTP side of the SkiTrak Concierge. Questions are asked only over the WebSocket (ConciergeSocket, /concierge-ws);
 * there is no POST /concierge. This servlet starts and stops ConciergeService (the socket uses it too) and serves:
 *
 *   GET /concierge/{jobId}   the job row (status queued / running / done / failed), e.g. to read a late answer after a "timeout" event
 *   GET /concierge/status    queue depth and the waiter's counters
 */
public class ConciergeServlet extends HttpServlet {
    private final Gson gson = new Gson();

    @Override
    public void init() throws ServletException {
        ConciergeService.start();
    }

    @Override
    public void destroy() {
        ConciergeService.stop();
    }

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse res) throws ServletException, IOException {
        res.setContentType("application/json");
        res.setCharacterEncoding("UTF-8");
        ConciergeService svc = ConciergeService.get();
        String path = req.getPathInfo();
        if (svc == null) {
            send(res, 503, new ResponseMsg("concierge not configured"));
            return;
        }
        if (path != null && path.equals("/status")) {
            send(res, 200, svc.status());
            return;
        }
        if (!svc.ready()) {
            send(res, 503, new ResponseMsg("concierge not configured"));
            return;
        }
        if (path == null || path.length() < 2 || path.indexOf('/', 1) >= 0) {
            send(res, 404, new ResponseMsg("GET /concierge/{jobId}"));
            return;
        }
        try {
            Map<String, Object> job = svc.store().get(path.substring(1));
            if (job == null) {
                send(res, 404, new ResponseMsg("no such job"));
                return;
            }
            send(res, 200, job);
        } catch (SQLException e) {
            res.setHeader("Retry-After", "2");
            send(res, 503, new ResponseMsg("database unavailable"));
        }
    }

    private void send(HttpServletResponse res, int status, Object body) throws IOException {
        res.setStatus(status);
        res.getWriter().write(gson.toJson(body));
    }
}
"""TEST-ONLY doubles.

None of these is a production LLM client or Mock LLM integration.
They exist so the Concierge agent loop can be tested deterministically
without the teammates' shared infrastructure.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, Awaitable, Callable, Union

from app.agent.llm import ChatMessage, LLMReply, TokenUsage, ToolCall

ScriptStep = Union[LLMReply, Exception, Callable[[], Awaitable[LLMReply]]]


def tool_call(name: str, args: dict[str, Any] | str = "{}", call_id: str | None = None) -> ToolCall:
    raw = args if isinstance(args, str) else json.dumps(args)
    return ToolCall(id=call_id or f"call_{name}", name=name, arguments=raw)


def final(text: str = "[TEST ANSWER]", prompt_tokens: int = 10, completion_tokens: int = 5) -> LLMReply:
    return LLMReply(content=text, finish_reason="stop",
                    usage=TokenUsage(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens))


def calls(*tool_calls: ToolCall) -> LLMReply:
    return LLMReply(tool_calls=list(tool_calls), finish_reason="tool_calls",
                    usage=TokenUsage(prompt_tokens=10, completion_tokens=2))


class ScriptedLLM:
    """Plays back a fixed sequence of replies; records what each round received.

    Stands in for a real tool-calling LLM behind the shared Gateway, so tests
    can drive exact multi-round / multi-tool behaviour.
    """

    def __init__(self, *steps: ScriptStep, repeat_last: bool = False) -> None:
        self.steps = list(steps)
        self.repeat_last = repeat_last
        self.received: list[list[ChatMessage]] = []
        self.tools_received: list[list[dict[str, Any]]] = []

    async def complete(self, messages, tools) -> LLMReply:
        self.received.append([m.model_copy(deep=True) for m in messages])
        self.tools_received.append(tools)
        index = len(self.received) - 1
        if index >= len(self.steps):
            if not self.repeat_last:
                raise AssertionError("ScriptedLLM called more times than scripted")
            index = len(self.steps) - 1
        step = self.steps[index]
        if isinstance(step, Exception):
            raise step
        if callable(step):
            return await step()
        return step


def slow(reply: LLMReply, seconds: float) -> Callable[[], Awaitable[LLMReply]]:
    async def _step() -> LLMReply:
        await asyncio.sleep(seconds)
        return reply
    return _step


class HashingEmbedder:
    """TEST-ONLY deterministic Embedder: hashed bag of words, 384 dimensions, unit length.

    Texts sharing words get similar vectors, so ranking is predictable without the
    real model. ``calls`` counts embedded texts (to check what was re-embedded).
    """

    model_name = "test/hashing-bow-384"
    dimensions = 384

    def __init__(self) -> None:
        self.calls = 0

    def _vector(self, text: str) -> list[float]:
        import hashlib
        import re
        vec = [0.0] * self.dimensions
        for word in re.findall(r"[a-z0-9]+", text.lower()):
            h = int.from_bytes(hashlib.sha256(word.encode()).digest()[:4], "big")
            vec[h % self.dimensions] += 1.0
        norm = sum(x * x for x in vec) ** 0.5
        return [x / norm for x in vec] if norm else vec

    def embed_documents(self, texts):
        self.calls += len(texts)
        return [self._vector(t) for t in texts]

    def embed_query(self, text):
        return self.embed_documents([text])[0]
-- Concierge Conversation History: PostgreSQL schema (database `ski`, schema `concierge`).
-- Owned by the Python Concierge service. It does not touch the Java-owned tables (skier_day, ...,
-- concierge_job) and has no foreign key to them: job_id is only a logical link to concierge_job.
-- PostgresConversationHistory runs this file at startup (CREATE ... IF NOT EXISTS, the same convention as
-- the Java consumer and servlet), so applying it by hand is optional:
--   docker exec -i pg psql -U ski -d ski < concierge_schema.sql

CREATE SCHEMA IF NOT EXISTS concierge;

-- One row per conversation. skier_id is INT like the Java tables; the owner never changes.
CREATE TABLE IF NOT EXISTS concierge.conversations (
    id         TEXT        PRIMARY KEY,
    skier_id   INT         NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- User-facing turns only: the question and the final answer of each completed job.
-- (conversation_id, job_id, role) is the idempotency key: a retried job cannot add a second copy.
CREATE TABLE IF NOT EXISTS concierge.conversation_messages (
    id              BIGSERIAL   PRIMARY KEY,
    conversation_id TEXT        NOT NULL,
    job_id          TEXT        NOT NULL,
    role            VARCHAR(20) NOT NULL,
    content         TEXT        NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT conversation_messages_conversation_fk
        FOREIGN KEY (conversation_id) REFERENCES concierge.conversations (id),
    CONSTRAINT conversation_messages_role_check CHECK (role IN ('user', 'assistant')),
    CONSTRAINT conversation_messages_turn_unique UNIQUE (conversation_id, job_id, role)
);

-- Most recent N messages of one conversation: reads only the first N index entries.
CREATE INDEX IF NOT EXISTS conversation_messages_recent
    ON concierge.conversation_messages (conversation_id, id DESC);
?? ski-client/jmeter/results/concierge_answer_path_selfcheck_20261214T055412Z/
?? ski-client/jmeter/results/concierge_end_check2_20261214T062644Z/
?? ski-client/jmeter/results/concierge_example_healthy_20261214T062721Z/
?? ski-client/jmeter/results/concierge_example_rate-limited_20261214T063047Z/
?? ski-client/jmeter/results/concierge_example_slow_20261214T062859Z/
?? ski-client/jmeter/results/concierge_interrupt_check_20261214T055326Z/
?? ski-client/jmeter/results/concierge_no_agent_check_20261214T055049Z/
?? ski-client/jmeter/results/concierge_short_wait_check_20261214T055239Z/
?? ski-client/jmeter/results/superseded/
1:# CS6650 Assignment 4: Optimization and an Agentic Feature (Group Assignment)
5:Working in **groups of 4**, you will (Part A) select the best-performing SkiTrak implementation from your group and optimize it, and (Part B) extend it with an **agentic AI feature** — the SkiTrak concierge — treating the LLM as one more component in a distributed system.
38:## Part B: The SkiTrak Concierge — an Agentic Feature (20 points)
40:Build an **agent endpoint** that answers a skier's natural-language questions about their day and their resort — e.g., *"How did I do today, and which lift should I hit next to beat my friend Sam?"*
42:The agent answers by running a short loop: it calls the **existing SkiTrak services as tools** (the Assignment 3 stats API, the resort leaderboard) and does **retrieval** over a small resort-info corpus (lift descriptions, trail difficulty, hours), then composes an answer. There is also an end-of-day **recap** agent that generates a personalized summary per skier ("You skied 14,000 vertical fee
44:**Use the provided Mock LLM** (`tools/mock-llm/`) as your inference endpoint. It mimics an OpenAI-style API with configurable latency, error rate, rate-limiting, and token cost. Pointing at a real model is an optional bonus; the mock is the graded target so everyone's numbers are comparable.
50:- A concierge request must not block a request thread for the full multi-second generation. Put the agent run behind a **queue / async job** and return a job handle or stream the result. (Weeks 6, 12.)
61:- Retrieval over the resort-info corpus (a simple keyword index is fine; a vector store is a bonus — Week 9). State how the agent's context is assembled and bounded (context-window limits).
65:- Drive concierge requests under load. Report **p50/p95/p99 latency**, **queue depth over time**, and **cost per 1,000 requests** (from the mock's token usage).
66:- Then **degrade the model** using the mock's knobs (`MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000`, and separately `MOCK_LLM_RATE_LIMIT_RATE=0.3`) and show that your timeouts, circuit breaker, and fallback keep the system stable. Include before/after graphs.
88:**Part B — Agentic Feature (20 points)**
90:- Correct agent loop: tool calls to SkiTrak services + retrieval, async LLM integration (6)
95:Include screenshots of JMeter results, system metrics, and the mock-LLM degradation runs. Appendices may contain extra graphs.
151:- **Concierge (Part B):** ramp concierge requests while the mock LLM is healthy, then rerun with the degraded-model settings
153:For each: average and p95/p99 response times, throughput, error rate, and resource utilization.
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — See which agent packages are cached and what would be downloaded (no install)</summary>

```bash
cd <scratch folder> && mkdir -p agentcheck && cd agentcheck && uv venv --offline --python 3.12 .venv 2>&1 | tail -2; printf '%s\n' 'requests>=2.31' 'httpx==0.29.0' 'pydantic==2.14.4' 'psycopg2-binary>=2.9' 'psycopg[binary]>=3.2' 'psycopg-pool>=3.2' 'aio-pika>=10,<11' 'typing_extensions>=4.0' 'pytest==9.2.0' 'pytest-asyncio==1.5.0' 'numpy' > req.txt; uv pip install --offline --dry-run --python .venv/bin/python -r req.txt 2>&1 | tail -15; echo; uv pip install --dry-run --python .venv/bin/python -r req.txt 2>&1 | tail -40; grep -rn "^import numpy\|^from numpy\|import numpy" ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent/src | head
```

Result:

```text
Creating virtual environment at: .venv
Activate with: source .venv/bin/activate
  × No solution found when resolving dependencies:
  ╰─▶ Because there is no version of httpx==0.29.0 and you require
      httpx==0.29.0, we can conclude that your requirements are unsatisfiable.

Resolved 31 packages in 824ms
Would download 23 packages
Would install 31 packages
 + aio-pika==10.2.7
 + aiormq==7.2.6
 + annotated-types==0.8.0
 + anyio==4.16.0
 + certifi==2026.11.20
 + charset-normalizer==3.5.3
 + h11==0.16.0
 + httpcore==1.0.9
 + httpx==0.29.0
 + idna==3.22
 + iniconfig==2.3.1
 + multidict==7.3.0
 + numpy==2.5.5
 + packaging==26.4
 + pamqp==6.0.0
 + pluggy==1.7.0
 + propcache==0.5.4
 + psycopg==3.3.10
 + psycopg-binary==3.3.10
 + psycopg-pool==3.3.4
 + psycopg2-binary==2.9.13
 + pydantic==2.14.4
 + pydantic-core==2.50.5
 + pygments==2.21.0
 + pytest==9.2.0
 + pytest-asyncio==1.5.0
 + requests==2.34.2
 + typing-extensions==4.16.0
 + typing-inspection==0.4.5
 + urllib3==2.8.1
 + yarl==1.25.1
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Check the agent&#x27;s recap wording, known skiers and corpus topics</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && cat ski-agent/src/ski_agent/__init__.py ski-agent/src/ski_agent/recap/__init__.py | head; python3 - <<'EOF'
import sys; sys.path.insert(0,'ski-agent/src')
from ski_agent.recap.recap_template import facts_sentence
from ski_agent.recap.recap_facts import compute_facts
print(facts_sentence(compute_facts({"skierID":7,"totalRuns":1,"totalVertical":900,"favoriteLift":3,"favoriteLiftRuns":1,"perResortDay":[{"resortID":3,"dayID":222,"runs":1,"vertical":900}]},222)))
EOF
python3 - <<'EOF'
import csv,collections,os
for p in ("local","aws"):
    f=os.path.expanduser("~/Desktop/NEU_CSA/cs6650/Assignment_4/ski-client/jmeter/data/%s/preload.csv"%p)
    c=collections.defaultdict(list)
    for r in csv.DictReader(open(f)): c[int(r["skier"])].append(int(r["resort"]))
    print(p,{s:(len(c[s]),len(set(c[s]))) for s in (7,42,101,102,103,222)})
EOF
python3 - <<'EOF'
import json,glob
for f in sorted(glob.glob('ski-agent/src/ski_agent/concierge-service/data/resort_corpus/*.json'))[:2]:
    d=json.load(open(f)); docs=d if isinstance(d,list) else d.get("documents",d)
    print(f.split('/')[-1], type(d).__name__, len(docs)); 
    for x in (docs if isinstance(docs,list) else [])[:60]:
        if x.get("document_type") in ("hours","trail","general"): print("  ",x.get("document_type"),x.get("title"))
EOF
```

Result:

```text
On day 222 you skied 900 vertical feet across 1 run at resort 3; your favorite lift is Lift 3 (1 run). Season so far: 900 vertical feet and 1 run over 1 day; your best day was day 222 with 900 feet.
local {7: (15, 7), 42: (13, 9), 101: (9, 6), 102: (9, 5), 103: (9, 7), 222: (11, 7)}
aws {7: (11, 7), 42: (7, 5), 101: (7, 4), 102: (5, 4), 103: (6, 4), 222: (8, 7)}
global.json dict 1
   general About the SkiTrak sample resort corpus
resort_1.json dict 52
   trail Green Valley Trail
   trail Bunny Meadow
   trail Cedar Loop
   trail Ridgeline
   trail Aspen Glade
   trail Fox Run
   trail Widow's Peak
   trail Avalanche Chute
   hours Lift operating hours
   hours Night skiing and holiday hours
   general Pine Hollow resort overview
   general Pine Hollow tickets, lessons and rentals
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Write the post-run checker&#x27;s tests and watch them fail</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && cat > test_post_checks.py <<'EOF'
#!/usr/bin/env python3
"""
Regression test of check_post_run.py, the checks after a measured run (a second; no JMeter, server or database needed):

  python3 test_post_checks.py

Builds post/ folders by hand, as run_concierge.sh leaves them, and checks the verdict. The recap texts are written by the
agent's own code (ski-agent/src/ski_agent/recap), so this also fails when the agent's wording changes and the checker can
no longer read it. Exit status 0 if every case passes.
"""
import copy
import csv
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "ski-agent", "src"))
from ski_agent.recap.recap_facts import compute_facts          # noqa: E402
from ski_agent.recap.recap_template import facts_sentence, no_rides_text   # noqa: E402

CONV = "0b6f0000-1111-4222-8333-444455556666"
OTHER = "99990000-1111-4222-8333-444455556666"
STATS = {"skierID": 7, "totalRuns": 12, "totalVertical": 15400, "favoriteLift": 12, "favoriteLiftRuns": 4,
         "perResortDay": [{"resortID": 3, "dayID": 222, "runs": 7, "vertical": 9000},
                          {"resortID": 5, "dayID": 222, "runs": 3, "vertical": 4400},
                          {"resortID": 5, "dayID": 221, "runs": 2, "vertical": 2000}]}
ONE_RUN = {"skierID": 7, "totalRuns": 1, "totalVertical": 900, "favoriteLift": 3, "favoriteLiftRuns": 1,
           "perResortDay": [{"resortID": 3, "dayID": 222, "runs": 1, "vertical": 900}]}


def recap_text(stats):
    return facts_sentence(compute_facts(stats, max(r["dayID"] for r in stats["perResortDay"])))


def reply(rid, job, kind="ask", **more):
    r = {"requestId": rid, "event": "answer", "code": 200, "jobId": job, "kind": kind, "skierID": 7, "status": "done",
         "answer": "ANSWER " + job, "degraded": False, "fallbackReason": None, "llmCalls": 1}
    if kind == "ask":
        r["conversationId"] = CONV
    r.update(more)
    return r


def good():
    """What the files hold when everything works."""
    return {
        "first": {"request": {"requestId": "post-first", "kind": "ask", "skierID": 7, "question": "Q1"},
                  "reply": reply("post-first", "job-1"), "elapsed_ms": 1200},
        "followup": {"request": {"requestId": "post-followup", "kind": "ask", "skierID": 7, "conversationId": CONV, "question": "Q2"},
                     "reply": reply("post-followup", "job-2"), "elapsed_ms": 1300},
        "recap": {"request": {"requestId": "post-recap", "kind": "recap", "skierID": 7},
                  "reply": reply("post-recap", "job-3", "recap", answer=recap_text(STATS) + "\n\nWhat a day!"), "elapsed_ms": 1400},
        "stats": STATS, "stats_code": "200",
        # message id, job, role, content, saved (its transaction began), the job was picked up
        "history": [["1", "job-1", "user", "Q1", "5000", "1000"], ["2", "job-1", "assistant", "ANSWER job-1", "5000", "1000"],
                    ["3", "job-2", "user", "Q2", "9900", "9000"], ["4", "job-2", "assistant", "ANSWER job-2", "9900", "9000"]]}


def run_case(root, name, case):
    d = os.path.join(root, name)
    os.makedirs(os.path.join(d, "post"))
    for label in ("first", "followup", "recap"):
        if case.get(label) is not None:
            file = {"first": "post_first_question", "followup": "post_followup", "recap": "post_recap"}[label]
            json.dump(case[label], open(os.path.join(d, "post", file + ".json"), "w"))
    json.dump(case["stats"], open(os.path.join(d, "post", "stats.json"), "w"))
    open(os.path.join(d, "post", "stats_code"), "w").write(case["stats_code"])
    if case["history"] is not None:
        with open(os.path.join(d, "post", "history.csv"), "w", newline="") as f:
            csv.writer(f).writerows([["id", "job_id", "role", "content", "saved_ms", "started_ms"]] + case["history"])
    p = subprocess.run([sys.executable, os.path.join(HERE, "check_post_run.py"), d], capture_output=True, text=True)
    out = os.path.join(d, "post_checks.json")
    sample = os.path.join(d, "sample_recap.txt")
    return (p.returncode, json.load(open(out)) if os.path.exists(out) else {"verdict": None, "checks": []},
            open(os.path.join(d, "post_checks.md")).read() if os.path.exists(out) else p.stderr,
            open(sample).read() if os.path.exists(sample) else None)


def main():
    cases = []   # name, the files, wanted verdict, the checks that must not be PASS ({name start: result}), text in post_checks.md, sample saved?

    def case(name, verdict, change=None, bad=None, text=None, sample=True):
        c = copy.deepcopy(good())
        if change:
            change(c)
        cases.append((name, c, verdict, bad or {}, text, sample))

    case("everything right", "PASS")
    case("one run: singular wording", "PASS", lambda c: c.update(
        stats=ONE_RUN, recap=dict(c["recap"], reply=reply("post-recap", "job-3", "recap", answer=recap_text(ONE_RUN)))))

    def wrong(field, value):
        def change(c):
            stats = dict(STATS, **{field: value})
            c["recap"]["reply"]["answer"] = recap_text(stats) + "\n\nWhat a day!"
        return change
    case("recap with a wrong season total", "FAIL", wrong("totalRuns", 13), {"recap matches": "FAIL"}, "season runs")
    case("recap with a wrong favorite lift", "FAIL", wrong("favoriteLift", 13), {"recap matches": "FAIL"}, "favorite lift")
    case("recap that leaves the facts out", "FAIL", lambda c: c["recap"]["reply"].update(answer="You had a great day!"),
         {"recap matches": "FAIL"}, "not stated")
    case("other numbers in the model's paragraph are only noted", "PASS", lambda c: c["recap"]["reply"].update(
        answer=recap_text(STATS) + "\n\nYou skied 14,250 feet!"), None, "14,250")
    case("degraded recap: the facts alone", "PASS", lambda c: c["recap"]["reply"].update(
        answer=recap_text(STATS), degraded=True, fallbackReason="llm_timeout", llmCalls=0), None, "llm_timeout")
    case("stored recap: no model call", "PASS", lambda c: c["recap"]["reply"].update(llmCalls=0), None, "stored")
    case("recap timed out", "FAIL", lambda c: c["recap"].update(
        reply={"requestId": "post-recap", "event": "timeout", "code": 504, "jobId": "job-3"}), {"recap answered": "FAIL", "recap matches": "FAIL"}, "timeout", False)
    case("recap of a skier without rides", "FAIL", lambda c: (c.update(stats={"message": "no rides"}, stats_code="404"),
         c["recap"]["reply"].update(answer=no_rides_text(7))), {"recap matches": "FAIL"}, "404")

    case("follow-up in another conversation", "FAIL", lambda c: c["followup"]["reply"].update(conversationId=OTHER),
         {"follow-up stays": "FAIL"})
    case("first reply without a conversationId", "FAIL", lambda c: (c["first"]["reply"].pop("conversationId"), c.update(followup=None, history=None)),
         {"first question answered": "FAIL", "follow-up stays": "FAIL", "both turns": "WARN"})
    case("first question timed out: no follow-up", "FAIL", lambda c: (c["first"].update(
        reply={"requestId": "post-first", "event": "timeout", "code": 504, "jobId": "job-1", "conversationId": CONV}), c.update(followup=None, history=[])),
         {"first question answered": "FAIL", "follow-up stays": "FAIL", "both turns": "FAIL"})
    case("first turn saved too late for the follow-up", "FAIL", lambda c: [h.__setitem__(4, "9500") for h in c["history"][:2]],
         {"both turns": "FAIL"}, "after the follow-up")
    case("first turn not saved", "FAIL", lambda c: c.update(history=c["history"][2:]), {"both turns": "FAIL"})
    case("saved answer is not the one sent", "FAIL", lambda c: c["history"][1].__setitem__(3, "SOMETHING ELSE"), {"both turns": "FAIL"})
    case("history tables not readable", "PASS", lambda c: c.update(history=None), {"both turns": "WARN"})

    root = tempfile.mkdtemp(prefix="concierge_post_test_")
    passed = 0
    for i, (name, c, verdict, bad, text, want_sample) in enumerate(cases):
        rc, out, md, sample = run_case(root, "case%02d" % i, c)
        got_bad = {k["name"]: k["result"] for k in out["checks"] if k["result"] != "PASS"}
        problems = []
        if out["verdict"] != verdict or rc != (0 if verdict == "PASS" else 1):
            problems.append("verdict %s, exit %s" % (out["verdict"], rc))
        if len(got_bad) != len(bad) or any(not any(g.startswith(b) and r == res for g, res in got_bad.items()) for b, r in bad.items()):
            problems.append("not-PASS checks %s, want %s" % (got_bad, bad))
        if text and text not in md:
            problems.append("no '%s' in post_checks.md" % text)
        if want_sample and sample != c["recap"]["reply"]["answer"] + "\n" or not want_sample and sample is not None:
            problems.append("sample_recap.txt is %r" % (sample and sample[:60]))
        passed += not problems
        print("%s  %s%s" % ("FAIL" if problems else "PASS", name, ": " + "; ".join(problems) if problems else ""))
    print("%d of %d cases passed%s" % (passed, len(cases), "" if passed == len(cases) else " (folders in %s)" % root))
    if passed == len(cases):
        shutil.rmtree(root)
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
EOF
python3 test_post_checks.py; echo "exit $?"
```

Result:

```text
FAIL  everything right: verdict None, exit 2; sample_recap.txt is None
FAIL  one run: singular wording: verdict None, exit 2; sample_recap.txt is None
FAIL  recap with a wrong season total: verdict None, exit 2; not-PASS checks {}, want {'recap matches': 'FAIL'}; no 'season runs' in post_checks.md; sample_recap.txt is None
FAIL  recap with a wrong favorite lift: verdict None, exit 2; not-PASS checks {}, want {'recap matches': 'FAIL'}; no 'favorite lift' in post_checks.md; sample_recap.txt is None
FAIL  recap that leaves the facts out: verdict None, exit 2; not-PASS checks {}, want {'recap matches': 'FAIL'}; no 'not stated' in post_checks.md; sample_recap.txt is None
FAIL  other numbers in the model's paragraph are only noted: verdict None, exit 2; no '14,250' in post_checks.md; sample_recap.txt is None
FAIL  degraded recap: the facts alone: verdict None, exit 2; no 'llm_timeout' in post_checks.md; sample_recap.txt is None
FAIL  stored recap: no model call: verdict None, exit 2; no 'stored' in post_checks.md; sample_recap.txt is None
FAIL  recap timed out: verdict None, exit 2; not-PASS checks {}, want {'recap answered': 'FAIL', 'recap matches': 'FAIL'}; no 'timeout' in post_checks.md
FAIL  recap of a skier without rides: verdict None, exit 2; not-PASS checks {}, want {'recap matches': 'FAIL'}; no '404' in post_checks.md; sample_recap.txt is None
FAIL  follow-up in another conversation: verdict None, exit 2; not-PASS checks {}, want {'follow-up stays': 'FAIL'}; sample_recap.txt is None
FAIL  first reply without a conversationId: verdict None, exit 2; not-PASS checks {}, want {'first question answered': 'FAIL', 'follow-up stays': 'FAIL', 'both turns': 'WARN'}; sample_recap.txt is None
FAIL  first question timed out: no follow-up: verdict None, exit 2; not-PASS checks {}, want {'first question answered': 'FAIL', 'follow-up stays': 'FAIL', 'both turns': 'FAIL'}; sample_recap.txt is None
FAIL  first turn saved too late for the follow-up: verdict None, exit 2; not-PASS checks {}, want {'both turns': 'FAIL'}; no 'after the follow-up' in post_checks.md; sample_recap.txt is None
FAIL  first turn not saved: verdict None, exit 2; not-PASS checks {}, want {'both turns': 'FAIL'}; sample_recap.txt is None
FAIL  saved answer is not the one sent: verdict None, exit 2; not-PASS checks {}, want {'both turns': 'FAIL'}; sample_recap.txt is None
FAIL  history tables not readable: verdict None, exit 2; not-PASS checks {}, want {'both turns': 'WARN'}; sample_recap.txt is None
0 of 17 cases passed (folders in <temp folder>/concierge_post_test_ggqklaiw)
exit 1
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Write the post-run checker and run its tests</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && cat > check_post_run.py <<'EOF'
#!/usr/bin/env python3
"""
Checks after a measured concierge run: a two-turn conversation and one sample recap (run_concierge.sh calls it):

  python3 check_post_run.py RUN_DIR

Reads RUN_DIR/post/, written by post_checks.jmx and run_concierge.sh:
  post_first_question.json, post_followup.json, post_recap.json    {"request", "reply", "elapsed_ms"} of each message
  stats.json, stats_code    GET /skiers/{id}/stats of the same skier, read just before the recap
  history.csv               the conversation's saved messages (concierge.conversation_messages), if they could be read
and writes post_checks.md/.json, and sample_recap.txt (the recap exactly as the user got it).

Two turns: the first question gets an answer and a conversationId; the follow-up, sent with that id, is answered in the
same conversation; the agent saved both turns, the first one before it picked up the follow-up (so it could load it).
Whether the model used the history is not visible here: that is in the agent's own logs.
Recap: every number in its facts (the first paragraph) must equal the skier's stats. The model's paragraph after it is
not checked; numbers in it that are not among the facts are listed.
None of this is part of the load-test numbers. Exit status: 0 the checks passed (or only warned), 1 one failed.
"""
import csv
import json
import os
import re
import sys

UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
N = r"(\d[\d,]*)"
# the agent's facts (ski-agent/src/ski_agent/recap/recap_template.py)
DAY = re.compile(r"On day (\d+) you skied %s vertical feet across %s runs? at resorts? (\d+(?:, \d+)*)" % (N, N))
LIFT = re.compile(r"favorite lift is (.+?) \(%s runs?\)" % N)
SEASON = re.compile(r"Season so far: %s vertical feet and %s runs? over %s days?" % (N, N, N))
BEST = re.compile(r"best day was day (\d+) with %s feet" % N)


def load(run, name):
    p = os.path.join(run, "post", name)
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except ValueError:
        return None


def num(text):
    return int(text.replace(",", ""))


def answered(x):
    r = (x or {}).get("reply") or {}
    return r.get("event") == "answer" and r.get("code") == 200 and bool(str(r.get("answer") or "").strip())


def got(x):
    """What came back, in a few words."""
    if x is None:
        return "not sent"
    r = x.get("reply")
    if not r:
        return "no final reply"
    if answered(x):
        how = "answer"
        if r.get("degraded"):
            how = "degraded answer (%s)" % r.get("fallbackReason")
        elif r.get("kind") == "recap" and r.get("llmCalls") == 0:
            how = "answer stored earlier for this skier and day (no model call)"
        return "%s in %d ms" % (how, x.get("elapsed_ms") or 0)
    return "%s %s: %s" % (r.get("event"), r.get("code"), r.get("error") or r.get("message") or "")


def expected_facts(stats):
    """The recap's facts, computed here from the stats endpoint's answer."""
    days = {}
    for r in stats["perResortDay"]:
        d = days.setdefault(r["dayID"], [0, 0, set()])
        d[0] += r["runs"]
        d[1] += r["vertical"]
        d[2].add(r["resortID"])
    last = max(days)
    best = min(days, key=lambda d: (-days[d][1], d))
    return [("day", last), ("day runs", days[last][0]), ("day vertical (ft)", days[last][1]), ("day resorts", sorted(days[last][2])),
            ("favorite lift", stats["favoriteLift"]), ("favorite lift runs", stats["favoriteLiftRuns"]),
            ("season runs", stats["totalRuns"]), ("season vertical (ft)", stats["totalVertical"]), ("season days", len(days)),
            ("best day", best), ("best day vertical (ft)", days[best][1])]


def stated_facts(text):
    out = {}
    m = DAY.search(text)
    if m:
        out.update({"day": int(m[1]), "day vertical (ft)": num(m[2]), "day runs": num(m[3]),
                    "day resorts": sorted(int(x) for x in m[4].split(", "))})
    m = LIFT.search(text)
    if m:
        lift = re.fullmatch(r"Lift (\d+)", m[1])
        out.update({"favorite lift": int(lift[1]) if lift else m[1], "favorite lift runs": num(m[2])})
    m = SEASON.search(text)
    if m:
        out.update({"season vertical (ft)": num(m[1]), "season runs": num(m[2]), "season days": num(m[3])})
    m = BEST.search(text)
    if m:
        out.update({"best day": int(m[1]), "best day vertical (ft)": num(m[2])})
    return out


def check_turns(first, follow, history):
    conv = ((first or {}).get("reply") or {}).get("conversationId")
    good_id = isinstance(conv, str) and UUID.fullmatch(conv) is not None
    yield ("first question answered, with a conversationId", "PASS" if answered(first) and good_id else "FAIL",
           got(first) + ("" if good_id else "; no conversationId in the reply (is the deployed server older than commit 88c8412?)"))
    if follow is None:
        yield "follow-up stays in the conversation", "FAIL", "not sent: it needs the first reply's conversationId"
    else:
        r = follow.get("reply") or {}
        wrong = []
        if not answered(follow):
            wrong.append("no answer")
        elif r.get("conversationId") != conv:
            wrong.append("its reply names another conversation")
        elif r.get("jobId") == first["reply"].get("jobId"):
            wrong.append("it repeats the first question's job")
        yield ("follow-up stays in the conversation", "FAIL" if wrong else "PASS",
               got(follow) + ("; " + ", ".join(wrong) if wrong else "; same skier, same conversationId, a job of its own"))
    name = "both turns saved, the first before the follow-up was picked up"
    if history is None:
        yield name, "WARN", "not checked: the agent's table concierge.conversation_messages could not be read"
        return
    if not answered(first) or not answered(follow):
        yield name, "FAIL", "%d messages saved; a turn without an answer is not saved" % len(history)
        return
    wrong = []
    for label, x in (("first", first), ("follow-up", follow)):
        rows = [(h["role"], h["content"]) for h in history if h["job_id"] == x["reply"].get("jobId")]
        want = [("user", x["request"]["question"]), ("assistant", x["reply"]["answer"])]
        if rows != want:
            wrong.append("the %s turn is %s" % (label, "not saved" if not rows else "saved with other text than was sent and answered"))
    if not wrong:
        saved = max(int(h["saved_ms"]) for h in history if h["job_id"] == first["reply"]["jobId"])
        started = next((int(h["started_ms"]) for h in history if h["job_id"] == follow["reply"]["jobId"] and h["started_ms"]), None)
        if started is None:
            wrong.append("the follow-up's job row has no start time")
        elif saved >= started:
            wrong.append("the first turn was saved %d ms after the follow-up was picked up: it was answered without it" % (saved - started))
    yield (name, "FAIL" if wrong else "PASS", "; ".join(wrong) if wrong else
           "4 messages; the first turn was saved %d ms before the follow-up was picked up" % (started - saved))


def check_recap(recap, stats, code):
    """-> the checks, and the lines of the fact table"""
    checks = [("recap answered", "PASS" if answered(recap) else "FAIL", got(recap))]
    name = "recap matches the skier's stats"
    if not answered(recap):
        return checks + [(name, "FAIL", "no recap to check")], []
    if code != "200" or not (stats or {}).get("perResortDay"):
        return checks + [(name, "FAIL", "GET /skiers/{id}/stats answered %s: not a skier with known rides. Load the test data, or "
                                        "choose another skier with --check-skier" % code)], []
    facts, _, narrative = recap["reply"]["answer"].partition("\n\n")
    said, want = stated_facts(facts), expected_facts(stats)
    table, wrong = [], []
    show = lambda v: ", ".join(map(str, v)) if isinstance(v, list) else "{:,}".format(v) if isinstance(v, int) else str(v)
    for fact, value in want:
        if fact not in said:
            result = "not stated"
        elif fact == "favorite lift" and isinstance(said[fact], str):
            result = "a name: not checked"
        else:
            result = "ok" if said[fact] == value else "WRONG"
        if result in ("not stated", "WRONG"):
            wrong.append("%s %s" % (fact, "not stated" if result == "not stated" else "%s instead of %s" % (show(said[fact]), show(value))))
        table.append("| %s | %s | %s | %s |" % (fact, show(said[fact]) if fact in said else "-", show(value), result))
    detail = "; ".join(wrong) if wrong else "all %d facts equal GET /skiers/{id}/stats" % len(want)
    if wrong and recap["reply"].get("llmCalls") == 0 and not recap["reply"].get("degraded"):
        detail += " (a recap stored earlier: the skier's stats may have changed since; choose another skier with --check-skier)"
    known = {n for _, v in want for n in (v if isinstance(v, list) else [v])}
    other = sorted({num(x) for x in re.findall(N, narrative)} - known)
    if other:
        detail += ". The model's paragraph also has %s, not in the stats" % ", ".join("{:,}".format(x) for x in other)
    return checks + [(name, "FAIL" if wrong else "PASS", detail)], table


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python3 check_post_run.py RUN_DIR")
    run = sys.argv[1]
    first, follow, recap = load(run, "post_first_question.json"), load(run, "post_followup.json"), load(run, "post_recap.json")
    stats = load(run, "stats.json")
    cp = os.path.join(run, "post", "stats_code")
    code = open(cp).read().strip() if os.path.exists(cp) else "nothing"
    hp = os.path.join(run, "post", "history.csv")
    history = list(csv.DictReader(open(hp, newline="", encoding="utf-8"))) if os.path.exists(hp) else None

    turns = list(check_turns(first, follow, history))
    recap_checks, table = check_recap(recap, stats, code)
    checks = turns + recap_checks
    verdict = "FAIL" if any(c[1] == "FAIL" for c in checks) else "PASS"
    sample = os.path.join(run, "sample_recap.txt")       # the agent team's analyze.py puts sample_recap* into its report
    if answered(recap):
        open(sample, "w", encoding="utf-8").write(recap["reply"]["answer"] + "\n")
    elif os.path.exists(sample):
        os.remove(sample)

    cell = lambda t: str(t).replace("|", "\\|").replace("\n", " ")
    quote = lambda t: ["> " + line for line in str(t).splitlines()]
    skier = ((recap or first or {}).get("request") or {}).get("skierID")
    md = ["# Checks after the measured run: %s" % verdict, "",
          "Sent after the load test had ended (skier %s); not part of its numbers." % skier, "",
          "| check | result | detail |", "|---|---|---|"] + ["| %s | %s | %s |" % tuple(map(cell, c)) for c in checks]
    md += ["", "## Two turns", ""]
    for x in (first, follow):
        if x:
            md += ["**%s**" % x["request"].get("question"), ""] + quote((x.get("reply") or {}).get("answer") if answered(x) else got(x)) + [""]
    md += ["## Sample recap", ""] + quote(recap["reply"]["answer"] if answered(recap) else got(recap))
    if table:
        md += ["", "| fact | recap | stats | |", "|---|---|---|---|"] + table
    open(os.path.join(run, "post_checks.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    json.dump({"verdict": verdict, "checks": [{"name": a, "result": b, "detail": c} for a, b, c in checks]},
              open(os.path.join(run, "post_checks.json"), "w"), indent=2)
    print("\n".join(md))
    return 1 if verdict == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
EOF
python3 test_post_checks.py; echo "exit $?"
```

Result:

```text
PASS  everything right
PASS  one run: singular wording
PASS  recap with a wrong season total
PASS  recap with a wrong favorite lift
PASS  recap that leaves the facts out
PASS  other numbers in the model's paragraph are only noted
PASS  degraded recap: the facts alone
PASS  stored recap: no model call
PASS  recap timed out
PASS  recap of a skier without rides
PASS  follow-up in another conversation
PASS  first reply without a conversationId
PASS  first question timed out: no follow-up
PASS  first turn saved too late for the follow-up
PASS  first turn not saved
PASS  saved answer is not the one sent
PASS  history tables not readable
17 of 17 cases passed
exit 0
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Write question and summary tests and watch them fail against the old code</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && cat > test_make_questions.py <<'EOF'
#!/usr/bin/env python3
"""
Regression test of make_questions.py, the load test's questions (a second; nothing else needed):

  python3 test_make_questions.py

The questions must be ask questions only, use only fields the server reads (checked against ski-server's ConciergeService),
say nothing about a friend, come out the same every time, and replace an older questions file. Exit status 0 if all pass.
"""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SERVICE = os.path.join(HERE, "..", "..", "..", "ski-server", "src", "main", "java", "util", "ConciergeService.java")
OLD_ROW = 'ask|"kind":"ask","skierID":5,"resortID":1,"dayID":222,"friendID":9,"question":"Did I ski more vertical than my friend today?"\n'


def make(path, *more):
    p = subprocess.run([sys.executable, os.path.join(HERE, "make_questions.py"), "--profile", "local", "--out", path, *more],
                       capture_output=True, text=True)
    return open(path).read() if os.path.exists(path) else "", p.stdout + p.stderr


def main():
    with tempfile.TemporaryDirectory(prefix="concierge_questions_test_") as d:
        path = os.path.join(d, "concierge_questions.csv")
        open(path, "w").write(OLD_ROW)
        text, said = make(path)
        again, said_again = make(path)
        other, _ = make(os.path.join(d, "second.csv"))
    rows = [line.split("|", 1) for line in text.splitlines()]
    try:
        messages = [json.loads("{%s}" % body) for _, body in rows]
    except ValueError:
        messages = []
    request = re.search(r"class Req \{(.*?)\n    \}", open(SERVICE).read(), re.S)
    fields = set(re.findall(r"public \w+ (\w+);", request[1])) if request else set()
    cases = [
        ("an older file (with friendID) is replaced, and the script says so", text != OLD_ROW and "replaced" in said),
        ("the second time nothing changes", text == again and "unchanged" in said_again),
        ("the same questions in every copy", text == other and len(rows) == 2000),
        ("ask questions only", bool(rows) and {k for k, _ in rows} == {"ask"} and {m.get("kind") for m in messages} == {"ask"}),
        ("no friend, in the fields or the text", bool(rows) and "friend" not in text.lower()),
        ("only fields the server reads", bool(messages) and "question" in fields and all(set(m) <= fields for m in messages)),
        ("each starts its own conversation (no conversationId)", bool(messages) and not any("conversationId" in m for m in messages)),
        ("valid for the server", bool(messages) and all(1 <= m["skierID"] <= 1000 and 1 <= m["resortID"] <= 10 and m["dayID"] == 222
                                                      and 0 < len(m["question"]) <= 500 for m in messages)),
    ]
    for name, ok in cases:
        print("%s  %s" % ("PASS" if ok else "FAIL", name))
    passed = sum(1 for _, ok in cases if ok)
    print("%d of %d cases passed" % (passed, len(cases)))
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
EOF
sed -i '' 's|ap.add_argument("--rows", type=int, default=2000)|ap.add_argument("--rows", type=int, default=2000)\n    ap.add_argument("--out", help=argparse.SUPPRESS)|' make_questions.py
python3 test_make_questions.py; echo "exit $?"; git checkout -q make_questions.py
python3 - <<'EOF'
p='test_summarize_concierge.py'; s=open(p).read()
s=s.replace('''def make_run(root, name, questions, jobs):
    """questions: (event, code, jobid) per measured question; jobs: (jobid, status) per row, or None for no jobs.csv"""''','''def make_run(root, name, questions, jobs, more_rows=(), reasons=None):
    """questions: (event, code, jobid) per measured question; jobs: (jobid, status) per row, or None for no jobs.csv;
    more_rows: (label, start in s, elapsed) of results that are not load questions; reasons: {jobid: (fallback_reason, error)}"""''')
s=s.replace('''                        event, code, "false" if event == "answer" else "", jobid or ""])
''','''                        event, code, "false" if event == "answer" else "", jobid or ""])
        for label, at_s, elapsed in more_rows:
            w.writerow([START + at_s * 1000, elapsed, label, "200", "true", "answer", "200", "false", "job-of-" + label])
''')
s=s.replace('''                w.writerow([jobid, "ask", status, "f", "", "", 1''','''                why = (reasons or {}).get(jobid, ("", ""))
                w.writerow([jobid, "ask", status, "t" if why[0] else "f", why[0], why[1], 1''')
s=s.replace('''    total = len(cases) + 1
''','''
    # rows after the load (post_*) and any recap are not load questions: the numbers must not change
    d = make_run(root, "with_post_rows", answered, [("job-%d" % i, "done") for i in range(4)],
                 [("post_first_question", 20, 9000), ("post_followup", 20, 9000), ("post_recap", 20, 9000), ("recap", 20, 9000)])
    s, _ = summarize(d)
    same = summarize(dirs["complete"])[0]
    ok = bool(s) and all(s.get(k) == same.get(k) for k in ("questions", "outcomes", "time_to_final_reply_ms", "jobs"))
    passed += ok
    print("%s  post_* and recap rows are not in the load numbers" % ("PASS" if ok else "FAIL"))

    # why answers were degraded and jobs failed, from the job rows
    d = make_run(root, "reasons", answered, [("job-0", "done"), ("job-1", "done"), ("job-2", "done"), ("job-3", "failed")],
                 reasons={"job-0": ("llm_timeout", ""), "job-1": ("llm_timeout", ""), "job-3": ("", "sla_expired_in_queue")})
    s, md = summarize(d)
    out = subprocess.run([sys.executable, os.path.join(HERE, "compare_concierge.py"), dirs["complete"], d], capture_output=True, text=True).stdout
    line = next((l for l in out.splitlines() if l.startswith("| job rows: reasons")), "")
    ok = (s.get("jobs", {}).get("reasons") == {"degraded: llm_timeout": 2, "failed: sla_expired_in_queue": 1}
          and "degraded: llm_timeout 2" in md and "sla_expired_in_queue 1" in line)
    passed += ok
    print("%s  reasons of degraded and failed jobs" % ("PASS" if ok else "FAIL"))
    total = len(cases) + 3
''')
open(p,'w').write(s)
EOF
python3 test_summarize_concierge.py; echo "exit $?"
```

Result:

```text
FAIL  an older file (with friendID) is replaced, and the script says so
FAIL  the second time nothing changes
FAIL  the same questions in every copy
PASS  ask questions only
FAIL  no friend, in the fields or the text
FAIL  only fields the server reads
PASS  each starts its own conversation (no conversationId)
PASS  valid for the server
3 of 8 cases passed
exit 1
PASS  complete
PASS  one_row_missing
PASS  no_job_rows_read
PASS  one_job_running
PASS  no_final_reply
PASS  refused_is_not_expected
PASS  comparison marks it
FAIL  post_* and recap rows are not in the load numbers
FAIL  reasons of degraded and failed jobs
7 of 9 cases passed (test folders in <temp folder>/concierge_summary_test_zdv4v4hn)
exit 1
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

The new cases fail for the right reasons (the older ones still pass). Now the question generator and the summary.

<details><summary>Tool call: Bash — Update the question generator, summary and comparison; run all three tests</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && cat > make_questions.py <<'EOF'
#!/usr/bin/env python3
"""
The questions of the concierge load test. The seed is fixed, so every run and every laptop gets the same file, and the
healthy, slow and rate-limited runs ask the same questions in the same order:

  python3 make_questions.py --profile local          # writes ../data/local/concierge_questions.csv
  python3 make_questions.py --profile aws

run_concierge.sh calls it before every run: an older file is replaced (do not edit the file, change the questions here).
run.json records its SHA-256, and compare_concierge.py warns when two runs asked different questions.

Each row is one message for the WebSocket /concierge-ws, without its requestId (JMeter adds a unique one):
  kind|body       kind is always ask (the sample label); body is the rest of the JSON message
with the fields the server reads: skierID, resortID, dayID and question. There is no conversationId, so each question
starts a conversation of its own. The skiers are the ones the JMeter test data loads on day 222 (profile local: skiers
1..1,000; aws: 1..50,000), and the questions are about what the agent has tools for: the skier's own stats, the resort's
leaderboard, and resort information.

Only random.Random.random() is used (its sequence for a seed is stable across Python versions, as in make_test_data.py).
"""
import argparse
import hashlib
import os
import json
import random

PROFILES = {"local": 1_000, "aws": 50_000}   # read skiers of make_test_data.py, day 222
DAY = 222
QUESTIONS = [
    "How did I do today?",                                          # get_skier_stats
    "How many runs and how much vertical did I ski today?",
    "What is my favorite lift?",
    "Where do I rank on the leaderboard today?",                    # get_resort_leaderboard
    "Which lift should I ride next to climb the leaderboard?",
    "When do the lifts open and close at this resort?",             # search_resort_info
    "Which trails at this resort are good for an intermediate skier?",
]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", choices=sorted(PROFILES), required=True)
    ap.add_argument("--rows", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=6650)
    ap.add_argument("--out", help="the file to write (default ../data/<profile>/concierge_questions.csv)")
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    below = lambda n: int(rnd.random() * n)      # 0 .. n-1
    lines = []
    for _ in range(a.rows):
        msg = {"kind": "ask", "skierID": 1 + below(PROFILES[a.profile]), "resortID": 1 + below(10), "dayID": DAY,
               "question": QUESTIONS[below(len(QUESTIONS))]}
        body = json.dumps(msg, separators=(",", ":"))[1:-1]   # without the braces: JMeter puts the requestId in front
        assert "|" not in body
        lines.append("ask|" + body)
    text = "\n".join(lines) + "\n"
    path = a.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", a.profile, "concierge_questions.csv")
    old = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    if text != old:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    print("%s: %d ask questions, skiers 1..%d, sha256 %s (%s)" % (
        os.path.normpath(path), len(lines), PROFILES[a.profile], hashlib.sha256(text.encode()).hexdigest(),
        "new" if old is None else "unchanged" if text == old else "replaced an older file with other questions"))


if __name__ == "__main__":
    main()
EOF
sed -i '' 's/^import os\nimport json$/X/' make_questions.py
python3 - <<'EOF'
p='make_questions.py'; s=open(p).read()
s=s.replace("import hashlib\nimport os\nimport json\nimport random","import hashlib\nimport json\nimport os\nimport random"); open(p,'w').write(s)

p='summarize_concierge.py'; s=open(p).read()
def rep(a,b,n=1):
    global s
    assert s.count(a)==n,(s.count(a),a); s=s.replace(a,b)
rep('''Measured: the questions SENT after the warm-up and before the end of the sending time; their replies may come later.
''','''Measured: the ask questions SENT after the warm-up and before the end of the sending time; their replies may come later.
Rows labelled post_* (the two-turn check and the sample recap after the load, check_post_run.py) are never counted.
''')
rep('''                (cost per 1,000 questions = the cost of the measured questions' jobs / their number x 1,000)
''','''                (cost per 1,000 questions = the cost of the measured questions' jobs / their number x 1,000), and why
                answers were degraded and jobs failed
''')
rep('''    questions = [r for r in rows if r["label"] in ("ask", "recap")]
''','''    questions = [r for r in rows if r["label"] == "ask"]
''')
rep('''    by_kind = {k: {"questions": len(rs), "answers": sum(1 for r in rs if outcome(r).startswith("answer")), "time_ms": dist(el(rs))}
               for k, rs in (("ask", [r for r in measured if r["label"] == "ask"]), ("recap", [r for r in measured if r["label"] == "recap"]))}
''','')
rep('''    unfinished = {s: stat.get(s, 0)''','''    reasons = {}
    for j in mine:
        why = "failed: " + (j["error"] or "no reason given") if j["status"] == "failed" else (
            "degraded: " + (j["fallback_reason"] or "no reason given") if j["degraded"] in ("t", "true") else None)
        if why:
            reasons[why] = reasons.get(why, 0) + 1
    unfinished = {s: stat.get(s, 0)''')
rep('''            "status": stat, "degraded"''','''            "status": stat, "reasons": reasons, "degraded"''')
rep('''         "by_kind": by_kind, "queue_depth"''','''         "queue_depth"''')
rep('''    for k, d in by_kind.items():
        t = d["time_ms"]
        md.append("| %s (%d answered) | %d | %s | %s | %s | %s | %s |" % (k, d["answers"], t["n"], f(t["mean"]), f(t["p50"]), f(t["p95"]), f(t["p99"]), f(t["max"])))
''','')
rep('''                   jobs["llm_calls"], jobs["retries"], jobs["tokens_in"], jobs["tokens_out"], cost_text), "",
''','''                   jobs["llm_calls"], jobs["retries"], jobs["tokens_in"], jobs["tokens_out"], cost_text), ""]
        if reasons:
            md += ["Why: %s." % ", ".join("%s %d" % kv for kv in sorted(reasons.items(), key=lambda kv: -kv[1])), ""]
        md += [
''')
open(p,'w').write(s)

p='compare_concierge.py'; s=open(p).read()
rep('''    row("model calls per question (retries)"''','''    row("job rows: reasons of degraded and failed", lambda r: ", ".join("%s %d" % kv for kv in sorted(
        (J(r).get("reasons") or {}).items(), key=lambda kv: -kv[1])) or "-")
    row("model calls per question (retries)"''')
open(p,'w').write(s)
EOF
for t in test_make_questions.py test_summarize_concierge.py test_post_checks.py; do python3 $t; done; sed -n '/Job rows (PostgreSQL)/,/agent work/p' summarize_concierge.py; for v in /usr/local/bin/python3.12 /opt/homebrew/bin/python3.15 /usr/bin/python3; do $v make_questions.py --profile aws --out <temp folder>/q_$$.csv 2>&1 | grep -o 'sha256 [0-9a-f]*'; done; rm -f <temp folder>/q_$$.csv
```

Result:

```text
PASS  an older file (with friendID) is replaced, and the script says so
PASS  the second time nothing changes
PASS  the same questions in every copy
PASS  ask questions only
PASS  no friend, in the fields or the text
PASS  only fields the server reads
PASS  each starts its own conversation (no conversationId)
PASS  valid for the server
8 of 8 cases passed
PASS  complete
PASS  one_row_missing
PASS  no_job_rows_read
PASS  one_job_running
PASS  no_final_reply
PASS  refused_is_not_expected
PASS  comparison marks it
PASS  post_* and recap rows are not in the load numbers
PASS  reasons of degraded and failed jobs
9 of 9 cases passed (test folders in <temp folder>/concierge_summary_test__d2i0v7k)
PASS  everything right
PASS  one run: singular wording
PASS  recap with a wrong season total
PASS  recap with a wrong favorite lift
PASS  recap that leaves the facts out
PASS  other numbers in the model's paragraph are only noted
PASS  degraded recap: the facts alone
PASS  stored recap: no model call
PASS  recap timed out
PASS  recap of a skier without rides
PASS  follow-up in another conversation
PASS  first reply without a conversationId
PASS  first question timed out: no follow-up
PASS  first turn saved too late for the follow-up
PASS  first turn not saved
PASS  saved answer is not the one sent
PASS  history tables not readable
17 of 17 cases passed
    md += ["", "## Job rows (PostgreSQL)", ""]
    if jobs["found"]:
        qw, aw = jobs["queue_wait_ms"], jobs["agent_work_ms"]
        if jobs["cost_provisional"]:
            cost_text = ("cost so far $%s: **$%s per 1,000 questions, PROVISIONAL**: %s. Their cost is not in it yet, so the "
                         "final cost is at least this (the cost per 1,000 is over all %d expected jobs)" % (
                             jobs["cost_usd"], f(jobs["cost_per_1000_questions_usd"]),
                             "; ".join(t for t in (missing_text(jobs) if m["total"] else "", unfinished_text(jobs) if u["total"] else "") if t),
                             jobs["expected"]))
        else:
            cost_text = "cost $%s: **$%s per 1,000 questions** (all %d expected jobs found and finished)" % (
                jobs["cost_usd"], f(jobs["cost_per_1000_questions_usd"]), jobs["expected"])
        md += ["%d of %d expected job rows found: %s; %d degraded. Model calls %d (retries %d), tokens %d in / %d out, %s." % (
                   jobs["found"], jobs["expected"], ", ".join("%s %d" % kv for kv in sorted(jobs["status"].items())), jobs["degraded"],
                   jobs["llm_calls"], jobs["retries"], jobs["tokens_in"], jobs["tokens_out"], cost_text), ""]
        if reasons:
            md += ["Why: %s." % ", ".join("%s %d" % kv for kv in sorted(reasons.items(), key=lambda kv: -kv[1])), ""]
        md += [
               "| server side (ms) | n | mean | p50 | p95 | p99 | max |", "|---|---|---|---|---|---|---|",
               "| queue wait (picked up - created) | %d | %s | %s | %s | %s | %s |" % (qw["n"], f(qw["mean"]), f(qw["p50"]), f(qw["p95"]), f(qw["p99"]), f(qw["max"])),
               "| agent work (finished - picked up) | %d | %s | %s | %s | %s | %s |" % (aw["n"], f(aw["mean"]), f(aw["p50"]), f(aw["p95"]), f(aw["p99"]), f(aw["max"]))]
sha256 be174d4f076485cdb90eb53bd6a5750ec05e9514f0a79d06f0dec9fa5cf98e92
sha256 be174d4f076485cdb90eb53bd6a5750ec05e9514f0a79d06f0dec9fa5cf98e92
sha256 be174d4f076485cdb90eb53bd6a5750ec05e9514f0a79d06f0dec9fa5cf98e92
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

Next, the JMeter side: record the conversation ID, add the post-run plan, and wire both into the runner.

<details><summary>Tool call: Bash — Record conversation IDs and write the post-run JMeter plan</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && python3 - <<'EOF'
def edit(p, pairs):
    s=open(p).read()
    for a,b in pairs:
        assert s.count(a)==1,(p,s.count(a),a[:80]); s=s.replace(a,b)
    open(p,'w').write(s)

edit('concierge_reply.groovy', [
('''// JSR223 PostProcessor of the question sampler (concierge.jmx). Its response''','''// JSR223 PostProcessor of the question samplers (concierge.jmx and post_checks.jmx). Its response'''),
('''//   c_jobid     the job id (the key of the job row in PostgreSQL)
''','''//   c_jobid     the job id (the key of the job row in PostgreSQL)
//   c_convid    the conversation's id, given by the server (a follow-up question sends it back); empty for a recap
'''),
("""['event', 'code', 'degraded', 'jobid'].each""","""['event', 'code', 'degraded', 'jobid', 'convid'].each"""),
("""vars.put('c_jobid', m.jobId?.toString() ?: '')
""","""vars.put('c_jobid', m.jobId?.toString() ?: '')
vars.put('c_convid', m.conversationId?.toString() ?: '')
"""),
])
edit('test_reply.groovy', [
("""println 'PASS: normal""","""def ids = { Map fields ->
    def variables = new JMeterVariables()
    variables.put('rid', 'question-1')
    variables.put('c_convid', 'the one before')
    def sample = new SampleResult()
    sample.setResponseData(JsonOutput.toJson([requestId: 'question-1', event: 'answer', code: 200, answer: 'x', jobId: 'j1'] + fields), 'UTF-8')
    processor.binding = new Binding([vars: variables, prev: sample, props: new Properties()])
    processor.run()
    return [variables.get('c_jobid'), variables.get('c_convid')]
}
assert ids([conversationId: 'c1']) == ['j1', 'c1']
assert ids([conversationId: null]) == ['j1', '']   // a recap has none: not the earlier question's id
println 'PASS: the job id and the conversation id are recorded'
println 'PASS: normal"""),
])
edit('concierge.jmx', [
('''    ask, recap   send {"requestId":..., <a row of the questions file>}; a text frame filter discards the
                 {"event":"queued"} reply, so the sample's time runs from sending to the final reply:
                 answer (200, maybe degraded), timeout (504), failed (502) or error (refused: 400, 429, 503).
                 concierge_reply.groovy records the outcome (c_event, c_code, c_degraded, c_jobid).
''','''    ask          send {"requestId":..., <a row of the questions file>}; a text frame filter discards the
                 {"event":"queued"} reply, so the sample's time runs from sending to the final reply:
                 answer (200, maybe degraded), timeout (504), failed (502) or error (refused: 400, 429, 503).
                 concierge_reply.groovy records the outcome (c_event, c_code, c_degraded, c_jobid, c_convid).
                 Each question starts a conversation of its own (no conversationId); post_checks.jmx has a follow-up.
'''),
])
EOF
cat > save_exchange.groovy <<'EOF'
// JSR223 PostProcessor of post_checks.jmx: saves one message and its final reply, word for word, as
// <outdir>/post/<sample label>.json: {"request": ..., "reply": ... (null if none came), "elapsed_ms": ...}
import groovy.json.JsonOutput
import groovy.json.JsonSlurper

def reply = null
try {
    reply = new JsonSlurper().parseText(prev.getResponseDataAsString())
} catch (Exception ignored) {
    // no final reply, or not JSON
}
new File(props.get('outdir') as String, 'post/' + prev.getSampleLabel() + '.json').setText(
    JsonOutput.toJson([request: new JsonSlurper().parseText(vars.get('message')), reply: reply, elapsed_ms: prev.getTime()]), 'UTF-8')
EOF
python3 - <<'EOF'
from xml.sax.saxutils import escape
WS="eu.luminis.jmeter.wssampler."
def jsr(kind,name,script="",filename="",ind=""):
    return f'''<{kind} guiclass="TestBeanGUI" testclass="{kind}" testname="{name}">
  <stringProp name="scriptLanguage">groovy</stringProp>
  <stringProp name="parameters"></stringProp>
  <stringProp name="filename">{filename}</stringProp>
  <stringProp name="cacheKey">true</stringProp>
  <stringProp name="script">{escape(script)}</stringProp>
</{kind}>
<hashTree/>'''
def indent(t,n):
    # text inside <stringProp name="script"> must keep its own line starts: only indent lines outside of scripts
    out=[];inside=False
    for l in t.split("\n"):
        out.append((" "*n+l) if not inside and l else l)
        if '<stringProp name="script">' in l and '</stringProp>' not in l: inside=True
        elif inside and '</stringProp>' in l: inside=False
    return "\n".join(out)
def where(extra=""):
    return '''  <boolProp name="TLS">false</boolProp>
  <stringProp name="server">${__P(host,localhost)}</stringProp>
  <stringProp name="port">${__P(port,8080)}</stringProp>
  <stringProp name="path">${__P(context,/ski-servlet)}/concierge-ws</stringProp>
  <stringProp name="connectTimeout">5000</stringProp>
'''+extra
connect=f'''<{WS}OpenWebSocketSampler guiclass="{WS}OpenWebSocketSamplerGui" testclass="{WS}OpenWebSocketSampler" testname="post_connect">
{where('  <stringProp name="readTimeout">5000</stringProp>')}
</{WS}OpenWebSocketSampler>
<hashTree/>
<{WS}SingleReadWebSocketSampler guiclass="{WS}SingleReadWebSocketSamplerGui" testclass="{WS}SingleReadWebSocketSampler" testname="post_connected">
{where('''  <stringProp name="dataType">Text</stringProp>
  <boolProp name="createNewConnection">false</boolProp>
  <stringProp name="readTimeout">5000</stringProp>
  <boolProp name="optional">false</boolProp>''')}
</{WS}SingleReadWebSocketSampler>
<hashTree/>'''
def ask(label,comment,script):
    inner=jsr("JSR223PreProcessor","the message",script)+f'''
<{WS}TextFrameFilter guiclass="{WS}TextFrameFilterGui" testclass="{WS}TextFrameFilter" testname="skip the queued reply">
  <stringProp name="comparisonType">Contains</stringProp>
  <stringProp name="matchValue">"event":"queued"</stringProp>
</{WS}TextFrameFilter>
<hashTree/>
'''+jsr("JSR223PostProcessor","record the outcome","", "${__P(scriptdir,.)}/concierge_reply.groovy")+"\n"+jsr("JSR223PostProcessor","save the message and its reply","","${__P(scriptdir,.)}/save_exchange.groovy")
    return f'''<!-- {comment} -->
<{WS}RequestResponseWebSocketSampler guiclass="{WS}RequestResponseWebSocketSamplerGui" testclass="{WS}RequestResponseWebSocketSampler" testname="{label}">
{where('''  <boolProp name="createNewConnection">false</boolProp>
  <stringProp name="requestData">${message}</stringProp>
  <stringProp name="readTimeout">${__P(readtimeout,20000)}</stringProp>
  <boolProp name="loadDataFromFile">false</boolProp>
  <boolProp name="binaryPayload">false</boolProp>''')}
</{WS}RequestResponseWebSocketSampler>
<hashTree>
{indent(inner,2)}
</hashTree>'''
def msg(rid,body):
    return f'''vars.put('rid', '{rid}')
vars.put('message', groovy.json.JsonOutput.toJson([requestId: '{rid}', {body}]))'''
SK="skierID: props.get('skier') as int"
first=ask("post_first_question","no conversationId: the server starts a conversation and names it in the reply",
 msg('post-first',f"kind: 'ask', {SK}, dayID: 222,\n    question: 'How many runs did I ski today?']").replace("]]","]"))
follow=ask("post_followup","only makes sense with the first turn; c_convid is still the first reply's id here (it is recorded after a reply)",
 msg('post-followup',f"kind: 'ask', {SK}, dayID: 222,\n    conversationId: vars.get('c_convid'), question: 'And how much vertical was that?']").replace("]]","]"))
recap=ask("post_recap","a recap takes the skier only",msg('post-recap',f"kind: 'recap', {SK}]").replace("]]","]"))
def group(name,body):
    return f'''<ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="{name}">
  <stringProp name="ThreadGroup.num_threads">1</stringProp>
  <stringProp name="ThreadGroup.ramp_time">0</stringProp>
  <boolProp name="ThreadGroup.same_user_on_next_iteration">true</boolProp>
  <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
  <elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControlPanel" testclass="LoopController" testname="Loop Controller">
    <stringProp name="LoopController.loops">1</stringProp>
    <boolProp name="LoopController.continue_forever">false</boolProp>
  </elementProp>
</ThreadGroup>
<hashTree>
  <{WS}PingFrameFilter guiclass="{WS}PingFrameFilterGui" testclass="{WS}PingFrameFilter" testname="answer server pings">
    <boolProp name="replyToPing">true</boolProp>
  </{WS}PingFrameFilter>
  <hashTree/>
{indent(connect,2)}
{indent(body,2)}
</hashTree>'''
two=first+f'''
<IfController guiclass="IfControllerPanel" testclass="IfController" testname="the first question has an answer and a conversation">
  <stringProp name="IfController.condition">${{__groovy(vars.get('c_event') == 'answer' &amp;&amp; vars.get('c_convid'))}}</stringProp>
  <boolProp name="IfController.evaluateAll">false</boolProp>
  <boolProp name="IfController.useExpression">true</boolProp>
</IfController>
<hashTree>
  <!-- the agent sends the answer first and saves the turn after it (at most 3 s later, its history timeout): a follow-up
       sent at once could be answered without the first turn -->
  <TestAction guiclass="TestActionGui" testclass="TestAction" testname="read the answer for 4 s">
    <intProp name="ActionProcessor.action">1</intProp>
    <intProp name="ActionProcessor.target">0</intProp>
    <stringProp name="ActionProcessor.duration">4000</stringProp>
  </TestAction>
  <hashTree/>
{indent(follow,2)}
</hashTree>'''
doc=f'''<?xml version="1.0" encoding="UTF-8"?>
<!--
  After a measured concierge run (run_concierge.sh starts it when the load is over and the queue is empty), one user sends:
    post_first_question   an ask question without a conversationId
    post_followup         the same skier's next question, with the conversationId of the first reply
    post_recap            one recap of the same skier
  Not load: its rows are appended to the run's results.jtl with labels that start with post_, which summarize_concierge.py
  and the agent team's analyze.py leave out of every number (analyze.py needs a successful post_recap row).
  Every message and its final reply are saved in <outdir>/post/ (save_exchange.groovy); check_post_run.py checks them.
  Needs the same plugin as concierge.jmx. Properties (-Jname=value):
    host, port, context   where the server is (default localhost:8080, /ski-servlet)
    skier                 who asks: a skier with known rides
    readtimeout           ms to wait for a final reply (default 20000)
    scriptdir, outdir     folder of the groovy files; the run's folder
-->
<jmeterTestPlan version="1.2" properties="5.0" jmeter="5.6.3">
  <hashTree>
    <TestPlan guiclass="TestPlanGui" testclass="TestPlan" testname="SkiTrak Concierge: after the run">
      <boolProp name="TestPlan.functional_mode">false</boolProp>
      <boolProp name="TestPlan.serialize_threadgroups">true</boolProp>
      <elementProp name="TestPlan.user_defined_variables" elementType="Arguments" guiclass="ArgumentsPanel" testclass="Arguments" testname="User Defined Variables">
        <collectionProp name="Arguments.arguments"/>
      </elementProp>
    </TestPlan>
    <hashTree>
{indent(group("Two turns",two),6)}

{indent(group("Sample recap",recap),6)}
    </hashTree>
  </hashTree>
</jmeterTestPlan>
'''
open('post_checks.jmx','w').write(doc)
EOF
xmllint --noout post_checks.jmx concierge.jmx && sed -n 24,140p post_checks.jmx
```

Result:

```text
    </TestPlan>
    <hashTree>
      <ThreadGroup guiclass="ThreadGroupGui" testclass="ThreadGroup" testname="Two turns">
        <stringProp name="ThreadGroup.num_threads">1</stringProp>
        <stringProp name="ThreadGroup.ramp_time">0</stringProp>
        <boolProp name="ThreadGroup.same_user_on_next_iteration">true</boolProp>
        <stringProp name="ThreadGroup.on_sample_error">continue</stringProp>
        <elementProp name="ThreadGroup.main_controller" elementType="LoopController" guiclass="LoopControlPanel" testclass="LoopController" testname="Loop Controller">
          <stringProp name="LoopController.loops">1</stringProp>
          <boolProp name="LoopController.continue_forever">false</boolProp>
        </elementProp>
      </ThreadGroup>
      <hashTree>
        <eu.luminis.jmeter.wssampler.PingFrameFilter guiclass="eu.luminis.jmeter.wssampler.PingFrameFilterGui" testclass="eu.luminis.jmeter.wssampler.PingFrameFilter" testname="answer server pings">
          <boolProp name="replyToPing">true</boolProp>
        </eu.luminis.jmeter.wssampler.PingFrameFilter>
        <hashTree/>
        <eu.luminis.jmeter.wssampler.OpenWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.OpenWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.OpenWebSocketSampler" testname="post_connect">
          <boolProp name="TLS">false</boolProp>
          <stringProp name="server">${__P(host,localhost)}</stringProp>
          <stringProp name="port">${__P(port,8080)}</stringProp>
          <stringProp name="path">${__P(context,/ski-servlet)}/concierge-ws</stringProp>
          <stringProp name="connectTimeout">5000</stringProp>
          <stringProp name="readTimeout">5000</stringProp>
        </eu.luminis.jmeter.wssampler.OpenWebSocketSampler>
        <hashTree/>
        <eu.luminis.jmeter.wssampler.SingleReadWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.SingleReadWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.SingleReadWebSocketSampler" testname="post_connected">
          <boolProp name="TLS">false</boolProp>
          <stringProp name="server">${__P(host,localhost)}</stringProp>
          <stringProp name="port">${__P(port,8080)}</stringProp>
          <stringProp name="path">${__P(context,/ski-servlet)}/concierge-ws</stringProp>
          <stringProp name="connectTimeout">5000</stringProp>
          <stringProp name="dataType">Text</stringProp>
          <boolProp name="createNewConnection">false</boolProp>
          <stringProp name="readTimeout">5000</stringProp>
          <boolProp name="optional">false</boolProp>
        </eu.luminis.jmeter.wssampler.SingleReadWebSocketSampler>
        <hashTree/>
        <!-- no conversationId: the server starts a conversation and names it in the reply -->
        <eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.RequestResponseWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler" testname="post_first_question">
          <boolProp name="TLS">false</boolProp>
          <stringProp name="server">${__P(host,localhost)}</stringProp>
          <stringProp name="port">${__P(port,8080)}</stringProp>
          <stringProp name="path">${__P(context,/ski-servlet)}/concierge-ws</stringProp>
          <stringProp name="connectTimeout">5000</stringProp>
          <boolProp name="createNewConnection">false</boolProp>
          <stringProp name="requestData">${message}</stringProp>
          <stringProp name="readTimeout">${__P(readtimeout,20000)}</stringProp>
          <boolProp name="loadDataFromFile">false</boolProp>
          <boolProp name="binaryPayload">false</boolProp>
        </eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler>
        <hashTree>
          <JSR223PreProcessor guiclass="TestBeanGUI" testclass="JSR223PreProcessor" testname="the message">
            <stringProp name="scriptLanguage">groovy</stringProp>
            <stringProp name="parameters"></stringProp>
            <stringProp name="filename"></stringProp>
            <stringProp name="cacheKey">true</stringProp>
            <stringProp name="script">vars.put('rid', 'post-first')
vars.put('message', groovy.json.JsonOutput.toJson([requestId: 'post-first', kind: 'ask', skierID: props.get('skier') as int, dayID: 222,
    question: 'How many runs did I ski today?']))</stringProp>
          </JSR223PreProcessor>
          <hashTree/>
          <eu.luminis.jmeter.wssampler.TextFrameFilter guiclass="eu.luminis.jmeter.wssampler.TextFrameFilterGui" testclass="eu.luminis.jmeter.wssampler.TextFrameFilter" testname="skip the queued reply">
            <stringProp name="comparisonType">Contains</stringProp>
            <stringProp name="matchValue">"event":"queued"</stringProp>
          </eu.luminis.jmeter.wssampler.TextFrameFilter>
          <hashTree/>
          <JSR223PostProcessor guiclass="TestBeanGUI" testclass="JSR223PostProcessor" testname="record the outcome">
            <stringProp name="scriptLanguage">groovy</stringProp>
            <stringProp name="parameters"></stringProp>
            <stringProp name="filename">${__P(scriptdir,.)}/concierge_reply.groovy</stringProp>
            <stringProp name="cacheKey">true</stringProp>
            <stringProp name="script"></stringProp>
          </JSR223PostProcessor>
          <hashTree/>
          <JSR223PostProcessor guiclass="TestBeanGUI" testclass="JSR223PostProcessor" testname="save the message and its reply">
            <stringProp name="scriptLanguage">groovy</stringProp>
            <stringProp name="parameters"></stringProp>
            <stringProp name="filename">${__P(scriptdir,.)}/save_exchange.groovy</stringProp>
            <stringProp name="cacheKey">true</stringProp>
            <stringProp name="script"></stringProp>
          </JSR223PostProcessor>
          <hashTree/>
        </hashTree>
        <IfController guiclass="IfControllerPanel" testclass="IfController" testname="the first question has an answer and a conversation">
          <stringProp name="IfController.condition">${__groovy(vars.get('c_event') == 'answer' &amp;&amp; vars.get('c_convid'))}</stringProp>
          <boolProp name="IfController.evaluateAll">false</boolProp>
          <boolProp name="IfController.useExpression">true</boolProp>
        </IfController>
        <hashTree>
          <!-- the agent sends the answer first and saves the turn after it (at most 3 s later, its history timeout): a follow-up
               sent at once could be answered without the first turn -->
          <TestAction guiclass="TestActionGui" testclass="TestAction" testname="read the answer for 4 s">
            <intProp name="ActionProcessor.action">1</intProp>
            <intProp name="ActionProcessor.target">0</intProp>
            <stringProp name="ActionProcessor.duration">4000</stringProp>
          </TestAction>
          <hashTree/>
          <!-- only makes sense with the first turn; c_convid is still the first reply's id here (it is recorded after a reply) -->
          <eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler guiclass="eu.luminis.jmeter.wssampler.RequestResponseWebSocketSamplerGui" testclass="eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler" testname="post_followup">
            <boolProp name="TLS">false</boolProp>
            <stringProp name="server">${__P(host,localhost)}</stringProp>
            <stringProp name="port">${__P(port,8080)}</stringProp>
            <stringProp name="path">${__P(context,/ski-servlet)}/concierge-ws</stringProp>
            <stringProp name="connectTimeout">5000</stringProp>
            <boolProp name="createNewConnection">false</boolProp>
            <stringProp name="requestData">${message}</stringProp>
            <stringProp name="readTimeout">${__P(readtimeout,20000)}</stringProp>
            <boolProp name="loadDataFromFile">false</boolProp>
            <boolProp name="binaryPayload">false</boolProp>
          </eu.luminis.jmeter.wssampler.RequestResponseWebSocketSampler>
          <hashTree>
            <JSR223PreProcessor guiclass="TestBeanGUI" testclass="JSR223PreProcessor" testname="the message">
              <stringProp name="scriptLanguage">groovy</stringProp>
              <stringProp name="parameters"></stringProp>
              <stringProp name="filename"></stringProp>
              <stringProp name="cacheKey">true</stringProp>
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Wire the new questions and post-run stage into the runner</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter && python3 - <<'EOF'
def edit(p, pairs):
    s=open(p).read()
    for a,b in pairs:
        assert s.count(a)==1,(p,s.count(a),a[:90]); s=s.replace(a,b)
    open(p,'w').write(s)

edit('concierge/run_concierge.sh', [
('''#   bash run_concierge.sh check --condition no-agent -Jrate=1 -Jsend_s=40 -Jwarmup=10
#
''','''#   bash run_concierge.sh check --condition no-agent --no-post -Jrate=1 -Jsend_s=40 -Jwarmup=10
#
# The load is ask questions only, the same ones in the same order in every run (make_questions.py is called before each
# run, so an older questions file is replaced). When the load is over and the queue is empty, one user asks a question and
# a follow-up in the same conversation, then for one recap (post_checks.jmx, check_post_run.py): not part of the load's
# numbers. --check-skier N says who asks (a skier with known rides; default 7); --no-post leaves this part out.
#
'''),
('''#   AGENT_HEALTH_URL                    the agent's health address, sampled with the queue depth (optional)
''',''),
('''# job rows), summary.md, checks.md, run.json. Exit: 0 checks passed, 1 a check failed, 2 could not run, 3 incomplete.
''','''# job rows), summary.md, checks.md, run.json; and from the part after the load post/, post_checks.md, sample_recap.txt.
# Exit: 0 all checks passed, 1 a check of the load failed, 2 could not run, 3 the load is incomplete, 4 only the checks
# after the load failed (the load's numbers are valid).
'''),
('''--condition <name> [--model \\"knobs\\"] [--out DIR] [-Jname=value ...]"''','''--condition <name> [--model \\"knobs\\"] [--check-skier N | --no-post] [--out DIR] [-Jname=value ...]"'''),
('''CONDITION=""; MODEL=""; OUT=""
''','''CONDITION=""; MODEL=""; OUT=""; POST=yes; CHECK_SKIER=7
'''),
('''    --out) OUT="${2:?--out needs a folder}"; shift ;;
''','''    --out) OUT="${2:?--out needs a folder}"; shift ;;
    --check-skier) CHECK_SKIER="${2:?--check-skier needs a skier id}"; shift ;;
    --no-post) POST=no ;;
'''),
('''[ "$WARMUP" -ge "$RAMPUP" ] ||''','''[ "$CHECK_SKIER" -ge 1 ] 2> /dev/null && [ "$CHECK_SKIER" -le 100000 ] || die "--check-skier must be 1 to 100000"
[ "$WARMUP" -ge "$RAMPUP" ] ||'''),
('''# ---- the questions: the same file for every run of this profile
QUESTIONS="$JDIR/data/$PROFILE/concierge_questions.csv"
[ -f "$QUESTIONS" ] || python3 "$HERE/make_questions.py" --profile "$PROFILE" > /dev/null || die "could not write $QUESTIONS"
''','''# ---- the questions: made again before every run (a fixed seed: the same file), so a file left by an older version is never used
QUESTIONS="$JDIR/data/$PROFILE/concierge_questions.csv"
QUESTIONS_SAID=$(python3 "$HERE/make_questions.py" --profile "$PROFILE") && [ -s "$QUESTIONS" ] || die "could not write $QUESTIONS"
say "questions: $QUESTIONS_SAID"
'''),
('''python3 "$HERE/sample_status.py" --server "$BASE" --out "$OUT/status.csv" ${AGENT_HEALTH_URL:+--agent-health "$AGENT_HEALTH_URL"} &
''','''python3 "$HERE/sample_status.py" --server "$BASE" --out "$OUT/status.csv" &
'''),
('''c_event,c_code,c_degraded,c_jobid \\
    -Jjmeter.save''','''"$SAMPLE_VARS" \\
    -Jjmeter.save'''),
('''READ_S=$(( (READ_MS + 999) / 1000 ))
''','''READ_S=$(( (READ_MS + 999) / 1000 ))
SAMPLE_VARS=c_event,c_code,c_degraded,c_jobid,c_convid   # the same for both JMeter runs: they write to one results.jtl
'''),
('''  stop_sampler
  printf '# Checks: FAIL (INCOMPLETE)''','''  stop_sampler
  if [ "$STAGE" = "checks after the load" ]; then      # the load is finished and summarized: its checks stay
    printf '# Checks after the measured run: FAIL (INCOMPLETE)\\n\\nInterrupted. The load test before them was complete: see summary.md and checks.md.\\n' > "$OUT/post_checks.md"
    echo "INTERRUPTED during $STAGE: the load's results in $OUT are complete, post_checks.md is not" >&2
    exit 4
  fi
  printf '# Checks: FAIL (INCOMPLETE)'''),
('''TARGET_HOST="$TARGET_HOST" python3 "$HERE/summarize_concierge.py" "$OUT"
rc=$?
echo "saved: $OUT"
exit $rc
''','''python3 "$HERE/summarize_concierge.py" "$OUT"
LOAD_RC=$?

# ---- after the load: a two-turn conversation and one sample recap, checked against the skier's stats
POST_RC=0
if [ "$POST" = yes ] && [ "$LOAD_RC" != 3 ]; then
  STAGE="checks after the load"
  mkdir -p "$OUT/post"
  depth() { curl -s -m 5 "$BASE/concierge/status" | grep -o '"queueDepth":[0-9]*' | cut -d: -f2; }
  for _ in $(seq 1 60); do [ "$(depth)" = 0 ] && break; sleep 1; done
  echo
  say "after the load: two turns and one recap of skier $CHECK_SKIER (queue depth $(depth))"
  curl -s -m 10 -o "$OUT/post/stats.json" -w '%{http_code}' "$BASE/skiers/$CHECK_SKIER/stats" > "$OUT/post/stats_code"
  (
    [ -n "${JMETER_JAVA_HOME:-}" ] && export JAVA_HOME="$JMETER_JAVA_HOME"
    exec "$JM" -n -t "$HERE/post_checks.jmx" \\
      -Jhost="$TARGET_HOST" -Jport="$TARGET_PORT" -Jcontext="$TARGET_CONTEXT" -Jscriptdir="$HERE" -Joutdir="$OUT" \\
      -Jskier="$CHECK_SKIER" -Jreadtimeout="$READ_MS" -Jsample_variables="$SAMPLE_VARS" \\
      -Jjmeter.save.saveservice.subresults=false -Jwebsocket.thread.stop.policy=wsClose \\
      -l "$OUT/results.jtl" -j "$OUT/post/jmeter.log"
  ) > "$OUT/post/jmeter.out" 2>&1 &
  JM_PID=$!
  wait "$JM_PID" || say "WARNING: JMeter did not finish normally: see $OUT/post/jmeter.out and jmeter.log"
  JM_PID=""
  # the conversation as the agent saved it, with the time each job was picked up (one database clock for both). The id
  # comes from a reply: only a UUID goes into the SQL. The agent saves the last turn after its answer, within 3 s.
  CONV=$(python3 -c 'import json, re, sys; c = (json.load(open(sys.argv[1]))["reply"] or {}).get("conversationId") or ""; print(c if re.fullmatch(r"[0-9a-f-]{36}", c) else "")' \\
    "$OUT/post/post_first_question.json" 2> /dev/null)
  if [ -n "$CONV" ] && [ "$DB_OK" = yes ]; then
    for _ in 1 2 3 4; do
      [ "$(psql_run "SELECT count(*) FROM concierge.conversation_messages WHERE conversation_id = '$CONV'" 2> /dev/null)" = 4 ] && break
      sleep 1
    done
    psql_run "COPY (SELECT m.id, m.job_id, m.role, m.content, (extract(epoch FROM m.created_at) * 1000)::bigint AS saved_ms, j.started_ms FROM concierge.conversation_messages m LEFT JOIN concierge_job j ON j.job_id = m.job_id WHERE m.conversation_id = '$CONV' ORDER BY m.id) TO STDOUT WITH CSV HEADER" \\
      > "$OUT/post/history.csv" 2> "$OUT/post/history.err" || rm -f "$OUT/post/history.csv"
    [ -s "$OUT/post/history.err" ] || rm -f "$OUT/post/history.err"
  fi
  python3 "$HERE/check_post_run.py" "$OUT"
  POST_RC=$?
fi

echo
[ "$LOAD_RC" = 0 ] && L=PASS || L=FAIL
[ "$POST" = no ] && P="not run" || { [ "$LOAD_RC" = 3 ] && P="not run (incomplete load)" || { [ "$POST_RC" = 0 ] && P=PASS || P=FAIL; }; }
echo "checks of the load: $L; after the load: $P"
# the agent team's analysis of the same run, over the same window (the measured questions only)
python3 - "$OUT" << 'EOF'
import json, os, sys
p = json.load(open(os.path.join(sys.argv[1], "params.json")))
if p["jmeter_start_ms"]:
    s = p["jmeter_start_ms"] / 1000
    print("same window in ski-agent/scripts/analyze.py: --since %.3f --until %.3f" % (s + p["warmup_s"], s + p["send_s"]))
EOF
echo "saved: $OUT"
[ "$LOAD_RC" = 0 ] || exit "$LOAD_RC"
[ "$POST_RC" = 0 ] || exit 4
exit 0
'''),
])
edit('concierge/sample_status.py', [
('''  python3 sample_status.py --server http://localhost:8080/ski-servlet --agent-health http://localhost:8090/health --out status.csv

''','''
'''),
('''completed, timed_out, poll_errors (that server's waiter: questions it holds for an answer, and its counters);
agent_health (the agent's health answer as compact JSON, with --agent-health; its fields are the agent team's).
''','''completed, timed_out, poll_errors (that server's waiter: questions it holds for an answer, and its counters).
'''),
('''    ap.add_argument("--agent-health")
''',''),
('''"poll_errors", "agent_health"])''','''"poll_errors"])'''),
('''            agent = get(a.agent_health) if a.agent_health else None
''',''),
('''                        waiter.get("timedOut", ""), waiter.get("pollErrors", ""),
                        json.dumps(agent, separators=(",", ":")) if agent is not None else ""])
''','''                        waiter.get("timedOut", ""), waiter.get("pollErrors", "")])
'''),
])
edit('bench.env.example', [
('''AGENT_HEALTH_URL=             # optional: the agent's health address, e.g. http://localhost:8090/health
''',''),
])
edit('local/local_stack.sh', [
('''    echo "export CATALINA_PID=''','''    echo "export CONCIERGE_NOTIFY=${CONCIERGE_NOTIFY:-on}"   # as deployed (ski-server/deploy/setenv.sh.example); off: poll the job table
    echo "export CATALINA_PID='''),
])
EOF
tail -3 bench.env.example; sed -n 1,20p concierge/sample_status.py; bash -n concierge/run_concierge.sh && bash -n local/local_stack.sh && python3 -m py_compile concierge/*.py && rm -rf concierge/__pycache__; git status --short | grep -v results/; grep -rn 'AGENT_HEALTH\|agent_health\|by_kind' . --include='*' -l | grep -v results | head
```

Result (error):

```text
Exit code 1
(eval):133: parse error near `)'
```

</details>

The script I was inserting contains its own `EOF` line, which ended my heredoc early, so nothing was applied. Retrying with a different delimiter.

<details><summary>Tool call: Bash — Apply the runner, sampler and settings changes</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter && git status --short -- concierge/run_concierge.sh concierge/sample_status.py bench.env.example local; python3 - <<'PATCH'
def edit(p, pairs):
    s=open(p).read()
    for a,b in pairs:
        assert s.count(a)==1,(p,s.count(a),a[:90]); s=s.replace(a,b)
    open(p,'w').write(s)

edit('concierge/run_concierge.sh', [
('''#   bash run_concierge.sh check --condition no-agent -Jrate=1 -Jsend_s=40 -Jwarmup=10
#
''','''#   bash run_concierge.sh check --condition no-agent --no-post -Jrate=1 -Jsend_s=40 -Jwarmup=10
#
# The load is ask questions only, the same ones in the same order in every run (make_questions.py is called before each
# run, so an older questions file is replaced). When the load is over and the queue is empty, one user asks a question and
# a follow-up in the same conversation, then for one recap (post_checks.jmx, check_post_run.py): not part of the load's
# numbers. --check-skier N says who asks (a skier with known rides; default 7); --no-post leaves this part out.
#
'''),
('''#   AGENT_HEALTH_URL                    the agent's health address, sampled with the queue depth (optional)
''',''),
('''# job rows), summary.md, checks.md, run.json. Exit: 0 checks passed, 1 a check failed, 2 could not run, 3 incomplete.
''','''# job rows), summary.md, checks.md, run.json; and from the part after the load post/, post_checks.md, sample_recap.txt.
# Exit: 0 all checks passed, 1 a check of the load failed, 2 could not run, 3 the load is incomplete, 4 only the checks
# after the load failed (the load's numbers are valid).
'''),
('''--condition <name> [--model \\"knobs\\"] [--out DIR] [-Jname=value ...]"''','''--condition <name> [--model \\"knobs\\"] [--check-skier N | --no-post] [--out DIR] [-Jname=value ...]"'''),
('''CONDITION=""; MODEL=""; OUT=""
''','''CONDITION=""; MODEL=""; OUT=""; POST=yes; CHECK_SKIER=7
'''),
('''    --out) OUT="${2:?--out needs a folder}"; shift ;;
''','''    --out) OUT="${2:?--out needs a folder}"; shift ;;
    --check-skier) CHECK_SKIER="${2:?--check-skier needs a skier id}"; shift ;;
    --no-post) POST=no ;;
'''),
('''[ "$WARMUP" -ge "$RAMPUP" ] ||''','''[ "$CHECK_SKIER" -ge 1 ] 2> /dev/null && [ "$CHECK_SKIER" -le 100000 ] || die "--check-skier must be 1 to 100000"
[ "$WARMUP" -ge "$RAMPUP" ] ||'''),
('''# ---- the questions: the same file for every run of this profile
QUESTIONS="$JDIR/data/$PROFILE/concierge_questions.csv"
[ -f "$QUESTIONS" ] || python3 "$HERE/make_questions.py" --profile "$PROFILE" > /dev/null || die "could not write $QUESTIONS"
''','''# ---- the questions: made again before every run (a fixed seed: the same file), so a file left by an older version is never used
QUESTIONS="$JDIR/data/$PROFILE/concierge_questions.csv"
QUESTIONS_SAID=$(python3 "$HERE/make_questions.py" --profile "$PROFILE") && [ -s "$QUESTIONS" ] || die "could not write $QUESTIONS"
say "questions: $QUESTIONS_SAID"
'''),
('''python3 "$HERE/sample_status.py" --server "$BASE" --out "$OUT/status.csv" ${AGENT_HEALTH_URL:+--agent-health "$AGENT_HEALTH_URL"} &
''','''python3 "$HERE/sample_status.py" --server "$BASE" --out "$OUT/status.csv" &
'''),
('''c_event,c_code,c_degraded,c_jobid \\
    -Jjmeter.save''','''"$SAMPLE_VARS" \\
    -Jjmeter.save'''),
('''READ_S=$(( (READ_MS + 999) / 1000 ))
''','''READ_S=$(( (READ_MS + 999) / 1000 ))
SAMPLE_VARS=c_event,c_code,c_degraded,c_jobid,c_convid   # the same for both JMeter runs: they write to one results.jtl
'''),
('''  stop_sampler
  printf '# Checks: FAIL (INCOMPLETE)''','''  stop_sampler
  if [ "$STAGE" = "checks after the load" ]; then      # the load is finished and summarized: its checks stay
    printf '# Checks after the measured run: FAIL (INCOMPLETE)\\n\\nInterrupted. The load test before them was complete: see summary.md and checks.md.\\n' > "$OUT/post_checks.md"
    echo "INTERRUPTED during $STAGE: the load's results in $OUT are complete, post_checks.md is not" >&2
    exit 4
  fi
  printf '# Checks: FAIL (INCOMPLETE)'''),
('''TARGET_HOST="$TARGET_HOST" python3 "$HERE/summarize_concierge.py" "$OUT"
rc=$?
echo "saved: $OUT"
exit $rc
''','''python3 "$HERE/summarize_concierge.py" "$OUT"
LOAD_RC=$?

# ---- after the load: a two-turn conversation and one sample recap, checked against the skier's stats
POST_RC=0; POST_SAID="not run"
if [ "$POST" = yes ] && [ "$LOAD_RC" != 3 ]; then
  STAGE="checks after the load"
  mkdir -p "$OUT/post"
  depth() { curl -s -m 5 "$BASE/concierge/status" | grep -o '"queueDepth":[0-9]*' | cut -d: -f2; }
  for _ in $(seq 1 60); do [ "$(depth)" = 0 ] && break; sleep 1; done
  echo
  say "after the load: two turns and one recap of skier $CHECK_SKIER (queue depth $(depth))"
  curl -s -m 10 -o "$OUT/post/stats.json" -w '%{http_code}' "$BASE/skiers/$CHECK_SKIER/stats" > "$OUT/post/stats_code"
  (
    [ -n "${JMETER_JAVA_HOME:-}" ] && export JAVA_HOME="$JMETER_JAVA_HOME"
    exec "$JM" -n -t "$HERE/post_checks.jmx" \\
      -Jhost="$TARGET_HOST" -Jport="$TARGET_PORT" -Jcontext="$TARGET_CONTEXT" -Jscriptdir="$HERE" -Joutdir="$OUT" \\
      -Jskier="$CHECK_SKIER" -Jreadtimeout="$READ_MS" -Jsample_variables="$SAMPLE_VARS" \\
      -Jjmeter.save.saveservice.subresults=false -Jwebsocket.thread.stop.policy=wsClose \\
      -l "$OUT/results.jtl" -j "$OUT/post/jmeter.log"
  ) > "$OUT/post/jmeter.out" 2>&1 &
  JM_PID=$!
  wait "$JM_PID" || say "WARNING: JMeter did not finish normally: see $OUT/post/jmeter.out and jmeter.log"
  JM_PID=""
  # the conversation as the agent saved it, with the time each job was picked up (one database clock for both). The id
  # comes from a reply: only a UUID goes into the SQL. The agent saves the last turn after its answer, within 3 s.
  CONV=$(python3 -c 'import json, re, sys; c = (json.load(open(sys.argv[1]))["reply"] or {}).get("conversationId") or ""; print(c if re.fullmatch(r"[0-9a-f-]{36}", c) else "")' \\
    "$OUT/post/post_first_question.json" 2> /dev/null)
  if [ -n "$CONV" ] && [ "$DB_OK" = yes ]; then
    for _ in 1 2 3 4; do
      [ "$(psql_run "SELECT count(*) FROM concierge.conversation_messages WHERE conversation_id = '$CONV'" 2> /dev/null)" = 4 ] && break
      sleep 1
    done
    psql_run "COPY (SELECT m.id, m.job_id, m.role, m.content, (extract(epoch FROM m.created_at) * 1000)::bigint AS saved_ms, j.started_ms FROM concierge.conversation_messages m LEFT JOIN concierge_job j ON j.job_id = m.job_id WHERE m.conversation_id = '$CONV' ORDER BY m.id) TO STDOUT WITH CSV HEADER" \\
      > "$OUT/post/history.csv" 2> "$OUT/post/history.err" || rm -f "$OUT/post/history.csv"
    [ -s "$OUT/post/history.err" ] || rm -f "$OUT/post/history.err"
  fi
  python3 "$HERE/check_post_run.py" "$OUT"
  POST_RC=$?
  [ "$POST_RC" = 0 ] && POST_SAID=PASS || POST_SAID=FAIL
fi

echo
echo "checks of the load: $([ "$LOAD_RC" = 0 ] && echo PASS || echo FAIL); after the load: $POST_SAID"
# the agent team's analysis of the same run counts the warm-up too, unless it is given this run's measured window
python3 -c 'import json, sys
p = json.load(open(sys.argv[1]))
s = (p["jmeter_start_ms"] or 0) / 1000
print("the measured window, for ski-agent/scripts/analyze.py: --since %.3f --until %.3f" % (s + p["warmup_s"], s + p["send_s"]))' "$OUT/params.json"
echo "saved: $OUT"
[ "$LOAD_RC" = 0 ] || exit "$LOAD_RC"
[ "$POST_RC" = 0 ] || exit 4
exit 0
'''),
])
edit('concierge/sample_status.py', [
('''  python3 sample_status.py --server http://localhost:8080/ski-servlet --agent-health http://localhost:8090/health --out status.csv

''','''
'''),
('''completed, timed_out, poll_errors (that server's waiter: questions it holds for an answer, and its counters);
agent_health (the agent's health answer as compact JSON, with --agent-health; its fields are the agent team's).
''','''completed, timed_out, poll_errors (that server's waiter: questions it holds for an answer, and its counters).
'''),
('''    ap.add_argument("--agent-health")
''',''),
('''"poll_errors", "agent_health"])''','''"poll_errors"])'''),
('''            agent = get(a.agent_health) if a.agent_health else None
''',''),
('''                        waiter.get("timedOut", ""), waiter.get("pollErrors", ""),
                        json.dumps(agent, separators=(",", ":")) if agent is not None else ""])
''','''                        waiter.get("timedOut", ""), waiter.get("pollErrors", "")])
'''),
])
edit('bench.env.example', [
('''AGENT_HEALTH_URL=             # optional: the agent's health address, e.g. http://localhost:8090/health
''',''),
])
edit('local/local_stack.sh', [
('''    echo "export CATALINA_PID=''','''    echo "export CONCIERGE_NOTIFY=${CONCIERGE_NOTIFY:-on}"   # as deployed (ski-server/deploy/setenv.sh.example); off: poll the job table
    echo "export CATALINA_PID='''),
])
PATCH
tail -3 bench.env.example; sed -n 1,16p concierge/sample_status.py; bash -n concierge/run_concierge.sh && bash -n local/local_stack.sh && python3 -m py_compile concierge/*.py && rm -rf concierge/__pycache__; git status --short | grep -v results/; grep -rln 'AGENT_HEALTH\|agent_health\|by_kind' . | grep -v results
```

Result:

```text
CONCIERGE_READ_TIMEOUT_MS=20000   # how long a question waits for its final reply (the server replies by 15 s)
# CONCIERGE_CONNECTIONS=50    # default: rate x read timeout + 10
AGENT_COMMIT=                 # the agent's git commit, into run.json
#!/usr/bin/env python3
"""
Samples the concierge once per interval during a run (standard library only); run_concierge.sh starts and stops it.

  python3 sample_status.py --server http://localhost:8080/ski-servlet --out status.csv

Columns: epoch_ms; queue_depth (messages in concierge.jobs, from the server's GET /concierge/status); waiting,
completed, timed_out, poll_errors (that server's waiter: questions it holds for an answer, and its counters).
Behind the load balancer each sample comes from one of the servers: the queue depth is the shared queue's, the waiter
columns are that one server's. An unanswered poll leaves the row's values empty. Stops on SIGTERM or Ctrl-C.
"""
import argparse
import csv
import json
import signal
import sys
 M bench.env.example
 M concierge/compare_concierge.py
 M concierge/concierge.jmx
 M concierge/concierge_reply.groovy
 M concierge/make_questions.py
 M concierge/run_concierge.sh
 M concierge/sample_status.py
 M concierge/summarize_concierge.py
 M concierge/test_reply.groovy
 M concierge/test_summarize_concierge.py
 M local/local_stack.sh
?? concierge/check_post_run.py
?? concierge/post_checks.jmx
?? concierge/save_exchange.groovy
?? concierge/test_make_questions.py
?? concierge/test_post_checks.py
concierge/README.md
concierge/example/runs/healthy/summary.json
concierge/example/runs/slow/summary.json
concierge/example/runs/no-agent-provisional/summary.json
concierge/example/runs/rate-limited/summary.json
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — List the agent packages with their PyPI sizes and check the local stack</summary>

```bash
cd <scratch folder>/agentcheck && grep -v -E 'pytest|numpy' req.txt > run-req.txt; uv pip install --dry-run --python .venv/bin/python -r run-req.txt 2>&1 | grep '^ +' | sed 's/ + //' > pk.txt; uv pip install --dry-run --python .venv/bin/python -r run-req.txt 2>&1 | grep -i 'would download'; .venv/bin/python -c 'import platform; print(platform.machine(), platform.python_version())'; python3 - <<'EOF'
import json,urllib.request,platform
tot=0;n=0
for l in open('pk.txt'):
    name,v=l.strip().split('==')
    d=json.load(urllib.request.urlopen(f'https://pypi.org/pypi/{name}/{v}/json',timeout=15))
    c=[u for u in d['urls'] if u['packagetype']=='bdist_wheel' and (('cp312' in u['filename'] and 'macos' in u['filename'] and ('arm64' in u['filename'] or 'universal2' in u['filename'])) or 'none-any' in u['filename'])]
    s=min((u['size'] for u in c),default=None); n+=1
    tot+=s or 0; print(f"{name:20s} {v:12s} {s and s//1024} KB")
print(n,'packages', round(tot/1e6,1),'MB')
EOF
bash ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/local/local_stack.sh status
```

Result:

```text
Would download 19 packages
arm64 3.12.8
aio-pika             10.2.7       61 KB
aiormq               7.2.6        39 KB
annotated-types      0.8.0        13 KB
anyio                4.16.0       131 KB
certifi              2026.11.20   124 KB
charset-normalizer   3.5.3        67 KB
h11                  0.16.0       36 KB
httpcore             1.0.9        76 KB
httpx                0.29.0       71 KB
idna                 3.22         69 KB
multidict            7.3.0        29 KB
pamqp                6.0.0        32 KB
propcache            0.5.4        15 KB
psycopg              3.3.10       222 KB
psycopg-binary       3.3.10       4024 KB
psycopg-pool         3.3.4        41 KB
psycopg2-binary      2.9.13       3728 KB
pydantic             2.14.4       483 KB
pydantic-core        2.50.5       2061 KB
requests             2.34.2       71 KB
typing-extensions    4.16.0       44 KB
typing-inspection    0.4.5        14 KB
urllib3              2.8.1        134 KB
yarl                 1.25.1       62 KB
24 packages 11.9 MB
PostgreSQL   Homebrew cluster down; Docker skitrak-pg16 absent
app uses     jdbc:postgresql://localhost:55434/ski
RabbitMQ     
down (or Docker not running)
consumer     down
server       down
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

**Claude asked (question form):**

- To check the updated Concierge test against your teammates' real agent worker on this Mac, I need its Python packages: up to 24 from PyPI, about 12 MB in total (the ones in ski-agent/requirements.txt that the worker imports, such as aio-pika, psycopg, httpx and pydantic). They would go into a throwaway virtual environment in my scratch folder, not the repo. The 90 MB embedding model would not be downloaded. May I download them?
    - Yes, download them (Recommended): The real server, queue, database and agent worker run locally. Only the model is a small local stand-in, and resort search uses the teammates' own test embedder.
    - No downloads: I check the server, JMeter and checkers locally with sample job results only. The agent's side (conversation history, recap wording end to end) stays unverified until it is deployed.

**Xingchen answered the question form (2026-12-16 16:39 PST):**

Your questions have been answered: "To check the updated Concierge test against your teammates' real agent worker on this Mac, I need its Python packages: up to 24 from PyPI, about 12 MB in total (the ones in ski-agent/requirements.txt that the worker imports, such as aio-pika, psycopg, httpx and pydantic). They would go into a throwaway virtual environment in my scratch folder, not the repo. The 90 MB embedding model would not be downloaded. May I download them?"="Yes, download them (Recommended)". You can now continue with these answers in mind.

## Claude

<details><summary>Tool call: Bash — Install the agent packages in scratch, read the retriever setup and start Docker</summary>

```bash
cd <scratch folder>/agentcheck && uv pip install --python .venv/bin/python -r run-req.txt 2>&1 | tail -4; cat ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent/src/ski_agent/concierge-service/app/retrieval/config.py; (docker info > /dev/null 2>&1 && echo docker up) || { open -g -a Docker; for i in $(seq 1 60); do docker info > /dev/null 2>&1 && break; sleep 2; done; docker info --format 'docker {{.ServerVersion}}'; }; docker ps -a --format '{{.Names}} {{.Status}}'; docker volume ls -q | grep skitrak; df -h /System/Volumes/Data | tail -1
```

Result:

```text
 + typing-extensions==4.16.0
 + typing-inspection==0.4.5
 + urllib3==2.8.1
 + yarl==1.25.1
"""Resort RAG backend selection (explicit; no silent fallback).

    RAG_BACKEND        postgres (default, production) | memory (unit tests / local dev only)
    RAG_CORPUS_DIR     corpus for the memory backend; default <service>/data/resort_corpus
    RAG_EMBEDDING_*    see app/retrieval/embeddings.py

``postgres`` needs the Concierge's shared pool (``history.pool``) and fails at
startup with ``RetrievalUnavailableError`` if pgvector, the table or the database
is unavailable. It never switches to ``memory`` on its own.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Mapping

from psycopg_pool import AsyncConnectionPool

from app.retrieval.corpus import load_corpus
from app.retrieval.embeddings import Embedder, EmbeddingConfig, FastEmbedEmbedder
from app.retrieval.pg_resort_rag import PgVectorResortRetriever
from app.retrieval.resort_rag import InMemoryResortRetriever, ResortRetriever

DEFAULT_CORPUS_DIR = Path(__file__).resolve().parents[2] / "data" / "resort_corpus"


class RagConfigError(ValueError):
    """Invalid RAG configuration."""


@dataclass(frozen=True)
class RagConfig:
    backend: Literal["postgres", "memory"] = "postgres"
    corpus_dir: Path = DEFAULT_CORPUS_DIR
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "RagConfig":
        env = os.environ if env is None else env
        backend = (env.get("RAG_BACKEND") or "postgres").strip().lower()
        if backend not in ("postgres", "memory"):
            raise RagConfigError(f"RAG_BACKEND must be 'postgres' or 'memory', got {backend!r}")
        return cls(backend=backend,  # type: ignore[arg-type]
                   corpus_dir=Path(env.get("RAG_CORPUS_DIR") or DEFAULT_CORPUS_DIR),
                   embedding=EmbeddingConfig.from_env(env))


async def create_resort_retriever(
    config: RagConfig, *, pool: AsyncConnectionPool | None = None,
    embedder: Embedder | None = None,
) -> ResortRetriever:
    """Build the configured retriever at service startup (loads the model once).

    ``pool``: the shared Concierge pool (``history.pool``), required for ``postgres``.
    ``embedder``: injectable for tests; default ``FastEmbedEmbedder(config.embedding)``.
    """
    if config.backend == "postgres" and pool is None:
        raise RagConfigError("RAG_BACKEND=postgres needs the shared PostgreSQL pool (history.pool)")
    embedder = embedder or FastEmbedEmbedder(config.embedding)
    if config.backend == "memory":
        return InMemoryResortRetriever(load_corpus(config.corpus_dir), embedder)
    retriever = PgVectorResortRetriever(pool, embedder)
    await retriever.verify()  # raises RetrievalUnavailableError: no fallback
    return retriever
docker 29.1.3
skitrak-pg16 Exited (0) 2 days ago
skitrak-rabbit Exited (137) 2 days ago
cs6620-lab5-localstack-1 Exited (137) 4 weeks ago
skitrak-pg16-data
/dev/disk3s5   460Gi   398Gi   8.2Gi    98%    3.5M   86M    4%   /System/Volumes/Data
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Build the latest server and consumer offline</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && export JAVA_HOME=$(/usr/libexec/java_home -v 21) && for m in ski-server ski-consumer; do (cd $m && mvn -o -q -DskipTests package 2>&1 | tail -5); done; ls -l ski-server/target/*.war ski-consumer/target/ski-consumer.jar; git status --short | grep -v results/ | head -20
```

Result:

```text
-rw-r--r--@ 1 xingchen  staff  5523267 Dec 16 16:39 ski-consumer/target/ski-consumer.jar
-rw-r--r--@ 1 xingchen  staff  5996027 Dec 16 16:39 ski-server/target/ski-servlet-1.0-SNAPSHOT.war
 M ski-client/jmeter/bench.env.example
 M ski-client/jmeter/concierge/compare_concierge.py
 M ski-client/jmeter/concierge/concierge.jmx
 M ski-client/jmeter/concierge/concierge_reply.groovy
 M ski-client/jmeter/concierge/make_questions.py
 M ski-client/jmeter/concierge/run_concierge.sh
 M ski-client/jmeter/concierge/sample_status.py
 M ski-client/jmeter/concierge/summarize_concierge.py
 M ski-client/jmeter/concierge/test_reply.groovy
 M ski-client/jmeter/concierge/test_summarize_concierge.py
 M ski-client/jmeter/local/local_stack.sh
?? ski-client/jmeter/concierge/check_post_run.py
?? ski-client/jmeter/concierge/post_checks.jmx
?? ski-client/jmeter/concierge/save_exchange.groovy
?? ski-client/jmeter/concierge/test_make_questions.py
?? ski-client/jmeter/concierge/test_post_checks.py
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Write a local stand-in model and worker launcher, then start the stack</summary>

```bash
cd <scratch folder> && cat agentcheck/../bench-pg16.env | grep -v -i password; cat > agentcheck/standin_model.py <<'EOF'
"""LOCAL STAND-IN for the course's mock model (which is not available here): only for checking the test against the real
agent worker. Same response shape as ski_agent/gateway/resilient_llm_client.py documents; knobs on the command line.
Logs the messages of every request, so a check can see whether the agent sent the conversation's history."""
import argparse, json, random, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
ap = argparse.ArgumentParser()
ap.add_argument("--port", type=int, default=9000); ap.add_argument("--tail-rate", type=float, default=0.05)
ap.add_argument("--tail-s", type=float, default=6); ap.add_argument("--rate-limit", type=float, default=0.0)
ap.add_argument("--tool-rate", type=float, default=0.5); ap.add_argument("--log", required=True)
a = ap.parse_args(); rnd = random.Random(6650); lock = threading.Lock(); log = open(a.log, "a")
class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *_): pass
    def reply(self, code, body, **h):
        b = json.dumps(body).encode(); self.send_response(code)
        self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b)))
        for k, v in h.items(): self.send_header(k.replace("_", "-"), v)
        self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        with lock: r429, rtail, rtool, lat = rnd.random(), rnd.random(), rnd.random(), rnd.uniform(0.8, 1.2)
        if r429 < a.rate_limit: return self.reply(429, {"error": "rate limited"}, Retry_After="1")
        time.sleep(a.tail_s if rtail < a.tail_rate else lat)
        m = req["messages"]; tools = req.get("tools"); tin = len(json.dumps(m)) // 4
        with lock: log.write(json.dumps({"t": time.time(), "messages": m}) + "\n"); log.flush()
        if tools and not any(x["role"] == "tool" for x in m) and rtool < a.tool_rate:
            msg = {"role": "assistant", "content": None, "tool_calls": [{"id": "c1", "type": "function", "function": {
                "name": tools[0]["function"]["name"], "arguments": "{\"skierID\": 12345}"}}]}
        else:
            msg = {"role": "assistant", "content": "Stand-in model text: you skied 14,250 feet today. Great day!"}
        try: self.reply(200, {"choices": [{"message": msg, "finish_reason": "stop"}],
                              "usage": {"prompt_tokens": tin, "completion_tokens": 60, "estimated_cost_usd": tin * 0.5e-6 + 60 * 1.5e-6}})
        except (BrokenPipeError, ConnectionResetError): pass
ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
EOF
cat > agentcheck/run_worker.py <<'EOF'
"""Runs the teammates' worker as it is (ski_agent.worker.__main__.main), with one change: the resort search uses their own
test embedder (concierge-service/tests/fakes.py HashingEmbedder) instead of the 90 MB embedding model."""
import asyncio, importlib.util, logging, os, sys
AGENT = os.path.expanduser("~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent")
sys.dont_write_bytecode = True
sys.path.insert(0, AGENT + "/src")
import ski_agent.worker.concierge_adapter                       # puts concierge-service on sys.path
import app.retrieval.config as rag
spec = importlib.util.spec_from_file_location("fakes", AGENT + "/src/ski_agent/concierge-service/tests/fakes.py")
fakes = importlib.util.module_from_spec(spec); spec.loader.exec_module(fakes)
rag.FastEmbedEmbedder = lambda config: fakes.HashingEmbedder()
from ski_agent.worker.__main__ import main
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
asyncio.run(main())
EOF
LOCAL_PG=docker bash ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/local/local_stack.sh start; curl -s localhost:8080/ski-servlet/concierge/status; echo; curl -s localhost:8080/ski-servlet/skiers/7/stats | head -c 400; echo; docker exec skitrak-pg16 psql -U ski -d ski -At -c "SELECT status,count(*) FROM concierge_job GROUP BY 1" -c "\d concierge_job" | head -40
```

Result:

```text
# Copy to bench.env (not committed) and fill in. run_mixed.sh and run_steps.sh read it.
# Two ready-made setups: the local stack (as is), and EC2 (comment out the local block, fill in the EC2 block).

# ---------------- local stack (local/local_stack.sh) ----------------
TARGET_HOST=localhost
TARGET_PORT=8080
TARGET_CONTEXT=/ski-servlet
TARGET_LABEL="laptop, PostgreSQL 16 in Docker (local measurement)"
PROFILE=aws                 # test data: data/<profile>/ from  python3 make_test_data.py --profile local
CHECK_VIA=local               # how the checks reach PostgreSQL and the consumer: local, or ssh (EC2)
LOCAL_PSQL="psql -h localhost -p 55434 -U ski -d ski"
LOCAL_CONSUMER=http://localhost:8081

# ---------------- EC2 (formal runs): remove the "# " and fill in the empty values ----------------
# TARGET_HOST=                      # the load balancer's DNS name, without http://
# TARGET_PORT=80
# TARGET_CONTEXT=/ski-servlet
# TARGET_LABEL=team-ec2
# PROFILE=aws
# CHECK_VIA=ssh
# SSH_KEY=                          # path of the .pem key that opens the database and consumer nodes
# SSH_USER=ec2-user
# DB_NODE=                          # public IP or DNS name of the database node
# CONSUMER_NODE=                    # public IP or DNS name of the consumer node
# PG_CONTAINER=pg                   # the PostgreSQL container on the database node
# APP_COMMIT=                       # git commit of the version deployed on EC2 (required: it goes into run.json)

# ---------------- JMeter ----------------
JMETER=~/skitrak-local/apache-jmeter-5.6.3/bin/jmeter
JMETER_JAVA_HOME=~/Library/Java/JavaVirtualMachines/corretto-21.0.9/Contents/Home
JMETER_HEAP="-Xms1g -Xmx1g"   # 1,000 users: use "-Xms2g -Xmx2g"
LAPTOP_LABEL=macbook-local

# ---------------- defaults for a run (override with -Jthreads= -Jrate= -Jduration= -Jwarmup= -Jrampup=) ----------------
THREADS=50
RATE=1000                       # requests/s, all users together
DURATION=240                   # measured seconds, after the warm-up
WARMUP=30                     # seconds dropped from the response-time numbers (its swipes are still checked)
RAMPUP=10
PRELOAD_THREADS=50            # used by --reset to load data/<profile>/preload.csv
PRELOAD_RATE=4000
SETTLE_TIMEOUT=300            # at most this long to wait for PostgreSQL to hold every accepted swipe
STEP_MAX_P99_MS=1000          # run_steps.sh: a step with a higher p99 is over capacity
[16:39:46] PostgreSQL 16.16 in Docker (skitrak-pg16, shared_buffers 2GB) on localhost:55434 (database ski)
[16:39:51] RabbitMQ up on localhost:5672 (management UI http://localhost:15672, user ski)
[16:39:52] consumer up (health http://localhost:8081/health)
[16:39:53] server up: http://localhost:8080/ski-servlet
{"queueDepth":0,"waiter":{"waiting":0,"completed":0,"completedByNotification":0,"notificationBeforeRegister":0,"pollMs":1000,"dbPoll":true,"timedOut":0,"rescuedAtDeadline":0,"pollErrors":0},"notify":"on","resultListener":{"serverId":"MacBook-e59d33","received":0,"reconnects":0}}
{"skierID":7,"totalRuns":11,"totalVertical":2382,"favoriteLift":37,"favoriteLiftRuns":2,"perResortDay":[{"resortID":1,"dayID":222,"runs":2,"vertical":476},{"resortID":2,"dayID":222,"runs":1,"vertical":273},{"resortID":3,"dayID":222,"runs":1,"vertical":74},{"resortID":5,"dayID":222,"runs":1,"vertical":296},{"resortID":6,"dayID":222,"runs":2,"vertical":546},{"resortID":8,"dayID":222,"runs":3,"vertic
done|1289
failed|72
job_id|text||not null|
kind|text||not null|
skier_id|integer||not null|
friend_id|integer|||
resort_id|integer|||
day_id|integer|||
question|text|||
status|text||not null|
answer|text|||
degraded|boolean||not null|false
fallback_reason|text|||
error|text|||
llm_calls|integer||not null|0
retries|integer||not null|0
tokens_in|integer||not null|0
tokens_out|integer||not null|0
cost_usd|double precision||not null|0
created_ms|bigint||not null|
started_ms|bigint|||
finished_ms|bigint|||
conversation_id|text|||
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Start the real worker with a stand-in model and do a short run</summary>

```bash
cd <scratch folder>/agentcheck && cat > start_agent.sh <<'EOF'
#!/bin/bash
# start_agent.sh <name> <stand-in model args...>   starts the stand-in model and the real worker; pids in <name>.pids
cd "$(dirname "$0")"; n=$1; shift
source ~/skitrak-local/local.env
nohup .venv/bin/python standin_model.py --log "$PWD/$n.model.jsonl" "$@" > "$n.model.out" 2>&1 & echo $! > "$n.pids"
export RABBITMQ_URL="amqp://ski:$RABBIT_PASSWORD@localhost:5672/" AGENT_DB_DSN="host=localhost port=55434 dbname=ski user=ski" \
  SKI_API_BASE_URL=http://localhost:8080/ski-servlet LLM_BASE_URL=http://localhost:9000 RAG_BACKEND=memory METRICS_DIR="$PWD/metrics-$n"
nohup .venv/bin/python run_worker.py > "$n.worker.log" 2>&1 & echo $! >> "$n.pids"
for _ in $(seq 1 30); do grep -q 'consuming' "$n.worker.log" && break; sleep 1; done
grep -E 'handling|metrics:|consuming|Error' "$n.worker.log"
EOF
cat > stop_agent.sh <<'EOF'
#!/bin/bash
cd "$(dirname "$0")"; for p in $(tail -r "$1.pids"); do kill -TERM "$p" 2>/dev/null; done; sleep 2; for p in $(cat "$1.pids"); do kill -0 "$p" 2>/dev/null && echo "still running $p"; done; rm -f "$1.pids"
EOF
bash start_agent.sh smoke
J=~/skitrak-local/apache-jmeter-5.6.3; cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && $(/usr/libexec/java_home -v 21)/bin/java -cp "$J/lib/*:$J/lib/ext/*" groovy.ui.GroovyMain test_reply.groovy "$J" 2>&1 | grep -v -i warn | tail -4
grep -c friendID ../data/aws/concierge_questions.csv
S=<scratch folder>
BENCH_ENV=$S/bench-pg16.env bash run_concierge.sh smoke --condition healthy --model "local stand-in model" --out $S/runs/smoke -Jrate=1 -Jsend_s=20 -Jwarmup=5 -Jrampup=3; echo "exit $?"; grep -c friendID ../data/aws/concierge_questions.csv
```

Result:

*[Output not reproduced: it printed excerpts of the raw session logs, which are reproduced in full in these transcript files.]*

</details>

<details><summary>Tool call: Bash — Check the follow-up&#x27;s context and run the teammates&#x27; analysis on the run</summary>

```bash
cd <scratch folder> && python3 - <<'EOF'
import json
for l in open('agentcheck/smoke.model.jsonl'):
    m=json.loads(l)["messages"]
    if any("how much vertical was that" in (x.get("content") or "") for x in m):
        print([(x["role"],(x.get("content") or "tool_call")[:60]) for x in m if x["role"]!="system"])
EOF
cut -d, -f1-5 runs/smoke/results.jtl | grep -E 'post_|timeStamp'; grep -c '' runs/smoke/results.jtl; ls runs/smoke runs/smoke/post
rm -rf runs/smoke-analyze; mkdir runs/smoke-analyze; cp runs/smoke/results.jtl runs/smoke/sample_recap.txt agentcheck/metrics-smoke/*.jsonl runs/smoke-analyze/
A=~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-agent/scripts/analyze.py
echo "=== whole run"; PYTHONDONTWRITEBYTECODE=1 python3 $A runs/smoke-analyze 2>&1 | sed -n 1,24p
echo "=== measured window"; PYTHONDONTWRITEBYTECODE=1 python3 $A runs/smoke-analyze --since 1797468014.804 --until 1797468029.804 2>&1
```

Result:

*[Output not reproduced: it printed excerpts of the raw session logs, which are reproduced in full in these transcript files.]*

</details>

<details><summary>Tool call: Bash — Run healthy, slow and rate-limited conditions with the real worker</summary>

```bash
S=<scratch folder>; cd $S/agentcheck && bash stop_agent.sh smoke; cat > three.sh <<EOF
cd $S/agentcheck
C=~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge
export BENCH_ENV=$S/bench-pg16.env
run() { # name condition skier knobs-text model-args...
  n=\$1; c=\$2; k=\$3; t=\$4; shift 4
  bash start_agent.sh \$n "\$@" > /dev/null
  bash \$C/run_concierge.sh \$n --condition \$c --model "\$t" --check-skier \$k --out $S/runs/\$n -Jrate=2 -Jsend_s=90 -Jwarmup=20 -Jrampup=5 > $S/runs/\$n.out 2>&1
  echo "\$n exit \$?"
  bash stop_agent.sh \$n
}
run healthy healthy 101 "LOCAL stand-in model: 0.8-1.2 s, 5% tail of 6 s"
run slow slow 102 "LOCAL stand-in model: 40% tail of 15 s" --tail-rate 0.4 --tail-s 15
run limited rate-limited 103 "LOCAL stand-in model: 30% of calls 429, Retry-After 1" --rate-limit 0.3
python3 \$C/compare_concierge.py $S/runs/healthy $S/runs/slow $S/runs/limited --title "LOCAL check: real agent worker, stand-in model" --out-md $S/runs/comparison.md > /dev/null; echo "compare exit \$?"
EOF
bash three.sh
```

Result:

```text
Command running in background with ID: <local id>. Output is being written to: <session temp folder>/tasks/<local id>.output. You will be notified when it completes — do not poll that file or sleep while waiting. Read the file only if the user asks for progress, or if you need a line it prints before you can go on, such as a server's ready line or port.
Session cwd remains ~/Desktop/NEU_CSA/cs6650/Assignment_1; directory changes made by the backgrounded command do not apply to subsequent commands.
```

</details>

While that runs (about 7 minutes), I'm updating the docs. I'm leaving the runner script alone until the runs finish, because bash reads it as it goes.

<details><summary>Tool call: Bash — Update the Concierge test docs</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && python3 - <<'PATCH'
def edit(p, pairs):
    s=open(p).read()
    for a,b in pairs:
        assert s.count(a)==1,(p,s.count(a),a[:90]); s=s.replace(a,b)
    open(p,'w').write(s)
edit('README.md', [
('''JMeter users ask the concierge questions over the WebSocket `/ski-servlet/concierge-ws` at a fixed rate. Each sample is
one question, timed from sending it to its **final** reply: the `queued` reply in between is skipped. Run it once per
model condition (healthy, slow, rate-limited) with the same settings, and compare the runs.

    question --WebSocket--> server --concierge.jobs--> agent --> mock model
    final reply <--------- server <-- job row / result -- agent          (HANDSHAKE_AGENT.md)
''','''JMeter users ask the concierge questions over the WebSocket `/ski-servlet/concierge-ws` at a fixed rate. Each sample is
one question, timed from sending it to its **final** reply: the `queued` reply in between is skipped. Run it once per
model condition (healthy, slow, rate-limited) with the same settings, and compare the runs.

    question --WebSocket--> server --concierge.jobs--> agent worker --> mock model
    final reply <--------- server <-- concierge.results, job row -- agent worker     (HANDSHAKE_AGENT.md)

**The load** is `ask` questions only, the same ones in the same order in every run, each in a conversation of its own.
**After the load**, when the queue is empty, one user checks two things that are not load and not in its numbers: a
follow-up question in the same conversation, and one recap, compared with the skier's stats.
'''),
('''| `timeout` (504) | no answer within the server's 15 s wait (`CONCIERGE_WAIT_MS`); the job goes on |
| `failed` (502) | the agent closed the job as failed |
''','''| `timeout` (504) | no answer within the server's 15 s wait (`CONCIERGE_WAIT_MS`); the job goes on |
| `failed` (502) | the agent closed the job as failed, for example `sla_expired_in_queue` (older than its 12 s limit when picked up) |
'''),
('''| `make_questions.py` | the questions (fixed seed): about 80% `ask` (half of them about a friend), 20% `recap`, for the skiers of the test data on day 222 |
| `concierge.jmx` | the JMeter test: one WebSocket connection per user, one open question each, a fixed question rate |
| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id. A''','''| `make_questions.py` | the questions (fixed seed): `ask` questions about the skier's stats, the leaderboard and the resort, for the skiers of the test data on day 222 |
| `concierge.jmx` | the load test: one WebSocket connection per user, one open question each, a fixed question rate |
| `post_checks.jmx`, `save_exchange.groovy` | after the load: a question, its follow-up and one recap, each saved with its reply |
| `check_post_run.py` | checks them: the conversation, its saved history, and the recap's numbers against the skier's stats |
| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id, conversation id. A'''),
('''(the server's `GET /concierge/status`), and the agent's health if given |''','''(the server's `GET /concierge/status`) |'''),
('''| `run_concierge.sh` | one run: JMeter, queue depth, the job rows from PostgreSQL, summary and checks, all in one folder |
''','''| `run_concierge.sh` | one run: the load, queue depth, the job rows from PostgreSQL, summary and checks, then the part after the load, all in one folder |
'''),
('''lines of `../bench.env.example` (defaults: 2 questions/s for 150 s, the first 30 s not measured). The questions file
(`../data/<profile>/concierge_questions.csv`) is written on the first run.
''','''lines of `../bench.env.example` (defaults: 2 questions/s for 150 s, the first 30 s not measured).

Nothing to do for the questions: the runner makes `../data/<profile>/concierge_questions.csv` again before every run, so
a file left from an older version (with `friendID` and recaps) is replaced, and the run says so.
'''),
('''bash run_concierge.sh healthy_1 --condition healthy --model "mock defaults"
bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000"
bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3"
''','''bash run_concierge.sh healthy_1 --condition healthy --model "mock defaults" --check-skier 101
bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000" --check-skier 102
bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3" --check-skier 103
'''),
('''(in `run.json` and the summary). Set `AGENT_COMMIT` in `bench.env` so the agent's version is recorded too, and
`AGENT_HEALTH_URL` to sample the agent's own counters with the queue depth. Use the same rate and length for all three
conditions. Between runs, the queue should be empty (the summary warns if it was not).
''','''(in `run.json` and the summary). Set `AGENT_COMMIT` in `bench.env` so the agent's version is recorded too. Use the same
rate and length for all three conditions. Between runs, the queue should be empty (the summary warns if it was not).

`--check-skier` is who asks in the part after the load: any skier with rides in the test data. Use another one in each
run: the agent stores one recap per skier and day, and a second request gets the stored text without a model call (the
checks then say so). The worker must handle both kinds of job (`WORKER_KINDS=recap,ask`, its default).
'''),
('''  created) and agent work (finished - picked up), the model calls, tokens and **cost per 1,000 questions**. Every
''','''  created) and agent work (finished - picked up), why answers were degraded and jobs failed, the model calls, tokens and
  **cost per 1,000 questions**. Every
'''),
('''- `results.jtl` (one row per question, with `c_event`, `c_code`, `c_degraded`, `c_jobid`), `status.csv` (queue depth per
  second, for the queue-depth graph), `jobs.csv` (the job rows), `run.json` (condition, settings, versions).
''','''- `results.jtl` (one row per question, with `c_event`, `c_code`, `c_degraded`, `c_jobid`, `c_convid`), `status.csv` (queue
  depth per second, for the queue-depth graph), `jobs.csv` (the job rows), `run.json` (condition, settings, versions).
- from the part after the load: `post_checks.md` (its checks, the two turns and the recap with a table of every fact),
  `sample_recap.txt` (the recap as the user got it), `post/` (each message with its reply, the stats, the saved history).

## After the load: two turns and one recap

Sent when the load is over, its job rows are read and summarized, and the queue is empty. In `results.jtl` these rows
are labelled `post_*`; the summary, the comparison and the agent team's `analyze.py` leave them out of every number.

| check | passes when |
|---|---|
| first question answered, with a conversationId | code 200, text, and the id the server gave the new conversation |
| follow-up stays in the conversation | the same skier's next question, sent with that id, is answered with the same id and a job of its own |
| both turns saved, the first before the follow-up was picked up | the agent's table `concierge.conversation_messages` holds both questions and answers, word for word, and the first turn was there when the follow-up's job started. WARN if the table cannot be read |
| recap answered | code 200 and text (full, degraded or stored earlier: the detail says which) |
| recap matches the skier's stats | the 11 facts of its first paragraph (day, runs, vertical, resorts, favorite lift, season, best day) equal `GET /skiers/{id}/stats` |

The follow-up waits 4 s, because the agent sends an answer first and saves the turn after it (at most 3 s later). The
model's own paragraph in a recap is not checked: the mock's text is fixed, so its numbers need not fit the skier (the
detail lists the ones that are not in the stats). Whether the model *used* the first turn cannot be seen from outside:
that is in the agent's logs. `--no-post` leaves this part out.

## The agent's own metrics

The worker writes `jobs-*.jsonl` and `samples-*.jsonl` (breaker state, calls per outcome); the agent team's
`ski-agent/scripts/collect_run.sh` copies them into a run folder and `analyze.py` reads them with this test's
`results.jtl`, `post_recap` row and `sample_recap.txt`. By default it counts the whole load, warm-up included. For the same
questions as `summary.md`, give it the window that `run_concierge.sh` prints at the end (`--since ... --until ...`).
'''),
('''Exit status: 0 the checks passed, 1 a check failed, 2 the run could not start, 3 incomplete (interrupted, or JMeter did not
finish). A run's checks''','''Exit status: 0 all checks passed, 1 a check of the load failed, 2 the run could not start, 3 the load is incomplete
(interrupted, or JMeter did not finish), 4 only the checks after the load failed (the load's numbers are valid). A run's checks'''),
('''## Checked locally (2026-12-13)

On the laptop''','''## Checked locally

RESULTS_PLACEHOLDER
**2026-12-13, before the agent existed** (with the older question mix). On the laptop'''),
('''| `test_summarize_concierge.py` | 7 cases (complete; one row missing; no rows read; one job running; a question with no final reply; a refused question, which has no job) and the comparison: all pass |

Not run yet: the agent and the mock model (the three conditions).
''','''
Tests without a server (a few seconds): `python3 test_make_questions.py`, `python3 test_post_checks.py` (its recap texts
come from the agent's own code), `python3 test_summarize_concierge.py`, and `test_reply.groovy` (command in the file).

Not run yet: the three conditions with the deployed agent and the course's mock model.
'''),
])
edit('example/README.md', [
('''`comparison.md` is the side-by-side table''','''> **Older than the agent.** These runs are from 2026-12-13, before the agent worker was in the repository, and used the
> older questions (`ask` and `recap`). The load is now `ask` questions only, and the table has one more row (the reasons
> of degraded and failed jobs). The real agent also behaves differently from the made-up rules below: it gives up a model
> call after 3 s, tries up to 3 times, and has a circuit breaker.

`comparison.md` is the side-by-side table'''),
('''bash run_concierge.sh example_slow --condition slow --model''','''bash run_concierge.sh example_slow --no-post --condition slow --model'''),
('''each condition in turn (an empty queue first, the sample jobs in the background, then the test):
''','''each condition in turn (an empty queue first, the sample jobs in the background, then the test; `--no-post`, because
the sample answers are placeholders, not recaps):
'''),
])
edit('../README.md', [
('''| `concierge/` | the concierge test: time from sending a question over the WebSocket to its final reply, per model condition (`concierge/README.md`) |''',
 '''| `concierge/` | the concierge test: time from sending a question over the WebSocket to its final reply, per model condition; then a two-turn check and a sample recap (`concierge/README.md`) |'''),
])
PATCH
git diff --stat -- . ; grep -n -i 'friend\|AGENT_HEALTH\|recap' README.md | head -30
```

Result:

*[Output not reproduced: it printed excerpts of the raw session logs, which are reproduced in full in these transcript files.]*

</details>

The docs are drafted. The failure checks come next, once the three runs finish.

<details><summary>Tool call: Bash — Prepare failure checks for after the main runs</summary>

```bash
S=<scratch folder>; cat > $S/agentcheck/failures.sh <<EOF
cd $S/agentcheck
C=~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge
export BENCH_ENV=$S/bench-pg16.env
Q() { docker exec skitrak-pg16 psql -U ski -d ski -At -c "\$1"; }
run() { n=\$1; shift; bash \$C/run_concierge.sh \$n --condition healthy --model "LOCAL stand-in model" --out $S/runs/\$n -Jrate=1 -Jsend_s=8 -Jwarmup=2 -Jrampup=1 -Jconnections=10 "\$@" > $S/runs/\$n.out 2>&1; echo "== \$n: exit \$?"; grep -E '^checks of the load|INTERRUPTED' $S/runs/\$n.out; [ -f $S/runs/\$n/post_checks.md ] && grep -E '^\| (first|follow|both|recap)|^Interrupted' $S/runs/\$n/post_checks.md | cut -c1-260; }
bash start_agent.sh fail > /dev/null
# a planted wrong recap: a stored one whose season total is off by one
Q "DELETE FROM daily_recap WHERE skier_id = 104" > /dev/null
run f_first --check-skier 104
Q "UPDATE daily_recap SET answer = regexp_replace(answer, 'and (\d+) runs? over', 'and 99 runs over') WHERE skier_id = 104" 
run f_wrong_recap --check-skier 104
run f_no_rides --check-skier \$(Q "SELECT g FROM generate_series(50001,100000) g WHERE NOT EXISTS (SELECT 1 FROM skier_day d WHERE d.skier_id = g) LIMIT 1")
run f_no_post --no-post
# interrupted in the part after the load
bash \$C/run_concierge.sh f_interrupt --condition healthy --out $S/runs/f_interrupt -Jrate=1 -Jsend_s=8 -Jwarmup=2 -Jrampup=1 -Jconnections=10 > $S/runs/f_interrupt.out 2>&1 & P=\$!
for _ in \$(seq 1 60); do grep -q 'after the load: two turns' $S/runs/f_interrupt.out && break; sleep 0.5; done; sleep 3; kill -TERM \$P; wait \$P; echo "== f_interrupt: exit \$?"; tail -1 $S/runs/f_interrupt.out | cut -c1-200; head -1 $S/runs/f_interrupt/checks.md; head -3 $S/runs/f_interrupt/post_checks.md; pgrep -fl 'post_checks.jmx|sample_status.py' || echo "nothing left running"
bash stop_agent.sh fail
run f_no_agent
docker exec skitrak-rabbit rabbitmqctl -q purge_queue concierge.jobs
EOF
echo ok
```

Result:

```text
ok
```

</details>

I'm waiting for the three runs to finish; I'll get a notification when they do.

*[App notification: Background command "Run healthy, slow and rate-limited conditions with the real worker" completed (exit code 0).]*

<details><summary>Tool call: Bash — Show the three runs&#x27; comparison and checks</summary>

```bash
S=<scratch folder>; cat <session temp folder>/tasks/<local id>.output; cat $S/runs/comparison.md; for r in healthy slow limited; do echo "##### $r"; cat $S/runs/$r/checks.md; sed -n 1,30p $S/runs/$r/post_checks.md; grep '^Why' $S/runs/$r/summary.md; done; python3 - <<EOF
import csv
a={}
for r in ("healthy","slow","limited"):
    rows=[x for x in csv.DictReader(open("$S/runs/%s/results.jtl"%r)) if x["label"]=="ask"]
    print(r,len(rows),len({x["c_convid"] for x in rows}))
EOF
```

Result:

```text
healthy exit 0
slow exit 0
limited exit 0
compare exit 0

[exited with code 0]
# LOCAL check: real agent worker, stand-in model

Same settings in every run (rate, length, connections, read timeout, questions, versions, target); only the model condition differs: 2 questions/s for 90 s, the first 20 s not measured.

| | healthy | slow | limited |
|---|---|---|---|
| model condition | **healthy** | **slow** | **rate-limited** |
| model settings | LOCAL stand-in model: 0.8-1.2 s, 5% tail of 6 s | LOCAL stand-in model: 40% tail of 15 s | LOCAL stand-in model: 30% of calls 429, Retry-After 1 |
| questions measured (sent/s, target) | 140 (2.0/s, 2) | 140 (2.0/s, 2) | 140 (2.0/s, 2) |
| answered | 100.0% | 100.0% | 100.0% |
| of all: degraded answers | 0.0% | 65.7% | 8.6% |
| of all: timeouts (504) | 0.0% | 0.0% | 0.0% |
| of all: failed (502) | 0.0% | 0.0% | 0.0% |
| of all: refused (400/429/503) | 0.0% | 0.0% | 0.0% |
| of all: no final reply | 0.0% | 0.0% | 0.0% |
| time to final reply, all (ms) p50 / p95 / p99 | 1,900 / 4,227 / 5,236 | 1,549 / 7,512 / 9,523 | 2,101 / 5,655 / 7,090 |
| time to final reply, answers (ms) p50 / p95 / p99 | 1,900 / 4,227 / 5,236 | 1,549 / 7,512 / 9,523 | 2,101 / 5,655 / 7,090 |
| time to final reply, max (ms) | 5,236 | 10,519 | 7,234 |
| queue depth, measured window: max / mean | 1 / 0.0 | 8 / 0.8 | 3 / 0.1 |
| queue depth at the end | 0 | 0 | 0 |
| queue wait (ms) p50 / p95 | 4 / 10 | 5 / 2,483 | 4 / 365 |
| agent work (ms) p50 / p95 | 1,889 / 4,175 | 836 / 7,501 | 2,059 / 5,399 |
| job rows: degraded (incl. answers that came after the user's timeout) | 0.0% | 65.7% | 8.6% |
| job rows: reasons of degraded and failed | - | degraded: circuit_open 90, degraded: llm_timeout 2 | degraded: rate_limited 9, degraded: llm_timeout 3 |
| model calls per question (retries) | 1.52 (0.09) | 0.56 (0.42) | 1.38 (0.77) |
| cost per 1,000 questions | $0.3037 | $0.1075 | $0.2719 |
| job rows expected / found | 140 / 140 | 140 / 140 | 140 / 140 |
| job rows missing | 0 | 0 | 0 |
| jobs unfinished when read (queued / running) | 0 / 0 | 0 / 0 | 0 / 0 |
| checks (warnings) | PASS (0) | PASS (0) | PASS (0) |

Shares are of the questions sent in the measured window; times run from sending a question to its final reply (nearest-rank percentiles). Queue wait = picked up - created, agent work = finished - picked up (job rows). A PROVISIONAL cost leaves out jobs whose rows were missing (no job id in the reply, or not among the rows read) or still queued or running when the run read its rows: the final cost is at least that.
##### healthy
# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, 180 questions sent in all |
| every question got its final reply | PASS | 0 of 140 measured questions without one (none) |
| nothing refused by the server's own limits | PASS | no 400 or 429 replies |
| target rate reached | PASS | 180 of 180 planned questions sent; 140 in the measured 70 s (expected about 140 at 2/s, at least 105 with random arrival times) |
| queue empty at the start | PASS | queue depth 0 when the run started |
| every expected job row found | PASS | 140 of 140 (one per measured question the server accepted) |
| jobs finished when their rows were read | PASS | all 140 found jobs done or failed |
# Checks after the measured run: PASS

Sent after the load test had ended (skier 101); not part of its numbers.

| check | result | detail |
|---|---|---|
| first question answered, with a conversationId | PASS | answer in 2199 ms |
| follow-up stays in the conversation | PASS | answer in 1190 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4162 ms before the follow-up was picked up |
| recap answered | PASS | answer in 1134 ms |
| recap matches the skier's stats | PASS | all 11 facts equal GET /skiers/{id}/stats. The model's paragraph also has 14,250, not in the stats |

## Two turns

**How many runs did I ski today?**

> Stand-in model text: you skied 14,250 feet today. Great day!

**And how much vertical was that?**

> Stand-in model text: you skied 14,250 feet today. Great day!

## Sample recap

> On day 222 you skied 1,594 vertical feet across 7 runs at resorts 3, 5, 6, 10; your favorite lift is Lift 9 (2 runs). Season so far: 1,594 vertical feet and 7 runs over 1 day; your best day was day 222 with 1,594 feet.
> 
> Stand-in model text: you skied 14,250 feet today. Great day!

| fact | recap | stats | |
|---|---|---|---|
##### slow
# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, 180 questions sent in all |
| every question got its final reply | PASS | 0 of 140 measured questions without one (none) |
| nothing refused by the server's own limits | PASS | no 400 or 429 replies |
| target rate reached | PASS | 180 of 180 planned questions sent; 140 in the measured 70 s (expected about 140 at 2/s, at least 105 with random arrival times) |
| queue empty at the start | PASS | queue depth 0 when the run started |
| every expected job row found | PASS | 140 of 140 (one per measured question the server accepted) |
| jobs finished when their rows were read | PASS | all 140 found jobs done or failed |
# Checks after the measured run: PASS

Sent after the load test had ended (skier 102); not part of its numbers.

| check | result | detail |
|---|---|---|
| first question answered, with a conversationId | PASS | answer in 2143 ms |
| follow-up stays in the conversation | PASS | answer in 4228 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4181 ms before the follow-up was picked up |
| recap answered | PASS | answer in 1150 ms |
| recap matches the skier's stats | PASS | all 11 facts equal GET /skiers/{id}/stats. The model's paragraph also has 14,250, not in the stats |

## Two turns

**How many runs did I ski today?**

> Stand-in model text: you skied 14,250 feet today. Great day!

**And how much vertical was that?**

> Stand-in model text: you skied 14,250 feet today. Great day!

## Sample recap

> On day 222 you skied 1,310 vertical feet across 5 runs at resorts 3, 4, 6, 10; your favorite lift is Lift 12 (1 run). Season so far: 1,310 vertical feet and 5 runs over 1 day; your best day was day 222 with 1,310 feet.
> 
> Stand-in model text: you skied 14,250 feet today. Great day!

| fact | recap | stats | |
|---|---|---|---|
Why: degraded: circuit_open 90, degraded: llm_timeout 2.
##### limited
# Checks: PASS

| check | result | detail |
|---|---|---|
| JMeter run complete | PASS | exit 0, end of run, 180 questions sent in all |
| every question got its final reply | PASS | 0 of 140 measured questions without one (none) |
| nothing refused by the server's own limits | PASS | no 400 or 429 replies |
| target rate reached | PASS | 180 of 180 planned questions sent; 140 in the measured 70 s (expected about 140 at 2/s, at least 105 with random arrival times) |
| queue empty at the start | PASS | queue depth 0 when the run started |
| every expected job row found | PASS | 140 of 140 (one per measured question the server accepted) |
| jobs finished when their rows were read | PASS | all 140 found jobs done or failed |
# Checks after the measured run: PASS

Sent after the load test had ended (skier 103); not part of its numbers.

| check | result | detail |
|---|---|---|
| first question answered, with a conversationId | PASS | answer in 3426 ms |
| follow-up stays in the conversation | PASS | answer in 4116 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4160 ms before the follow-up was picked up |
| recap answered | PASS | answer in 911 ms |
| recap matches the skier's stats | PASS | all 11 facts equal GET /skiers/{id}/stats. The model's paragraph also has 14,250, not in the stats |

## Two turns

**How many runs did I ski today?**

> Stand-in model text: you skied 14,250 feet today. Great day!

**And how much vertical was that?**

> Stand-in model text: you skied 14,250 feet today. Great day!

## Sample recap

> On day 222 you skied 937 vertical feet across 6 runs at resorts 1, 4, 9, 10; your favorite lift is Lift 34 (2 runs). Season so far: 937 vertical feet and 6 runs over 1 day; your best day was day 222 with 937 feet.
> 
> Stand-in model text: you skied 14,250 feet today. Great day!

| fact | recap | stats | |
|---|---|---|---|
Why: degraded: rate_limited 9, degraded: llm_timeout 3.
healthy 180 180
slow 180 180
limited 180 180
```

</details>

<details><summary>Tool call: Bash — Confirm from the database that all three runs asked the same questions</summary>

```bash
S=<scratch folder>; docker exec skitrak-pg16 psql -U ski -d ski -At -F' | ' -c "WITH r AS (SELECT question, created_ms, skier_id, resort_id, row_number() OVER (ORDER BY created_ms) n FROM concierge_job WHERE kind='ask' AND conversation_id IS NOT NULL) SELECT count(*), count(distinct question) FROM r"; python3 - <<EOF
import csv,subprocess,collections
runs={}
for r in ("healthy","slow","limited"):
    ids=[x["c_jobid"] for x in csv.DictReader(open("$S/runs/%s/results.jtl"%r)) if x["label"]=="ask"]
    q="SELECT skier_id,resort_id,day_id,question FROM concierge_job WHERE job_id IN (%s)"%",".join("'%s'"%i for i in ids)
    out=subprocess.run(["docker","exec","skitrak-pg16","psql","-U","ski","-d","ski","-At","-c",q],capture_output=True,text=True).stdout.split("\n")
    runs[r]=collections.Counter(filter(None,out)); print(r,len(ids),sum(runs[r].values()))
print("same questions in all three:",runs["healthy"]==runs["slow"]==runs["limited"])
f=[l.split("|",1)[1] for l in open("~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/data/aws/concierge_questions.csv")][:180]
import json
want=collections.Counter("%d|%d|%d|%s"%(m["skierID"],m["resortID"],m["dayID"],m["question"]) for m in (json.loads("{%s}"%x) for x in f))
print("and they are the first 180 rows of the file:",want==runs["healthy"])
EOF
```

Result:

```text
568 | 9
healthy 180 180
slow 180 180
limited 180 180
same questions in all three: True
and they are the first 180 rows of the file: True
```

</details>

<details><summary>Tool call: Bash — Run the planted-error, interrupt and no-agent checks</summary>

```bash
bash <scratch folder>/agentcheck/failures.sh
```

Result:

```text
== f_first: exit 0
checks of the load: PASS; after the load: PASS
| first question answered, with a conversationId | PASS | answer in 1833 ms |
| follow-up stays in the conversation | PASS | answer in 1947 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4159 ms before the follow-up was picked up |
| recap answered | PASS | answer in 1164 ms |
| recap matches the skier's stats | PASS | all 11 facts equal GET /skiers/{id}/stats. The model's paragraph also has 14,250, not in the stats |
UPDATE 1
== f_wrong_recap: exit 4
checks of the load: PASS; after the load: FAIL
| first question answered, with a conversationId | PASS | answer in 1127 ms |
| follow-up stays in the conversation | PASS | answer in 1929 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4162 ms before the follow-up was picked up |
| recap answered | PASS | answer stored earlier for this skier and day (no model call) in 16 ms |
| recap matches the skier's stats | FAIL | season runs 99 instead of 16 (a recap stored earlier: the skier's stats may have changed since; choose another skier with --check-skier). The model's paragraph also has 14,250, not in the stats |
== f_no_rides: exit 4
checks of the load: PASS; after the load: FAIL
| first question answered, with a conversationId | PASS | answer in 2246 ms |
| follow-up stays in the conversation | PASS | answer in 1010 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4168 ms before the follow-up was picked up |
| recap answered | PASS | answer stored earlier for this skier and day (no model call) in 16 ms |
| recap matches the skier's stats | FAIL | GET /skiers/{id}/stats answered 404: not a skier with known rides. Load the test data, or choose another skier with --check-skier |
== f_no_post: exit 0
checks of the load: PASS; after the load: not run
== f_interrupt: exit 4
INTERRUPTED during checks after the load: the load's results in <scratch folder>/runs/f_inter
# Checks: PASS
# Checks after the measured run: FAIL (INCOMPLETE)

Interrupted. The load test before them was complete: see summary.md and checks.md.
20111 ~/Library/Java/JavaVirtualMachines/corretto-21.0.9/Contents/Home/bin/java --add-opens java.desktop/sun.awt=ALL-UNNAMED --add-opens java.desktop/sun.swing=ALL-UNNAMED --add-opens java.desktop/javax.swing.text.html=ALL-UNNAMED --add-opens java.desktop/java.awt=ALL-UNNAMED --add-opens java.desktop/java.awt.font=ALL-UNNAMED --add-opens=java.base/java.lang=ALL-UNNAMED --add-opens=java.base/java.lang.invoke=ALL-UNNAMED --add-opens=java.base/java.lang.reflect=ALL-UNNAMED --add-opens=java.base/java.util=ALL-UNNAMED --add-opens=java.base/java.text=ALL-UNNAMED --add-opens=java.desktop/sun.awt.X11=ALL-UNNAMED --add-opens=java.desktop/sun.awt.shell=ALL-UNNAMED -server -XX:+HeapDumpOnOutOfMemoryError -Xms1g -Xmx1g -XX:MaxMetaspaceSize=256m -XX:+UseG1GC -XX:MaxGCPauseMillis=100 -XX:G1ReservePercent=20 -Djava.security.egd=file:/dev/urandom -Duser.language=en -Duser.region=EN -Xdock:icon=~/skitrak-local/apache-jmeter-5.6.3/bin/../docs/images/jmeter_square.png -Xdock:name=JMeter -Xdock:icon=~/skitrak-local/apache-jmeter-5.6.3/bin/../docs/images/jmeter_square.png -Dapple.laf.useScreenMenuBar=true -Dapple.eawt.quitStrategy=CLOSE_ALL_WINDOWS -jar ~/skitrak-local/apache-jmeter-5.6.3/bin/ApacheJMeter.jar -n -t ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge/post_checks.jmx -Jhost=localhost -Jport=8080 -Jcontext=/ski-servlet -Jscriptdir=~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge -Joutdir=<scratch folder>/runs/f_interrupt -Jskier=7 -Jreadtimeout=20000 -Jsample_variables=c_event,c_code,c_degraded,c_jobid,c_convid -Jjmeter.save.saveservice.subresults=false -Jwebsocket.thread.stop.policy=wsClose -l <scratch folder>/runs/f_interrupt/results.jtl -j <scratch folder>/runs/f_interrupt/post/jmeter.log
== f_no_agent: exit 4
checks of the load: PASS; after the load: FAIL
| first question answered, with a conversationId | FAIL | timeout 504: not finished within 15000 ms; the job continues, read it with GET /ski-servlet/concierge/3d69c2a1-7bf8-4cca-a2c8-738d25db3dea |
| follow-up stays in the conversation | FAIL | not sent: it needs the first reply's conversationId |
| both turns saved, the first before the follow-up was picked up | FAIL | 0 messages saved; a turn without an answer is not saved |
| recap answered | FAIL | timeout 504: not finished within 15000 ms; the job continues, read it with GET /ski-servlet/concierge/d8a3ed1d-b196-41dd-9d8f-cd1844ba6e9d |
| recap matches the skier's stats | FAIL | no recap to check |
```

</details>

<details><summary>Tool call: Bash — Check the leftover process and write a failing test for the wrong wording</summary>

```bash
pgrep -fl post_checks.jmx | cut -c1-60 || echo "JMeter from the interrupted run: gone"; S=<scratch folder>
python3 -c "import json;d=json.load(open('$S/runs/f_no_rides/post/post_recap.json'));print(d['reply']['answer'], d['reply']['llmCalls'], d['reply']['degraded'])"
docker exec skitrak-pg16 psql -U ski -d ski -At -c "DELETE FROM daily_recap WHERE skier_id=104"
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && python3 - <<'PATCH'
p='test_post_checks.py'; s=open(p).read()
a='''         c["recap"]["reply"].update(answer=no_rides_text(7))), {"recap matches": "FAIL"}, "404")
'''
assert s.count(a)==1
s=s.replace(a,'''         c["recap"]["reply"].update(answer=no_rides_text(7), llmCalls=0)), {"recap matches": "FAIL"}, "no rides yet, no model call")
''')
open(p,'w').write(s)
PATCH
python3 test_post_checks.py | grep -v ^PASS
```

Result:

```text
Skier 50001 has no rides yet, so there is nothing to recap. 0 False
DELETE 1
FAIL  recap of a skier without rides: no 'no rides yet, no model call' in post_checks.md
16 of 17 cases passed (folders in <temp folder>/concierge_post_test_zcakcq9q)
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Fix the wording, rerun all tests and review the interrupt handler</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && python3 - <<'PATCH'
p='check_post_run.py'; s=open(p).read()
a='''        elif r.get("kind") == "recap" and r.get("llmCalls") == 0:
            how = "answer stored earlier for this skier and day (no model call)"
'''
assert s.count(a)==1
s=s.replace(a,'''        elif r.get("kind") == "recap" and r.get("llmCalls") == 0:
            how = ("answer (no rides yet, no model call)" if "no rides yet" in r["answer"] else
                   "answer stored earlier for this skier and day (no model call)")
''')
open(p,'w').write(s)
PATCH
for t in test_make_questions.py test_post_checks.py test_summarize_concierge.py; do python3 $t | grep -E '^FAIL|cases passed'; done
sed -n '/^interrupted()/,/^}/p' run_concierge.sh
```

Result:

```text
8 of 8 cases passed
17 of 17 cases passed
9 of 9 cases passed (test folders in <temp folder>/concierge_summary_test_bmahtzq_)
interrupted() {
  trap - INT TERM
  if [ -n "$JM_PID" ]; then
    pkill -TERM -P "$JM_PID" 2> /dev/null
    kill -TERM "$JM_PID" 2> /dev/null
  fi
  stop_sampler
  if [ "$STAGE" = "checks after the load" ]; then      # the load is finished and summarized: its checks stay
    printf '# Checks after the measured run: FAIL (INCOMPLETE)\n\nInterrupted. The load test before them was complete: see summary.md and checks.md.\n' > "$OUT/post_checks.md"
    echo "INTERRUPTED during $STAGE: the load's results in $OUT are complete, post_checks.md is not" >&2
    exit 4
  fi
  printf '# Checks: FAIL (INCOMPLETE)\n\nThe run was interrupted during: %s. Its numbers are not valid.\n' "$STAGE" > "$OUT/checks.md"
  printf '{"verdict": "FAIL", "incomplete": true, "checks": [{"name": "JMeter run complete", "result": "FAIL", "detail": "run interrupted during %s"}]}\n' \
    "$STAGE" > "$OUT/checks.json"
  echo "INTERRUPTED during $STAGE: $OUT is marked incomplete" >&2
  exit 3
}
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Test polling mode and the SSH query path, then stop the local stack</summary>

```bash
S=<scratch folder>; L=~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter
mkdir -p $S/fakessh && cat > $S/fakessh/ssh <<'EOF'
#!/bin/bash
# stand-in for ssh: runs the last argument in a fresh shell, as the remote host would
exec bash -c "${@: -1}"
EOF
chmod +x $S/fakessh/ssh
sed -e 's/^CHECK_VIA=.*/CHECK_VIA=ssh\nSSH_KEY=none\nDB_NODE=stand-in\nPG_CONTAINER=skitrak-pg16/' $S/bench-pg16.env > $S/bench-fakessh.env
bash $L/local/local_stack.sh stop && CONCIERGE_NOTIFY=off LOCAL_PG=docker bash $L/local/local_stack.sh start; curl -s localhost:8080/ski-servlet/concierge/status | grep -o '"notify":"[a-z]*"'
cd $S/agentcheck && bash start_agent.sh off | tail -1 | cut -c1-120
PATH="$S/fakessh:$PATH" BENCH_ENV=$S/bench-fakessh.env bash $L/concierge/run_concierge.sh off --condition healthy --model "LOCAL stand-in model" --check-skier 105 --out $S/runs/off -Jrate=1 -Jsend_s=8 -Jwarmup=2 -Jrampup=1 -Jconnections=10 > $S/runs/off.out 2>&1; echo "exit $?"
tail -4 $S/runs/off.out | cut -c1-140; grep -E '^\| (first|follow|both|recap)' $S/runs/off/post_checks.md | cut -c1-200; grep 'job row' $S/runs/off/checks.md; grep -c 'post_' $S/runs/off/results.jtl
bash stop_agent.sh off; bash $L/local/local_stack.sh stop; docker ps --format '{{.Names}}'; pgrep -fl 'standin_model|run_worker|catalina|ski-consumer|ApacheJMeter' | cut -c1-80; df -h /System/Volumes/Data | tail -1
```

Result:

```text
[16:51:54] stopped (data kept in ~/skitrak-local and the Docker volume skitrak-pg16-data)
[16:51:54] PostgreSQL 16.16 in Docker (skitrak-pg16, shared_buffers 2GB) on localhost:55434 (database ski)
[16:51:59] RabbitMQ up on localhost:5672 (management UI http://localhost:15672, user ski)
[16:52:00] consumer up (health http://localhost:8081/health)
[16:52:01] server up: http://localhost:8080/ski-servlet
"notify":"off"
2026-12-16 16:52:02,618 INFO ski_agent.worker.mq_job_consumer: consuming concierge.jobs with prefetch 8
exit 0

checks of the load: PASS; after the load: PASS
the measured window, for ski-agent/scripts/analyze.py: --since 1797468726.047 --until 1797468732.047
saved: <scratch folder>/runs/off
| first question answered, with a conversationId | PASS | answer in 1915 ms |
| follow-up stays in the conversation | PASS | answer in 1967 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4240 ms before the follow-up was picked up |
| recap answered | PASS | answer in 1243 ms |
| recap matches the skier's stats | PASS | all 11 facts equal GET /skiers/{id}/stats. The model's paragraph also has 14,250, not in the stats |
| every expected job row found | PASS | 6 of 6 (one per measured question the server accepted) |
7
[16:52:34] stopped (data kept in ~/skitrak-local and the Docker volume skitrak-pg16-data)
/dev/disk3s5   460Gi   398Gi   7.2Gi    99%    3.5M   76M    4%   /System/Volumes/Data
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

Both paths work, and the local stack is stopped. I'm adding the local results to the README, then reviewing the whole diff.

<details><summary>Tool call: Bash — Add local results to the README and review the full diff</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && python3 - <<'PATCH'
p='README.md'; s=open(p).read()
assert s.count("RESULTS_PLACEHOLDER\n")==1
s=s.replace("RESULTS_PLACEHOLDER\n",'''**2026-12-16, with the real agent worker** (`ski-agent` of `dcfc4ee`, one process, `WORKER_PREFETCH=8`) on the laptop stack
(`LOCAL_PG=docker bash ../local/local_stack.sh start`). The course's mock model is not in this repository, so a small local
stand-in with the same response format answered the model calls, and the resort search used the agent team's test embedder.
This checks that the test and the system fit together; the times and costs are **not** results.

| run | result |
|---|---|
| healthy, slow and rate-limited settings of the stand-in, 2 questions/s for 90 s | all checks PASS; every question answered (degraded 0%, 66% and 9%; the reasons were `circuit_open`, `llm_timeout` and `rate_limited`); the job rows show the same 180 questions in all three runs, each in its own conversation |
| an old questions file with `friendID` was in `../data` | replaced before the first run |
| two turns and a recap after each run | all checks PASS; the stand-in's log shows that the first question and its answer were in the follow-up's model request |
| a stored recap changed by hand (season runs 99 instead of 16) | `recap matches the skier's stats` FAIL, exit 4; the load's checks stay PASS |
| a skier without rides; interrupted after the load; no worker running | exit 4 each time, the load's summary unchanged |
| `CONCIERGE_NOTIFY=off` (the server polls the job table) instead of `on` (as deployed) | the same checks PASS |
| `ski-agent/scripts/analyze.py` on the same run and window | the same count, percentiles and model calls as `summary.md` |

''')
a='''  at all the cost is unknown. The cost per 1,000 is over all expected jobs.
'''
assert s.count(a)==1
s=s.replace(a,'''  at all the cost is unknown. The cost per 1,000 is over all expected jobs. The agent counts tokens only for model calls
  that returned: calls it gave up on (3 s timeout) are not in the cost.
''')
open(p,'w').write(s)
PATCH
sed -n 1,30p README.md; sed -n 78,160p README.md; cd ../../.. && git diff -- ski-client/jmeter/concierge/run_concierge.sh ski-client/jmeter/local ski-client/jmeter/concierge/summarize_concierge.py | head -260; git status --short | grep -v results/; git diff --check; grep -rnE '/Users/|/private/|[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+' $(git diff --name-only; git ls-files -o --exclude-standard ski-client/jmeter/concierge) | grep -v '127.0.0.1\|results/' | head
```

Result:

````text
# Concierge test: time from a question to its final reply

JMeter users ask the concierge questions over the WebSocket `/ski-servlet/concierge-ws` at a fixed rate. Each sample is
one question, timed from sending it to its **final** reply: the `queued` reply in between is skipped. Run it once per
model condition (healthy, slow, rate-limited) with the same settings, and compare the runs.

    question --WebSocket--> server --concierge.jobs--> agent worker --> mock model
    final reply <--------- server <-- concierge.results, job row -- agent worker     (HANDSHAKE_AGENT.md)

**The load** is `ask` questions only, the same ones in the same order in every run, each in a conversation of its own.
**After the load**, when the queue is empty, one user checks two things that are not load and not in its numbers: a
follow-up question in the same conversation, and one recap, compared with the skier's stats.

| final reply | meaning |
|---|---|
| `answer` (200) | an answer; `degraded: true` when it is the fallback (no model text) |
| `timeout` (504) | no answer within the server's 15 s wait (`CONCIERGE_WAIT_MS`); the job goes on |
| `failed` (502) | the agent closed the job as failed, for example `sla_expired_in_queue` (older than its 12 s limit when picked up) |
| `error` (400, 429, 503) | refused: a bad question, the server's per-client limit, or load shedding (queue full) |
| no final reply | nothing within the read timeout (20 s), or the connection broke: a test problem |

| file | what it is |
|---|---|
| `make_questions.py` | the questions (fixed seed): `ask` questions about the skier's stats, the leaderboard and the resort, for the skiers of the test data on day 222 |
| `concierge.jmx` | the load test: one WebSocket connection per user, one open question each, a fixed question rate |
| `post_checks.jmx`, `save_exchange.groovy` | after the load: a question, its follow-up and one recap, each saved with its reply |
| `check_post_run.py` | checks them: the conversation, its saved history, and the recap's numbers against the skier's stats |
| `concierge_reply.groovy` | records each final reply: outcome, code, degraded, job id, conversation id. A normal or degraded answer requires code 200 and nonblank text in `answer`. |
| `sample_status.py` | the queue depth of `concierge.jobs` every second (the server's `GET /concierge/status`) |
| `run_concierge.sh` | one run: the load, queue depth, the job rows from PostgreSQL, summary and checks, then the part after the load, all in one folder |
  **cost per 1,000 questions**. Every
  measured question the server accepted should have one job row. The cost is marked **PROVISIONAL** (a lower bound:
  what is missing can only add to it), with the counts and a warning in the checks, when expected rows are **missing**
  (the reply carried no job id, or the id is not among the rows read), even if every row found is complete, or when
  found jobs were still `queued` or `running` when the runner read the rows (right after the last reply). With no rows
  at all the cost is unknown. The cost per 1,000 is over all expected jobs. The agent counts tokens only for model calls
  that returned: calls it gave up on (3 s timeout) are not in the cost.
- `checks.md`: is the run valid? JMeter finished; every question got its final reply; nothing was refused by the
  server's own limits (400, 429); the planned questions were all sent; the queue was empty at the start; job rows were found.
- `results.jtl` (one row per question, with `c_event`, `c_code`, `c_degraded`, `c_jobid`, `c_convid`), `status.csv` (queue
  depth per second, for the queue-depth graph), `jobs.csv` (the job rows), `run.json` (condition, settings, versions).
- from the part after the load: `post_checks.md` (its checks, the two turns and the recap with a table of every fact),
  `sample_recap.txt` (the recap as the user got it), `post/` (each message with its reply, the stats, the saved history).

## After the load: two turns and one recap

Sent when the load is over, its job rows are read and summarized, and the queue is empty. In `results.jtl` these rows
are labelled `post_*`; the summary, the comparison and the agent team's `analyze.py` leave them out of every number.

| check | passes when |
|---|---|
| first question answered, with a conversationId | code 200, text, and the id the server gave the new conversation |
| follow-up stays in the conversation | the same skier's next question, sent with that id, is answered with the same id and a job of its own |
| both turns saved, the first before the follow-up was picked up | the agent's table `concierge.conversation_messages` holds both questions and answers, word for word, and the first turn was there when the follow-up's job started. WARN if the table cannot be read |
| recap answered | code 200 and text (full, degraded or stored earlier: the detail says which) |
| recap matches the skier's stats | the 11 facts of its first paragraph (day, runs, vertical, resorts, favorite lift, season, best day) equal `GET /skiers/{id}/stats` |

The follow-up waits 4 s, because the agent sends an answer first and saves the turn after it (at most 3 s later). The
model's own paragraph in a recap is not checked: the mock's text is fixed, so its numbers need not fit the skier (the
detail lists the ones that are not in the stats). Whether the model *used* the first turn cannot be seen from outside:
that is in the agent's logs. `--no-post` leaves this part out.

## The agent's own metrics

The worker writes `jobs-*.jsonl` and `samples-*.jsonl` (breaker state, calls per outcome); the agent team's
`ski-agent/scripts/collect_run.sh` copies them into a run folder and `analyze.py` reads them with this test's
`results.jtl`, `post_recap` row and `sample_recap.txt`. By default it counts the whole load, warm-up included. For the same
questions as `summary.md`, give it the window that `run_concierge.sh` prints at the end (`--since ... --until ...`).

Compare the three conditions, one column per run (it warns when the runs differ in anything but the model condition):

```bash
python3 compare_concierge.py ../results/concierge_healthy_1_* ../results/concierge_slow_1_* ../results/concierge_limited_1_* \
    --out-md ../results/concierge_comparison.md
```

Exit status: 0 all checks passed, 1 a check of the load failed, 2 the run could not start, 3 the load is incomplete
(interrupted, or JMeter did not finish), 4 only the checks after the load failed (the load's numbers are valid). A run's checks say whether its numbers are valid, not whether the concierge did well: timeouts and degraded
answers are results.

Server limits that shape a run: 50 questions/s per client (`CONCIERGE_RATE_PER_SEC`; all of a laptop's connections are
one client), 5 open questions per connection (the test keeps one), and at most 200 questions waiting per server
(`CONCIERGE_MAX_WAITING`; beyond that, 503). The number of connections defaults to rate x read timeout + 10, enough to
hold the rate even if every reply takes the whole wait.

## Checked locally

**2026-12-16, with the real agent worker** (`ski-agent` of `dcfc4ee`, one process, `WORKER_PREFETCH=8`) on the laptop stack
(`LOCAL_PG=docker bash ../local/local_stack.sh start`). The course's mock model is not in this repository, so a small local
stand-in with the same response format answered the model calls, and the resort search used the agent team's test embedder.
This checks that the test and the system fit together; the times and costs are **not** results.

| run | result |
|---|---|
| healthy, slow and rate-limited settings of the stand-in, 2 questions/s for 90 s | all checks PASS; every question answered (degraded 0%, 66% and 9%; the reasons were `circuit_open`, `llm_timeout` and `rate_limited`); the job rows show the same 180 questions in all three runs, each in its own conversation |
| an old questions file with `friendID` was in `../data` | replaced before the first run |
| two turns and a recap after each run | all checks PASS; the stand-in's log shows that the first question and its answer were in the follow-up's model request |
| a stored recap changed by hand (season runs 99 instead of 16) | `recap matches the skier's stats` FAIL, exit 4; the load's checks stay PASS |
| a skier without rides; interrupted after the load; no worker running | exit 4 each time, the load's summary unchanged |
| `CONCIERGE_NOTIFY=off` (the server polls the job table) instead of `on` (as deployed) | the same checks PASS |
| `ski-agent/scripts/analyze.py` on the same run and window | the same count, percentiles and model calls as `summary.md` |

**2026-12-13, before the agent existed** (with the older question mix). On the laptop stack (`LOCAL_PG=docker bash ../local/local_stack.sh start`), with no agent running:

| run | result |
|---|---|
| 2 questions/s for 40 s | every question queued, then `timeout` (504) after 15.0-15.2 s (p50 15,086 ms); the queue grew to 80 messages; all 54 job rows still `queued`; checks PASS |
| read timeout 5 s (shorter than the server's wait) | 15 of 15 questions without a final reply: check FAIL, exit 1; each user reconnected, so no late reply was taken for the next question |
| runner interrupted after 12 s | exit 3, checks marked INCOMPLETE, no JMeter or sampler left running |
| job rows finished by SQL 2 s after creation (a check of the test, not an agent) | answers in 2.26 s (p50), degraded and failed replies recorded as such, $0.40 per 1,000 questions from the rows' cost |
| the end of a run, with the sample jobs of `example/` | the test ends as soon as sending is over and every question has its reply (an end-of-test user stops JMeter; before, idle users waited in the rate timer for up to 35 s more), so the job rows are read 5-6 s after the last reply |
| no agent: the job rows read while all jobs were still `queued` | the summary counts them (54 of 54 unfinished) and marks the cost PROVISIONAL, with a warning in the checks |
| a copy of the healthy example run with 5 of its 140 job rows removed (the 135 left all `done`) | cost PROVISIONAL, "5 of 140 expected job rows missing", a warning in the checks; the comparison shows "PROVISIONAL (at least; 5 missing)" next to the original's final $0.3584 |
diff --git a/ski-client/jmeter/concierge/run_concierge.sh b/ski-client/jmeter/concierge/run_concierge.sh
index 4e9ad22..1cfb57c 100644
--- a/ski-client/jmeter/concierge/run_concierge.sh
+++ b/ski-client/jmeter/concierge/run_concierge.sh
@@ -5,7 +5,12 @@
 #   bash run_concierge.sh healthy_1 --condition healthy
 #   bash run_concierge.sh slow_1 --condition slow --model "MOCK_LLM_TAIL_RATE=0.4 MOCK_LLM_TAIL_LATENCY_MS=15000"
 #   bash run_concierge.sh limited_1 --condition rate-limited --model "MOCK_LLM_RATE_LIMIT_RATE=0.3"
-#   bash run_concierge.sh check --condition no-agent -Jrate=1 -Jsend_s=40 -Jwarmup=10
+#   bash run_concierge.sh check --condition no-agent --no-post -Jrate=1 -Jsend_s=40 -Jwarmup=10
+#
+# The load is ask questions only, the same ones in the same order in every run (make_questions.py is called before each
+# run, so an older questions file is replaced). When the load is over and the queue is empty, one user asks a question and
+# a follow-up in the same conversation, then for one recap (post_checks.jmx, check_post_run.py): not part of the load's
+# numbers. --check-skier N says who asks (a skier with known rides; default 7); --no-post leaves this part out.
 #
 # --condition names how the model behaves (healthy, slow, rate-limited, no-agent, ...); --model says how the mock model
 # was started (its knobs). The test does not start or configure the model or the agent: start them for the condition,
@@ -20,11 +25,12 @@
 #   CONCIERGE_CONNECTIONS [rate x read timeout + 10]   users = WebSocket connections, one open question each: enough to
 #                                       hold the rate even if every reply takes the whole wait
 #   AGENT_COMMIT                        the agent's git commit (into run.json)
-#   AGENT_HEALTH_URL                    the agent's health address, sampled with the queue depth (optional)
 # -Jrate=, -Jsend_s=, -Jwarmup=, -Jrampup=, -Jconnections=, -Jreadtimeout= change them for one run.
 # Needs the JMeter plugin "WebSocket Samplers by Peter Doornbosch" (README.md).
 # Results: ../results/concierge_<label>_<UTC time>/ (or --out DIR): results.jtl, status.csv (queue depth), jobs.csv (the
-# job rows), summary.md, checks.md, run.json. Exit: 0 checks passed, 1 a check failed, 2 could not run, 3 incomplete.
+# job rows), summary.md, checks.md, run.json; and from the part after the load post/, post_checks.md, sample_recap.txt.
+# Exit: 0 all checks passed, 1 a check of the load failed, 2 could not run, 3 the load is incomplete, 4 only the checks
+# after the load failed (the load's numbers are valid).
 set -uo pipefail
 HERE="$(cd "$(dirname "$0")" && pwd)"
 JDIR="$(cd "$HERE/.." && pwd)"
@@ -32,12 +38,12 @@ die() { echo "ERROR: $*" >&2; exit 2; }
 say() { echo "[$(date +%H:%M:%S)] $*"; }
 
 LABEL="${1:-}"; shift || true
-[ -n "$LABEL" ] && [ "${LABEL#-}" = "$LABEL" ] || die "usage: bash run_concierge.sh <label> --condition <name> [--model \"knobs\"] [--out DIR] [-Jname=value ...]"
+[ -n "$LABEL" ] && [ "${LABEL#-}" = "$LABEL" ] || die "usage: bash run_concierge.sh <label> --condition <name> [--model \"knobs\"] [--check-skier N | --no-post] [--out DIR] [-Jname=value ...]"
 ENV_FILE="${BENCH_ENV:-$JDIR/bench.env}"
 [ -f "$ENV_FILE" ] || die "no settings file $ENV_FILE: copy ../bench.env.example to ../bench.env and fill it in"
 # shellcheck disable=SC1090
 source "$ENV_FILE"
-CONDITION=""; MODEL=""; OUT=""
+CONDITION=""; MODEL=""; OUT=""; POST=yes; CHECK_SKIER=7
 RATE="${CONCIERGE_RATE:-2}"; SEND_S="${CONCIERGE_SEND_S:-150}"; WARMUP="${CONCIERGE_WARMUP:-30}"; RAMPUP="${CONCIERGE_RAMPUP:-10}"
 READ_MS="${CONCIERGE_READ_TIMEOUT_MS:-20000}"; CONNECTIONS="${CONCIERGE_CONNECTIONS:-}"
 while [ $# -gt 0 ]; do
@@ -45,6 +51,8 @@ while [ $# -gt 0 ]; do
     --condition) CONDITION="${2:?--condition needs a name}"; shift ;;
     --model) MODEL="${2:?--model needs the knobs}"; shift ;;
     --out) OUT="${2:?--out needs a folder}"; shift ;;
+    --check-skier) CHECK_SKIER="${2:?--check-skier needs a skier id}"; shift ;;
+    --no-post) POST=no ;;
     -Jrate=*) RATE="${1#*=}" ;;
     -Jsend_s=*) SEND_S="${1#*=}" ;;
     -Jwarmup=*) WARMUP="${1#*=}" ;;
@@ -62,6 +70,7 @@ python3 -c 'import sys; r = float(sys.argv[1]); assert r > 0' "$RATE" 2> /dev/nu
 for v in SEND_S WARMUP RAMPUP READ_MS; do
   [ "${!v}" -ge 0 ] 2> /dev/null || die "$v must be a whole number"
 done
+[ "$CHECK_SKIER" -ge 1 ] 2> /dev/null && [ "$CHECK_SKIER" -le 100000 ] || die "--check-skier must be 1 to 100000"
 [ "$WARMUP" -ge "$RAMPUP" ] || die "the warm-up (${WARMUP}s) must be at least the ramp-up (${RAMPUP}s)"
 [ "$SEND_S" -gt "$WARMUP" ] || die "the sending time (${SEND_S}s) must be longer than the warm-up (${WARMUP}s)"
 [ -n "$CONNECTIONS" ] || CONNECTIONS=$(python3 -c 'import math, sys; print(math.ceil(float(sys.argv[1]) * int(sys.argv[2]) / 1000) + 10)' "$RATE" "$READ_MS")
@@ -79,9 +88,10 @@ command -v "$JM" > /dev/null || die "JMeter not found ('$JM'): install it and se
 ls "$(dirname "$(command -v "$JM")")/../lib/ext/" 2> /dev/null | grep -q jmeter-websocket-samplers ||
   die "the JMeter plugin 'WebSocket Samplers by Peter Doornbosch' is not in JMeter's lib/ext (see README.md)"
 
-# ---- the questions: the same file for every run of this profile
+# ---- the questions: made again before every run (a fixed seed: the same file), so a file left by an older version is never used
 QUESTIONS="$JDIR/data/$PROFILE/concierge_questions.csv"
-[ -f "$QUESTIONS" ] || python3 "$HERE/make_questions.py" --profile "$PROFILE" > /dev/null || die "could not write $QUESTIONS"
+QUESTIONS_SAID=$(python3 "$HERE/make_questions.py" --profile "$PROFILE") && [ -s "$QUESTIONS" ] || die "could not write $QUESTIONS"
+say "questions: $QUESTIONS_SAID"
 
 # ---- how the job rows are read: directly (local stack) or over SSH (EC2), as in run_mixed.sh
 if [ "$CHECK_VIA" = ssh ]; then
@@ -126,6 +136,11 @@ interrupted() {
     kill -TERM "$JM_PID" 2> /dev/null
   fi
   stop_sampler
+  if [ "$STAGE" = "checks after the load" ]; then      # the load is finished and summarized: its checks stay
+    printf '# Checks after the measured run: FAIL (INCOMPLETE)\n\nInterrupted. The load test before them was complete: see summary.md and checks.md.\n' > "$OUT/post_checks.md"
+    echo "INTERRUPTED during $STAGE: the load's results in $OUT are complete, post_checks.md is not" >&2
+    exit 4
+  fi
   printf '# Checks: FAIL (INCOMPLETE)\n\nThe run was interrupted during: %s. Its numbers are not valid.\n' "$STAGE" > "$OUT/checks.md"
   printf '{"verdict": "FAIL", "incomplete": true, "checks": [{"name": "JMeter run complete", "result": "FAIL", "detail": "run interrupted during %s"}]}\n' \
     "$STAGE" > "$OUT/checks.json"
@@ -136,16 +151,17 @@ trap interrupted INT TERM
 
 # ---- queue depth during the run, then JMeter (in the background, so an interrupt can stop it)
 STAGE="JMeter run"
-python3 "$HERE/sample_status.py" --server "$BASE" --out "$OUT/status.csv" ${AGENT_HEALTH_URL:+--agent-health "$AGENT_HEALTH_URL"} &
+python3 "$HERE/sample_status.py" --server "$BASE" --out "$OUT/status.csv" &
 SAMPLER_PID=$!
 READ_S=$(( (READ_MS + 999) / 1000 ))
+SAMPLE_VARS=c_event,c_code,c_degraded,c_jobid,c_convid   # the same for both JMeter runs: they write to one results.jtl
 (
   [ -n "${JMETER_JAVA_HOME:-}" ] && export JAVA_HOME="$JMETER_JAVA_HOME"
   export HEAP="${JMETER_HEAP:--Xms1g -Xmx1g}"
   exec "$JM" -n -t "$HERE/concierge.jmx" \
     -Jhost="$TARGET_HOST" -Jport="$TARGET_PORT" -Jcontext="$TARGET_CONTEXT" -Jscriptdir="$HERE" -Jquestions="$QUESTIONS" \
     -Jconnections="$CONNECTIONS" -Jrampup="$RAMPUP" -Jrate="$RATE" -Jsend_s="$SEND_S" -Jreadtimeout="$READ_MS" \
-    -Jstop_s=$((SEND_S + READ_S + 15)) -Jsample_variables=c_event,c_code,c_degraded,c_jobid \
+    -Jstop_s=$((SEND_S + READ_S + 15)) -Jsample_variables="$SAMPLE_VARS" \
     -Jjmeter.save.saveservice.subresults=false -Jsummariser.interval=10 -Jwebsocket.thread.stop.policy=wsClose \
     -l "$OUT/results.jtl" -j "$OUT/jmeter.log"
 ) > "$OUT/jmeter.out" 2>&1 &
@@ -217,7 +233,56 @@ run = {"label": e["LABEL"], "started_utc": e["STARTED"],
 json.dump(run, open(os.path.join(out, "run.json"), "w"), indent=2)
 EOF
 echo
-TARGET_HOST="$TARGET_HOST" python3 "$HERE/summarize_concierge.py" "$OUT"
-rc=$?
+python3 "$HERE/summarize_concierge.py" "$OUT"
+LOAD_RC=$?
+
+# ---- after the load: a two-turn conversation and one sample recap, checked against the skier's stats
+POST_RC=0; POST_SAID="not run"
+if [ "$POST" = yes ] && [ "$LOAD_RC" != 3 ]; then
+  STAGE="checks after the load"
+  mkdir -p "$OUT/post"
+  depth() { curl -s -m 5 "$BASE/concierge/status" | grep -o '"queueDepth":[0-9]*' | cut -d: -f2; }
+  for _ in $(seq 1 60); do [ "$(depth)" = 0 ] && break; sleep 1; done
+  echo
+  say "after the load: two turns and one recap of skier $CHECK_SKIER (queue depth $(depth))"
+  curl -s -m 10 -o "$OUT/post/stats.json" -w '%{http_code}' "$BASE/skiers/$CHECK_SKIER/stats" > "$OUT/post/stats_code"
+  (
+    [ -n "${JMETER_JAVA_HOME:-}" ] && export JAVA_HOME="$JMETER_JAVA_HOME"
+    exec "$JM" -n -t "$HERE/post_checks.jmx" \
+      -Jhost="$TARGET_HOST" -Jport="$TARGET_PORT" -Jcontext="$TARGET_CONTEXT" -Jscriptdir="$HERE" -Joutdir="$OUT" \
+      -Jskier="$CHECK_SKIER" -Jreadtimeout="$READ_MS" -Jsample_variables="$SAMPLE_VARS" \
+      -Jjmeter.save.saveservice.subresults=false -Jwebsocket.thread.stop.policy=wsClose \
+      -l "$OUT/results.jtl" -j "$OUT/post/jmeter.log"
+  ) > "$OUT/post/jmeter.out" 2>&1 &
+  JM_PID=$!
+  wait "$JM_PID" || say "WARNING: JMeter did not finish normally: see $OUT/post/jmeter.out and jmeter.log"
+  JM_PID=""
+  # the conversation as the agent saved it, with the time each job was picked up (one database clock for both). The id
+  # comes from a reply: only a UUID goes into the SQL. The agent saves the last turn after its answer, within 3 s.
+  CONV=$(python3 -c 'import json, re, sys; c = (json.load(open(sys.argv[1]))["reply"] or {}).get("conversationId") or ""; print(c if re.fullmatch(r"[0-9a-f-]{36}", c) else "")' \
+    "$OUT/post/post_first_question.json" 2> /dev/null)
+  if [ -n "$CONV" ] && [ "$DB_OK" = yes ]; then
+    for _ in 1 2 3 4; do
+      [ "$(psql_run "SELECT count(*) FROM concierge.conversation_messages WHERE conversation_id = '$CONV'" 2> /dev/null)" = 4 ] && break
+      sleep 1
+    done
+    psql_run "COPY (SELECT m.id, m.job_id, m.role, m.content, (extract(epoch FROM m.created_at) * 1000)::bigint AS saved_ms, j.started_ms FROM concierge.conversation_messages m LEFT JOIN concierge_job j ON j.job_id = m.job_id WHERE m.conversation_id = '$CONV' ORDER BY m.id) TO STDOUT WITH CSV HEADER" \
+      > "$OUT/post/history.csv" 2> "$OUT/post/history.err" || rm -f "$OUT/post/history.csv"
+    [ -s "$OUT/post/history.err" ] || rm -f "$OUT/post/history.err"
+  fi
+  python3 "$HERE/check_post_run.py" "$OUT"
+  POST_RC=$?
+  [ "$POST_RC" = 0 ] && POST_SAID=PASS || POST_SAID=FAIL
+fi
+
+echo
+echo "checks of the load: $([ "$LOAD_RC" = 0 ] && echo PASS || echo FAIL); after the load: $POST_SAID"
+# the agent team's analysis of the same run counts the warm-up too, unless it is given this run's measured window
+python3 -c 'import json, sys
+p = json.load(open(sys.argv[1]))
+s = (p["jmeter_start_ms"] or 0) / 1000
+print("the measured window, for ski-agent/scripts/analyze.py: --since %.3f --until %.3f" % (s + p["warmup_s"], s + p["send_s"]))' "$OUT/params.json"
 echo "saved: $OUT"
-exit $rc
+[ "$LOAD_RC" = 0 ] || exit "$LOAD_RC"
+[ "$POST_RC" = 0 ] || exit 4
+exit 0
diff --git a/ski-client/jmeter/concierge/summarize_concierge.py b/ski-client/jmeter/concierge/summarize_concierge.py
index d77bca4..8123471 100644
--- a/ski-client/jmeter/concierge/summarize_concierge.py
+++ b/ski-client/jmeter/concierge/summarize_concierge.py
@@ -8,13 +8,15 @@ Reads results.jtl (one sample per question: its time from sending to the final r
 concierge_reply.groovy), params.json, jmeter_status.json, status.csv (queue depth over time) and jobs.csv (the job rows
 from PostgreSQL), and writes summary.md/.json and checks.md/.json.
 
-Measured: the questions SENT after the warm-up and before the end of the sending time; their replies may come later.
+Measured: the ask questions SENT after the warm-up and before the end of the sending time; their replies may come later.
+Rows labelled post_* (the two-turn check and the sample recap after the load, check_post_run.py) are never counted.
   outcomes      answer (degraded or not), timeout (504: no answer within the server's wait), failed (502), refused (an
                 error reply: 400, 429, 503), no final reply (none within the read timeout, or the connection broke)
   time          from sending the question to its final reply, in ms: p50/p95/p99 (nearest rank), mean, max
   queue depth   messages waiting in concierge.jobs, sampled every second
   job rows      server-side times (queue wait = started - created, agent work = finished - started) and the cost
-                (cost per 1,000 questions = the cost of the measured questions' jobs / their number x 1,000)
+                (cost per 1,000 questions = the cost of the measured questions' jobs / their number x 1,000), and why
+                answers were degraded and jobs failed
 Checks (is the run valid?): JMeter finished; every question got its final reply; nothing refused by the server's own
 limits (400, 429); the target rate was reached (warn); the queue was empty at the start (warn); every expected job row
 was found (warn) and finished (warn): otherwise the cost is PROVISIONAL (a lower bound), or unknown with no rows at all.
@@ -75,7 +77,7 @@ def main():
             rows.append(r)
     start = P.get("jmeter_start_ms") or (min(int(r["timeStamp"]) for r in rows) if rows else 0)
     w0, w1 = start + P["warmup_s"] * 1000, start + P["send_s"] * 1000
-    questions = [r for r in rows if r["label"] in ("ask", "recap")]
+    questions = [r for r in rows if r["label"] == "ask"]
     measured = [r for r in questions if w0 <= int(r["timeStamp"]) < w1]
 
     def outcome(r):
@@ -99,8 +101,6 @@ def main():
         "answers, degraded": dist(el([r for r in measured if outcome(r) == "answer, degraded"])),
         "timeouts": dist(el([r for r in measured if outcome(r) == "timeout"])),
     }
-    by_kind = {k: {"questions": len(rs), "answers": sum(1 for r in rs if outcome(r).startswith("answer")), "time_ms": dist(el(rs))}
-               for k, rs in (("ask", [r for r in measured if r["label"] == "ask"]), ("recap", [r for r in measured if r["label"] == "recap"]))}
     window_s = (w1 - w0) / 1000
     rate = round(n / window_s, 2) if window_s > 0 else None
 
@@ -133,6 +133,12 @@ def main():
     stat = {}
     for j in mine:
         stat[j["status"]] = stat.get(j["status"], 0) + 1
+    reasons = {}
+    for j in mine:
+        why = "failed: " + (j["error"] or "no reason given") if j["status"] == "failed" else (
+            "degraded: " + (j["fallback_reason"] or "no reason given") if j["degraded"] in ("t", "true") else None)
+        if why:
+            reasons[why] = reasons.get(why, 0) + 1
     unfinished = {s: stat.get(s, 0) for s in ("queued", "running")}
     unfinished["total"] = unfinished["queued"] + unfinished["running"]
     qwait = [num(j["started_ms"]) - num(j["created_ms"]) for j in mine if num(j["started_ms"]) and num(j["created_ms"])]
@@ -143,7 +149,7 @@ def main():
     jobs = {"rows_read": rows_read, "expected": len(expected), "found": len(mine), "missing": missing, "unfinished": unfinished,
             "cost_provisional": bool(missing["total"] or unfinished["total"]),
             "rows_read_after_last_reply_s": round((read_ms - last_reply) / 1000, 1) if rows_read and read_ms and last_reply else None,
-            "status": stat, "degraded": sum(1 for j in mine if j["degraded"] in ("t", "true")),
+            "status": stat, "reasons": reasons, "degraded": sum(1 for j in mine if j["degraded"] in ("t", "true")),
             "llm_calls": sum(int(num(j["llm_calls"]) or 0) for j in mine), "retries": sum(int(num(j["retries"]) or 0) for j in mine),
             "tokens_in": sum(int(num(j["tokens_in"]) or 0) for j in mine), "tokens_out": sum(int(num(j["tokens_out"]) or 0) for j in mine),
             "cost_usd": round(cost, 6) if mine else None,
@@ -152,7 +158,7 @@ def main():
 
     S = {"condition": P["condition"], "model_settings": P.get("model_settings"), "rate_target": P["rate"],
          "rate_sent": rate, "measured_s": window_s, "questions": n, "outcomes": counts, "time_to_final_reply_ms": times,
-         "by_kind": by_kind, "queue_depth": qd, "jobs": jobs, "bad_rows": bad}
+         "queue_depth": qd, "jobs": jobs, "bad_rows": bad}
 
     # ---- checks
     incomplete = []
@@ -207,9 +213,6 @@ def main():
            "| questions | n | mean | p50 | p95 | p99 | max |", "|---|---|---|---|---|---|---|"]
     for k, d in times.items():
         md.append("| %s | %d | %s | %s | %s | %s | %s |" % (k, d["n"], f(d["mean"]), f(d["p50"]), f(d["p95"]), f(d["p99"]), f(d["max"])))
-    for k, d in by_kind.items():
-        t = d["time_ms"]
-        md.append("| %s (%d answered) | %d | %s | %s | %s | %s | %s |" % (k, d["answers"], t["n"], f(t["mean"]), f(t["p50"]), f(t["p95"]), f(t["p99"]), f(t["max"])))
     md += ["", "## Queue depth (concierge.jobs, sampled every second)", "",
            "At the start %s; during the measured window max %s, mean %s; highest in the run %s; at the end %s. Questions the "
            "server held for an answer: at most %s." % (f(qd.get("at_start")), f(qd.get("measured_max")), f(qd.get("measured_mean")),
@@ -228,7 +231,10 @@ def main():
                 jobs["cost_usd"], f(jobs["cost_per_1000_questions_usd"]), jobs["expected"])
         md += ["%d of %d expected job rows found: %s; %d degraded. Model calls %d (retries %d), tokens %d in / %d out, %s." % (
                    jobs["found"], jobs["expected"], ", ".join("%s %d" % kv for kv in sorted(jobs["status"].items())), jobs["degraded"],
-                   jobs["llm_calls"], jobs["retries"], jobs["tokens_in"], jobs["tokens_out"], cost_text), "",
+                   jobs["llm_calls"], jobs["retries"], jobs["tokens_in"], jobs["tokens_out"], cost_text), ""]
+        if reasons:
+            md += ["Why: %s." % ", ".join("%s %d" % kv for kv in sorted(reasons.items(), key=lambda kv: -kv[1])), ""]
+        md += [
 M ski-client/jmeter/README.md
 M ski-client/jmeter/bench.env.example
 M ski-client/jmeter/concierge/README.md
 M ski-client/jmeter/concierge/compare_concierge.py
 M ski-client/jmeter/concierge/concierge.jmx
 M ski-client/jmeter/concierge/concierge_reply.groovy
 M ski-client/jmeter/concierge/example/README.md
 M ski-client/jmeter/concierge/make_questions.py
 M ski-client/jmeter/concierge/run_concierge.sh
 M ski-client/jmeter/concierge/sample_status.py
 M ski-client/jmeter/concierge/summarize_concierge.py
 M ski-client/jmeter/concierge/test_reply.groovy
 M ski-client/jmeter/concierge/test_summarize_concierge.py
 M ski-client/jmeter/local/local_stack.sh
?? ski-client/jmeter/concierge/check_post_run.py
?? ski-client/jmeter/concierge/post_checks.jmx
?? ski-client/jmeter/concierge/save_exchange.groovy
?? ski-client/jmeter/concierge/test_make_questions.py
?? ski-client/jmeter/concierge/test_post_checks.py
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
````

</details>

Everything passes review except two small README wording fixes. After those, one last full test pass and cleanup.

<details><summary>Tool call: Bash — Fix README wording, rerun every test, clean up and quit Docker</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && python3 - <<'PATCH'
p='README.md'; s=open(p).read()
for a,b in [('''(interrupted, or JMeter did not finish), 4 only the checks after the load failed (the load's numbers are valid). A run's checks say whether its numbers are valid, not whether the concierge did well: timeouts and degraded
answers are results.
''','''(interrupted, or JMeter did not finish), 4 only the checks after the load failed (the load's numbers are valid). The
load's checks say whether its numbers are valid, not whether the concierge did well: timeouts and degraded answers are
results.
'''),('''| `ski-agent/scripts/analyze.py` on the same run and window |''','''| `ski-agent/scripts/analyze.py` on a short run (15 measured questions), same window |''')]:
    assert s.count(a)==1,a[:50]; s=s.replace(a,b)
open(p,'w').write(s)
PATCH
for t in test_make_questions.py test_post_checks.py test_summarize_concierge.py; do python3 $t | grep -E '^FAIL|cases passed' | cut -c1-40; done
J=~/skitrak-local/apache-jmeter-5.6.3; $(/usr/libexec/java_home -v 21)/bin/java -cp "$J/lib/*:$J/lib/ext/*" groovy.ui.GroovyMain test_reply.groovy "$J" 2>&1 | grep PASS
bash -n run_concierge.sh && bash -n ../local/local_stack.sh && xmllint --noout *.jmx && python3 - <<'EOF'
import ast,glob
for f in glob.glob("*.py"): ast.parse(open(f).read())
print("all scripts parse")
EOF
for t in ../test_common_data.py ../test_run_steps.py; do python3 $t 2>&1 | tail -1; done
cd ../../.. && find ski-agent ski-client/jmeter -name __pycache__ -type d -prune -exec rm -rf {} + ; git diff --check && git status -sb | head -1; git fetch -q && git log --oneline HEAD..origin/main | head; osascript -e 'quit app "Docker"'; sleep 3; pgrep -fl 'standin_model|run_worker|ApacheJMeter|catalina' || echo "nothing of mine running"
```

Result:

```text
8 of 8 cases passed
17 of 17 cases passed
9 of 9 cases passed (test folders in /va
PASS: the job id and the conversation id are recorded
PASS: normal and degraded text accepted; five malformed answers rejected
all scripts parse
OK
OK
## concierge-test-agent
nothing of mine running
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Update the A4 notes in memory</summary>

```bash
cd <Claude Code project folder>/memory && python3 - <<'EOF'
p='cs6650-a4-status.md'; s=open(p).read()
a="Still pending: concierge WebSocket test"
assert s.count(a)==1
s=s.replace(a,'''State on 12/16 (main dcfc4ee): PRs #1-#14 so far merged, incl. #2 (backups), #3 (concierge test), #8 (restore/test fixes). The real agent worker is in ski-agent/ (python -m ski_agent.worker; kinds ask + recap; 12 s SLA, 3 s per model call, 3 attempts, circuit breaker). friendID is gone; conversationId is required for ask. Deployed servers use CONCIERGE_NOTIFY=on. The course mock model is still not in the repo.
- Concierge test updated on LOCAL branch concierge-test-agent (from main dcfc4ee, worktree Assignment_4-concierge), NOT committed or pushed as of 12/16: ask-only questions, the questions file is regenerated before every run, post-run stage (post_checks.jmx, check_post_run.py: two turns + one recap vs. stats; rows post_*, sample_recap.txt as ski-agent/scripts/analyze.py needs), exit 4 = only the post-run checks failed, AGENT_HEALTH_URL removed (the worker has no health endpoint).
- Verified locally with the real worker + a local stand-in model (scratchpad agentcheck/): the 3 conditions pass, same 180 questions each. Those numbers are NOT results.
- Known agent behavior: the answer is sent before the history turn is saved (the follow-up waits 4 s); a stored full recap per skier+day is never refreshed (use another --check-skier per run).
- The agent's internal logs (jobs-*.jsonl, samples-*.jsonl, analyze.py) are a teammate's job.
- Still needs the deployed agent: the 3 measured conditions with the course mock model, history read over real SSH, 4 servers behind the ALB.

Still pending (older note): concierge WebSocket test''')
open(p,'w').write(s)
m=open('MEMORY.md').read()
old="PRs 1 and 5 merged 12/14, default mix now 70% stats / 30% swipes on A3 and A4"
assert m.count(old)==1
open('MEMORY.md','w').write(m.replace(old,"real agent in main (12/16); concierge test updated on local branch concierge-test-agent, uncommitted; measured runs need the deployed agent"))
EOF
grep 'A4 status' MEMORY.md
```

Result:

*[Output not reproduced: it shows Claude's memory notes, which hold personal details about me along with project notes. The project facts in them also appear in the conversation.]*

</details>

The Concierge tests now match the server and agent in the latest `main`, and they pass locally against your teammates' real agent worker. The measured runs still need the deployed agent and the course's mock model. Your last PR was already merged, so this is on a new local branch, `concierge-test-agent`. Nothing is committed yet.

#### What changed
- **Load test:** it now sends only `ask` questions, with no recaps and no `friendID`. I replaced the friend questions with two about resort hours and trails, since the agent can now look those up.
- **Question file:** the runner only created this file if it was missing, so your laptop would have kept using the old `friendID` version. It now rebuilds the file before every run.
- **Two-turn check:** after the load, the same skier asks a follow-up using the first reply's `conversationId`. It waits 4 seconds because the agent sends its answer before saving the conversation.
- **Recap check:** one recap is saved as `sample_recap.txt`, and its 11 facts are compared with the skier's stats.
- **Load numbers:** the two-turn and recap rows start with `post_`, so your summary and your teammates' `analyze.py` both leave them out. Exit code 4 means only these later checks failed and the load numbers are still valid.
- **Smaller changes:** the summary now shows why answers were degraded. I removed the agent health setting because the worker has no health address. The local stack now sends answers the way the deployed servers do.

#### What I checked locally
I ran the real server, queue, database and worker, with a small stand-in for the model and a test version of resort search. The times and costs from these runs are not results for the report.
- All three conditions passed, and the job records show the same 180 questions in each.
- The follow-up reached the model with the first question and answer included.
- A recap I deliberately altered, a skier with no rides, an interrupted run and a missing worker were all caught.

#### What still needs the deployed agent
- The healthy, slow and rate-limited runs with the course's mock model.
- Reading the saved conversation over real SSH, and running through the load balancer with all four servers.
- Your teammate's logs for circuit breaker behavior, and for whether the model actually used the first turn.

#### Before the real runs
- **Use a different `--check-skier` for each run.** The agent stores one full recap per skier per day and never refreshes it. A skier who asks at noon and again after more runs gets the noon recap, so your teammates may want to know.
- **Use the time window the runner prints** when running `analyze.py`; otherwise it counts the warm-up too.
- **The example comparison is still the old one** from before the agent existed. I labeled it that way.

The commands are in the [Concierge README](../../ski-client/jmeter/concierge/README.md).

Do you want me to commit these changes and push `concierge-test-agent` to GitHub so you can open the PR?

## Xingchen (2026-12-16 17:11 PST)

Please make the post-run check fail if a reply’s request ID doesn’t match the question or JMeter marked it as failed, and show a WARN if the model’s recap gives numbers that conflict with the skier’s stats. Test both cases locally and leave the changes uncommitted so I can commit, push, and open the PR myself.

## Claude

I'll start by checking that the branch is as I left it, then write the failing tests first.

<details><summary>Tool call: Bash — Check the branch, main, leftover files and current tests</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge && git fetch -q origin && git status -sb | grep -v results/; echo "main since the branch point:"; git log --oneline HEAD..origin/main; echo "untracked under results:"; git ls-files -o --exclude-standard --directory ski-client/jmeter/results; S=<scratch folder>; ls $S/agentcheck | head -20; ls $S/runs; cd ski-client/jmeter/concierge; for t in test_make_questions.py test_post_checks.py test_summarize_concierge.py; do python3 $t | grep -o '[0-9]* of [0-9]* cases passed'; done; head -1 $S/runs/healthy/results.jtl; grep ',post_recap,' $S/runs/healthy/results.jtl
```

Result:

```text
## concierge-test-agent
 M ski-client/jmeter/README.md
 M ski-client/jmeter/bench.env.example
 M ski-client/jmeter/concierge/README.md
 M ski-client/jmeter/concierge/compare_concierge.py
 M ski-client/jmeter/concierge/concierge.jmx
 M ski-client/jmeter/concierge/concierge_reply.groovy
 M ski-client/jmeter/concierge/example/README.md
 M ski-client/jmeter/concierge/make_questions.py
 M ski-client/jmeter/concierge/run_concierge.sh
 M ski-client/jmeter/concierge/sample_status.py
 M ski-client/jmeter/concierge/summarize_concierge.py
 M ski-client/jmeter/concierge/test_reply.groovy
 M ski-client/jmeter/concierge/test_summarize_concierge.py
 M ski-client/jmeter/local/local_stack.sh
?? ski-client/jmeter/concierge/check_post_run.py
?? ski-client/jmeter/concierge/post_checks.jmx
?? ski-client/jmeter/concierge/save_exchange.groovy
?? ski-client/jmeter/concierge/test_make_questions.py
?? ski-client/jmeter/concierge/test_post_checks.py
main since the branch point:
8d4febd Merge pull request #15 from boyanglineu-prog/hewen-agent
820a7a7 test(concierge): align history tests with publish ordering
untracked under results:
ski-client/jmeter/results/concierge_answer_path_selfcheck_20261214T055412Z/
ski-client/jmeter/results/concierge_end_check2_20261214T062644Z/
ski-client/jmeter/results/concierge_example_healthy_20261214T062721Z/
ski-client/jmeter/results/concierge_example_rate-limited_20261214T063047Z/
ski-client/jmeter/results/concierge_example_slow_20261214T062859Z/
ski-client/jmeter/results/concierge_interrupt_check_20261214T055326Z/
ski-client/jmeter/results/concierge_no_agent_check_20261214T055049Z/
ski-client/jmeter/results/concierge_short_wait_check_20261214T055239Z/
ski-client/jmeter/results/superseded/
fail.model.jsonl
fail.model.out
fail.worker.log
failures.sh
healthy.model.jsonl
healthy.model.out
healthy.worker.log
limited.model.jsonl
limited.model.out
limited.worker.log
metrics-fail
metrics-healthy
metrics-limited
metrics-off
metrics-slow
metrics-smoke
off.model.jsonl
off.model.out
off.worker.log
pk.txt
comparison.md
f_first
f_first.out
f_interrupt
f_interrupt.out
f_no_agent
f_no_agent.out
f_no_post
f_no_post.out
f_no_rides
f_no_rides.out
f_wrong_recap
f_wrong_recap.out
healthy
healthy.out
limited
limited.out
off
off.out
slow
slow.out
smoke
smoke-analyze
8 of 8 cases passed
17 of 17 cases passed
9 of 9 cases passed
timeStamp,elapsed,label,responseCode,responseMessage,threadName,dataType,success,failureMessage,bytes,sentBytes,grpThreads,allThreads,URL,Latency,IdleTime,Connect,"c_event","c_code","c_degraded","c_jobid","c_convid"
1797468173394,1134,post_recap,200,answer,Sample recap 2-1,text,true,,533,61,1,1,null,0,0,0,answer,200,false,b0da3f40-dfc6-4546-836e-f04f07521ff0,
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

Nothing moved on the branch (`main` only gained an agent test fix). Adding the new cases to the test first, and watching them fail against today's checker:

<details><summary>Tool call: Bash — Add the new test cases and watch them fail</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && python3 - <<'PATCH'
p='test_post_checks.py'; s=open(p).read()
def rep(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
rep('''        "stats": STATS, "stats_code": "200",
''','''        "stats": STATS, "stats_code": "200",
        # what JMeter recorded in results.jtl: label -> success, message
        "jtl": {"post_first_question": ("true", "answer"), "post_followup": ("true", "answer"), "post_recap": ("true", "answer")},
''')
rep('''    json.dump(case["stats"], open(''','''    with open(os.path.join(d, "results.jtl"), "w", newline="") as f:
        csv.writer(f).writerows([["timeStamp", "elapsed", "label", "responseCode", "responseMessage", "success"],
                                 ["1", "900", "ask", "502", "FAILED: a load question", "false"]]
                                + [["2", "900", label, "200", message, ok] for label, (ok, message) in case["jtl"].items()])
    json.dump(case["stats"], open(''')
rep('''    case("other numbers in the model's paragraph are only noted", "PASS", lambda c: c["recap"]["reply"].update(
        answer=recap_text(STATS) + "\\n\\nYou skied 14,250 feet!"), None, "14,250")
''','''
    # the model's paragraph: a number that conflicts with the stats is a WARN, never a FAIL
    def says(paragraph):
        return lambda c: c["recap"]["reply"].update(answer=recap_text(STATS) + "\\n\\n" + paragraph)
    model = {"model's paragraph": "WARN"}
    case("model: another vertical", "PASS", says("You skied 14,250 feet today!"), model, "14,250 feet")
    case("model: another number of runs", "PASS", says("11 runs, wow."), model, "11 runs")
    case("model: a number of the stats, but of something else", "PASS", says("You skied 10 days!"), model, "10 days")
    case("model: a wrong day", "PASS", says("Day 221 was your best."), model, "day 221")
    case("model: a number without a unit that is nowhere in the stats", "PASS", says("You racked up 14,250!"), model, "14,250")
    case("model: rounded, not equal", "PASS", says("About 13.5k feet."), model, "13.5k feet")
    case("model: every number right", "PASS", says("On day 222 you did 10 runs and 13,400 vertical feet (13.4k feet) at 2 resorts, "
                                                   "4 runs on Lift 12; 12 runs and 15,400 ft in 2 days. Your 1st season!"))
    case("model: no numbers", "PASS", says("What a day!"))
''')
rep('''    case("follow-up in another conversation"''','''    # a reply to another request, or one JMeter marked as failed, is not an answer, whatever it says
    case("recap: the reply is for another request", "FAIL", lambda c: c["recap"]["reply"].update(requestId="post-old"),
         {"recap answered": "FAIL", "recap matches": "FAIL"}, "another request", False)
    case("recap: the reply names no request", "FAIL", lambda c: c["recap"]["reply"].pop("requestId"),
         {"recap answered": "FAIL", "recap matches": "FAIL"}, "another request", False)
    case("recap: JMeter marked it as failed", "FAIL", lambda c: c["jtl"].update(post_recap=("false", "Sampler error: read failed")),
         {"recap answered": "FAIL", "recap matches": "FAIL"}, "Sampler error: read failed", False)
    case("recap: no row in results.jtl", "FAIL", lambda c: c["jtl"].pop("post_recap"),
         {"recap answered": "FAIL", "recap matches": "FAIL"}, "no row in results.jtl", False)
    case("first question: the reply is for another request", "FAIL", lambda c: c["first"]["reply"].update(requestId="u1-9"),
         {"first question answered": "FAIL", "both turns": "FAIL"}, "another request")
    case("follow-up: the reply is for the first question", "FAIL", lambda c: c["followup"]["reply"].update(requestId="post-first"),
         {"follow-up stays": "FAIL", "both turns": "FAIL"}, "another request")
    case("follow-up: JMeter marked it as failed", "FAIL", lambda c: c["jtl"].update(post_followup=("false", "UNEXPECTED REPLY")),
         {"follow-up stays": "FAIL", "both turns": "FAIL"}, "UNEXPECTED REPLY")

    case("follow-up in another conversation"''')
open(p,'w').write(s)
PATCH
python3 test_post_checks.py | grep -v ^PASS | cut -c1-230
```

Result:

```text
FAIL  model: another vertical: not-PASS checks {}, want {"model's paragraph": 'WARN'}
FAIL  model: another number of runs: not-PASS checks {}, want {"model's paragraph": 'WARN'}
FAIL  model: a number of the stats, but of something else: not-PASS checks {}, want {"model's paragraph": 'WARN'}
FAIL  model: a wrong day: not-PASS checks {}, want {"model's paragraph": 'WARN'}; no 'day 221' in post_checks.md
FAIL  model: a number without a unit that is nowhere in the stats: not-PASS checks {}, want {"model's paragraph": 'WARN'}
FAIL  model: rounded, not equal: not-PASS checks {}, want {"model's paragraph": 'WARN'}
FAIL  recap: the reply is for another request: verdict PASS, exit 0; not-PASS checks {}, want {'recap answered': 'FAIL', 'recap matches': 'FAIL'}; no 'another request' in post_checks.md; sample_recap.txt is 'On day 222 you skied 1
FAIL  recap: the reply names no request: verdict PASS, exit 0; not-PASS checks {}, want {'recap answered': 'FAIL', 'recap matches': 'FAIL'}; no 'another request' in post_checks.md; sample_recap.txt is 'On day 222 you skied 13,400 
FAIL  recap: JMeter marked it as failed: verdict PASS, exit 0; not-PASS checks {}, want {'recap answered': 'FAIL', 'recap matches': 'FAIL'}; no 'Sampler error: read failed' in post_checks.md; sample_recap.txt is 'On day 222 you sk
FAIL  recap: no row in results.jtl: verdict PASS, exit 0; not-PASS checks {}, want {'recap answered': 'FAIL', 'recap matches': 'FAIL'}; no 'no row in results.jtl' in post_checks.md; sample_recap.txt is 'On day 222 you skied 13,400
FAIL  first question: the reply is for another request: verdict PASS, exit 0; not-PASS checks {}, want {'first question answered': 'FAIL', 'both turns': 'FAIL'}; no 'another request' in post_checks.md
FAIL  follow-up: the reply is for the first question: verdict PASS, exit 0; not-PASS checks {}, want {'follow-up stays': 'FAIL', 'both turns': 'FAIL'}; no 'another request' in post_checks.md
FAIL  follow-up: JMeter marked it as failed: verdict PASS, exit 0; not-PASS checks {}, want {'follow-up stays': 'FAIL', 'both turns': 'FAIL'}; no 'UNEXPECTED REPLY' in post_checks.md
18 of 31 cases passed (folders in <temp folder>/concierge_post_test_0lzugw1b)
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

The gap is real: the old checker accepted all seven bad replies, and even saved the wrong one as the sample recap. Now the fix.

<details><summary>Tool call: Bash — Implement the stricter reply check and the recap WARN, then rerun the tests</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && python3 - <<'PATCH'
p='check_post_run.py'; s=open(p).read()
def rep(a,b):
    global s
    assert s.count(a)==1,(s.count(a),a[:80]); s=s.replace(a,b)
rep('''Reads RUN_DIR/post/, written by post_checks.jmx and run_concierge.sh:
''','''Reads RUN_DIR/results.jtl (what JMeter recorded for each post_* message) and RUN_DIR/post/, written by post_checks.jmx
and run_concierge.sh:
''')
rep('''Two turns: the first question''','''A reply counts as an answer only if it carries the request id of its own message and JMeter marked it as successful.
Two turns: the first question''')
rep('''Recap: every number in its facts (the first paragraph) must equal the skier's stats. The model's paragraph after it is
not checked; numbers in it that are not among the facts are listed.
''','''Recap: every number in its facts (the first paragraph) must equal the skier's stats. A number in the model's paragraph
after it that conflicts with the stats is a WARN: feet, runs, days, "day N", "resort N" and "lift N" are each compared
with the stats of that kind, any other number with all of them. Not caught: a right number used for the wrong thing (the
season's feet as today's), and numbers written as words.
''')
rep('''BEST = re.compile(r"best day was day (\\d+) with %s feet" % N)
''','''BEST = re.compile(r"best day was day (\\d+) with %s feet" % N)
# a number in the model's paragraph (13,400 or 13.4k; not 1st), and the word that says what it counts
NUMBER = re.compile(r"(?<![\\w.,])(\\d{1,3}(?:,\\d{3})+|\\d+)(\\.\\d+)?(k?)(?=\\W|$|ft\\b|feet\\b)", re.I)
BEFORE = re.compile(r"\\b(day|resort|lift|skier)\\s*#?$", re.I)
AFTER = re.compile(r"[\\s-]*(?:[a-z]+[\\s-]+)?(vertical feet|feet|foot|ft|vertical|runs?|rides?|days?|resorts?)\\b", re.I)
''')
rep('''def num(text):
''','''def load_message(run, label):
    """{"request", "reply", "elapsed_ms"} of one message, with JMeter's verdict on it; None if it was not sent."""
    x = load(run, label + ".json")
    if x is None:
        return None
    x["jmeter"] = None
    p = os.path.join(run, "results.jtl")
    if os.path.exists(p):
        with open(p, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("label") == label:
                    x["jmeter"] = {"success": r.get("success") == "true",
                                   "message": r.get("failureMessage") or r.get("responseMessage") or "no reason recorded"}
    return x


def num(text):
''')
rep('''def answered(x):
    r = (x or {}).get("reply") or {}
    return r.get("event") == "answer" and r.get("code") == 200 and bool(str(r.get("answer") or "").strip())
''','''def problem(x):
    """Why this message has no valid answer, or None if it has one."""
    if x is None:
        return "not sent"
    r = x.get("reply")
    if not r:
        return "no final reply"
    asked = x["request"]["requestId"]
    if r.get("requestId") != asked:
        return "the reply is for another request: its requestId is %s, the message's is %s" % (r.get("requestId"), asked)
    if r.get("event") != "answer" or r.get("code") != 200:
        return "%s %s: %s" % (r.get("event"), r.get("code"), r.get("error") or r.get("message") or "")
    if not str(r.get("answer") or "").strip():
        return "an answer without text"
    if x["jmeter"] is None:
        return "no row in results.jtl for it"
    if not x["jmeter"]["success"]:
        return "JMeter marked it as failed: %s" % x["jmeter"]["message"]
    return None


def answered(x):
    return problem(x) is None
''')
rep('''    """What came back, in a few words."""
    if x is None:
        return "not sent"
    r = x.get("reply")
    if not r:
        return "no final reply"
    if answered(x):
        how = "answer"
        if r.get("degraded"):
            how = "degraded answer (%s)" % r.get("fallbackReason")
        elif r.get("kind") == "recap" and r.get("llmCalls") == 0:
            how = ("answer (no rides yet, no model call)" if "no rides yet" in r["answer"] else
                   "answer stored earlier for this skier and day (no model call)")
        return "%s in %d ms" % (how, x.get("elapsed_ms") or 0)
    return "%s %s: %s" % (r.get("event"), r.get("code"), r.get("error") or r.get("message") or "")
''','''    """What came back, in a few words."""
    if not answered(x):
        return problem(x)
    r, how = x["reply"], "answer"
    if r.get("degraded"):
        how = "degraded answer (%s)" % r.get("fallbackReason")
    elif r.get("kind") == "recap" and r.get("llmCalls") == 0:
        how = ("answer (no rides yet, no model call)" if "no rides yet" in r["answer"] else
               "answer stored earlier for this skier and day (no model call)")
    return "%s in %d ms" % (how, x.get("elapsed_ms") or 0)
''')
rep('''def check_turns(first, follow, history):
''','''def check_paragraph(text, stats):
    """The numbers of the model's paragraph against the stats, each with those of its own kind."""
    name = "model's paragraph agrees with the stats"
    if not text.strip():
        return name, "PASS", "no model's paragraph: the facts alone"
    f = dict(expected_facts(stats))
    feet = {f["day vertical (ft)"], f["season vertical (ft)"], f["best day vertical (ft)"]}
    runs = {f["day runs"], f["season runs"], f["favorite lift runs"]}
    resorts = {r["resortID"] for r in stats["perResortDay"]}
    of = {"day": {f["day"], f["best day"]}, "resort": resorts, "lift": {f["favorite lift"]}, "skier": {stats.get("skierID")},
          "days": {f["season days"]}, "resorts": {len(f["day resorts"]), len(resorts)}, "runs": runs, "feet": feet}
    every = set().union(*of.values())
    found, wrong = 0, []
    for m in NUMBER.finditer(text):
        found += 1
        value = round(float(m[1].replace(",", "") + (m[2] or "")) * (1000 if m[3] else 1), 2)
        before, after = BEFORE.search(text[:m.start()]), AFTER.match(text[m.end():])
        if before:
            kind, said = before[1].lower(), "%s %s" % (before[1].lower(), m[0])
        elif after:
            unit = after[1].lower()
            kind = "runs" if unit[:3] in ("run", "rid") else "days" if unit[:3] == "day" else "resorts" if unit[:3] == "res" else "feet"
            said = "%s %s" % (m[0], unit)
        else:
            kind, said = None, m[0]
        if value not in (of[kind] if kind else every):
            wrong.append("%s (%s)" % (said, "stats: " + " or ".join("{:,}".format(v) for v in sorted(of[kind])) if kind else "nowhere in the stats"))
    if wrong:
        return name, "WARN", "conflicts with the stats: " + "; ".join(dict.fromkeys(wrong))
    return name, "PASS", "%d numbers, all in the stats" % found if found else "no numbers in it"


def check_turns(first, follow, history):
''')
rep('''    known = {n for _, v in want for n in (v if isinstance(v, list) else [v])}
    other = sorted({num(x) for x in re.findall(N, narrative)} - known)
    if other:
        detail += ". The model's paragraph also has %s, not in the stats" % ", ".join("{:,}".format(x) for x in other)
    return checks + [(name, "FAIL" if wrong else "PASS", detail)], table
''','''    return checks + [(name, "FAIL" if wrong else "PASS", detail), check_paragraph(narrative, stats)], table
''')
rep('''    first, follow, recap = load(run, "post_first_question.json"), load(run, "post_followup.json"), load(run, "post_recap.json")
''','''    first, follow, recap = (load_message(run, label) for label in ("post_first_question", "post_followup", "post_recap"))
''')
rep('''    verdict = "FAIL" if any(c[1] == "FAIL" for c in checks) else "PASS"
''','''    verdict = "FAIL" if any(c[1] == "FAIL" for c in checks) else "PASS"
    warned = sum(1 for c in checks if c[1] == "WARN")
''')
rep('''    md = ["# Checks after the measured run: %s" % verdict, "",
''','''    md = ["# Checks after the measured run: %s%s" % (verdict, ", %d WARN" % warned if warned else ""), "",
''')
open(p,'w').write(s)
PATCH
python3 test_post_checks.py | cut -c1-250
```

Result:

```text
PASS  everything right
PASS  one run: singular wording
PASS  recap with a wrong season total
PASS  recap with a wrong favorite lift
PASS  recap that leaves the facts out
PASS  model: another vertical
PASS  model: another number of runs
PASS  model: a number of the stats, but of something else
PASS  model: a wrong day
PASS  model: a number without a unit that is nowhere in the stats
PASS  model: rounded, not equal
PASS  model: every number right
PASS  model: no numbers
PASS  degraded recap: the facts alone
PASS  stored recap: no model call
PASS  recap timed out
PASS  recap of a skier without rides
PASS  recap: the reply is for another request
PASS  recap: the reply names no request
PASS  recap: JMeter marked it as failed
PASS  recap: no row in results.jtl
PASS  first question: the reply is for another request
PASS  follow-up: the reply is for the first question
PASS  follow-up: JMeter marked it as failed
PASS  follow-up in another conversation
PASS  first reply without a conversationId
PASS  first question timed out: no follow-up
PASS  first turn saved too late for the follow-up
PASS  first turn not saved
PASS  saved answer is not the one sent
PASS  history tables not readable
31 of 31 cases passed
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Surface the warning, update docs, write the test proxy and start the local stack</summary>

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge && python3 - <<'PATCH'
def edit(p, pairs):
    s=open(p).read()
    for a,b in pairs:
        assert s.count(a)==1,(p,s.count(a),a[:80]); s=s.replace(a,b)
    open(p,'w').write(s)
edit('run_concierge.sh',[('''  [ "$POST_RC" = 0 ] && POST_SAID=PASS || POST_SAID=FAIL
''','''  [ "$POST_RC" = 0 ] && POST_SAID=PASS || POST_SAID=FAIL
  WARNED=$(grep -c '| WARN |' "$OUT/post_checks.md")
  [ "$WARNED" = 0 ] || POST_SAID="$POST_SAID, $WARNED WARN (see post_checks.md)"
''')])
edit('README.md',[
('''are labelled `post_*`; the summary, the comparison and the agent team's `analyze.py` leave them out of every number.
''','''are labelled `post_*`; the summary, the comparison and the agent team's `analyze.py` leave them out of every number.

A reply counts as an answer only if it carries the `requestId` of its own message and JMeter marked its row in
`results.jtl` as successful. Otherwise its checks FAIL (exit 4), and a recap like that is not saved as `sample_recap.txt`.
'''),
('''resorts, favorite lift, season, best day) equal `GET /skiers/{id}/stats` |
''','''resorts, favorite lift, season, best day) equal `GET /skiers/{id}/stats` |
| model's paragraph agrees with the stats | no number in the model's own paragraph conflicts with the stats; otherwise **WARN**, with each number and what the stats say. Never a FAIL |
'''),
('''The follow-up waits 4 s, because the agent sends an answer first and saves the turn after it (at most 3 s later). The
model's own paragraph in a recap is not checked: the mock's text is fixed, so its numbers need not fit the skier (the
detail lists the ones that are not in the stats). Whether the model *used* the first turn cannot be seen from outside:
that is in the agent's logs. `--no-post` leaves this part out.
''','''The follow-up waits 4 s, because the agent sends an answer first and saves the turn after it (at most 3 s later).
Whether the model *used* the first turn cannot be seen from outside: that is in the agent's logs.

In the model's paragraph, feet, runs, days, "day 222", "resort 3" and "lift 12" are each compared with the stats of that
kind, and any other number with all of them; a rounded number ("about 2,400 feet") is a WARN too. Not caught: a right
number used for the wrong thing (the season's feet as today's) and numbers written as words. A model that answers with
fixed text, as a mock does, will give this WARN whenever its text has numbers: expected, but do not show that paragraph
in a report as if it were about the skier.

`--no-post` leaves this part out.
'''),
])
PATCH
bash -n run_concierge.sh
S=<scratch folder>
cat > $S/agentcheck/swap_proxy.py <<'EOF'
"""LOCAL TEST ONLY: passes everything between JMeter (:8090) and the server (:8080), but in the server's replies to the
post-run recap it changes the request id (same length, so the WebSocket frames stay valid)."""
import socket, threading
OLD, NEW = b'"requestId":"post-recap"', b'"requestId":"post-other"'
assert len(OLD) == len(NEW)
def pump(a, b, swap):
    try:
        while True:
            d = a.recv(65536)
            if not d: break
            b.sendall(d.replace(OLD, NEW) if swap else d)
    except OSError: pass
    for s in (a, b):
        try: s.shutdown(socket.SHUT_RDWR)
        except OSError: pass
l = socket.create_server(("127.0.0.1", 8090))
while True:
    c, _ = l.accept(); s = socket.create_connection(("127.0.0.1", 8080))
    threading.Thread(target=pump, args=(c, s, False), daemon=True).start()
    threading.Thread(target=pump, args=(s, c, True), daemon=True).start()
EOF
sed 's/^TARGET_PORT=8080/TARGET_PORT=8090/' $S/bench-pg16.env > $S/bench-proxy.env
open -g -a Docker; for i in $(seq 1 60); do docker info > /dev/null 2>&1 && break; sleep 2; done
LOCAL_PG=docker bash ../local/local_stack.sh start; df -h /System/Volumes/Data | tail -1
```

Result:

```text
Command did not complete within its 400s timeout and was moved to the background (ID: <local id>). Output is being written to: <session temp folder>/tasks/<local id>.output. You will be notified when it completes. It is running now: do not start a second copy while it runs. No output had been read from it when it was moved. A program that buffers its output, or a pipe into one such as tail, can keep the output file empty until the command finishes. To check interim output, use Read on that file path.
Session cwd remains ~/Desktop/NEU_CSA/cs6650/Assignment_1; directory changes made by the backgrounded command do not apply to subsequent commands.
```

</details>

<details><summary>Tool call: Bash — Run both cases through the real server, agent and JMeter</summary>

```bash
S=<scratch folder>; C=~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge
cd $S/agentcheck && rm -rf $S/runs/g_* && bash start_agent.sh guard | tail -1 | cut -c1-110; nohup python3 swap_proxy.py > proxy.out 2>&1 & echo $! > $S/agentcheck/proxy.pid; sleep 1
cd $S/agentcheck
show() { grep -E '^checks of the load' $S/runs/$1.out; head -1 $S/runs/$1/post_checks.md; grep -E '^\| (first|follow|both|recap|model)' $S/runs/$1/post_checks.md | cut -c1-230; ls $S/runs/$1/sample_recap.txt 2>/dev/null || echo "no sample_recap.txt"; grep -E ',post_recap,' $S/runs/$1/results.jtl | cut -d, -f2-5,8; }
A="--condition healthy -Jrate=1 -Jsend_s=8 -Jwarmup=2 -Jrampup=1 -Jconnections=10"
echo "== 1. normal, the model's text says 14,250 feet"; BENCH_ENV=$S/bench-pg16.env bash $C/run_concierge.sh g_warn ${=A} --check-skier 111 --out $S/runs/g_warn > $S/runs/g_warn.out 2>&1; echo "exit $?"; show g_warn
echo "== 2. the recap's reply carries another request id"; BENCH_ENV=$S/bench-proxy.env bash $C/run_concierge.sh g_swap ${=A} --check-skier 112 --out $S/runs/g_swap > $S/runs/g_swap.out 2>&1; echo "exit $?"; show g_swap
kill $(cat proxy.pid); rm proxy.pid; bash stop_agent.sh guard
echo "== 3. copy of run 2 with JMeter's mark changed to success: the id alone must fail it"; cp -R $S/runs/g_swap $S/runs/g_swap_id; sed -i '' '/,post_recap,/s/,false,/,true,/' $S/runs/g_swap_id/results.jtl; python3 $C/check_post_run.py $S/runs/g_swap_id | grep -E '^\| recap'; python3 $C/check_post_run.py $S/runs/g_swap_id > /dev/null; echo "exit $?"
echo "== 4. copy of run 1 with JMeter's mark changed to failed: the mark alone must fail it"; cp -R $S/runs/g_warn $S/runs/g_mark; sed -i '' '/,post_recap,/s/,true,/,false,/' $S/runs/g_mark/results.jtl; python3 $C/check_post_run.py $S/runs/g_mark | grep -E '^\| recap'; python3 $C/check_post_run.py $S/runs/g_mark > /dev/null; echo "exit $?"; ls $S/runs/g_mark/sample_recap.txt 2>&1 | tail -1 | grep -o 'No such file.*'
```

Result:

```text
(eval):2: no matches found: <scratch folder>/runs/g_*
== 1. normal, the model's text says 14,250 feet
exit 2
head: <scratch folder>/runs/g_warn/post_checks.md: No such file or directory
ugrep: warning: <scratch folder>/runs/g_warn/post_checks.md: No such file or directory
no sample_recap.txt
ugrep: warning: <scratch folder>/runs/g_warn/results.jtl: No such file or directory
== 2. the recap's reply carries another request id
exit 2
head: <scratch folder>/runs/g_swap/post_checks.md: No such file or directory
ugrep: warning: <scratch folder>/runs/g_swap/post_checks.md: No such file or directory
no sample_recap.txt
ugrep: warning: <scratch folder>/runs/g_swap/results.jtl: No such file or directory
(eval):kill:8: kill 23411 failed: no such process
tail: guard.pids: No such file or directory
cat: guard.pids: No such file or directory
== 3. copy of run 2 with JMeter's mark changed to success: the id alone must fail it
cp: <scratch folder>/runs/g_swap: No such file or directory
sed: <scratch folder>/runs/g_swap_id/results.jtl: No such file or directory
Traceback (most recent call last):
  File "~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge/check_post_run.py", line 292, in <module>
    sys.exit(main())
             ~~~~^^
  File "~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge/check_post_run.py", line 284, in main
    open(os.path.join(run, "post_checks.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
FileNotFoundError: [Errno 2] No such file or directory: '<scratch folder>/runs/g_swap_id/post_checks.md'
Traceback (most recent call last):
  File "~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge/check_post_run.py", line 292, in <module>
    sys.exit(main())
             ~~~~^^
  File "~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge/check_post_run.py", line 284, in main
    open(os.path.join(run, "post_checks.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
FileNotFoundError: [Errno 2] No such file or directory: '<scratch folder>/runs/g_swap_id/post_checks.md'
exit 1
== 4. copy of run 1 with JMeter's mark changed to failed: the mark alone must fail it
cp: <scratch folder>/runs/g_warn: No such file or directory
sed: <scratch folder>/runs/g_mark/results.jtl: No such file or directory
Traceback (most recent call last):
  File "~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge/check_post_run.py", line 292, in <module>
    sys.exit(main())
             ~~~~^^
  File "~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge/check_post_run.py", line 284, in main
    open(os.path.join(run, "post_checks.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
FileNotFoundError: [Errno 2] No such file or directory: '<scratch folder>/runs/g_mark/post_checks.md'
Traceback (most recent call last):
  File "~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge/check_post_run.py", line 292, in <module>
    sys.exit(main())
             ~~~~^^
  File "~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge/check_post_run.py", line 284, in main
    open(os.path.join(run, "post_checks.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    ~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
FileNotFoundError: [Errno 2] No such file or directory: '<scratch folder>/runs/g_mark/post_checks.md'
exit 1
No such file or directory
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

The local stack didn't come up, so nothing in that second step counts. I'm finding out why.

<details><summary>Tool call: Bash — See why Docker or the local stack did not start</summary>

```bash
cat <session temp folder>/tasks/<local id>.output; pgrep -fl 'Docker Desktop|com.docker.backend' | cut -c1-110 | head -5; perl -e 'alarm 10; exec @ARGV' docker info --format '{{.ServerVersion}}' 2>&1 | head -2; echo "rc done"; df -h /System/Volumes/Data | tail -1; pgrep -fl local_stack | cut -c1-120; tail -5 ~/Library/Containers/com.docker.docker/Data/log/host/com.docker.backend.log 2>/dev/null | cut -c1-250
```

Result:

```text
17699 /Applications/Docker.app/Contents/MacOS/com.docker.backend
17717 /Applications/Docker.app/Contents/MacOS/com.docker.backend services
17718 /Applications/Docker.app/Contents/MacOS/com.docker.backend fork
17751 /Applications/Docker.app/Contents/MacOS/Docker Desktop.app/Contents/MacOS/Docker Desktop --reason=open-t
17775 /Applications/Docker.app/Contents/MacOS/Docker Desktop.app/Contents/Frameworks/Docker Desktop Helper (GP
request returned 500 Internal Server Error for API route and version http://%2FUsers%2Fxingchen%2F.docker%2Frun%2Fdocker.sock/v1.52/info, check if the server supports the requested API version

rc done
/dev/disk3s5   460Gi   398Gi   8.2Gi    98%    3.5M   86M    4%   /System/Volumes/Data
23017 /bin/zsh -c source ~/.claude/shell-snapshots/snapshot-zsh-1797467352006-z3mfxy.sh 2>/dev/null || tru
def edit(p, pairs):
    s=open(p).read()
    for a,b in pairs:
        assert s.count(a)==1,(p,s.count(a),a[:80]); s=s.replace(a,b)
    open(p,'"'"'w'"'"').write(s)
edit('"'"'run_concierge.sh'"'"',[('"'"''"'"''"'"'  [ "$POST_RC" = 0 ] && POST_SAID=PASS || POST_SAID=FAIL
'"'"''"'"''"'"','"'"''"'"''"'"'  [ "$POST_RC" = 0 ] && POST_SAID=PASS || POST_SAID=FAIL
  WARNED=$(grep -c '"'"'| WARN |'"'"' "$OUT/post_checks.md")
  [ "$WARNED" = 0 ] || POST_SAID="$POST_SAID, $WARNED WARN (see post_checks.md)"
'"'"''"'"''"'"')])
edit('"'"'README.md'"'"',[
('"'"''"'"''"'"'are labelled `post_*`; the summary, the comparison and the agent team'"'"'s `analyze.py` leave them out 
'"'"''"'"''"'"','"'"''"'"''"'"'are labelled `post_*`; the summary, the comparison and the agent team'"'"'s `analyze.py` 

A reply counts as an answer only if it carries the `requestId` of its own message and JMeter marked its row in
`results.jtl` as successful. Otherwise its checks FAIL (exit 4), and a recap like that is not saved as `sample_recap.txt
'"'"''"'"''"'"'),
('"'"''"'"''"'"'resorts, favorite lift, season, best day) equal `GET /skiers/{id}/stats` |
'"'"''"'"''"'"','"'"''"'"''"'"'resorts, favorite lift, season, best day) equal `GET /skiers/{id}/stats` |
| model'"'"'s paragraph agrees with the stats | no number in the model'"'"'s own paragraph conflicts with the stats; oth
'"'"''"'"''"'"'),
('"'"''"'"''"'"'The follow-up waits 4 s, because the agent sends an answer first and saves the turn after it (at most 3 
model'"'"'s own paragraph in a recap is not checked: the mock'"'"'s text is fixed, so its numbers need not fit the skier
detail lists the ones that are not in the stats). Whether the model *used* the first turn cannot be seen from outside:
that is in the agent'"'"'s logs. `--no-post` leaves this part out.
'"'"''"'"''"'"','"'"''"'"''"'"'The follow-up waits 4 s, because the agent sends an answer first and saves the turn after
Whether the model *used* the first turn cannot be seen from outside: that is in the agent'"'"'s logs.

In the model'"'"'s paragraph, feet, runs, days, "day 222", "resort 3" and "lift 12" are each compared with the stats of 
kind, and any other number with all of them; a rounded number ("about 2,400 feet") is a WARN too. Not caught: a right
number used for the wrong thing (the season'"'"'s feet as today'"'"'s) and numbers written as words. A model that answer
fixed text, as a mock does, will give this WARN whenever its text has numbers: expected, but do not show that paragraph
in a report as if it were about the skier.

`--no-post` leaves this part out.
'"'"''"'"''"'"'),
])
PATCH
bash -n run_concierge.sh
S=<session temp folder>/scrat
cat > $S/agentcheck/swap_proxy.py <<'"'"'EOF'"'"'
"""LOCAL TEST ONLY: passes everything between JMeter (:8090) and the server (:8080), but in the server'"'"'s replies to 
post-run recap it changes the request id (same length, so the WebSocket frames stay valid)."""
import socket, threading
OLD, NEW = b'"'"'"requestId":"post-recap"'"'"', b'"'"'"requestId":"post-other"'"'"'
assert len(OLD) == len(NEW)
def pump(a, b, swap):
    try:
        while True:
            d = a.recv(65536)
            if not d: break
            b.sendall(d.replace(OLD, NEW) if swap else d)
    except OSError: pass
    for s in (a, b):
        try: s.shutdown(socket.SHUT_RDWR)
        except OSError: pass
l = socket.create_server(("127.0.0.1", 8090))
while True:
    c, _ = l.accept(); s = socket.create_connection(("127.0.0.1", 8080))
    threading.Thread(target=pump, args=(c, s, False), daemon=True).start()
    threading.Thread(target=pump, args=(s, c, True), daemon=True).start()
EOF
sed '"'"'s/^TARGET_PORT=8080/TARGET_PORT=8090/'"'"' $S/bench-pg16.env > $S/bench-proxy.env
open -g -a Docker; for i in $(seq 1 60); do docker info > /dev/null 2>&1 && break; sleep 2; done
LOCAL_PG=docker bash ../local/local_stack.sh start; df -h /System/Volumes/Data | tail -1' && pwd -P >| /tmp/claude-9baf-
[2026-12-17T01:21:47.737834000Z][com.docker.backend.apiproxy] still dialing [REDACTED: private IP]:2376 after 1.504793292s: connect tcp [REDACTED: private IP]:2376: no route to host
[2026-12-17T01:21:47.737871000Z][com.docker.backend.apiproxy] still dialing [REDACTED: private IP]:2376 after 2.470271833s: connect tcp [REDACTED: private IP]:2376: no route to host
[2026-12-17T01:21:47.737900000Z][com.docker.backend.apiproxy] still dialing [REDACTED: private IP]:2376 after 5.031734s: connect tcp [REDACTED: private IP]:2376: no route to host
[2026-12-17T01:21:47.737955000Z][com.docker.backend.apiproxy] still dialing [REDACTED: private IP]:2376 after 2.6345555s: connect tcp [REDACTED: private IP]:2376: no route to host
[2026-12-17T01:21:47.737978000Z][com.docker.backend.apiproxy] still dialing [REDACTED: private IP]:2376 after 8.738673459s: connect tcp [REDACTED: private IP]:2376: no route to host
```

</details>

<details><summary>Tool call: Bash — Restart Docker Desktop and wait for it</summary>

```bash
(perl -e 'alarm 150; exec @ARGV' docker desktop restart 2>&1 | tail -3); for i in $(seq 1 30); do perl -e 'alarm 5; exec @ARGV' docker info --format 'docker {{.ServerVersion}}' 2>/dev/null && break; sleep 3; done; docker desktop status 2>&1 | tail -2
```

Result:

```text
✓ Starting Docker Desktop
docker 29.1.3
Status              running
SessionID           <Docker Desktop session id>
```

</details>

Docker is back, and the waiting start command should now continue by itself. Once the server answers, I'll rerun the end-to-end test.

<details><summary>Tool call: Bash — Wait for the server, then run both cases end to end</summary>

```bash
for i in $(seq 1 60); do curl -sf -m 2 localhost:8080/ski-servlet/health > /dev/null && curl -s -m 2 localhost:8080/ski-servlet/concierge/status | grep -q queueDepth && break; sleep 3; done; cat <session temp folder>/tasks/<local id>.output
cat > <scratch folder>/agentcheck/guards.sh <<'EOF'
#!/bin/bash
set -u
S=<scratch folder>
C=~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge
cd $S/agentcheck; rm -rf $S/runs/g_*
bash start_agent.sh guard | tail -1 | cut -c1-110; [ -s guard.pids ] || exit 1
python3 swap_proxy.py > proxy.out 2>&1 & P=$!
sleep 1
show() { grep -E '^checks of the load' $S/runs/$1.out; head -1 $S/runs/$1/post_checks.md; grep -E '^\| (first|follow|both|recap|model)' $S/runs/$1/post_checks.md | cut -c1-250; ls $S/runs/$1/ | grep sample_recap || echo "no sample_recap.txt"; grep ',post_recap,' $S/runs/$1/results.jtl | cut -d, -f2-5,8; }
run() { n=$1; e=$2; k=$3; BENCH_ENV=$S/$e bash $C/run_concierge.sh $n --condition healthy --model "LOCAL stand-in model" --check-skier $k --out $S/runs/$n -Jrate=1 -Jsend_s=8 -Jwarmup=2 -Jrampup=1 -Jconnections=10 > $S/runs/$n.out 2>&1; echo "exit $?"; show $n; }
echo "== 1. normal replies; the model's text says 14,250 feet"; run g_warn bench-pg16.env 111
echo "== 2. the recap's reply carries another request id"; run g_swap bench-proxy.env 112
kill $P; bash stop_agent.sh guard
echo "== 3. copy of run 2, JMeter's mark changed to success: the id alone must fail it"
cp -R $S/runs/g_swap $S/runs/g_id; sed -i '' '/,post_recap,/s/,false,/,true,/' $S/runs/g_id/results.jtl; python3 $C/check_post_run.py $S/runs/g_id > $S/runs/g_id.out; echo "exit $?"; grep -E '^\| recap' $S/runs/g_id.out
echo "== 4. copy of run 1, JMeter's mark changed to failed: the mark alone must fail it"
cp -R $S/runs/g_warn $S/runs/g_mark; sed -i '' '/,post_recap,/s/,true,/,false,/' $S/runs/g_mark/results.jtl; python3 $C/check_post_run.py $S/runs/g_mark > $S/runs/g_mark.out; echo "exit $?"; grep -E '^\| recap' $S/runs/g_mark.out; ls $S/runs/g_mark | grep sample_recap || echo "no sample_recap.txt"
EOF
bash <scratch folder>/agentcheck/guards.sh
```

Result:

```text
[17:22:12] PostgreSQL 16.16 in Docker (skitrak-pg16, shared_buffers 2GB) on localhost:55434 (database ski)
[17:22:17] RabbitMQ up on localhost:5672 (management UI http://localhost:15672, user ski)
[17:22:18] consumer up (health http://localhost:8081/health)
[17:22:19] server up: http://localhost:8080/ski-servlet
/dev/disk3s5   460Gi   398Gi   8.2Gi    98%    3.5M   86M    4%   /System/Volumes/Data

[exited with code 0]
2026-12-16 17:22:25,303 INFO ski_agent.worker.mq_job_consumer: consuming concierge.jobs with prefetch 8
== 1. normal replies; the model's text says 14,250 feet
exit 0
checks of the load: PASS; after the load: PASS, 1 WARN (see post_checks.md)
# Checks after the measured run: PASS, 1 WARN
| first question answered, with a conversationId | PASS | answer in 1838 ms |
| follow-up stays in the conversation | PASS | answer in 1946 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4165 ms before the follow-up was picked up |
| recap answered | PASS | answer in 1180 ms |
| recap matches the skier's stats | PASS | all 11 facts equal GET /skiers/{id}/stats |
| model's paragraph agrees with the stats | WARN | conflicts with the stats: 14,250 feet (stats: 4,462) |
sample_recap.txt
1180,post_recap,200,answer,true
== 2. the recap's reply carries another request id
exit 4
checks of the load: PASS; after the load: FAIL
# Checks after the measured run: FAIL
| first question answered, with a conversationId | PASS | answer in 1120 ms |
| follow-up stays in the conversation | PASS | answer in 1930 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4150 ms before the follow-up was picked up |
| recap answered | FAIL | the reply is for another request: its requestId is post-other, the message's is post-recap |
| recap matches the skier's stats | FAIL | no recap to check |
no sample_recap.txt
926,post_recap,200,"WRONG REPLY: requestId post-other,text
<scratch folder>/agentcheck/guards.sh: line 13: 23925 Terminated: 15          python3 swap_proxy.py > proxy.out 2>&1
== 3. copy of run 2, JMeter's mark changed to success: the id alone must fail it
exit 1
| recap answered | FAIL | the reply is for another request: its requestId is post-other, the message's is post-recap |
| recap matches the skier's stats | FAIL | no recap to check |
== 4. copy of run 1, JMeter's mark changed to failed: the mark alone must fail it
exit 1
| recap answered | FAIL | JMeter marked it as failed: answer |
| recap matches the skier's stats | FAIL | no recap to check |
no sample_recap.txt
```

</details>

<details><summary>Tool call: Bash — Confirm marks, recheck earlier runs, update README, shut down and verify the final state</summary>

```bash
S=<scratch folder>; cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge/ski-client/jmeter/concierge
python3 - <<EOF
import csv
for r in ("g_warn","g_swap","g_id","g_mark"):
    print(r, [(x["success"], x["responseMessage"][:60]) for x in csv.DictReader(open("$S/runs/%s/results.jtl"%r)) if x["label"]=="post_recap"])
EOF
for r in healthy slow limited off; do rm -rf $S/runs/re_$r; cp -R $S/runs/$r $S/runs/re_$r; python3 check_post_run.py $S/runs/re_$r > $S/runs/re_$r.out; echo "$r exit $? $(head -1 $S/runs/re_$r.out) $(grep -o 'WARN | .*' $S/runs/re_$r.out)"; done
python3 - <<'PATCH'
p='README.md'; s=open(p).read()
a='''| a skier without rides; interrupted after the load; no worker running |'''
assert s.count(a)==1
s=s.replace(a,'''| the recap's reply given another `requestId` (changed on its way from the server to JMeter) | `recap answered` FAIL, exit 4, no `sample_recap.txt`. In copies of the runs, the wrong id alone and JMeter's failed mark alone each FAIL too |
| the stand-in's fixed text says "14,250 feet", the skier's stats 4,462 | WARN with both numbers, exit 0 |
'''+a)
open(p,'w').write(s)
PATCH
bash ../local/local_stack.sh stop; docker desktop stop 2>&1 | tail -1; sleep 2; pgrep -fl 'standin_model|run_worker|swap_proxy|ApacheJMeter|catalina|ski-consumer' || echo "nothing of mine running"; docker desktop status 2>&1 | grep -i status
for t in test_make_questions.py test_post_checks.py test_summarize_concierge.py; do python3 $t | grep -o '[0-9]* of [0-9]* cases passed'; done
J=~/skitrak-local/apache-jmeter-5.6.3; $(/usr/libexec/java_home -v 21)/bin/java -cp "$J/lib/*:$J/lib/ext/*" groovy.ui.GroovyMain test_reply.groovy "$J" 2>&1 | grep -c PASS
bash -n run_concierge.sh && xmllint --noout *.jmx && echo "scripts parse"
cd ../../.. && find ski-agent ski-client/jmeter -name __pycache__ -type d -prune -exec rm -rf {} +; git diff --check; git diff --cached --stat; git log --oneline -1; git status --short | grep -v results/
echo "--- dry run of the commit command"; git add --dry-run ski-client/jmeter/README.md ski-client/jmeter/bench.env.example ski-client/jmeter/concierge ski-client/jmeter/local/local_stack.sh | wc -l
git merge-tree --write-tree origin/main HEAD > /dev/null && git diff --name-only HEAD origin/main
```

Result:

```text
g_warn [('true', 'answer')]
g_swap [('false', 'WRONG REPLY: requestId post-other, expected post-recap')]
g_id [('true', 'WRONG REPLY: requestId post-other, expected post-recap')]
g_mark [('false', 'answer')]
healthy exit 0 # Checks after the measured run: PASS, 1 WARN WARN | conflicts with the stats: 14,250 feet (stats: 1,594) |
slow exit 0 # Checks after the measured run: PASS, 1 WARN WARN | conflicts with the stats: 14,250 feet (stats: 1,310) |
limited exit 0 # Checks after the measured run: PASS, 1 WARN WARN | conflicts with the stats: 14,250 feet (stats: 937) |
off exit 0 # Checks after the measured run: PASS, 1 WARN WARN | conflicts with the stats: 14,250 feet (stats: 3,359) |
[17:23:40] stopped (data kept in ~/skitrak-local and the Docker volume skitrak-pg16-data)
✓ Stopping Docker Desktop
nothing of mine running
Could not retrieve status. Is Docker Desktop running?
8 of 8 cases passed
31 of 31 cases passed
9 of 9 cases passed
2
scripts parse
dcfc4ee Merge pull request #14 from boyanglineu-prog/agent-metrics
 M ski-client/jmeter/README.md
 M ski-client/jmeter/bench.env.example
 M ski-client/jmeter/concierge/README.md
 M ski-client/jmeter/concierge/compare_concierge.py
 M ski-client/jmeter/concierge/concierge.jmx
 M ski-client/jmeter/concierge/concierge_reply.groovy
 M ski-client/jmeter/concierge/example/README.md
 M ski-client/jmeter/concierge/make_questions.py
 M ski-client/jmeter/concierge/run_concierge.sh
 M ski-client/jmeter/concierge/sample_status.py
 M ski-client/jmeter/concierge/summarize_concierge.py
 M ski-client/jmeter/concierge/test_reply.groovy
 M ski-client/jmeter/concierge/test_summarize_concierge.py
 M ski-client/jmeter/local/local_stack.sh
?? ski-client/jmeter/concierge/check_post_run.py
?? ski-client/jmeter/concierge/post_checks.jmx
?? ski-client/jmeter/concierge/save_exchange.groovy
?? ski-client/jmeter/concierge/test_make_questions.py
?? ski-client/jmeter/concierge/test_post_checks.py
--- dry run of the commit command
      19
ski-agent/src/ski_agent/concierge-service/README.md
ski-agent/src/ski_agent/concierge-service/tests/test_history_after_finish.py
Shell cwd was reset to ~/Desktop/NEU_CSA/cs6650/Assignment_1
```

</details>

<details><summary>Tool call: Bash — Update the A4 notes in memory</summary>

```bash
cd <Claude Code project folder>/memory && python3 - <<'EOF'
p='cs6650-a4-status.md'; s=open(p).read()
a="- Verified locally with the real worker + a local stand-in model"
if s.count(a)==1:
    s=s.replace(a,'''- 12/16 follow-up (also uncommitted; the USER commits, pushes and opens the PR): check_post_run.py FAILs a reply whose requestId is not its message's or whose results.jtl row JMeter marked failed (or is missing), and WARNs when the model's recap paragraph has numbers that conflict with the stats. A fixed-text mock will likely always WARN. 9 old local run folders of mine under ski-client/jmeter/results/ are untracked: never git add that folder.
- Docker Desktop: quitting it with osascript left its VM half-stopped; use `docker desktop stop` / `docker desktop restart`.
'''+a)
    open(p,'w').write(s); print("updated")
else: print("text changed, not updated", s.count(a))
EOF
```

Result:

*[Output not reproduced: it shows Claude's memory notes, which hold personal details about me along with project notes. The project facts in them also appear in the conversation.]*

</details>

Both rules are in, and I tested them locally with the real server, the real agent worker and JMeter. Nothing is committed or staged.

#### What changed
- **Bad replies now fail.** This covers a reply with another message's request ID, one JMeter marked as failed, and one with no row in `results.jtl`. It applies to the first question, the follow-up and the recap. The old check let all of these through and would have saved the wrong reply as the sample recap.
- **Conflicting numbers now show a WARN.** Feet, runs, days, resorts and lifts in the model's paragraph are each compared with the skier's stats. The WARN lists each conflicting number and also appears in the runner's last line, but it never fails the run.

#### Test results

| case | result |
|---|---|
| Recap reply given another request ID on its way to JMeter | FAIL, exit code 4, no sample recap saved |
| Only the request ID wrong, or only JMeter's mark failed (edited copies of the runs) | FAIL each time |
| Model text says "14,250 feet", stats say 4,462 | WARN, exit code 0 |

The checker's 31 test cases pass, as do the other Concierge tests. My earlier full runs still pass, now with the WARN.

#### Good to know
- **Expect the WARN with the course's mock model** if its fixed text contains numbers. Don't present that paragraph in the report as facts about the skier.
- **It can't catch everything.** It misses a correct number used for the wrong thing, such as season feet given as today's, and numbers written as words.

#### Committing
Don't use `git add -A`: nine of my old local test folders in `ski-client/jmeter/results/` would be included. These commands add only the 19 files for this change:

```bash
cd ~/Desktop/NEU_CSA/cs6650/Assignment_4-concierge
```
```bash
git add ski-client/jmeter/README.md ski-client/jmeter/bench.env.example ski-client/jmeter/concierge ski-client/jmeter/local/local_stack.sh
```
```bash
git commit -m "Concierge test: match the deployed agent, add two-turn and recap checks"
```
```bash
git push -u origin concierge-test-agent
```

`main` has moved by one small merge since I branched. It only touches the agent's README and one of its tests, so it doesn't conflict.
