# Backup impact: LOCAL MEASUREMENTS (one laptop, not AWS)

## Same seconds, with and without a backup (all runs of each kind together)

"during": requests sent while a backup ran; in the runs without backups, the same seconds of the measured window. "after": the 10 s after each of those windows. "rest": the remainder of the measured window.

| | seconds | requests | req/s | mean ms | p50 | p95 | p99 | max | errors |
|---|---|---|---|---|---|---|---|---|---|
| without backups: during | 14.3 | 14443 | 1013.3 | 2.1 | 1 | 7 | 13 | 52 | 0 |
| without backups: after | 60.0 | 60004 | 1000.1 | 3.5 | 1 | 8 | 38 | 340 | 0 |
| without backups: rest | 405.6 | 405488 | 999.8 | 3.4 | 1 | 8 | 46 | 454 | 0 |
| with backups: during | 14.3 | 14422 | 1011.7 | 2.2 | 1 | 8 | 15 | 41 | 0 |
| with backups: after | 60.0 | 60095 | 1001.6 | 3.1 | 1 | 8 | 39 | 269 | 0 |
| with backups: rest | 405.6 | 405427 | 999.7 | 4.5 | 1 | 11 | 67 | 579 | 0 |

## By request type, during the backups (or the same seconds)

| request | backups | requests | mean ms | p50 | p95 | p99 | max | errors |
|---|---|---|---|---|---|---|---|---|
| GET leaderboard | without | 2922 | 5.8 | 5 | 9 | 19 | 52 | 0 |
| GET leaderboard | with | 2929 | 6.6 | 6 | 11 | 24 | 40 | 0 |
| GET stats | without | 7257 | 1.6 | 1 | 3 | 13 | 43 | 0 |
| GET stats | with | 7226 | 1.5 | 1 | 3 | 15 | 41 | 0 |
| POST swipe | without | 4264 | 0.4 | 0 | 1 | 3 | 7 | 0 |
| POST swipe | with | 4267 | 0.2 | 0 | 1 | 1 | 6 | 0 |

## Each run

| | seconds | requests | req/s | mean ms | p50 | p95 | p99 | max | errors |
|---|---|---|---|---|---|---|---|---|---|
| nobackup_1 (no backup, checks PASS): whole measured window | 239.9 | 239973 | 1000.2 | 4.3 | 1 | 10 | 55 | 454 | 0 |
| nobackup_1 (no backup, checks PASS): during | 7.1 | 7227 | 1014.0 | 2.1 | 1 | 8 | 10 | 30 | 0 |
| nobackup_1 (no backup, checks PASS): after | 30.0 | 30000 | 1000.0 | 4.5 | 1 | 15 | 43 | 340 | 0 |
| nobackup_1 (no backup, checks PASS): rest | 202.8 | 202746 | 999.8 | 4.3 | 1 | 10 | 58 | 454 | 0 |
| backup_1 (with backups, 3 of 3 restored, checks PASS): whole measured window | 239.9 | 239971 | 1000.3 | 6.1 | 1 | 31 | 89 | 579 | 0 |
| backup_1 (with backups, 3 of 3 restored, checks PASS): during | 7.6 | 7713 | 1010.7 | 2.5 | 1 | 10 | 20 | 41 | 0 |
| backup_1 (with backups, 3 of 3 restored, checks PASS): after | 30.0 | 30056 | 1001.9 | 3.9 | 1 | 10 | 51 | 269 | 0 |
| backup_1 (with backups, 3 of 3 restored, checks PASS): rest | 202.3 | 202202 | 999.7 | 6.5 | 1 | 34 | 95 | 579 | 0 |
| nobackup_2 (no backup, checks PASS): whole measured window | 239.9 | 239962 | 1000.2 | 2.4 | 1 | 6 | 25 | 206 | 0 |
| nobackup_2 (no backup, checks PASS): during | 7.1 | 7216 | 1012.5 | 2.0 | 1 | 6 | 16 | 52 | 0 |
| nobackup_2 (no backup, checks PASS): after | 30.0 | 30004 | 1000.1 | 2.6 | 1 | 6 | 24 | 206 | 0 |
| nobackup_2 (no backup, checks PASS): rest | 202.8 | 202742 | 999.8 | 2.4 | 1 | 6 | 26 | 196 | 0 |
| backup_2 (with backups, 3 of 3 restored, checks PASS): whole measured window | 239.9 | 239973 | 1000.3 | 2.4 | 1 | 6 | 21 | 221 | 0 |
| backup_2 (with backups, 3 of 3 restored, checks PASS): during | 6.6 | 6709 | 1012.8 | 1.8 | 1 | 6 | 7 | 29 | 0 |
| backup_2 (with backups, 3 of 3 restored, checks PASS): after | 30.0 | 30039 | 1001.3 | 2.3 | 1 | 6 | 19 | 137 | 0 |
| backup_2 (with backups, 3 of 3 restored, checks PASS): rest | 203.3 | 203225 | 999.7 | 2.5 | 1 | 6 | 22 | 221 | 0 |

## The backups

| run | backup | started at (s into the measured window) | job s | pg_dump s | dump bytes | restore check | recovery s |
|---|---|---|---|---|---|---|---|
| backup_1 | ski_20261213T234710Z | 60.03 | 2.8 | 1.7 | 18640369 | PASS | 4.9 |
| backup_1 | ski_20261213T234810Z | 120.03 | 2.3 | 1.6 | 19382924 | PASS | 5.1 |
| backup_1 | ski_20261213T234910Z | 180.03 | 2.5 | 1.7 | 20112633 | PASS | 5.2 |
| backup_2 | ski_20261214T001417Z | 60.04 | 2.2 | 1.5 | 18627629 | PASS | 2.6 |
| backup_2 | ski_20261214T001517Z | 120.05 | 2.2 | 1.5 | 19371263 | PASS | 2.6 |
| backup_2 | ski_20261214T001617Z | 180.03 | 2.2 | 1.6 | 20102086 | PASS | 2.6 |
