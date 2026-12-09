import unittest

from time_bucket_histogram_utils import (
    Bucket,
    Histogram,
    InvalidBucketError,
    TimeBucketHistogram,
)


class InvalidBucketTests(unittest.TestCase):
    def test_zero_size_rejected(self):
        with self.assertRaises(InvalidBucketError):
            TimeBucketHistogram(0)

    def test_negative_size_rejected(self):
        with self.assertRaises(InvalidBucketError):
            TimeBucketHistogram(-60)

    def test_non_integer_size_rejected(self):
        with self.assertRaises(InvalidBucketError):
            TimeBucketHistogram(60.0)  # type: ignore[arg-type]

    def test_bool_size_rejected(self):
        # bool is a subclass of int, but True is not a meaningful bucket size.
        with self.assertRaises(InvalidBucketError):
            TimeBucketHistogram(True)  # type: ignore[arg-type]


class BucketStartTests(unittest.TestCase):
    def test_aligned_to_epoch(self):
        hist = TimeBucketHistogram(60)
        self.assertEqual(hist.bucket_start(0), 0)
        self.assertEqual(hist.bucket_start(59), 0)
        self.assertEqual(hist.bucket_start(60), 60)
        self.assertEqual(hist.bucket_start(121), 120)

    def test_negative_timestamps_floor(self):
        # -1 must fall into the bucket starting at -60, not at 0.
        hist = TimeBucketHistogram(60)
        self.assertEqual(hist.bucket_start(-1), -60)
        self.assertEqual(hist.bucket_start(-60), -60)
        self.assertEqual(hist.bucket_start(-61), -120)


class AddTests(unittest.TestCase):
    def test_default_count_is_one(self):
        hist = TimeBucketHistogram(10)
        hist.add(5)
        snap = hist.snapshot()
        self.assertEqual(snap.counts(), [1])

    def test_explicit_count(self):
        hist = TimeBucketHistogram(10)
        hist.add(5, count=3)
        self.assertEqual(hist.snapshot().counts(), [3])

    def test_zero_count_rejected(self):
        hist = TimeBucketHistogram(10)
        with self.assertRaises(ValueError):
            hist.add(5, count=0)

    def test_negative_count_rejected(self):
        hist = TimeBucketHistogram(10)
        with self.assertRaises(ValueError):
            hist.add(5, count=-1)

    def test_non_integer_count_rejected(self):
        hist = TimeBucketHistogram(10)
        with self.assertRaises(ValueError):
            hist.add(5, count=2.0)  # type: ignore[arg-type]

    def test_add_many(self):
        hist = TimeBucketHistogram(10)
        hist.add_many([0, 1, 2, 10, 11])
        snap = hist.snapshot()
        self.assertEqual(snap.counts(), [3, 2])

    def test_same_bucket_accumulates(self):
        hist = TimeBucketHistogram(10)
        hist.add(0)
        hist.add(5)
        hist.add(9)
        snap = hist.snapshot()
        self.assertEqual(len(snap), 1)
        self.assertEqual(snap.counts(), [3])


class SnapshotTests(unittest.TestCase):
    def test_sorted_by_start(self):
        hist = TimeBucketHistogram(10)
        hist.add(35)
        hist.add(5)
        hist.add(25)
        snap = hist.snapshot()
        self.assertEqual([b.start for b in snap], [0, 20, 30])

    def test_bucket_end_is_start_plus_size(self):
        hist = TimeBucketHistogram(10)
        hist.add(5)
        bucket = hist.snapshot().buckets[0]
        self.assertEqual(bucket.start, 0)
        self.assertEqual(bucket.end, 10)
        self.assertEqual(bucket.size, 10)

    def test_snapshot_is_independent_of_later_adds(self):
        hist = TimeBucketHistogram(10)
        hist.add(5)
        snap = hist.snapshot()
        hist.add(5)
        self.assertEqual(snap.counts(), [1])
        self.assertEqual(hist.snapshot().counts(), [2])

    def test_empty_histogram(self):
        hist = TimeBucketHistogram(10)
        snap = hist.snapshot()
        self.assertEqual(len(snap), 0)
        self.assertEqual(snap.counts(), [])
        self.assertEqual(snap.total(), 0)

    def test_total(self):
        hist = TimeBucketHistogram(10)
        hist.add(5, count=2)
        hist.add(15, count=3)
        self.assertEqual(hist.snapshot().total(), 5)

    def test_iteration_yields_buckets(self):
        hist = TimeBucketHistogram(10)
        hist.add(5)
        hist.add(15)
        buckets = list(hist.snapshot())
        self.assertEqual(len(buckets), 2)
        self.assertIsInstance(buckets[0], Bucket)

    def test_histogram_type(self):
        hist = TimeBucketHistogram(10)
        self.assertIsInstance(hist.snapshot(), Histogram)


class MergeTests(unittest.TestCase):
    def test_merge_sums_matching_buckets(self):
        a = TimeBucketHistogram(10)
        b = TimeBucketHistogram(10)
        a.add(5)
        b.add(7, count=2)
        a.merge(b)
        self.assertEqual(a.snapshot().counts(), [3])

    def test_merge_keeps_disjoint_buckets(self):
        a = TimeBucketHistogram(10)
        b = TimeBucketHistogram(10)
        a.add(5)
        b.add(25)
        a.merge(b)
        self.assertEqual([x.start for x in a.snapshot()], [0, 20])

    def test_merge_rejects_mismatched_size(self):
        a = TimeBucketHistogram(10)
        b = TimeBucketHistogram(20)
        with self.assertRaises(ValueError):
            a.merge(b)

    def test_merge_does_not_mutate_source(self):
        a = TimeBucketHistogram(10)
        b = TimeBucketHistogram(10)
        b.add(5, count=4)
        a.merge(b)
        self.assertEqual(b.snapshot().counts(), [4])


class ClearTests(unittest.TestCase):
    def test_clear_removes_everything(self):
        hist = TimeBucketHistogram(10)
        hist.add(5)
        hist.clear()
        self.assertEqual(len(hist), 0)
        self.assertEqual(hist.snapshot().counts(), [])


class NegativeTimestampTests(unittest.TestCase):
    def test_events_before_epoch(self):
        hist = TimeBucketHistogram(60)
        hist.add(-1)
        hist.add(-30)
        hist.add(-61)
        snap = hist.snapshot()
        self.assertEqual([b.start for b in snap], [-120, -60])
        self.assertEqual(snap.counts(), [1, 2])


if __name__ == "__main__":
    unittest.main()
