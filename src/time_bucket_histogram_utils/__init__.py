"""Time bucket histogram utilities.

Groups timestamped events into fixed-size chronological buckets and reports
counts per bucket. See :mod:`time_bucket_histogram_utils.core` for the
implementation.
"""

from .core import (
    Bucket,
    Histogram,
    InvalidBucketError,
    TimeBucketHistogram,
)

__all__ = [
    "Bucket",
    "Histogram",
    "InvalidBucketError",
    "TimeBucketHistogram",
]
