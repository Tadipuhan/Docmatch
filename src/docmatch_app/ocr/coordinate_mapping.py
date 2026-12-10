"""Map TSV word rectangles using actual raster origin, not requested clip origin."""
import math
import pymupdf as fitz

def map_words(candidate, *, origin, size, dpi, clip, page_no):
    scale=dpi/72
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Invalid raster scale")
    result=[]
    for item in candidate.get("word_boxes", []):
        try:
            x0,y0,x1,y1=item["pixel_rect"]
            if not (0 <= x0 < x1 <= size[0] and 0 <= y0 < y1 <= size[1]):
                continue
            r=fitz.Rect((x0+origin[0])/scale,(y0+origin[1])/scale,
                        (x1+origin[0])/scale,(y1+origin[1])/scale)
            r &= clip
            if r.is_empty: continue
            result.append(dict(word=item["word"],rect=r,page=page_no,
                               confidence=item["confidence"],source="ocr",precision="word"))
        except (KeyError,TypeError,ValueError):
            continue
    candidate["mapped_words"]=result
    candidate["coordinate_status"]="complete" if result and len(result)==candidate.get("words") else "incomplete"
    return candidate
