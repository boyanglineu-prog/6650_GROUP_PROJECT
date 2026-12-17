# Checks after the measured run: PASS

Sent after the load test had ended (skier 103); not part of its numbers.

| check | result | detail |
|---|---|---|
| first question answered, with a conversationId | PASS | answer in 2061 ms |
| follow-up stays in the conversation | PASS | answer in 1263 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4220 ms before the follow-up was picked up |
| recap answered | PASS | answer in 969 ms |
| recap matches the skier's stats | PASS | all 11 facts equal GET /skiers/{id}/stats |
| model's paragraph agrees with the stats | PASS | no numbers in it |

## Two turns

**How many runs did I ski today?**

> This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.

**And how much vertical was that?**

> This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.

## Sample recap

> On day 222 you skied 937 vertical feet across 6 runs at resorts 1, 4, 9, 10; your favorite lift is Lift 34 (2 runs). Season so far: 937 vertical feet and 6 runs over 1 day; your best day was day 222 with 937 feet.
> 
> This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.

| fact | recap | stats | |
|---|---|---|---|
| day | 222 | 222 | ok |
| day runs | 6 | 6 | ok |
| day vertical (ft) | 937 | 937 | ok |
| day resorts | 1, 4, 9, 10 | 1, 4, 9, 10 | ok |
| favorite lift | 34 | 34 | ok |
| favorite lift runs | 2 | 2 | ok |
| season runs | 6 | 6 | ok |
| season vertical (ft) | 937 | 937 | ok |
| season days | 1 | 1 | ok |
| best day | 222 | 222 | ok |
| best day vertical (ft) | 937 | 937 | ok |
