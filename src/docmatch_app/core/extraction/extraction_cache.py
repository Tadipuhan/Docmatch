"""Session-local bounded LRU for read-only PDF extraction; no disk persistence."""
from collections import OrderedDict
from copy import deepcopy
import sys


def estimated_size(value):
    size = sys.getsizeof(value)
    if isinstance(value, dict):
        size += sum(estimated_size(k)+estimated_size(v) for k,v in value.items())
    elif isinstance(value, (list, tuple)):
        size += sum(estimated_size(v) for v in value)
    return size


class ExtractionCache:
    def __init__(self, max_entries=64, max_bytes=8*1024*1024):
        self.max_entries=max_entries; self.max_bytes=max_bytes
        self.entries=OrderedDict(); self.bytes=0; self.hits=0; self.misses=0
        self.doc=None; self.profile=None

    def bind(self, doc, profile):
        if self.doc is not doc or self.profile != profile:
            self.clear(); self.doc=doc; self.profile=profile

    def clear(self):
        self.entries.clear(); self.bytes=0; self.hits=0; self.misses=0
        self.doc=None; self.profile=None

    def get_or_compute(self, key, compute):
        if key in self.entries:
            self.hits+=1; self.entries.move_to_end(key)
            return deepcopy(self.entries[key][0])
        self.misses+=1
        value=compute()
        if value is not None:
            size=estimated_size(key)+estimated_size(value)
            if size<=self.max_bytes and self.max_entries>0:
                while self.entries and (len(self.entries)>=self.max_entries or self.bytes+size>self.max_bytes):
                    _, (_, old)=self.entries.popitem(last=False); self.bytes-=old
                self.entries[key]=(deepcopy(value),size); self.bytes+=size
        return value

    def stats(self):
        return dict(hits=self.hits, misses=self.misses, entries=len(self.entries), estimated_bytes=self.bytes)
