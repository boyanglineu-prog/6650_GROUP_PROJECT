# Checks after the measured run: PASS

Sent after the load test had ended (skier 102); not part of its numbers.

| check | result | detail |
|---|---|---|
| first question answered, with a conversationId | PASS | answer in 850 ms |
| follow-up stays in the conversation | PASS | answer in 1201 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4244 ms before the follow-up was picked up |
| recap answered | PASS | answer in 1233 ms |
| recap matches the skier's stats | PASS | all 11 facts equal GET /skiers/{id}/stats |
| model's paragraph agrees with the stats | PASS | no numbers in it |

## Two turns

**How many runs did I ski today?**

> This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.

**And how much vertical was that?**

> This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.

## Sample recap

> On day 222 you skied 1,310 vertical feet across 5 runs at resorts 3, 4, 6, 10; your favorite lift is Lift 12 (1 run). Season so far: 1,310 vertical feet and 5 runs over 1 day; your best day was day 222 with 1,310 feet.
> 
> This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.

| fact | recap | stats | |
|---|---|---|---|
| day | 222 | 222 | ok |
| day runs | 5 | 5 | ok |
| day vertical (ft) | 1,310 | 1,310 | ok |
| day resorts | 3, 4, 6, 10 | 3, 4, 6, 10 | ok |
| favorite lift | 12 | 12 | ok |
| favorite lift runs | 1 | 1 | ok |
| season runs | 5 | 5 | ok |
| season vertical (ft) | 1,310 | 1,310 | ok |
| season days | 1 | 1 | ok |
| best day | 222 | 222 | ok |
| best day vertical (ft) | 1,310 | 1,310 | ok |
