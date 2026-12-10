"""Actual vector PDF preview with explicitly simulated correction notes."""
from __future__ import annotations
from docmatch_app.utils.performance import measure as _perf_measure
import json
from pathlib import Path
import pymupdf as fitz
from docmatch_app.templates.annotation_settings import validate_layouts, ADDRESS_FIELDS

def render_preview(path, template, settings, field, all_fields, note, output, *, use_regions=False, simulation_mode="normal", annotation_mode="single"):
    from docmatch_app.core.comparison.waybill_rules import extract
    from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections
    from docmatch_app.carriers.custom.custom_shipping import is_custom
    from docmatch_app.core.extraction.visual_field_engine import test_field
    from docmatch_app.annotations.multi_annotation import MODES, plan_instances
    if annotation_mode not in MODES: raise ValueError('Mode anotasi tidak dikenal.')
    if annotation_mode != 'single':
        if simulation_mode != 'normal' or note.strip():
            raise ValueError('Multi-anotasi saat ini hanya mendukung layout biasa tanpa value acuan gabungan.')
        use_regions = True
        settings = {k:{a:b for a,b in v.items() if a != 'manual_offset'} for k,v in settings.items()}
    modes={"normal","partial","full","missing","extra","matched","custom"}
    if simulation_mode not in modes:raise ValueError("Mode simulasi tidak dikenal.")
    if simulation_mode!="normal" and simulation_mode!="matched" and not note.strip() and simulation_mode in {"partial","full","custom"}:
        raise ValueError("Masukkan value acuan simulasi.")
    use_regions = use_regions or is_custom(template['profile'])
    names=[f['name'] for f in template['fields']]
    validate_layouts(settings,names)
    if field not in names:raise ValueError('Parameter tidak terdaftar.')
    chosen=names if all_fields else [field]
    with fitz.open(path) as source:
        if source.needs_pass or not 1<=len(source)<=10:raise ValueError('Pilih PDF tanpa password, 1–10 halaman.')
        if any(p.rotation or p.rect.width<150 or p.rect.height<150 or p.rect.width>2000 or p.rect.height>2000 for p in source):raise ValueError('Preview memerlukan halaman tanpa rotasi, berukuran 150–2000 pt.')
        if Path(path).resolve()==Path(output).resolve():
            raise ValueError('PDF sumber tidak boleh ditimpa.')
        diagnostics={}; detection={}
        if use_regions:
            records={};cache={}
            for spec in template['fields']:
                name=spec['name']
                if name not in chosen:continue
                result=test_field(source,template['profile'],spec['regions'],cache)
                records[name]=dict(text=result['text'],words=result['words'],valid=result['read'] and bool(result['words']))
                detection[name]=[r.get('detection') for r in result['regions']]
                diagnostics[name]=[r['status'] for r in result['regions']] or ['unmapped']
        else:
            records=extract(path,chosen=chosen,profile=template['profile'])
        groups=[];skipped=[];marks=[];checks=[];simulated=False
        planned=[]
        for field_name in chosen:
            parts=plan_instances(records.get(field_name,{}), annotation_mode, split_cargo=field_name in {"Cargo Description", "Main - Cargo Description"})
            if not parts: skipped.append(field_name)
            planned.extend((field_name, part) for part in parts)
        identities={}
        for sequence,(field_name,rec) in enumerate(planned,1):
            if not rec.get('valid') or not rec.get('words'):
                skipped.append(field_name);continue
            by_page={}
            for word in rec['words']:
                n=int(word.get('page',0))
                if not 0<=n<len(source):continue
                r=fitz.Rect(word['rect']) & source[n].rect
                if not r.is_empty and not r.is_infinite:by_page.setdefault(n,[]).append(r)
            if not by_page:skipped.append(field_name);continue
            number=chosen.index(field_name)+1 if annotation_mode=="single" else sequence
            for n,rects in by_page.items():
                primary=rects
                if field_name in ADDRESS_FIELDS and annotation_mode=="single":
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
                mode=simulation_mode if field_name==field else "normal"
                old=str(rec.get("text","")).strip()
                new=note.strip()
                pairs=[]
                if mode!="normal":
                    simulated=True
                    if mode=="matched":
                        checks.extend(dict(page=n,rect=list(r),field=field_name,id=number,kind="Sama") for r in rects)
                        continue
                    if mode=="missing":
                        # Hypothetical missing value: retain actual source and use its location as anchor.
                        text="SIMULASI HILANG - "+(new or old)
                    else:
                        if mode=="extra":new=""
                        if mode in {"partial","full","custom"} and old.casefold()==new.casefold():
                            raise ValueError("Value acuan harus berbeda dari value terbaca.")
                        kind="Berlebih" if mode=="extra" else "Perubahan"
                        from docmatch_app.annotations.selective_strikes import changed_tokens
                        tokens,changed=changed_tokens(old,new)
                        if mode=="partial" and (not changed or all(changed.get(i)==list(range(len(t))) for i,t in enumerate(tokens))):
                            raise ValueError("Mode sebagian memerlukan bagian salah dan bagian yang tetap benar.")
                        if mode=="full" and not all(changed.get(i)==list(range(len(t))) for i,t in enumerate(tokens)):
                            raise ValueError("Mode seluruh value memerlukan acuan yang berbeda seluruhnya.")
                        pairs=[dict(id=number,kind=kind,old=old,new=new,field=field_name)]
                        marks.extend(dict(page=n,rect=list(r),id=number,kind=kind,field=field_name) for r in rects)
                        text="SIMULASI - "+(new if mode!="extra" else "Hapus value tambahan")
                key=field_name if annotation_mode=='single' else f"{field_name}:p{n}:r{','.join(map(str,rec['child_ids']))}:b{rec.get('block_id',0)}"
                identities[key]=dict(parent_id=chosen.index(field_name)+1,child_ids=rec['child_ids'],annotation_mode=annotation_mode,block_id=rec.get("block_id"))
                position_key=f"{annotation_mode}|{key}" if annotation_mode!="single" else None
                identities[key]["position_key"]=position_key
                groups.append(dict(_instance_position_key=position_key,strike_pairs=pairs,page=n,field=field_name,numbers=[number],text=text,anchor=anchor,protected_rects=[list(r) for r in rects],profile=template['profile'],key=key))
        if simulation_mode!="normal" and not simulated:raise ValueError("Parameter terpilih tidak memiliki value terbaca untuk simulasi.")
        if not groups and not checks:raise ValueError('Tidak ada value yang berhasil dibaca pada parameter terpilih. Periksa profil atau PDF contoh. '+str(diagnostics))
        output=Path(output);meta=output.with_suffix('.json')
        write_inline_corrections(source,groups,marks,output,match_checks=checks,layout_target=meta,preview_only=True,annotation_settings=settings)
        with fitz.open(output) as rendered:
            metadata=rendered.metadata
            metadata['subject']='DocMatch - SIMULASI, bukan hasil pemeriksaan aktual; mode '+simulation_mode
            rendered.set_metadata(metadata)
            rendered.saveIncr()
        placements=json.loads(meta.read_text(encoding='utf-8'))
        for p in placements:
            p.update(identities.get(p['key'],{}))
        meta.write_text(json.dumps(placements,ensure_ascii=False),encoding='utf-8')
        overflow=sum(p['rect'][3]>source[p['page']].rect.height+.1 for p in placements)
        summary=[]
        for p in placements:
            g=next((g for g in groups if g['key']==p['key'] and g['page']==p['page']),None)
            if not g:continue
            a=g['anchor'];r=fitz.Rect(p['rect'])
            cfg=settings.get(p['field'],{});requested=cfg.get('side','auto')
            offset=cfg.get('instance_offsets',{}).get(p.get('position_key')) if p.get('position_key') else cfg.get('manual_offset')
            if offset is not None:
                if abs(r.x0-a.x0-offset[0])>1 or abs(r.y0-a.y0-offset[1])>1:summary.append(f"{p['field']}: posisi manual disesuaikan dengan batas halaman atau ukuran box.")
                protected=[fitz.Rect(rr) for other in groups if other['page']==p['page'] for rr in other.get('protected_rects',[])]
                if any(r.intersects(rr) for rr in protected):
                    summary.append(f"{p['field']}: PERINGATAN menutupi value asli.")
                if any(other is not p and other['page']==p['page'] and r.intersects(fitz.Rect(other['rect'])) for other in placements):
                    summary.append(f"{p['field']}: PERINGATAN bertumpuk dengan anotasi lain.")
                continue
            actual=[side for side,ok in [('right',r.x0>=a.x1),('left',r.x1<=a.x0),('top',r.y1<=a.y0),('bottom',r.y0>=a.y1)] if ok]
            if requested!='auto' and requested not in actual:
                summary.append(f"{p['field']}: posisi {requested} tidak tersedia; alternatif {('/'.join(actual) or 'lain')}.")
        return dict(annotation_mode=annotation_mode,simulation_mode=simulation_mode, matched_marks=len(checks), boxes=len(placements),overflow=overflow,skipped=skipped,placements=placements,position_summary=' '.join(summary), extraction_mode='regions' if use_regions else 'preset', region_status=diagnostics, region_detection=detection)

# Optional diagnostic instrumentation; original function bodies remain unchanged.
render_preview = _perf_measure("services.annotation_preview.render_preview")(render_preview)

