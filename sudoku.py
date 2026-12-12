"""A fast Sudoku solver using constraint propagation and search.

The solver represents the candidate digits of every cell as a 9-bit mask
(bit ``d`` set means digit ``d`` is still possible).  Two propagation rules
run to a fixed point whenever a digit is placed or removed:

* **Naked singles** -- if a cell has exactly one candidate left, that digit
  is eliminated from all 20 of its peers (same row, column, or box).
* **Hidden singles** -- if, inside a unit (row/column/box), a digit can
  only go in one cell, it is assigned there.

When propagation alone cannot finish the grid, the solver branches on the
unresolved cell with the fewest candidates (minimum-remaining-values
heuristic) and recurses.  Contradictions prune the branch immediately, so
even famously hard puzzles resolve in milliseconds.

Only the Python standard library is used.

Example:
    >>> solution = solve(
    ...     "003020600900305001001806400008102900"
    ...     "700000008006708200002609500800203009005010300"
    ... )
    >>> solution is not None
    True
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

__all__ = [
    "InvalidPuzzleError",
    "parse",
    "solve",
    "count_solutions",
    "is_valid_solution",
    "format_grid",
    "main",
]

FULL_MASK = 0b1111111110  # bits 1..9 set


class InvalidPuzzleError(ValueError):
    """Raised when a puzzle string is malformed or self-contradictory."""


def _build_units() -> list[list[int]]:
    """Return the 27 units (9 rows, 9 columns, 9 boxes) as cell indices."""
    units: list[list[int]] = []
    for r in range(9):
        units.append([r * 9 + c for c in range(9)])
    for c in range(9):
        units.append([r * 9 + c for r in range(9)])
    for br in range(0, 9, 3):
        for bc in range(0, 9, 3):
            units.append(
                [(br + dr) * 9 + (bc + dc) for dr in range(3) for dc in range(3)]
            )
    return units


UNITS = _build_units()

# Units each cell belongs to, and the set of peers (cells sharing a unit).
CELL_UNITS: list[list[list[int]]] = [
    [unit for unit in UNITS if cell in unit] for cell in range(81)
]
PEERS: list[list[int]] = [
    sorted({other for unit in CELL_UNITS[cell] for other in unit if other != cell})
    for cell in range(81)
]


def parse(puzzle: str) -> list[int]:
    """Parse an 81-character puzzle string into a list of 81 ints.

    Digits ``1``-``9`` are givens; ``0`` and ``.`` denote blank cells.
    Whitespace is ignored, so a grid may also be pasted as nine lines.

    Raises:
        InvalidPuzzleError: if the input does not contain exactly 81 cells,
            contains unexpected characters, or has contradictory givens
            (the same digit twice in a row, column, or box).
    """
    compact = "".join(puzzle.split())
    if len(compact) != 81:
        raise InvalidPuzzleError(
            f"expected 81 cells, got {len(compact)} characters"
        )
    grid: list[int] = []
    for ch in compact:
        if ch in "0.":
            grid.append(0)
        elif "1" <= ch <= "9":
            grid.append(int(ch))
        else:
            raise InvalidPuzzleError(f"unexpected character {ch!r} in puzzle")
    for unit in UNITS:
        seen = [grid[cell] for cell in unit if grid[cell] != 0]
        if len(seen) != len(set(seen)):
            raise InvalidPuzzleError(
                "contradictory givens: a digit repeats in a row, column, or box"
            )
    return grid


def _assign(cands: list[int], cell: int, digit: int) -> bool:
    """Assign ``digit`` to ``cell`` by eliminating every other candidate."""
    others = cands[cell] & ~(1 << digit)
    while others:
        bit = others & -others
        if not _eliminate(cands, cell, bit.bit_length() - 1):
            return False
        others &= others - 1
    return True


def _eliminate(cands: list[int], cell: int, digit: int) -> bool:
    """Remove ``digit`` from ``cell``'s candidates and propagate.

    Returns ``False`` on contradiction (a cell with no candidates, or a
    digit with nowhere to go in some unit).
    """
    bit = 1 << digit
    if not cands[cell] & bit:
        return True  # already eliminated
    cands[cell] &= ~bit

    remaining = cands[cell]
    if remaining == 0:
        return False  # no candidate left for this cell
    if remaining & (remaining - 1) == 0:
        # Naked single: this cell is decided; remove its digit from peers.
        only_digit = remaining.bit_length() - 1
        for peer in PEERS[cell]:
            if not _eliminate(cands, peer, only_digit):
                return False

    # Hidden single: if `digit` now fits in exactly one cell of any unit
    # containing `cell`, it must go there.
    for unit in CELL_UNITS[cell]:
        place = -1
        for c in unit:
            if cands[c] & bit:
                if place != -1:
                    place = -2  # more than one place: no hidden single
                    break
                place = c
        if place == -1:
            return False  # digit has nowhere to go in this unit
        if place >= 0 and not _assign(cands, place, digit):
            return False
    return True


def _search(cands: list[int]) -> list[int] | None:
    """Depth-first search branching on the cell with fewest candidates."""
    # Pick the unresolved cell with the minimum remaining values.
    best_cell = -1
    best_count = 10
    for cell, mask in enumerate(cands):
        count = mask.bit_count()
        if 1 < count < best_count:
            best_cell, best_count = cell, count
            if count == 2:
                break
    if best_cell == -1:
        return cands  # every cell decided: solved

    mask = cands[best_cell]
    while mask:
        bit = mask & -mask
        branch = cands.copy()
        if _assign(branch, best_cell, bit.bit_length() - 1):
            result = _search(branch)
            if result is not None:
                return result
        mask &= mask - 1
    return None


def solve(puzzle: str | list[int]) -> list[int] | None:
    """Solve a Sudoku puzzle.

    Args:
        puzzle: an 81-character string (``0``/``.`` for blanks) or a list
            of 81 ints as returned by :func:`parse`.

    Returns:
        A list of 81 ints (the completed grid), or ``None`` if the puzzle
        has no solution.

    Raises:
        InvalidPuzzleError: if the puzzle is malformed or its givens are
            contradictory.
    """
    grid = parse(puzzle) if isinstance(puzzle, str) else puzzle
    if len(grid) != 81 or any(not 0 <= value <= 9 for value in grid):
        raise InvalidPuzzleError("grid must be 81 ints in the range 0-9")

    cands = _initial_candidates(grid)
    if cands is None:
        return None  # givens are consistent, yet propagation fails
    solved = _search(cands)
    if solved is None:
        return None
    return [mask.bit_length() - 1 for mask in solved]


def _initial_candidates(grid: list[int]) -> list[int] | None:
    """Candidate masks after assigning all givens, or None on contradiction."""
    cands = [FULL_MASK] * 81
    for cell, digit in enumerate(grid):
        if digit != 0 and not _assign(cands, cell, digit):
            return None
    return cands


def count_solutions(puzzle: str | list[int], limit: int = 2) -> int:
    """Count solutions of a puzzle, stopping early at ``limit``.

    Useful for checking that a puzzle has a unique solution
    (``count_solutions(puzzle, limit=2) == 1``) without enumerating the
    astronomically many completions of an under-constrained grid.
    """
    grid = parse(puzzle) if isinstance(puzzle, str) else puzzle
    if len(grid) != 81 or any(not 0 <= value <= 9 for value in grid):
        raise InvalidPuzzleError("grid must be 81 ints in the range 0-9")
    cands = _initial_candidates(grid)
    if cands is None:
        return 0

    count = 0

    def search(state: list[int]) -> None:
        nonlocal count
        if count >= limit:
            return
        best_cell, best_count = -1, 10
        for cell, mask in enumerate(state):
            n = mask.bit_count()
            if 1 < n < best_count:
                best_cell, best_count = cell, n
                if n == 2:
                    break
        if best_cell == -1:
            count += 1
            return
        mask = state[best_cell]
        while mask and count < limit:
            bit = mask & -mask
            branch = state.copy()
            if _assign(branch, best_cell, bit.bit_length() - 1):
                search(branch)
            mask &= mask - 1

    search(cands)
    return count


def is_valid_solution(grid: list[int], givens: list[int] | None = None) -> bool:
    """Check that ``grid`` is a complete, legal Sudoku solution.

    Every row, column, and box must contain the digits 1-9 exactly once.
    If ``givens`` is supplied, every non-zero given must be respected.
    """
    if len(grid) != 81:
        return False
    for unit in UNITS:
        if sorted(grid[cell] for cell in unit) != list(range(1, 10)):
            return False
    if givens is not None:
        return all(g == 0 or g == grid[i] for i, g in enumerate(givens))
    return True


def format_grid(grid: list[int]) -> str:
    """Render a grid as a human-readable 9x9 board."""
    lines: list[str] = []
    for r in range(9):
        if r in (3, 6):
            lines.append("------+-------+------")
        row = grid[r * 9 : (r + 1) * 9]
        cells = [str(v) if v else "." for v in row]
        lines.append(
            " ".join(cells[0:3]) + " | " + " ".join(cells[3:6]) + " | " + " ".join(cells[6:9])
        )
    return "\n".join(lines)


def _solve_and_report(puzzle: str, show_time: bool, compact: bool) -> bool:
    """Solve one puzzle, print the result, return True on success."""
    try:
        givens = parse(puzzle)
    except InvalidPuzzleError as exc:
        print(f"invalid puzzle: {exc}", file=sys.stderr)
        return False
    start = time.perf_counter()
    solution = solve(givens)
    elapsed = time.perf_counter() - start
    if solution is None:
        print("no solution exists for this puzzle")
        return False
    if compact:
        print("".join(str(v) for v in solution))
    else:
        print(format_grid(solution))
    if show_time:
        print(f"solved in {elapsed * 1000:.2f} ms")
    return True


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point."""
    parser = argparse.ArgumentParser(
        prog="sudoku",
        description="Solve Sudoku puzzles with constraint propagation + search.",
    )
    parser.add_argument(
        "puzzle",
        nargs="?",
        help="81-character puzzle string (0 or . for blanks)",
    )
    parser.add_argument(
        "-f",
        "--file",
        type=Path,
        help="file with one puzzle per line ('#' comments and blank lines ignored)",
    )
    parser.add_argument(
        "-t", "--time", action="store_true", help="show the solve time"
    )
    parser.add_argument(
        "-c",
        "--compact",
        action="store_true",
        help="print solutions as 81-character strings instead of boards",
    )
    args = parser.parse_args(argv)

    if bool(args.puzzle) == bool(args.file):
        parser.error("give exactly one of a puzzle argument or --file")

    if args.puzzle:
        return 0 if _solve_and_report(args.puzzle, args.time, args.compact) else 1

    try:
        lines = args.file.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        print(f"cannot read {args.file}: {exc}", file=sys.stderr)
        return 1
    puzzles = [
        line.strip() for line in lines if line.strip() and not line.strip().startswith("#")
    ]
    if not puzzles:
        print(f"no puzzles found in {args.file}", file=sys.stderr)
        return 1
    ok = True
    for index, puzzle in enumerate(puzzles):
        if index:
            print()
        ok = _solve_and_report(puzzle, args.time, args.compact) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        # Downstream closed the pipe (e.g. `| head`); exit quietly.
        sys.stdout = open("/dev/null", "w")  # noqa: SIM115 - process is exiting
        raise SystemExit(0) from None
