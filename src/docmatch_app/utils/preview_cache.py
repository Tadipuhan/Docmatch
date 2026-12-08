"""Byte-bounded LRU for GUI-owned raster images; no PDF objects retained."""
from collections import OrderedDict

class PreviewCache:
    def __init__(self, max_bytes=32*1024*1024, max_entries=3):
        self.max_bytes = max_bytes
        self.max_entries = max_entries
        self._items = OrderedDict()
        self.bytes_used = 0

    def clear(self):
        self._items.clear()
        self.bytes_used = 0

    def get(self, key):
        entry = self._items.get(key)
        if entry is None:
            return None
        self._items.move_to_end(key)
        return entry[0]

    def put(self, key, image):
        size = int(image.sizeInBytes())
        old = self._items.pop(key, None)
        if old is not None:
            self.bytes_used -= old[1]
        if size > self.max_bytes or size <= 0:
            return
        while self._items and (self.bytes_used + size > self.max_bytes or len(self._items) >= self.max_entries):
            _, (_, removed) = self._items.popitem(last=False)
            self.bytes_used -= removed
        self._items[key] = (image, size)
        self.bytes_used += size
