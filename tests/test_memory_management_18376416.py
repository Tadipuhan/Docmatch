from docmatch_app.utils.preview_cache import PreviewCache

class Image:
    def __init__(self, size): self.size = size
    def sizeInBytes(self): return self.size

def test_viewer_budget_and_lru():
    for budget, count in [(16,2),(24,3)]:
        c=PreviewCache(max_bytes=budget,max_entries=count)
        for i in range(20):
            c.put(i,Image(7))
            assert c.bytes_used <= budget
            assert len(c._items) <= count
        assert c.get(19) is not None
        c.clear()
        assert c.bytes_used == 0 and not c._items

def test_oversize_and_replacement():
    c=PreviewCache(max_bytes=16,max_entries=2)
    c.put("a",Image(8))
    c.put("a",Image(17))
    assert c.get("a") is None and c.bytes_used == 0
    c.put("b",Image(8))
    c.put("b",Image(4))
    assert c.bytes_used == 4
