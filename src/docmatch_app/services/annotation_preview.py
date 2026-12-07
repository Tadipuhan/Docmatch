"""Actual vector PDF preview with explicitly simulated correction notes."""
from __future__ import annotations
from docmatch_app.utils.performance import measure as _perf_measure
import json
from pathlib import Path
import pymupdf as fitz
from docmatch_app.templates.annotation_settings import validate_layouts, ADDRESS_FIELDS

def render_preview(path, template, settings, field, all_fields, note, output):
    from docmatch_app.core.comparison.waybill_rules import extract
    from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections
    names=[f['name'] for f in template['fields']]
    validate_layouts(settings,names)
    if field not in names:raise ValueError('Parameter tidak terdaftar.')
    chosen=names if all_fields else [field]
    with fitz.open(path) as source:
        if source.needs_pass or not 1<=len(source)<=10:raise ValueError('Pilih PDF tanpa password, 1–10 halaman.')
        if any(p.rotation or p.rect.width<150 or p.rect.height<150 or p.rect.width>2000 or p.rect.height>2000 for p in source):raise ValueError('Preview memerlukan halaman tanpa rotasi, berukuran 150–2000 pt.')
        records=extract(path,chosen=chosen,profile=template['profile'])
        groups=[];skipped=[]
        for field_name in chosen:
            rec=records.get(field_name,{})
            if not rec.get('valid') or not rec.get('words'):
                skipped.append(field_name);continue
            by_page={}
            for word in rec['words']:
                n=int(word.get('page',0))
                if not 0<=n<len(source):continue
                r=fitz.Rect(word['rect']) & source[n].rect
                if not r.is_empty and not r.is_infinite:by_page.setdefault(n,[]).append(r)
            if not by_page:skipped.append(field_name);continue
            number=chosen.index(field_name)+1
            for n,rects in by_page.items():
                primary=rects
                if field_name in ADDRESS_FIELDS:
                    zones=next(f['regions'] for f in template['fields'] if f['name']==field_name)
                    region=next((z for z in zones if z[0]==n),None)
                    if region:
                        _,x0,y0,x1,y1=region;w,h=source[n].rect.width,source[n].rect.height
                        zone=fitz.Rect(x0*w,y0*h,x1*w,y1*h)
                        primary=[r for r in rects if zone.contains((r.tl+r.br)*.5)] or rects
                anchor=fitz.Rect(primary[0])
                for r in primary[1:]:anchor|=r
                # Notes are not actual findings: use source value or explicit test note.
                text='SIMULASI - '+(note.strip() if field_name==field and note.strip() else str(rec.get('text',''))[:1500])
                groups.append(dict(page=n,field=field_name,numbers=[number],text=text,anchor=anchor,protected_rects=[list(r) for r in rects],profile=template['profile'],key=field_name))
        if not groups:raise ValueError('Tidak ada value yang berhasil dibaca pada parameter terpilih. Periksa profil atau PDF contoh.')
        output=Path(output);meta=output.with_suffix('.json')
        write_inline_corrections(source,groups,[],output,layout_target=meta,preview_only=True,annotation_settings=settings)
        placements=json.loads(meta.read_text(encoding='utf-8'))
        overflow=sum(p['rect'][3]>source[p['page']].rect.height+.1 for p in placements)
        return dict(boxes=len(placements),overflow=overflow,skipped=skipped,placements=placements)

# Optional diagnostic instrumentation; original function bodies remain unchanged.
render_preview = _perf_measure("services.annotation_preview.render_preview")(render_preview)

