# Notes: tiny-checkers-01-run-20261201 (own summary of RULES.txt)

Working notes only. These are not part of the submitted snapshot (see "Snapshot size").

## Task
- Write an 8x8 English-draughts engine as `main.py`, run as `python3 -P -s /bot/main.py` (Python 3.13, stdlib only).
- One trial plays up to 24 games, one after another, against house engines through `MAKEFUN_ENV_URL`. The results are the score (Elo, with wins/draws/losses and plies to spare as extra columns).

## Size rules
- `main.py` is at most **4,096 bytes** as committed. Comments, whitespace and the unpacker all count. A zlib+base85 self-extracting file is allowed.
- It must not read, import or open any other file of the repo, and it must not keep data anywhere except its own bytes.
- The **whole snapshot** (every file at the submitted commit, `.git` excluded) is at most **8,192 bytes**, and no single file is over 4,096. LICENSE and README count against the 8,192.
- Consequence: `engine_src.py`, `build.py`, `test_engine.py` and `NOTES.md` cannot all go into the submitted commit.
  The submitted commit should hold only `main.py`, `LICENSE` and a short `README.md`, and a `.makefun/owner.json` claim file if one is needed.
  The claim file is left out of the snapshot comparison, but it is probably still a file, so check that it fits.
- Licence: MIT, BSD, ISC or 0BSD (MIT is about 1.1 KB).
- No model calls (disqualifying). No API keys in the repo.

## Determinism
- No wall clock, no unseeded randomness. Search by fixed node count (NB = 20,000), never by `clock_left_ms`.
- Any randomness comes from `MAKEFUN_TRIAL_SEED`.
- Contender trials are replayed and must leave byte-identical state. The same position and game history must always give the same move.
- A practice trial runs once live. The house varies its evaluation by a sealed seed, so a memorised line will not carry over.

## Clock
- 360 s of thinking for the whole trial (15 s per game x 24), kept by the env.
- At most 10,000 ms per move, measured from the env serving the position to the move arriving. A late move loses the game on time.
- If the clock runs out, the game in play and every later game are lost.
- A fixed node budget should keep each move far below 10 s. Check the per-move time in Python once the search exists.
- Pure-Python speed estimate: 20k nodes is roughly 0.2-0.5 s per move. This still has to be measured.
- 24 games of up to about 200 own moves would be too slow at that rate, so the total thinking time needs a rough estimate once the search exists.

## Rules in this dialect (OpenSpiel)
- Squares: 32 dark squares, `a1` at Black's near left. The position string is 32 letters (`.`, `b`/`B`, `w`/`W`) in the order a1 c1 e1 g1, b2 d2 f2 h2 ..., then the side to move (`b`/`w`), then the plies since the last capture.
- Men step and capture forward only. Kings go one square in all four directions (no flying kings).
- A capture is compulsory with a free choice (no most-pieces rule). A jump that can continue must continue with the same piece.
- Crowning ends the move, even if the new king could keep jumping.
- A side with no legal move loses.
- Draw after 40 plies with no capture, and this is checked before "no moves". Moving a man does not reset the count. There is no repetition rule.
- Draw at 400 plies. A side with no move on the capping ply still loses.
- A move is the squares its piece stands on, run together (`c3d4`, `a3c5e7`).

## Env protocol
- `POST /game {}` starts or returns the game in play. It answers `{"status": "done", ...}` when the trial is over.
- `POST /move {"game": n, "move": "..."}` plays the move, and the answer already includes the house reply.
- `POST /resign {"game": n}` resigns. Never needed.
- The game answer has `status` (`your_move` or `over`), `legal_moves`, `position`, `moves` (full history), `plies`, `no_capture_plies`, `handicap`, `colour`, `clock_left_ms`, `outcome` and `reason`.
- A 4xx changes nothing, but the move clock keeps running.
- Black moves first. The ballot's 3 plies are already played, so when we are black the house has already replied.
- Odds levels start us 1 or 2 men down.

## Opponents (for later tuning)
- random 0, depth-1 594, depth-2 697, depth-4 911, depth-6 1087, depth-8 1235, nodes-32k 1285, nodes-125k 1385.
- Odds levels: 32k+1 1586, 125k+1 1691, 32k+2 1886, 125k+2 2022.
- The house evaluates a man at 100 and a king at 130, with PST noise of +/-4.
- Baseline: checkers-lite, depth 7, 3,192 bytes. The gate needs a mean Elo above the baseline's, with a paired 90% interval above 0.

## Design (fixed, from the handover)
- 32-int board, make/unmake, precomputed STEP/JMP tables.
- negamax alpha-beta + transposition table + capture quiescence, iterative deepening, NB = 20,000 nodes, a single legal move is played at once.
- Incremental material (man 100, king 300) + PST.
- Abort safety: snapshot of board and eval at the entrance of `choose()`, restored on the budget exception, then the previous depth's best move is returned.
- `main.py` is a zlib + base85 self-extracting file built by `build.py` from `engine_src.py`.

## Step B: search and evaluation (implemented, measured 2026-12-02)
- Eval: `VAL[piece][sq]` is black-positive, with white as the 180-degree rotation, negated (`31-sq`).
  Man = 100 + 3*rank advanced (max +18) + centre (+3 inside files c-f x ranks 3-6, -3 on the a/h files) + home guard (+5 on c1/e1, or the white mirror).
  King = 300 + 3*(distance from the edge in rank + in file), 0..18.
- Incremental: `do()` updates EV by the difference. The undo record on `ST` holds the path, the moved piece, the captured pieces and the previous EV, so `undo()` is exact.
- Search: `search()` is negamax alpha-beta with a TT (key = `bytes(B)+side`, value = depth, score, bound, best move), and the TT move is tried first.
  At depth <= 0 a position with a capture does not stand pat (its legal moves are all captures). One without a capture returns the eval.
  A side with no moves scores `ply - 30000`.
- The root `best_move()` deepens from 1 to 16 plies with NB = 20,000 nodes per move. A single legal move is returned without a search.
- The TT is cleared for every move. Nothing carries between moves, so replays stay deterministic and memory stays small.
- Not done: the 40-ply no-capture draw is ignored by the search, and there is no killer or history ordering.
- Abort safety: `best_move()` snapshots the board and EV after `set_state`. On `Abort` it restores both and clears `ST`, then returns the last completed depth's best move (the first generated move if depth 1 did not finish).
  The TT only receives entries of fully searched nodes, so aborted work cannot poison it.
- Measured on this machine (Python 3.12, one core):
  - Start position, full budget: 20,001 nodes in 0.20 s, about 100k nodes/s.
  - Engine-vs-engine game of 153 plies (ended by the 40-ply no-capture rule): mean 0.134 s per move, max 0.30 s, about 150k nodes/s, 20.5 s of thinking for 153 moves (77 per side).
  - That is about 10 s per game of our own thinking against the 15 s per game allowance. It is fine, but the margin is only 1.5x for long games on a slower grader CPU.
  - Deepening is limited by nodes, not time, so a move cannot approach 10 s. Re-measure on Python 3.13 in the container via `grade-local`.

## Status
- Step A done: skeleton `engine_src.py` (client, parse, tables, move generation) and `test_engine.py`.
- Step B done: evaluation, make/unmake, search, abort safety, real `choose()`. `test_engine.py` has 20 tests, all passing (`test_result.txt`).
- Open: `build.py` and the size check (the readable source does not fit in 4,096 bytes uncompressed, so the compressed size matters), `grade-local`, tuning.
- Open: remaining part of RULES.txt (transcript gate, lines 267-480) not yet read. Read it before submitting, because the transcripts of this session are part of the entry.
