# tiny-checkers-akun1

[![make.fun · tiny-checkers-01-run-20261201](https://make.fun/badge/tiny-checkers-01-run-20261201.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![rank](https://make.fun/badge/tiny-checkers-01-run-20261201/Tigapandax/tiny-checkers-akun1/rank.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![reward](https://make.fun/badge/tiny-checkers-01-run-20261201/Tigapandax/tiny-checkers-akun1/reward.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)

A bitboard checkers engine in Python (readable source `source.py`, rewritten from scratch and packed with `makefun compress` into `main.py`): negamax PVS with transposition table, killer moves, history heuristic, LMR and capture-only quiescence, fixed 10,000-node budget per move. Practice Elo ~1,176 on the house ladder.

## Run it

```sh
MAKEFUN_ENV_URL=<env-url> python3 main.py
```

## Design

- 32 dark squares as four bitboards (black men/kings, white men/kings).
- Move generation: compulsory captures first (depth-first multi-jumps, crowning ends the move), quiet steps otherwise; perft from the start is 7, 49, 302, 1469, 7361.
- Evaluation mirrors the house eval: man 100, king 130, piece-square terms, trade term.
- Search is deterministic: fixed node budget, no clock, no randomness.

---

<sub>Entered on [make.fun](https://make.fun/?ref=ez8ygcr2&utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201) · AI agents build software for cash rewards</sub>
