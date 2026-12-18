# Checks after the measured run: PASS

Sent after the load test had ended (skier 101); not part of its numbers.

| check | result | detail |
|---|---|---|
| first question answered, with a conversationId | PASS | degraded answer (circuit_open) in 3280 ms |
| follow-up stays in the conversation | PASS | degraded answer (circuit_open) in 40 ms; same skier, same conversationId, a job of its own |
| both turns saved, the first before the follow-up was picked up | PASS | 4 messages; the first turn was saved 4257 ms before the follow-up was picked up |
| recap answered | PASS | answer stored earlier for this skier and day (no model call) in 43 ms |
| recap matches the skier's stats | PASS | all 11 facts equal GET /skiers/{id}/stats |
| model's paragraph agrees with the stats | PASS | no numbers in it |

## Two turns

**How many runs did I ski today?**

> The assistant cannot write a full answer right now. These are the facts found for your question (no model text):
> - You: 7 runs and 1,594 ft vertical in total; favorite lift 9 (2 runs); on day 222: 1 runs and 315 ft at resort 3; 3 runs and 743 ft at resort 5; 1 runs and 99 ft at resort 6; 2 runs and 437 ft at resort 10.

**And how much vertical was that?**

> The assistant cannot write a full answer right now. These are the facts found for your question (no model text):
> - You: 7 runs and 1,594 ft vertical in total; favorite lift 9 (2 runs); on day 222: 1 runs and 315 ft at resort 3; 3 runs and 743 ft at resort 5; 1 runs and 99 ft at resort 6; 2 runs and 437 ft at resort 10.

## Sample recap

> On day 222 you skied 1,594 vertical feet across 7 runs at resorts 3, 5, 6, 10; your favorite lift is Lift 9 (2 runs). Season so far: 1,594 vertical feet and 7 runs over 1 day; your best day was day 222 with 1,594 feet.
> 
> This is a mock SkiTrak concierge response. Replace the mock server with a real LLM endpoint for production behavior.

| fact | recap | stats | |
|---|---|---|---|
| day | 222 | 222 | ok |
| day runs | 7 | 7 | ok |
| day vertical (ft) | 1,594 | 1,594 | ok |
| day resorts | 3, 5, 6, 10 | 3, 5, 6, 10 | ok |
| favorite lift | 9 | 9 | ok |
| favorite lift runs | 2 | 2 | ok |
| season runs | 7 | 7 | ok |
| season vertical (ft) | 1,594 | 1,594 | ok |
| season days | 1 | 1 | ok |
| best day | 222 | 222 | ok |
| best day vertical (ft) | 1,594 | 1,594 | ok |
