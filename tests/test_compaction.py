"""Cenários do enunciado e bordas das três modalidades de compactação."""

import unittest

from memory_simulator import Block, BlockMovement, DefragOption, FitAlg, MemorySimulator, MemoryState


def fragmented_example() -> MemorySimulator:
    """Prepara os blocos id=1 @0 +10B e id=3 @18 +6B do professor."""

    simulator = MemorySimulator()
    simulator.init(64)
    for size in (10, 8, 6):
        simulator.alloc(size, FitAlg.FIRST)
    simulator.free_id(2)
    return simulator


class EndCompactionTests(unittest.TestCase):
    def test_official_end_example_and_current_address(self) -> None:
        simulator = fragmented_example()
        result = simulator.defrag(DefragOption.END)
        self.assertTrue(result.success)
        self.assertEqual(result.movements, (BlockMovement(Block(18, 6, 3), Block(10, 6, 3)),))
        self.assertEqual((result.moved_blocks, result.moved_bytes, result.cut), (1, 6, 2))
        self.assertEqual(simulator.state, MemoryState(
            64, (Block(0, 10, 1), Block(10, 6, 3), Block(16, 48)), 4, 0
        ))
        self.assertFalse(simulator.free_addr(18).success)
        self.assertTrue(simulator.free_addr(10).success)

    def test_empty_full_and_already_compact_reset_cursor_without_zero_block(self) -> None:
        for sizes, expected in (
            ((), (Block(0, 16),)),
            ((16,), (Block(0, 16, 1),)),
            ((6, 4), (Block(0, 6, 1), Block(6, 4, 2), Block(10, 6))),
        ):
            with self.subTest(sizes=sizes):
                simulator = MemorySimulator()
                simulator.init(16)
                for size in sizes:
                    simulator.alloc(size, FitAlg.FIRST)
                before_id = simulator.state.next_id
                result = simulator.defrag(DefragOption.END)
                self.assertEqual(result.movements, ())
                self.assertEqual((result.moved_blocks, result.moved_bytes), (0, 0))
                self.assertEqual(simulator.state, MemoryState(16, expected, before_id, 0))

    def test_invalid_option_and_uninitialized_state_do_not_mutate(self) -> None:
        simulator = MemorySimulator()
        self.assertFalse(simulator.defrag(DefragOption.END).success)
        self.assertIsNone(simulator.state)
        simulator.init(8)
        before = simulator.state
        self.assertFalse(simulator.defrag("end").success)
        self.assertIs(simulator.state, before)


class InitCompactionTests(unittest.TestCase):
    def test_official_init_example(self) -> None:
        simulator = fragmented_example()
        result = simulator.defrag(DefragOption.INIT)
        self.assertEqual(result.movements, (
            BlockMovement(Block(0, 10, 1), Block(48, 10, 1)),
            BlockMovement(Block(18, 6, 3), Block(58, 6, 3)),
        ))
        self.assertEqual((result.moved_blocks, result.moved_bytes, result.cut), (2, 16, 0))
        self.assertEqual(simulator.state, MemoryState(
            64, (Block(0, 48), Block(48, 10, 1), Block(58, 6, 3)), 4, 0
        ))

    def test_empty_full_and_already_at_end(self) -> None:
        for sizes, expected in (
            ((), (Block(0, 16),)),
            ((16,), (Block(0, 16, 1),)),
        ):
            with self.subTest(sizes=sizes):
                simulator = MemorySimulator()
                simulator.init(16)
                for size in sizes:
                    simulator.alloc(size, FitAlg.FIRST)
                next_id = simulator.state.next_id
                result = simulator.defrag(DefragOption.INIT)
                self.assertEqual((result.moved_blocks, result.moved_bytes), (0, 0))
                self.assertEqual(simulator.state, MemoryState(16, expected, next_id, 0))

        simulator = MemorySimulator()
        simulator.init(16)
        simulator.alloc(6, FitAlg.FIRST)
        simulator.defrag(DefragOption.INIT)
        before = simulator.state
        result = simulator.defrag(DefragOption.INIT)
        self.assertEqual(result.movements, ())
        self.assertEqual(simulator.state, before)


if __name__ == "__main__":
    unittest.main()
