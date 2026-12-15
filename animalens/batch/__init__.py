"""Batch queue handling: per-item settings, relative paths and ZIP output."""

from .dedupe import find_duplicates, hash_file
from .queue import QueueItem, build_output_path, maybe_add

__all__ = ["QueueItem", "build_output_path", "find_duplicates", "hash_file", "maybe_add"]
