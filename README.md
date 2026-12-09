# time_bucket_histogram_utils

Groups timestamped events into fixed-size chronological buckets and reports the count per bucket.

## Usage

```python
from time_bucket_histogram_utils import TimeBucketHistogram

hist = TimeBucketHistogram(size=60)  # one-minute buckets
hist.add(0)
hist.add(59)
hist.add(60)
hist.add(120, count=3)

snapshot = hist.snapshot()
print(snapshot.counts())   # [2, 1, 3]
print(snapshot.total())    # 6
for bucket in snapshot:
    print(bucket.start, bucket.end, bucket.count)
```

## Why this exists

Counting events per time window is the sort of thing that gets hand-rolled with a
dictionary and a `//` expression, and then quietly disagrees with the next
hand-rolled copy because one of them anchored buckets to the first event seen and
the other anchored them to the epoch. This library picks the epoch anchor and
sticks to it: a timestamp always lands in the bucket starting at
`(timestamp // size) * size`. That makes the result reproducible and lets two
histograms built from independent streams be merged without re-bucketing either
one.

The trade-off is that you cannot choose an arbitrary origin. If your reporting
period starts at, say, 09:17, you either accept epoch-aligned buckets or offset
your timestamps before inserting them. The alignment rule is stated here so it is
not a surprise later.

## Behaviour worth knowing

- Timestamps are integer seconds since the Unix epoch. Negative timestamps are
  supported and floor toward negative infinity, so `-1` with a size of `60` lands
  in the bucket starting at `-60`, not at `0`.
- `snapshot()` returns an immutable `Histogram` whose `buckets` tuple is sorted
  by `start` and omits empty buckets. It does not share mutable state with the
  histogram, so later `add` calls do not change a snapshot you already hold.
- `merge()` folds another histogram in place and refuses mismatched bucket sizes.
- `add()` rejects non-positive counts; `TimeBucketHistogram` rejects non-positive,
  non-integer, and boolean bucket sizes.

## API

- `TimeBucketHistogram(size)` — accumulator. Methods: `add(timestamp, count=1)`,
  `add_many(timestamps)`, `snapshot()`, `merge(other)`, `clear()`, `bucket_start(timestamp)`,
  and the `size` property.
- `Histogram` — immutable snapshot with `buckets`, `size`, `total()`, `counts()`, and
  iteration over `Bucket` objects.
- `Bucket` — frozen dataclass with `start`, `end`, `count`, and the `size` property.
- `InvalidBucketError` — raised for invalid bucket sizes.
