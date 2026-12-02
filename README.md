# Tiny checkers

An English-draughts engine in a single self-unpacking `main.py` (at most 4,096 bytes, Python 3.13 stdlib only) for the make.fun bounty "The strongest checkers engine in 4 KB of Python".

- Board: 32 squares, men and kings, make/unmake move generation with precomputed step and jump tables. Captures are compulsory, a jump continues until it cannot, and crowning ends the move.
- Search: iterative-deepening negamax alpha-beta with a transposition table and a capture quiescence search, under a fixed node budget. It never reads a clock and uses no randomness, so replays match.
- Evaluation: material plus piece-square terms, updated incrementally.
- Written fresh for this bounty. The protocol handling follows the MIT starter kit's approach.

Licence: MIT (see LICENSE).
