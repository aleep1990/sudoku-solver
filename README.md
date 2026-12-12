# Sudoku Solver

A fast Sudoku solver in pure Python (standard library only), built on
constraint propagation with a minimum-remaining-values search. It solves
a 204-puzzle corpus — including Arto Inkala's *AI Escargot* and puzzles
from Peter Norvig's hard list — at roughly **1.3 ms per puzzle**.

## Quick start

```bash
# Solve one puzzle (81 characters; 0 or . for blanks)
python3 sudoku.py 003020600900305001001806400008102900700000008006708200002609500800203009005010300

# Show the solve time
python3 sudoku.py --time "1....7.9..3..2...8..96..5....53..9...1..8...26....4...3......1..4......7..7...3.."

# Solve every puzzle in a file (one per line, '#' comments allowed)
python3 sudoku.py --file puzzles.txt --compact

# Run the benchmark and the tests
python3 benchmark.py
python3 -m unittest discover -s tests
```

Output:

```
1 6 2 | 8 5 7 | 4 9 3
5 3 4 | 1 2 9 | 6 7 8
7 8 9 | 6 4 3 | 5 2 1
...
solved in 1.68 ms
```

Invalid input (wrong length, unexpected characters, contradictory givens)
and unsolvable puzzles are reported cleanly with a non-zero exit code.

## Using it as a library

```python
from sudoku import solve, count_solutions, is_valid_solution, parse

solution = solve("4.....8.5.3..........7......2.....6.....8.4......1.......6.3.7.5..2.....1.4......")
assert is_valid_solution(solution, parse("4.....8.5.3..........7......2.....6.....8.4......1.......6.3.7.5..2.....1.4......"))

count_solutions("." * 81, limit=2)   # -> 2 (stops counting at the limit)
```

`count_solutions(puzzle, limit=2) == 1` is the standard uniqueness check
for puzzle generation: it proves a puzzle has exactly one solution without
enumerating completions of an under-constrained grid.

## How it works

Each cell's remaining candidate digits are stored as a 9-bit mask in a
flat list of 81 ints. Placing or removing a digit triggers propagation to
a fixed point with two rules:

- **Naked singles** — a cell reduced to one candidate eliminates that
  digit from all 20 of its peers (same row, column, or box).
- **Hidden singles** — if a digit fits in only one cell of a unit, it is
  assigned there.

A cell with no candidates, or a digit with nowhere to go in a unit, is a
contradiction and prunes the branch immediately. When propagation stalls
with cells still unresolved, the solver branches on the cell with the
fewest candidates (minimum-remaining-values heuristic) and recurses on a
copy of the candidate list — 81 small ints, so copying is cheaper than
undo bookkeeping.

This is the approach popularised by Peter Norvig's essay *Solving Every
Sudoku Puzzle*, reimplemented here with bitmask candidates instead of
strings/sets, which keeps the inner loop tight in pure Python.

## Benchmark

`puzzles.txt` holds 204 puzzles: 4 well-known hard examples (Norvig's
grid1/grid2, *AI Escargot*, and a puzzle from Norvig's hard list) plus 200
generated puzzles with proven unique solutions (17–32 givens, mean 27.9;
see `generate_puzzles.py`). Every solution is verified against the givens
during the benchmark.

Measured with `python3 benchmark.py` (best of 3 runs per puzzle, to filter
scheduler noise) on Python 3.12:

| Metric            | Value          |
|-------------------|----------------|
| Puzzles           | 204            |
| Total time        | 0.27 s         |
| Mean per puzzle   | 1.32 ms        |
| Median per puzzle | 1.15 ms        |
| Slowest puzzle    | 2.65 ms        |
| Throughput        | ~760 puzzles/s |

The famous hard puzzles individually (best of 20 runs): Norvig grid2
1.76 ms, *AI Escargot* 1.54 ms. Absolute numbers vary with hardware; the
point is that propagation + MRV keeps even hard puzzles in the low
single-digit milliseconds, with no native code and no dependencies.

## Project layout

| File                  | Purpose                                              |
|-----------------------|------------------------------------------------------|
| `sudoku.py`           | Solver, validator, and CLI                           |
| `benchmark.py`        | Corpus benchmark with solution verification          |
| `generate_puzzles.py` | Generates unique-solution puzzles (seeded)           |
| `puzzles.txt`         | 204-puzzle corpus                                    |
| `tests/test_sudoku.py`| 24 unit tests (correctness, edge cases, CLI)         |

## Design notes

- **Bitmask candidates** make candidate counting a single `int.bit_count()`
  and elimination a single `& ~bit`, avoiding set allocations in the hot
  loop.
- **Copy-on-branch**: recursion copies the 81-element candidate list rather
  than recording and undoing changes; at this size the copy is faster and
  the code is far simpler to reason about.
- **Early exit in hidden-single scans**: the scan stops as soon as a digit
  is seen to fit in two cells, which is the common case.
- **No dependencies**: everything runs on a stock Python 3.10+.

## License

MIT — see [LICENSE](LICENSE).
