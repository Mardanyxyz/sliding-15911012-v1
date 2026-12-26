# Sliding 15-Puzzle Blitz: Fastest Solver

![make.fun bounty](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)
![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/Mardanyxyz/sliding-15911012-v1/rank.svg)
![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/Mardanyxyz/sliding-15911012-v1/reward.svg)

An exact solver for the 4x4 sliding 15-puzzle, built for the make.fun bounty
[Sliding 15-Puzzle Blitz: Fastest Solver](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012).

## How it works

- Additive (disjoint) pattern databases over three groups of five tiles:
  `[1, 2, 5, 6, 9]`, `[3, 4, 7, 8, 12]` and `[10, 11, 13, 14, 15]`.
  Each table gives, for the positions of one group's tiles plus the blank,
  the fewest moves of that group's own tiles needed to bring them home.
  The three values sum to an admissible, consistent heuristic.
- The tables live in `table.txt` as text: each entry is stored as its excess
  over the group's Manhattan distance (always even), halved and capped,
  packed two bits per entry, LZMA-compressed and base64-encoded.
- Search is A* organised in rounds by `f = g + h`, deepest nodes first
  inside a round, with a best-`g` table. The first time the solved board
  is generated, its `g` is proven minimal, and that number is the answer.

## Run

```sh
python3 -P -s main.py
```

The program reads the single `.in` file in `$MAKEFUN_INPUT_DIR`
(default `/input`), which holds one or more boards back to back, four
lines of four integers each, and writes one answer per board, in order,
to the matching `.out` file in `$MAKEFUN_OUTPUT_DIR` (default `/output`).
Only the Python standard library is used.

## Licence

MIT — see [LICENSE](LICENSE).
