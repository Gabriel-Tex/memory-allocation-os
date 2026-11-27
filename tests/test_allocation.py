"""Escolha First Fit, divisão de buracos e falhas sem mutação."""

import unittest

from memory_simulator import Block, FitAlg, MemorySimulator, MemoryState
from memory_simulator.core.allocation import select_first_fit


class FirstFitTests(unittest.TestCase):
    def test_divides_hole_and_updates_id_and_cursor(self) -> None:
        simulator = MemorySimulator()
        simulator.init(32)
        result = simulator.alloc(8, FitAlg.FIRST)
        self.assertTrue(result.success)
        self.assertEqual(result.affected_block, Block(0, 8, 1))
        self.assertEqual(result.chosen_hole, Block(0, 32))
        self.assertEqual(result.examined_holes, (Block(0, 32),))
        self.assertEqual(simulator.state, MemoryState(32, (Block(0, 8, 1), Block(8, 24)), 2, 8))

    def test_exact_fit_does_not_create_zero_size_hole(self) -> None:
        simulator = MemorySimulator()
        simulator.init(8)
        self.assertTrue(simulator.alloc(8, FitAlg.FIRST).success)
        self.assertEqual(simulator.state, MemoryState(8, (Block(0, 8, 1),), 2, 8))

    def test_first_fit_examines_holes_in_address_order(self) -> None:
        blocks = (Block(0, 4), Block(4, 2, 1), Block(6, 8), Block(14, 2, 2), Block(16, 10))
        chosen, examined = select_first_fit(blocks, 7)
        self.assertEqual(chosen, Block(6, 8))
        self.assertEqual(examined, (Block(0, 4), Block(6, 8)))
        chosen, examined = select_first_fit(blocks, 11)
        self.assertIsNone(chosen)
        self.assertEqual(examined, (Block(0, 4), Block(6, 8), Block(16, 10)))

    def test_invalid_requests_and_full_memory_preserve_state(self) -> None:
        simulator = MemorySimulator()
        self.assertFalse(simulator.alloc(1, FitAlg.FIRST).success)
        self.assertIsNone(simulator.state)
        simulator.init(8)
        before = simulator.state
        for size in (0, -1, "2", 2.0, True, None):
            self.assertFalse(simulator.alloc(size, FitAlg.FIRST).success)
            self.assertIs(simulator.state, before)
        self.assertFalse(simulator.alloc(1, "next").success)
        self.assertIs(simulator.state, before)
        self.assertTrue(simulator.alloc(8, FitAlg.FIRST).success)
        before = simulator.state
        failure = simulator.alloc(1, FitAlg.FIRST)
        self.assertFalse(failure.success)
        self.assertEqual(failure.message, "Erro: sem espaço contíguo para 1 bytes (livre total: 0, maior buraco: 0)")
        self.assertIs(simulator.state, before)


class BestWorstFitTests(unittest.TestCase):
    @staticmethod
    def three_holes() -> MemorySimulator:
        """Produz buracos @0+10, @20+6 e @40+14 por transições públicas."""

        simulator = MemorySimulator()
        simulator.init(54)
        for size in (10, 10, 6, 14, 14):
            simulator.alloc(size, FitAlg.FIRST)
        for block_id in (1, 3, 5):
            simulator.free_id(block_id)
        return simulator

    def test_strategies_choose_different_holes_from_same_layout(self) -> None:
        holes = (Block(0, 10), Block(20, 6), Block(40, 14))
        for algorithm, chosen, examined in (
            (FitAlg.FIRST, holes[0], holes[:1]),
            (FitAlg.BEST, holes[1], holes),
            (FitAlg.WORST, holes[2], holes),
        ):
            with self.subTest(algorithm=algorithm):
                simulator = self.three_holes()
                result = simulator.alloc(5, algorithm)
                self.assertTrue(result.success)
                self.assertEqual(result.chosen_hole, chosen)
                self.assertEqual(result.examined_holes, examined)
                self.assertEqual(result.affected_block, Block(chosen.start, 5, 6))
                self.assertEqual(simulator.state.next_id, 7)
                self.assertEqual(simulator.state.next_fit_cursor, chosen.start + 5)

    def test_ties_use_lowest_address(self) -> None:
        for algorithm in (FitAlg.BEST, FitAlg.WORST):
            with self.subTest(algorithm=algorithm):
                simulator = MemorySimulator()
                simulator.init(32)
                for _ in range(4):
                    simulator.alloc(8, FitAlg.FIRST)
                simulator.free_id(1)
                simulator.free_id(3)
                result = simulator.alloc(5, algorithm)
                self.assertEqual(result.chosen_hole, Block(0, 8))
                self.assertEqual(result.examined_holes, (Block(0, 8), Block(16, 8)))

    def test_failure_preserves_id_cursor_and_snapshot(self) -> None:
        for algorithm in (FitAlg.BEST, FitAlg.WORST):
            with self.subTest(algorithm=algorithm):
                simulator = self.three_holes()
                before = simulator.state
                result = simulator.alloc(15, algorithm)
                self.assertFalse(result.success)
                self.assertEqual(result.message, "Erro: sem espaço contíguo para 15 bytes (livre total: 30, maior buraco: 14)")
                self.assertEqual(result.examined_holes, (Block(0, 10), Block(20, 6), Block(40, 14)))
                self.assertIs(simulator.state, before)

    def test_professor_interactive_example_uses_best_fit(self) -> None:
        simulator = MemorySimulator()
        simulator.init(64)
        simulator.alloc(10, FitAlg.FIRST)
        simulator.alloc(8, FitAlg.FIRST)
        simulator.free_id(2)
        result = simulator.alloc(6, FitAlg.BEST)
        self.assertEqual(result.affected_block, Block(10, 6, 3))
        self.assertEqual(
            simulator.state,
            MemoryState(64, (Block(0, 10, 1), Block(10, 6, 3), Block(16, 48)), 4, 16),
        )


class NextFitTests(unittest.TestCase):
    def test_official_32_byte_example_and_circular_trace(self) -> None:
        simulator = MemorySimulator()
        simulator.init(32)
        for block_id in (1, 2, 3):
            result = simulator.alloc(8, FitAlg.NEXT)
            self.assertEqual(result.affected_block, Block((block_id - 1) * 8, 8, block_id))
        self.assertEqual(simulator.state.next_fit_cursor, 24)
        simulator.free_id(1)
        self.assertEqual(simulator.state.next_fit_cursor, 24)

        fourth = simulator.alloc(4, FitAlg.NEXT)
        self.assertEqual(fourth.affected_block, Block(24, 4, 4))
        self.assertEqual(fourth.examined_holes, (Block(24, 8),))
        self.assertEqual(simulator.state.next_fit_cursor, 28)

        fifth = simulator.alloc(6, FitAlg.NEXT)
        self.assertEqual(fifth.affected_block, Block(0, 6, 5))
        self.assertEqual(fifth.examined_holes, (Block(28, 4), Block(0, 8)))
        self.assertEqual(
            simulator.state,
            MemoryState(
                32,
                (
                    Block(0, 6, 5), Block(6, 2), Block(8, 8, 2),
                    Block(16, 8, 3), Block(24, 4, 4), Block(28, 4),
                ),
                6, 6,
            ),
        )

    def test_cursor_inside_hole_examines_whole_hole_and_allocates_at_start(self) -> None:
        simulator = MemorySimulator()
        simulator.init(20)
        simulator.alloc(10, FitAlg.FIRST)
        simulator.alloc(5, FitAlg.FIRST)
        simulator.free_id(2)
        self.assertEqual(simulator.state.next_fit_cursor, 15)
        result = simulator.alloc(6, FitAlg.NEXT)
        self.assertEqual(result.chosen_hole, Block(10, 10))
        self.assertEqual(result.examined_holes, (Block(10, 10),))
        self.assertEqual(result.affected_block, Block(10, 6, 3))
        self.assertEqual(simulator.state.next_fit_cursor, 16)

    def test_cursor_at_memory_end_wraps_to_zero(self) -> None:
        simulator = MemorySimulator()
        simulator.init(16)
        simulator.alloc(16, FitAlg.FIRST)
        self.assertEqual(simulator.state.next_fit_cursor, 16)
        simulator.free_id(1)
        result = simulator.alloc(4, FitAlg.NEXT)
        self.assertEqual(result.examined_holes, (Block(0, 16),))
        self.assertEqual(result.affected_block, Block(0, 4, 2))
        self.assertEqual(simulator.state.next_fit_cursor, 4)

    def test_failure_examines_each_hole_once_and_preserves_state(self) -> None:
        simulator = MemorySimulator()
        simulator.init(24)
        for _ in range(3):
            simulator.alloc(8, FitAlg.FIRST)
        simulator.free_id(1)
        simulator.free_id(3)
        before = simulator.state
        result = simulator.alloc(9, FitAlg.NEXT)
        self.assertFalse(result.success)
        self.assertEqual(result.message, "Erro: sem espaço contíguo para 9 bytes (livre total: 16, maior buraco: 8)")
        self.assertEqual(result.examined_holes, (Block(0, 8), Block(16, 8)))
        self.assertIs(simulator.state, before)

    def test_init_resets_cursor_and_id_after_next_fit(self) -> None:
        simulator = MemorySimulator()
        simulator.init(8)
        simulator.alloc(4, FitAlg.NEXT)
        simulator.init(12)
        self.assertEqual(simulator.state, MemoryState(12, (Block(0, 12),), 1, 0))


if __name__ == "__main__":
    unittest.main()
