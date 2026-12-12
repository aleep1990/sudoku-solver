"""Tests for the Sudoku solver.  Run with: python3 -m unittest discover"""

import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sudoku import (  # noqa: E402
    InvalidPuzzleError,
    count_solutions,
    format_grid,
    is_valid_solution,
    main,
    parse,
    solve,
)

EASY = "003020600900305001001806400008102900700000008006708200002609500800203009005010300"
HARD = "4.....8.5.3..........7......2.....6.....8.4......1.......6.3.7.5..2.....1.4......"
ESCARGOT = "1....7.9..3..2...8..96..5....53..9...1..8...26....4...3......1..4......7..7...3.."
NORVIG_HARD = "85...24..72......9..4.........1.7..23.5...9...4...........8..7..17..........36.4."
# Givens do not contradict each other directly, yet no completion exists:
# the top row still needs a 9 in its last cell, but that column already
# contains a 9.
UNSOLVABLE = "12345678." + "........9" + "." * 63


class TestSolve(unittest.TestCase):
    def assert_solves(self, puzzle: str) -> list[int]:
        solution = solve(puzzle)
        self.assertIsNotNone(solution)
        assert solution is not None
        self.assertTrue(is_valid_solution(solution, parse(puzzle)))
        return solution

    def test_easy(self) -> None:
        self.assert_solves(EASY)

    def test_hard(self) -> None:
        self.assert_solves(HARD)

    def test_ai_escargot(self) -> None:
        self.assert_solves(ESCARGOT)

    def test_norvig_hard(self) -> None:
        self.assert_solves(NORVIG_HARD)

    def test_already_solved(self) -> None:
        solution = self.assert_solves(EASY)
        self.assertEqual(solve(solution), solution)

    def test_empty_grid_gets_a_valid_completion(self) -> None:
        solution = solve("." * 81)
        self.assertIsNotNone(solution)
        assert solution is not None
        self.assertTrue(is_valid_solution(solution))

    def test_unsolvable_returns_none(self) -> None:
        self.assertIsNone(solve(UNSOLVABLE))

    def test_corpus_all_solve_and_validate(self) -> None:
        corpus = Path(__file__).resolve().parent.parent / "puzzles.txt"
        puzzles = [
            line.strip()
            for line in corpus.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        self.assertGreater(len(puzzles), 100)
        for puzzle in puzzles:
            self.assert_solves(puzzle)


class TestCountSolutions(unittest.TestCase):
    def test_famous_puzzles_are_unique(self) -> None:
        for puzzle in (EASY, HARD, ESCARGOT, NORVIG_HARD):
            self.assertEqual(count_solutions(puzzle, limit=2), 1, puzzle)

    def test_unsolvable_counts_zero(self) -> None:
        self.assertEqual(count_solutions(UNSOLVABLE), 0)

    def test_underconstrained_hits_the_limit(self) -> None:
        self.assertEqual(count_solutions("." * 81, limit=2), 2)


class TestParse(unittest.TestCase):
    def test_dots_and_zeros_are_blanks(self) -> None:
        self.assertEqual(parse("." * 81), [0] * 81)
        self.assertEqual(parse("0" * 81), [0] * 81)

    def test_whitespace_is_ignored(self) -> None:
        rows = "\n".join(EASY[i : i + 9] for i in range(0, 81, 9))
        self.assertEqual(parse(rows), parse(EASY))

    def test_wrong_length(self) -> None:
        with self.assertRaises(InvalidPuzzleError):
            parse("12345")
        with self.assertRaises(InvalidPuzzleError):
            parse("." * 82)

    def test_unexpected_character(self) -> None:
        with self.assertRaises(InvalidPuzzleError):
            parse("x" + "." * 80)

    def test_contradictory_givens(self) -> None:
        with self.assertRaises(InvalidPuzzleError):
            parse("11" + "." * 79)  # same digit twice in a row
        with self.assertRaises(InvalidPuzzleError):
            parse("1........" + "1........" + "." * 63)  # twice in a column
        with self.assertRaises(InvalidPuzzleError):
            parse("1........" + ".1......." + "." * 63)  # twice in a box


class TestValidator(unittest.TestCase):
    def test_rejects_incomplete_grid(self) -> None:
        self.assertFalse(is_valid_solution(parse(EASY)))

    def test_rejects_wrong_length(self) -> None:
        self.assertFalse(is_valid_solution([1, 2, 3]))

    def test_rejects_solution_that_ignores_a_given(self) -> None:
        solution = solve(EASY)
        assert solution is not None
        givens = parse(EASY)
        # Flip a given to a different digit: the solution no longer fits.
        index = next(i for i, v in enumerate(givens) if v != 0)
        givens[index] = givens[index] % 9 + 1
        self.assertFalse(is_valid_solution(solution, givens))


class TestCli(unittest.TestCase):
    def run_cli(self, argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_solve_one_puzzle(self) -> None:
        code, out, _ = self.run_cli([EASY])
        self.assertEqual(code, 0)
        self.assertIn("4 8 3 | 9 2 1 | 6 5 7", out)

    def test_compact_and_time_flags(self) -> None:
        code, out, _ = self.run_cli(["--compact", "--time", EASY])
        self.assertEqual(code, 0)
        lines = out.strip().splitlines()
        self.assertEqual(len(lines[0]), 81)
        self.assertTrue(lines[0].isdigit())
        self.assertIn("solved in", lines[1])

    def test_unsolvable_exit_code(self) -> None:
        code, out, _ = self.run_cli([UNSOLVABLE])
        self.assertEqual(code, 1)
        self.assertIn("no solution", out)

    def test_invalid_input_exit_code(self) -> None:
        code, _, err = self.run_cli(["not-a-puzzle"])
        self.assertEqual(code, 1)
        self.assertIn("invalid puzzle", err)

    def test_format_grid_shape(self) -> None:
        solution = solve(EASY)
        assert solution is not None
        self.assertEqual(len(format_grid(solution).splitlines()), 11)


if __name__ == "__main__":
    unittest.main()
