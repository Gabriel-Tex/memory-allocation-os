"""Contratos observáveis das transições do núcleo."""

import unittest

from memory_simulator import Block, FitAlg, MemorySimulator, MemoryState


class InitializationTests(unittest.TestCase):
    def test_initial_state_and_reinitialization(self) -> None:
        simulator = MemorySimulator()
        self.assertIsNone(simulator.state)
        self.assertTrue(simulator.init(64).success)
        self.assertEqual(simulator.state, MemoryState(64, (Block(0, 64),), 1, 0))
        self.assertTrue(simulator.alloc(8, FitAlg.FIRST).success)
        self.assertTrue(simulator.init(24).success)
        self.assertEqual(simulator.state, MemoryState(24, (Block(0, 24),), 1, 0))

    def test_invalid_init_preserves_existing_or_absent_state(self) -> None:
        simulator = MemorySimulator()
        for value in (0, -1, "64", 3.0, True, None):
            self.assertFalse(simulator.init(value).success)
            self.assertIsNone(simulator.state)
        simulator.init(64)
        before = simulator.state
        for value in (0, -1, "64", 3.0, True, None):
            self.assertFalse(simulator.init(value).success)
            self.assertIs(simulator.state, before)

    def test_snapshot_is_immutable_and_validated(self) -> None:
        simulator = MemorySimulator()
        simulator.init(8)
        with self.assertRaises(AttributeError):
            simulator.state.next_id = 7
        with self.assertRaises(ValueError):
            MemoryState(8, (Block(0, 4), Block(4, 4)), 1, 0)


if __name__ == "__main__":
    unittest.main()
