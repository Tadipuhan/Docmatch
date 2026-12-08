from docmatch_app.utils.preview_cache import PreviewCache

class Image:
    def __init__(self, size): self.size = size
    def sizeInBytes(self): return self.size

def test_preview_cache_lru_and_byte_budget():
    c = PreviewCache(10, 3)
    a = Image(4)
    c.put((0, 1.0), a)
    c.put((1, 1.0), Image(4))
    assert c.get((0, 1.0)) is a
    c.put((2, 1.0), Image(4))
    assert c.get((1, 1.0)) is None
    assert c.bytes_used == 8
    assert c.get((0, 1.0001)) is None

def test_preview_cache_clear_and_oversize():
    c = PreviewCache(10, 2)
    c.put(0, Image(11))
    assert c.get(0) is None
    c.put(0, Image(4))
    c.put(0, Image(6))
    assert c.bytes_used == 6
    c.clear()
    assert c.bytes_used == 0 and c.get(0) is None
