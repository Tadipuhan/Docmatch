"""Bounded session page cache for incremental vector preview, never export."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
import pymupdf as fitz
from .layout_cache import packed

MAX_BYTES = 32 * 1024 * 1024
MAX_ENTRIES = 12
MAX_ENTRY = 8 * 1024 * 1024

def page_key(digest, name, page, groups, marks, ops, layouts, checks, manual, settings, protection):
    if not digest:
        return None
    try:
        return hashlib.sha256(packed([1, digest, str(name), page, groups, marks, ops,
            layouts, checks, manual, settings, protection])).hexdigest()
    except (TypeError, ValueError, OverflowError):
        return None

def restore(directory, key, output):
    if not directory or not key:
        return None
    path = Path(directory) / (key + ".page")
    try:
        if path.stat().st_size > MAX_ENTRY:
            return None
        raw = path.read_bytes()
        checksum, header, pdf = raw.split(b"\\n", 2)
        if hashlib.sha256(header+b"\\n"+pdf).hexdigest().encode() != checksum:
            return None
        data = json.loads(header)
        if data["key"] != key or not isinstance(data["rows"], list):
            return None
        with fitz.open(stream=pdf, filetype="pdf") as cached:
            if len(cached) != 1:
                return None
            output.insert_pdf(cached)
        try: os.utime(path, None)
        except OSError: pass
        return data["rows"]
    except (OSError, ValueError, RuntimeError, KeyError, TypeError):
        return None

def store(directory, key, output, rows):
    if not directory or not key:
        return
    try:
        with fitz.open() as single:
            single.insert_pdf(output, from_page=len(output)-1, to_page=len(output)-1)
            pdf = single.tobytes(garbage=1, deflate=True)
        header = json.dumps({"key":key,"rows":rows}, ensure_ascii=False, allow_nan=False).encode()
        payload = header+b"\\n"+pdf
        blob = hashlib.sha256(payload).hexdigest().encode()+b"\\n"+payload
        if len(blob)>MAX_ENTRY:
            return
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        fd,tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd,"wb") as f: f.write(blob)
            os.replace(tmp,directory/(key+".page"))
        finally:
            Path(tmp).unlink(missing_ok=True)
        entries=[]
        for p in directory.glob("*.page"):
            try:
                st=p.stat(); entries.append((st.st_mtime_ns,st.st_size,p))
            except OSError: pass
        total=0
        for i,(_,size,p) in enumerate(sorted(entries,reverse=True)):
            total+=size
            if i>=MAX_ENTRIES or total>MAX_BYTES:
                try: p.unlink(missing_ok=True)
                except OSError: pass
    except (OSError, ValueError, RuntimeError, TypeError):
        pass
