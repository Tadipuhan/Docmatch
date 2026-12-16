"""Validation of a draft against one explicitly reviewed sample. No production activation."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import tempfile
from itertools import combinations
import pymupdf as fitz
from docmatch_app.templates.comparison_settings import default_rule, compare_values
from docmatch_app.templates.annotation_settings import default_settings
from docmatch_app.core.extraction.visual_field_engine import validate_pdf, test_field, page_rect


def fingerprint(template):
    payload={k:v for k,v in template.items() if k!='validation'}
    return hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()).hexdigest()


def file_hash(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def validate_sample(path, template, expected, output, *, extraction_only=False):
    """expected: independent PDF ground truth, key absent = not reviewed.
    An empty expected value is explicit absence, not an automatic pass.
    Every mapped field is exercised in the simulated dense layout.
    """
    from docmatch_app.templates.template_catalog import validate_catalog, SCHEMA_VERSION
    from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections, _segments_cross, _segment_hits_rect
    draft={k:v for k,v in template.items() if k!='validation'}
    validate_catalog({'schema_version':SCHEMA_VERSION,'drafts':[draft]})
    if not isinstance(expected,dict) or not set(expected)<= {f['name'] for f in draft['fields']} or any(not isinstance(v,str) or len(v)>20000 for v in expected.values()):
        raise ValueError('Value acuan uji tidak valid.')
    if not draft['fields']:raise ValueError('Template tidak memiliki parameter.')
    path=Path(path);output=Path(output)
    if path.resolve()==output.resolve() or (output.exists() and path.samefile(output)):raise ValueError('PDF sumber tidak boleh ditimpa.')
    source_hash=file_hash(path)
    rows=[];issues=[];groups=[];cache={};settings=draft.get('annotation_layouts',{})
    def issue(level,code,field,message,page=None):issues.append(dict(level=level,code=code,field=field,message=message,page=page))
    with fitz.open(path) as doc:
        validate_pdf(doc)
        for number,f in enumerate(draft['fields'],1):
            name=f['name'];regions=f['regions'];rule=draft.get('comparison_rules',{}).get(name,default_rule(name));ref=expected.get(name)
            result=test_field(doc,draft['profile'],regions,cache)
            text=result['text']; status='pass'
            def fail(code,msg,page=None):
                nonlocal status
                status='fail';issue('error',code,name,msg,page)
            if not regions:fail('unmapped','Belum ada region; ketidakhadiran value tidak dapat diverifikasi.')
            for reg,r in zip(regions,result['regions']):
                if r['status'] not in ('read','empty'):fail(r['status'],'Region tidak dapat dibaca: '+r['method'],r['page'])
                elif r['status']=='empty' and (rule['required'] or text.strip() or (ref is not None and ref.strip())):fail('empty_region','Region kosong; periksa halaman dan koordinat.',r['page'])
                if r['page']<len(doc):
                    p=doc[r['page']];box=page_rect(reg,p.rect.width,p.rect.height)
                    if box.width<2 or box.height<2:fail('tiny_region','Region lebih kecil dari 2 pt.',r['page'])
            if ref is None:
                if status!='fail':status='review'
                issue('review','expected_missing',name,'Isi value benar dari PDF secara independen; jangan menyalin hasil ekstraksi tanpa memeriksa.')
            else:
                cmp=compare_values(name,rule,ref,text)
                if cmp['status'] not in ('match','within_tolerance','not_compared'):fail('comparison_'+cmp['status'],cmp['message'])
                elif cmp['status']=='within_tolerance':issue('warning','tolerance',name,'Value berbeda namun dalam toleransi aturan; periksa kembali.')
                elif cmp['status']=='not_compared' and status!='fail':status='optional_empty'
            if not text.strip() and rule['required'] and status!='fail':fail('required_empty','Value wajib tidak terbaca.')
            rows.append(dict(field=name,status=status,expected=ref,actual=text,regions=[{k:v for k,v in r.items() if k!='words'} for r in result['regions']]))
            by_page={}
            for w in result['words']:
                n=w['page'];r=fitz.Rect(w['rect']) & doc[n].rect
                if not r.is_empty:by_page.setdefault(n,[]).append(r)
            for n,rects in by_page.items():
                anchor=fitz.Rect(rects[0])
                for r in rects[1:]:anchor|=r
                note=ref if ref and ref.strip() else text
                groups.append(dict(page=n,field=name,numbers=[number],key=name,anchor=anchor,protected_rects=[list(r) for r in rects],text='SIMULASI - '+note,profile=draft['profile']))
        # Shared extracted words across different fields can be intentional (e.g. cargo/invoice).
        for a,b in combinations(groups,2):
            if a['page']!=b['page'] or a['field']==b['field']:continue
            aa={tuple(round(x,2) for x in r) for r in a['protected_rects']};bb={tuple(round(x,2) for x in r) for r in b['protected_rects']}
            if aa & bb:issue('warning','shared_words',a['field'],f'Kata juga berada pada region {b["field"]}. Periksa apakah disengaja.',a['page'])
        extraction_issues=list(issues)
        placements=[];overflow=overlap=covered=crossings=markers=leader_box_hits=leader_value_hits=0
        if extraction_only:
            pass
        elif groups:
            with tempfile.TemporaryDirectory() as tmp:
                meta=Path(tmp)/'layout.json'
                write_inline_corrections(doc,groups,[],output,layout_target=meta,preview_only=True,annotation_settings=settings)
                placements=json.loads(meta.read_text(encoding='utf-8'))
            if len(placements)!=len(groups):issue('error','missing_box','','Jumlah textbox berbeda dari jumlah grup uji.')
            for p in placements:
                page=p['page'];r=fitz.Rect(p['rect']);name=p['field'];cfg=settings.get(name,default_settings(name))
                if not doc[page].rect.contains(r):overflow+=1;issue('error','overflow',name,'Textbox keluar halaman asli.',page)
                if any(r.intersects(fitz.Rect(rr)) for g in groups if g['page']==page for rr in g['protected_rects']):covered+=1;issue('error','covered_value',name,'Textbox menutupi value yang dibaca.',page)
                points=[fitz.Point(v) for v in p.get('leader_path',[])]
                if not points:
                    if p.get('link_status')=='unlinked':
                        issue('error','unlinked',name,'Tidak ada garis atau marker aman; perbaiki posisi textbox.',page)
                    else:
                        markers+=1;issue('warning' if cfg['leader']=='marker' else 'error','marker',name,'Marker digunakan sebagai pengganti garis.',page)
                if cfg['priority'] and cfg['side']=='right':
                    a=next(g['anchor'] for g in groups if g['page']==page and g['field']==name)
                    if r.x0<a.x1 or r.x0-a.x1>cfg['gap']+12 or min(a.y1,r.y1)<=max(a.y0,r.y0):issue('warning','address_fallback',name,'Posisi kanan dekat tidak tercapai.',page)
                if points and sum(abs(u-v) for u,v in zip(points,points[1:]))>150:issue('warning','long_leader',name,'Garis lebih panjang dari 150 pt.',page)
                for q in placements:
                    if q is p or q['page']!=page:continue
                    if any(_segment_hits_rect(u,v,fitz.Rect(q['rect'])) for u,v in zip(points,points[1:])):
                        leader_box_hits+=1;issue('error','leader_through_box',name,'Garis melewati textbox '+q['field']+'.',page)
                own=next(g['anchor'] for g in groups if g['page']==page and g['field']==name)
                for g in groups:
                    if g['page']!=page or g['field']==name:continue
                    other=[fitz.Rect(v) for v in g['protected_rects'] if not fitz.Rect(v).intersects(own)]
                    if any(_segment_hits_rect(u,v,rect) for u,v in zip(points,points[1:]) for rect in other):
                        leader_value_hits+=1;issue('error','leader_through_value',name,'Garis melewati value '+g['field']+'.',page)
            for a,b in combinations(placements,2):
                if a['page']!=b['page']:continue
                if fitz.Rect(a['rect']).intersects(fitz.Rect(b['rect'])):overlap+=1;issue('error','overlap',a['field'],'Textbox bertumpuk dengan '+b['field']+'.',a['page'])
                aa=[fitz.Point(v) for v in a.get('leader_path',[])];bb=[fitz.Point(v) for v in b.get('leader_path',[])]
                if any(_segments_cross(u,v,w,z) for u,v in zip(aa,aa[1:]) for w,z in zip(bb,bb[1:])):crossings+=1;issue('error','crossing',a['field'],'Garis menyilang dengan '+b['field']+'.',a['page'])
        else:issue('error','no_boxes','','Tidak ada value yang dapat diuji dalam anotasi.')
    if file_hash(path)!=source_hash:raise ValueError('PDF sumber berubah selama pengujian; ulangi.')
    counts={s:sum(r['status']==s for r in rows) for s in ('pass','fail','review','optional_empty')}
    errors=sum(i['level']=='error' for i in issues);reviews=sum(i['level']=='review' for i in issues);warnings=sum(i['level']=='warning' for i in issues)
    return dict(scope='extraction' if extraction_only else 'full',extraction_ready=not any(i['level'] in ('error','review') for i in extraction_issues),annotation_ready=bool(placements) and not any(i['level']=='error' for i in issues[len(extraction_issues):]),template_id=draft['id'],fingerprint=fingerprint(draft),sample_sha256=source_hash,sample_name=path.name,rows=rows,issues=issues,counts=counts,layout=dict(boxes=len(placements),overflow=overflow,overlap=overlap,covered=covered,crossings=crossings,markers=markers,leader_box_hits=leader_box_hits,leader_value_hits=leader_value_hits),errors=errors,reviews=reviews,warnings=warnings,ready=not errors and not reviews and bool(placements),preview=bool(placements))


def passed_record(report,template,acknowledged=False,*,reuse_pdf=None):
    fields={f['name'] for f in template['fields']}
    rows=report.get('rows',[])
    if (report.get('scope','full')!='full' or not report.get('ready') or report.get('template_id')!=template['id']
            or report.get('fingerprint')!=fingerprint(template)
            or report.get('errors')!=0 or report.get('reviews')!=0
            or not report.get('preview') or len(rows)!=len(fields)
            or {r.get('field') for r in rows}!=fields
            or any(r.get('status') not in ('pass','optional_empty') or not isinstance(r.get('expected'),str) for r in rows)
            or (report['warnings'] and not acknowledged)):
        raise ValueError('Validasi belum lulus atau peringatan belum ditinjau.')
    record=dict(fingerprint=report['fingerprint'],sample_sha256=report['sample_sha256'],warnings=report['warnings'])
    record['references']={r['field']:r['expected'] for r in rows}
    if reuse_pdf is not None:
        if file_hash(reuse_pdf)!=record['sample_sha256']:raise ValueError('PDF bukan sampel yang lulus validasi.')
        from docmatch_app.templates.template_reusability import build_signature
        record['layout']=build_signature(reuse_pdf,template)
        if file_hash(reuse_pdf)!=record['sample_sha256']:raise ValueError('PDF berubah saat menyimpan sidik layout.')
    return record


def save_blockers(report, acknowledged, busy=False):
    if busy:return ['Validasi sedang berjalan.']
    if not report:return ['Jalankan validasi terlebih dahulu.']
    reasons=[]
    if report.get('scope')=='extraction':reasons.append('Diagnostik extraction saja; jalankan validasi lengkap untuk publish.')
    if report.get('errors'):reasons.append(f"{report['errors']} error harus diperbaiki.")
    if report.get('reviews'):reasons.append(f"{report['reviews']} acuan perlu review.")
    if not report.get('preview'):reasons.append('Preview anotasi belum tersedia.')
    if not report.get('ready') and not reasons:reasons.append('Validasi belum lulus; jalankan ulang.')
    if not acknowledged:reasons.append('Centang konfirmasi setelah meninjau preview.')
    return reasons
