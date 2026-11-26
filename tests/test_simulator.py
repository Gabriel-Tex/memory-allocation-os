"""Contratos observáveis das transições do núcleo."""

import unittest

from memory_simulator import Block, FitAlg, MemorySimulator, MemoryState, Statistics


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


class ReleaseTests(unittest.TestCase):
    def test_official_three_blocks_return_to_one_hole(self) -> None:
        simulator = MemorySimulator()
        simulator.init(24)
        for _ in range(3):
            self.assertTrue(simulator.alloc(8, FitAlg.FIRST).success)
        self.assertEqual(simulator.state.next_id, 4)
        self.assertEqual(simulator.state.next_fit_cursor, 24)
        self.assertTrue(simulator.free_id(1).success)
        self.assertTrue(simulator.free_id(3).success)
        result = simulator.free_id(2)
        self.assertTrue(result.success)
        self.assertEqual(result.affected_block, Block(8, 8, 2))
        self.assertEqual(result.merged_holes, (Block(0, 8), Block(16, 8)))
        self.assertEqual(result.final_hole, Block(0, 24))
        self.assertEqual(simulator.state, MemoryState(24, (Block(0, 24),), 4, 24))

    def test_merge_right_then_left_and_preserve_ids(self) -> None:
        simulator = MemorySimulator()
        simulator.init(32)
        for _ in range(3):
            simulator.alloc(8, FitAlg.FIRST)
        right = simulator.free_id(3)
        self.assertEqual(right.merged_holes, (Block(24, 8),))
        self.assertEqual(right.final_hole, Block(16, 16))
        left = simulator.free_id(2)
        self.assertEqual(left.merged_holes, (Block(16, 16),))
        self.assertEqual(left.final_hole, Block(8, 24))
        self.assertEqual(simulator.state.next_id, 4)
        self.assertEqual(simulator.state.next_fit_cursor, 24)
        allocated = simulator.alloc(4, FitAlg.FIRST)
        self.assertEqual(allocated.affected_block, Block(8, 4, 4))
        self.assertEqual(simulator.state.next_id, 5)

    def test_invalid_or_repeated_id_preserves_snapshot(self) -> None:
        simulator = MemorySimulator()
        self.assertFalse(simulator.free_id(1).success)
        self.assertIsNone(simulator.state)
        simulator.init(16)
        simulator.alloc(8, FitAlg.FIRST)
        before = simulator.state
        for block_id in (0, -1, "1", 1.0, True, None, 2):
            self.assertFalse(simulator.free_id(block_id).success)
            self.assertIs(simulator.state, before)
        self.assertTrue(simulator.free_id(1).success)
        before = simulator.state
        self.assertFalse(simulator.free_id(1).success)
        self.assertIs(simulator.state, before)

    def test_fragmented_free_total_does_not_satisfy_large_request(self) -> None:
        simulator = MemorySimulator()
        simulator.init(24)
        for _ in range(3):
            simulator.alloc(8, FitAlg.FIRST)
        simulator.free_id(1)
        simulator.free_id(3)
        before = simulator.state
        failure = simulator.alloc(12, FitAlg.FIRST)
        self.assertFalse(failure.success)
        self.assertEqual(failure.message, "Erro: sem espaço contíguo para 12 bytes (livre total: 16, maior buraco: 8)")
        self.assertEqual(failure.examined_holes, (Block(0, 8), Block(16, 8)))
        self.assertIs(simulator.state, before)

    def test_free_addr_has_same_transition_and_report_as_free_id(self) -> None:
        by_address = MemorySimulator()
        by_id = MemorySimulator()
        for simulator in (by_address, by_id):
            simulator.init(32)
            for _ in range(3):
                simulator.alloc(8, FitAlg.FIRST)
            simulator.free_id(1)
            simulator.free_id(3)
        result = by_address.free_addr(8)
        self.assertEqual(result, by_id.free_id(2))
        self.assertEqual(result.affected_block, Block(8, 8, 2))
        self.assertEqual(result.merged_holes, (Block(0, 8), Block(16, 16)))
        self.assertEqual(result.final_hole, Block(0, 32))
        self.assertEqual(by_address.state, by_id.state)
        self.assertEqual(by_address.state.next_id, 4)
        self.assertEqual(by_address.state.next_fit_cursor, 24)

    def test_free_addr_rejects_internal_free_or_out_of_range_address(self) -> None:
        simulator = MemorySimulator()
        self.assertFalse(simulator.free_addr(0).success)
        self.assertIsNone(simulator.state)
        simulator.init(16)
        simulator.alloc(8, FitAlg.FIRST)
        before = simulator.state
        for address in (-1, 1, 7, 8, 15, 16, 17, "0", 0.0, True, None):
            self.assertFalse(simulator.free_addr(address).success)
            self.assertIs(simulator.state, before)
        self.assertTrue(simulator.free_addr(0).success)
        before = simulator.state
        self.assertFalse(simulator.free_addr(0).success)
        self.assertIs(simulator.state, before)


class StatisticsTests(unittest.TestCase):
    def test_requires_init_without_changing_absent_state(self) -> None:
        simulator = MemorySimulator()
        with self.assertRaisesRegex(ValueError, "inicialize a memória"):
            simulator.stats()
        self.assertIsNone(simulator.state)

    def test_empty_and_full_memory(self) -> None:
        simulator = MemorySimulator()
        simulator.init(16)
        before = simulator.state
        self.assertEqual(simulator.stats(), Statistics(16, 0, 16, 1, 16, 0.0))
        self.assertIs(simulator.state, before)
        simulator.alloc(16, FitAlg.FIRST)
        before = simulator.state
        self.assertEqual(simulator.stats(), Statistics(16, 16, 0, 0, 0, 100.0))
        self.assertIs(simulator.state, before)

    def test_professor_64_byte_example(self) -> None:
        simulator = MemorySimulator()
        simulator.init(64)
        simulator.alloc(10, FitAlg.FIRST)
        simulator.alloc(8, FitAlg.FIRST)
        simulator.free_id(2)
        simulator.alloc(6, FitAlg.BEST)
        before = simulator.state
        stats = simulator.stats()
        self.assertEqual(stats, Statistics(64, 16, 48, 1, 48, 25.0))
        self.assertEqual(stats.occupied + stats.free, stats.total_size)
        self.assertIs(simulator.state, before)

    def test_professor_next_fit_final_state_and_fragmentation(self) -> None:
        simulator = MemorySimulator()
        simulator.init(32)
        for _ in range(3):
            simulator.alloc(8, FitAlg.NEXT)
        simulator.free_id(1)
        simulator.alloc(4, FitAlg.NEXT)
        simulator.alloc(6, FitAlg.NEXT)
        before = simulator.state
        stats = simulator.stats()
        self.assertEqual(stats, Statistics(32, 26, 6, 2, 4, 81.25))
        self.assertEqual(stats.occupied + stats.free, stats.total_size)
        self.assertIs(simulator.state, before)
        with self.assertRaises(AttributeError):
            stats.occupied = 0


if __name__ == "__main__":
    unittest.main()
