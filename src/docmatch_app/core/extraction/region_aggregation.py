"""Ordered draft aggregation; never promote OCR candidates to verified words."""
import pymupdf as fitz


def aggregate_regions(reports):
    from .visual_field_engine import line_text
    seen = []
    verified_seen = []
    words, texts, instances = [], [], []
    for i, report in enumerate(reports):
        report['region_id'] = i + 1
        ocr = report['status'] == 'ocr_review'
        candidates = report.get('ocr_words', []) if ocr else report.get('words', [])
        unique = []
        for word in candidates:
            rect = fitz.Rect(word['rect'])
            # Same text and near-identical physical location only; never dedup across pages.
            def duplicate(old):
                if old['page'] != report['page'] or old['word'] != word['word']:
                    return False
                prior = fitz.Rect(old['rect'])
                union = prior.get_area() + rect.get_area() - (prior & rect).get_area()
                return union > 0 and (prior & rect).get_area() / union >= .85
            item = dict(word, page=report['page'], region_id=i+1)
            if report['status'] == 'read' and not any(duplicate(old) for old in verified_seen):
                verified_seen.append(item); words.append(item)
            if any(duplicate(old) for old in seen):
                continue
            seen.append(item); unique.append(item)
        complete = not ocr or report.get('coordinate_status') == 'complete'
        # Incomplete OCR geometry cannot safely reconstruct or deduplicate text.
        text = line_text(unique) if candidates and complete else report['text']
        if text: texts.append(text)
        instances.append(dict(region_id=i+1, page=report['page'], status=report['status'],
                              method=report['method'], text=text, words=unique,
                              duplicates=len(candidates)-len(unique), geometry_complete=complete))
    readable = sum(r['status'] == 'read' for r in reports)
    review = sum(bool(r['text']) and r['status'] != 'read' for r in reports)
    state = 'empty' if not reports else 'read' if readable == len(reports) else 'partial' if readable else 'review' if review else 'unavailable'
    return dict(text='\n'.join(texts), words=words, regions=reports, instances=instances,
                read=bool(reports) and readable==len(reports), aggregate_status=state,
                summary=dict(total=len(reports), read=readable, review=review, unavailable=len(reports)-readable-review))
