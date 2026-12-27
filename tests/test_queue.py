import unittest
from abogida.structures.queue import Queue
class TestQueue(unittest.TestCase):
    def test_fifo_order_and_empty_error(self):
        q = Queue()
        for v in [1, 2, 3]:
            q.enqueue(v)
        self.assertEqual([q.dequeue(), q.dequeue()], [1, 2])
        q.enqueue(4)
        self.assertEqual([q.dequeue(), q.dequeue()], [3, 4])
        self.assertTrue(q.is_empty())
        with self.assertRaises(IndexError):
            q.dequeue()

if __name__ == "__main__":
    unittest.main()

