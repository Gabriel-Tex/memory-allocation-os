"""Escolha First Fit, divisão de buracos e falhas sem mutação."""

import unittest

from memory_simulator import Block, FitAlg, MemorySimulator, MemoryState
from memory_simulator.allocation import select_first_fit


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
        self.assertFalse(simulator.alloc(1, FitAlg.BEST).success)
        self.assertIs(simulator.state, before)
        self.assertTrue(simulator.alloc(8, FitAlg.FIRST).success)
        before = simulator.state
        failure = simulator.alloc(1, FitAlg.FIRST)
        self.assertFalse(failure.success)
        self.assertEqual(failure.message, "Erro: sem espaço contíguo para 1 bytes (livre total: 0, maior buraco: 0)")
        self.assertIs(simulator.state, before)


if __name__ == "__main__":
    unittest.main()
