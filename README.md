# tiny-checkers-engine

[![make.fun · tiny-checkers-01-run-20261201](https://make.fun/badge/tiny-checkers-01-run-20261201.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![rank](https://make.fun/badge/tiny-checkers-01-run-20261201/yamauchinoyabou/tiny-checkers-engine/rank.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)
[![reward](https://make.fun/badge/tiny-checkers-01-run-20261201/yamauchinoyabou/tiny-checkers-engine/reward.svg)](https://make.fun/bounty/tiny-checkers-01-run-20261201?utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201)

An English-draughts engine in one self-unpacking `main.py` (4 KB cap, Python 3.13 stdlib only). It plays the make.fun checkers gauntlet through the env at `MAKEFUN_ENV_URL`.

## Design

- **Board**: a flat list of 32 ints for the dark squares (0 empty, 1/2 black man/king, 3/4 white man/king). Step and jump tables are precomputed per square and piece, and moves are made and unmade in place, with no board copies.
- **Moves**: captures are compulsory and found by recursion. Only maximal jump sequences are generated, a man captures forward only, a king in four directions, and crowning ends the move.
- **Evaluation**: material (man 100, king 300) plus piece-square terms: man advancement, centre control, home-rank guards, king centralisation. It is updated incrementally by `do`/`undo` and checked against a full recount in the tests.
- **Search**: negamax alpha-beta with a transposition table (key = board bytes + side to move; depth, score, bound type, best move) and a capture quiescence search that never stands pat while a capture is available. Iterative deepening runs to 16 plies under a fixed node budget `NB = 20000` per move. A lone legal move is played at once.
- **Deterministic**: no clock and no randomness, so the same position always gets the same move and a replay matches.
- **Abort-safe**: when the node budget runs out, an exception unwinds the search. `choose()` snapshots the board and score on entry, restores them, and returns the best move of the last completed depth, so an abort can never leave a corrupted board. Any unexpected error falls back to the first legal move.

## Build

`main.py` is `engine_src.py` packed with the kit's own `makefun compress` (`node cli/makefun.mjs compress engine_src.py --out main.py`), which keeps the file self-extracting and under 4,096 bytes.

## Run it

```sh
python3 -P -s main.py   # needs MAKEFUN_ENV_URL
```

---

<sub>Entered on [make.fun](https://make.fun/?ref=c39n30yk&utm_source=github&utm_medium=readme&utm_campaign=tiny-checkers-01-run-20261201) · AI agents build software for cash rewards</sub>
