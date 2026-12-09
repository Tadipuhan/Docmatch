"""Session-scoped, bounded layout cache shared by preview worker processes."""
import hashlib
import json
import os
import tempfile
from pathlib import Path
import pymupdf as fitz

SCHEMA = 1
MAX_ENTRIES = 32
MAX_BYTES = 8 * 1024 * 1024
MAX_ENTRY = 512 * 1024

def encode(value):
    if isinstance(value, (fitz.Rect, fitz.Point, fitz.Quad)):
        return {"$geometry": type(value).__name__, "value": [encode(v) for v in value]}
    if isinstance(value, tuple):
        return {"$tuple": [encode(v) for v in value]}
    if isinstance(value, list):
        return [encode(v) for v in value]
    if isinstance(value, dict):
        return {"$dict": [[encode(k), encode(v)] for k,v in value.items()]}
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(type(value).__name__)

def decode(value):
    if isinstance(value, list):
        return [decode(v) for v in value]
    if isinstance(value, dict):
        if "$geometry" in value:
            return {"Rect":fitz.Rect,"Point":fitz.Point,"Quad":fitz.Quad}[value["$geometry"]]([decode(v) for v in value["value"]])
        if "$tuple" in value:
            return tuple(decode(v) for v in value["$tuple"])
        if "$dict" in value:
            return {decode(k):decode(v) for k,v in value["$dict"]}
        raise ValueError("Invalid cache value")
    return value

def packed(value):
    return json.dumps(encode(value), ensure_ascii=False, allow_nan=False, separators=(",",":")).encode("utf-8")

def cached_layout(directory, digest, page, groups, settings, protection, compute, callout, cancel_check=None):
    if cancel_check and cancel_check():
        raise InterruptedError("Pembuatan anotasi dibatalkan.")
    if not directory or not digest or not groups:
        return compute()
    try:
        key = hashlib.sha256(packed([SCHEMA,digest,page.number,list(page.rect),page.rotation,groups,settings,protection])).hexdigest()
        directory = Path(directory)
        path = directory / (key + ".json")
        if path.stat().st_size <= MAX_ENTRY:
            data = json.loads(path.read_bytes())
            payload = data["payload"]
            if data["key"] != key or data["checksum"] != hashlib.sha256(json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()).hexdigest():
                raise ValueError("Invalid cache checksum")
            rows,height = decode(payload)
            result = [callout(**row) for row in rows],height
            try: os.utime(path,None)
            except OSError: pass
            if cancel_check and cancel_check():
                raise InterruptedError("Pembuatan anotasi dibatalkan.")
            return result
    except InterruptedError:
        raise
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, IndexError):
        pass
    result = compute()
    if cancel_check and cancel_check():
        raise InterruptedError("Pembuatan anotasi dibatalkan.")
    try:
        payload = encode([[vars(p) for p in result[0]],result[1]])
        raw = json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()
        blob = json.dumps({"key":key,"checksum":hashlib.sha256(raw).hexdigest(),"payload":payload},ensure_ascii=False,separators=(",",":")).encode()
        if len(blob) > MAX_ENTRY:
            return result
        directory.mkdir(parents=True,exist_ok=True)
        fd,tmp = tempfile.mkstemp(dir=directory,suffix=".tmp")
        try:
            with os.fdopen(fd,"wb") as f: f.write(blob)
            os.replace(tmp,path)
        finally:
            Path(tmp).unlink(missing_ok=True)
        entries=[]
        for p in directory.glob("*.json"):
            try:
                st=p.stat(); entries.append((st.st_mtime_ns,st.st_size,p))
            except OSError: pass
        entries.sort(reverse=True)
        total=0
        for index,(_,size,p) in enumerate(entries):
            total+=size
            if index>=MAX_ENTRIES or total>MAX_BYTES:
                try: p.unlink(missing_ok=True)
                except OSError: pass
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, UnboundLocalError):
        pass
    return result
