"""Regression: text-level drag selection, one-box manual additions, and export."""
from __future__ import annotations
from pathlib import Path
import json
import sys
import pymupdf as fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from docmatch_app.annotations.manual_inline_selection import selected_text, create_operation, validate_operations
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections, run_inline_worker


def sample():
    doc=fitz.open(); page=doc.new_page(width=595,height=842)
    page.insert_text((45,80),'SHIPPER: PT BRIDGESTONE TIRE INDONESIA',fontsize=12)
    page.insert_text((45,110),'ROOM 1106-07 NEW WORLD TOWER',fontsize=12)
    page.insert_text((45,140),'NET WEIGHT 7696.784 KGS',fontsize=12)
    return doc


def select_word(page,word):
    w=next(w for w in page.get_text('words') if w[4]==word)
    return fitz.Rect(w[:4])


def test_exact_character_selection_and_case():
    with sample() as doc:
        p=doc[0]; r=select_word(p,'BRIDGESTONE')
        text,rects=selected_text(p,r)
        assert text=='BRIDGESTONE'
        assert len(rects)==1 and abs(rects[0][0]-r.x0)<1
        partial=fitz.Rect(r.x0,r.y0,r.x0+r.width*.48,r.y1)
        short,_=selected_text(p,partial)
        assert short and len(short)<len(text) and text.startswith(short)


def test_deletion_requires_selected_letters():
    with sample() as doc:
        p=doc[0]
        rect=fitz.Rect(200,200,250,230)
        with pytest.raises(ValueError):create_operation(p,rect,'delete')
        op=create_operation(p,select_word(p,'BRIDGESTONE'),'delete')
        assert op['source_text']=='BRIDGESTONE' and op['rects']


def test_insertion_can_start_from_blank_area():
    with sample() as doc:
        op=create_operation(doc[0],fitz.Rect(200,200,250,230),'insert','TAMBAHAN\nAlamat')
        assert op['kind']=='insert' and op['text'].splitlines()==['TAMBAHAN','Alamat']
        assert not op['rects']


def test_validate_filters_stale_pages_and_rects():
    with sample() as doc:
        op=create_operation(doc[0],select_word(doc[0],'BRIDGESTONE'),'delete')
        corrupted=dict(op,page=4)
        outside=dict(op,anchor=[2000,2000,2100,2100])
        assert validate_operations([op,corrupted,outside],doc)==[op]


def test_writer_keeps_full_text_and_one_box(tmp_path):
    with sample() as source:
        p=source[0]; r=select_word(p,'BRIDGESTONE')
        ops=[create_operation(p,r,'replace',"BRIDGESTONE ASIA\nKAWASAN INDUSTRI"),
             create_operation(p,fitz.Rect(200,210,260,240),'insert','TIN No.: 001.000.118.8-092.000')]
        output=tmp_path/'result.pdf'; layout=tmp_path/'layout.json'
        write_inline_corrections(source,[],[],output,layout_target=layout,manual_ops=ops)
    positions=json.loads(layout.read_text(encoding="utf-8"))
    assert len(positions)==2
    assert all(x['key'].startswith('manual:') and x['text'] for x in positions)
    with fitz.open(output) as result:
        page=result[0]
        body=page.get_text()
        assert 'BRIDGESTONE ASIA' in body
        assert 'TIN No.: 001.000.118.8-092.000' in body
        assert page.rect.height <= 950
        # No extra sticky-note / popup icon should be created.
        assert not list(page.annots() or [])
        for box in positions:
            assert fitz.Rect(box['rect']).intersects(page.rect)


def test_worker_includes_manual_operations(tmp_path):
    with sample() as source:
        pdf=tmp_path/'source.pdf'; source.save(pdf)
        op=create_operation(source[0],select_word(source[0],'ROOM'),'delete')
    target=tmp_path/'out.pdf'; manifest=tmp_path/'manifest.json'
    manifest.write_text(json.dumps({'source':str(pdf),'target':str(target),
                                    'groups':[],'marks':[],'manual_ops':[op],
                                    'layout_target':str(target)+'.layout.json'}))
    assert run_inline_worker(manifest)==0
    with fitz.open(target) as doc:
        assert len(doc[0].get_drawings())>0


def test_gui_wiring_and_persistent_mode_source():
    root=Path(__file__).resolve().parents[1]
    gui=(root/'src/docmatch_app/ui/inspection/correction_preview.py').read_text(encoding="utf-8")
    source=(root/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding="utf-8")
    assert 'class DragTextCanvas' in gui
    assert 'self.canvas.selectionMade.connect(self._selection_finished)' in gui
    assert 'self.host.inline_manual_ops.append(operation)' in gui
    assert 'manual_ops' in gui
    assert "'inline_manual_ops':self.inline_manual_ops" in source
    assert 'manual_ops=self.inline_manual_ops' in source
    assert 'class CompactEditor' in gui
