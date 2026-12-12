"""Generate a corpus of Sudoku puzzles with unique solutions.

Each puzzle starts from a completed grid (a shuffled pattern grid) and
cells are blanked one at a time in random order.  A blanking is kept only
if the puzzle still has exactly one solution, checked with
:func:`sudoku.count_solutions`.  The result is a set of proper puzzles --
unique solution, typically 24-34 givens -- suitable for benchmarking.

Usage:
    python3 generate_puzzles.py [--count N] [--seed S] [--out FILE]
"""

from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

from sudoku import count_solutions

# Well-known example puzzles, included at the top of the corpus.
# The first two are Peter Norvig's classic grid1/grid2 examples; the third
# is Arto Inkala's "AI Escargot"; the fourth heads Norvig's list of hard
# puzzles.  All four are verified unique by the test suite.
FAMOUS = [
    ("easy example (Norvig grid1)",
     "003020600900305001001806400008102900700000008006708200002609500800203009005010300"),
    ("hard example (Norvig grid2)",
     "4.....8.5.3..........7......2.....6.....8.4......1.......6.3.7.5..2.....1.4......"),
    ("AI Escargot (Arto Inkala)",
     "1....7.9..3..2...8..96..5....53..9...1..8...26....4...3......1..4......7..7...3.."),
    ("hard puzzle (Norvig's hard list)",
     "85...24..72......9..4.........1.7..23.5...9...4...........8..7..17..........36.4."),
]


def completed_grid(rng: random.Random) -> list[int]:
    """Build a random completed grid by shuffling the base pattern."""
    base = 3
    side = base * base

    def shuffled(seq: list[int]) -> list[int]:
        seq = seq[:]
        rng.shuffle(seq)
        return seq

    # Rows/columns shuffled within bands/stacks, bands/stacks shuffled too:
    # every such permutation of the pattern grid stays a valid solution.
    rows = [g * base + r for g in shuffled(list(range(base)))
            for r in shuffled(list(range(base)))]
    cols = [g * base + c for g in shuffled(list(range(base)))
            for c in shuffled(list(range(base)))]
    digits = shuffled(list(range(1, side + 1)))
    return [
        digits[(base * (r % base) + r // base + c) % side]
        for r in rows
        for c in cols
    ]


def make_puzzle(rng: random.Random, target_givens: int = 28) -> str:
    """Blank cells of a completed grid while the solution stays unique."""
    grid = completed_grid(rng)
    order = list(range(81))
    rng.shuffle(order)
    givens = 81
    for cell in order:
        if givens <= target_givens:
            break
        saved, grid[cell] = grid[cell], 0
        if count_solutions(grid, limit=2) != 1:
            grid[cell] = saved  # blanking broke uniqueness; put it back
        else:
            givens -= 1
    return "".join(str(v) if v else "." for v in grid)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--count", type=int, default=200,
                        help="number of generated puzzles (default 200)")
    parser.add_argument("--seed", type=int, default=20261209,
                        help="random seed, for reproducibility")
    parser.add_argument("--out", type=Path, default=Path("puzzles.txt"),
                        help="output file (default puzzles.txt)")
    args = parser.parse_args(argv)

    rng = random.Random(args.seed)
    lines = [
        "# Sudoku corpus: 4 well-known puzzles, then generated puzzles",
        "# with unique solutions (see generate_puzzles.py).",
        "# One puzzle per line; '.' is a blank cell.",
    ]
    for label, puzzle in FAMOUS:
        lines.append(f"# {label}")
        lines.append(puzzle)
    lines.append(f"# generated puzzles (seed {args.seed})")
    for i in range(args.count):
        lines.append(make_puzzle(rng))
        if (i + 1) % 50 == 0:
            print(f"generated {i + 1}/{args.count}", file=sys.stderr)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(FAMOUS) + args.count} puzzles to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
