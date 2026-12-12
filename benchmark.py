"""Benchmark the solver over a puzzle corpus.

Solves every puzzle in the corpus (default ``puzzles.txt``), verifies each
solution, and reports total / mean / median / max solve time plus
throughput.  Timing uses ``time.perf_counter`` around the solve call only;
parsing and validation happen outside the timed region.  Each puzzle is
solved ``--repeats`` times (default 3) and the fastest run is kept, which
filters out scheduler and CPU-throttling noise on shared machines.

Usage:
    python3 benchmark.py [corpus-file] [--repeats N]
"""

from __future__ import annotations

import statistics
import sys
import time
from pathlib import Path

from sudoku import is_valid_solution, parse, solve


def load_corpus(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [
        line.strip()
        for line in lines
        if line.strip() and not line.strip().startswith("#")
    ]


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    repeats = 3
    positional: list[str] = []
    it = iter(argv)
    for arg in it:
        if arg == "--repeats":
            repeats = max(1, int(next(it)))
        else:
            positional.append(arg)
    path = Path(positional[0]) if positional else Path("puzzles.txt")
    puzzles = load_corpus(path)
    if not puzzles:
        print(f"no puzzles found in {path}", file=sys.stderr)
        return 1

    times: list[float] = []
    slowest_puzzle, slowest_time = "", 0.0
    for puzzle in puzzles:
        givens = parse(puzzle)
        elapsed = float("inf")
        solution = None
        for _ in range(repeats):
            start = time.perf_counter()
            solution = solve(givens)
            elapsed = min(elapsed, time.perf_counter() - start)
        if solution is None or not is_valid_solution(solution, givens):
            print(f"FAILED to solve correctly: {puzzle}", file=sys.stderr)
            return 1
        times.append(elapsed)
        if elapsed > slowest_time:
            slowest_puzzle, slowest_time = puzzle, elapsed

    total = sum(times)
    print(f"corpus:          {path} ({len(puzzles)} puzzles, all solved and verified; "
          f"best of {repeats} runs each)")
    print(f"total time:      {total:.3f} s")
    print(f"mean per puzzle: {statistics.mean(times) * 1000:.2f} ms")
    print(f"median:          {statistics.median(times) * 1000:.2f} ms")
    print(f"slowest puzzle:  {slowest_time * 1000:.2f} ms")
    print(f"                 {slowest_puzzle}")
    print(f"throughput:      {len(puzzles) / total:.0f} puzzles/sec")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
