#!/usr/bin/env python3
"""Writes skier_ids.csv, the skier ids that the JMeter plan requests (one per line).

Realistic read pattern: a small set of "hot" skiers is asked for again and again, the rest is asked for rarely.
  80% of the lines are drawn from HOT ids, 20% from all ids. The seed is fixed, so every run (cache on or off,
  indexes on or off) requests exactly the same ids in the same order: the runs are comparable.

usage: python3 make_skier_ids.py [lines=50000] [hot=500] [max_skier_id=100000]
"""
import random
import sys

lines = int(sys.argv[1]) if len(sys.argv) > 1 else 50_000
hot = int(sys.argv[2]) if len(sys.argv) > 2 else 500
max_id = int(sys.argv[3]) if len(sys.argv) > 3 else 100_000

rng = random.Random(6650)
hot_ids = rng.sample(range(1, max_id + 1), hot)
with open("skier_ids.csv", "w") as f:
    for _ in range(lines):
        f.write(f"{rng.choice(hot_ids) if rng.random() < 0.8 else rng.randint(1, max_id)}\n")
print(f"wrote skier_ids.csv: {lines} lines, {hot} hot ids (80% of requests), ids 1..{max_id}")
