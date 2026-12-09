"""Core implementation for grouping timestamped events into buckets.

The design decision here is that buckets are aligned to the Unix epoch, not to
the first event seen. That means the same timestamp always falls into the same
bucket regardless of what else was inserted before it, which makes results
reproducible and lets you merge histograms from independent sources.

All timestamps are integer seconds since the Unix epoch. This library does not
touch the wall clock; callers pass timestamps in explicitly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Iterator, List, Tuple


class InvalidBucketError(ValueError):
    """Raised when a bucket size is not a positive integer."""


@dataclass(frozen=True)
class Bucket:
    """A single fixed-size time bucket.

    Attributes:
        start: Inclusive start timestamp of the bucket, in epoch seconds.
        end: Exclusive end timestamp of the bucket (``start + size``).
        count: Number of events recorded in this bucket.
    """

    start: int
    end: int
    count: int

    @property
    def size(self) -> int:
        """Width of the bucket in seconds."""
        return self.end - self.start


@dataclass(frozen=True)
class Histogram:
    """An immutable snapshot of bucket counts.

    The ``buckets`` tuple is sorted by ``start`` and only contains buckets that
    have at least one event. Empty buckets are omitted rather than materialised,
    which keeps memory proportional to the number of distinct buckets touched.
    """

    buckets: Tuple[Bucket, ...]
    size: int

    def total(self) -> int:
        """Return the total number of events across all buckets."""
        return sum(bucket.count for bucket in self.buckets)

    def counts(self) -> List[int]:
        """Return the counts in chronological order."""
        return [bucket.count for bucket in self.buckets]

    def __len__(self) -> int:
        return len(self.buckets)

    def __iter__(self) -> Iterator[Bucket]:
        return iter(self.buckets)


class TimeBucketHistogram:
    """Accumulates events into fixed-size chronological buckets.

    Buckets are aligned to the Unix epoch: a timestamp ``t`` belongs to the
    bucket whose start is ``(t // size) * size``. This alignment is stable, so
    two histograms built from disjoint event streams can be merged and still
    agree on bucket boundaries.

    Args:
        size: Bucket width in seconds. Must be a positive integer.

    Raises:
        InvalidBucketError: If ``size`` is not a positive integer.
    """

    def __init__(self, size: int) -> None:
        if isinstance(size, bool) or not isinstance(size, int):
            raise InvalidBucketError("bucket size must be an integer")
        if size <= 0:
            raise InvalidBucketError("bucket size must be positive")
        self._size = size
        self._counts: dict[int, int] = {}

    @property
    def size(self) -> int:
        """Bucket width in seconds."""
        return self._size

    def bucket_start(self, timestamp: int) -> int:
        """Return the epoch-aligned start of the bucket containing ``timestamp``.

        Python's floor division already rounds toward negative infinity, which
        is what we want for timestamps before 1970. Using ``int(timestamp)
        // size`` would be wrong for negative values, so we rely on ``//``
        directly.
        """
        return (timestamp // self._size) * self._size

    def add(self, timestamp: int, count: int = 1) -> None:
        """Record ``count`` events at ``timestamp``.

        Args:
            timestamp: Event time in epoch seconds. May be negative.
            count: Number of events to record. Must be positive.

        Raises:
            ValueError: If ``count`` is not a positive integer.
        """
        if isinstance(count, bool) or not isinstance(count, int):
            raise ValueError("count must be an integer")
        if count <= 0:
            raise ValueError("count must be positive")
        start = self.bucket_start(timestamp)
        self._counts[start] = self._counts.get(start, 0) + count

    def add_many(self, timestamps: Iterable[int]) -> None:
        """Record one event for each timestamp in ``timestamps``."""
        for timestamp in timestamps:
            self.add(timestamp)

    def snapshot(self) -> Histogram:
        """Return an immutable, chronologically sorted view of the counts.

        The returned histogram does not share mutable state with this object,
        so later calls to :meth:`add` will not change it.
        """
        buckets = tuple(
            Bucket(start=start, end=start + self._size, count=count)
            for start, count in sorted(self._counts.items())
        )
        return Histogram(buckets=buckets, size=self._size)

    def merge(self, other: "TimeBucketHistogram") -> None:
        """Fold another histogram into this one in place.

        Args:
            other: A histogram with the same bucket size.

        Raises:
            ValueError: If the bucket sizes differ.
        """
        if other._size != self._size:
            raise ValueError(
                f"cannot merge bucket size {other._size} into {self._size}"
            )
        for start, count in other._counts.items():
            self._counts[start] = self._counts.get(start, 0) + count

    def clear(self) -> None:
        """Remove all recorded events."""
        self._counts.clear()

    def __len__(self) -> int:
        return len(self._counts)
