"""Bounded session history. Never writes the catalog."""
from copy import deepcopy
from functools import wraps

def tracked(label):
    def decorate(fn):
        @wraps(fn)
        def run(self,*args,**kwargs):
            before=self.snapshot()
            try: result=fn(self,*args,**kwargs)
            except Exception:
                self.restore_snapshot(before)
                raise
            after=self.snapshot()
            if before[0]!=after[0]: self.history.record(label,before,after)
            return result
        return run
    return decorate

class WorkspaceHistory:
    def __init__(self,limit=50):
        self.limit=limit; self.entries=[]; self.cursor=0; self.checkpoint='Awal sesi'
    def record(self,label,before,after):
        del self.entries[self.cursor:]
        self.entries.append((label,deepcopy(before),deepcopy(after)))
        self.entries=self.entries[-self.limit:]; self.cursor=len(self.entries)
    def undo(self):
        if not self.cursor: return None
        self.cursor-=1; return deepcopy(self.entries[self.cursor][1])
    def redo(self):
        if self.cursor==len(self.entries): return None
        result=deepcopy(self.entries[self.cursor][2]); self.cursor+=1; return result
    def clear(self,label):
        self.entries.clear(); self.cursor=0; self.checkpoint=label
