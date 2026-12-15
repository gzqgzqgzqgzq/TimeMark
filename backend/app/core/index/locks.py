# app/core/index/locks.py
import threading

# English: Process-level lock for content index read/write/rebuild.
CONTENT_INDEX_LOCK = threading.RLock()
IMAGE_INDEX_LOCK = threading.RLock()  # English: protects image index + AssetVectorRow mapping.