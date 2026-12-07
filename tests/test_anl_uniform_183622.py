import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections, RED, _should_strike_mark

def test_family_selective_strikes_and_short_leaders(tmp_path):
    with fitz.open() as src:
        p=src.new_page(width=595,height=842)
        p.insert_text((40,100),'ORIGINAL VALUE',fontsize=12)
        anchor=p.search_for('ORIGINAL')[0]
        g=dict(page=0,field='Cargo Description',profile='waybill_anl',numbers=[1],anchor=tuple(anchor),text='CORRECTED VALUE',strike_pairs=[dict(id=1,kind='Perubahan',old='ORIGINAL',new='CORRECTED')])
        target=tmp_path/'out.pdf'
        write_inline_corrections(src,[g],[dict(page=0,id=1,rect=tuple(anchor),kind='Perubahan')],target)
        with fitz.open(target) as out:
            assert 'ORIGINAL VALUE' in out[0].get_text()
            assert 'CORRECTED VALUE' in out[0].get_text()
            found_strike = False
            for drawing in out[0].get_drawings():
                for item in drawing['items']:
                    if item[0]=='l':
                        assert abs(item[1]-item[2])<=155.01
                        if abs(item[1].y-(anchor.y0+anchor.height*.54))<.1 and item[1].x==anchor.x0 and item[2].x==anchor.x1:
                            found_strike = True
            assert found_strike
    assert _should_strike_mark({'profile':'waybill_anl','field':'Additional Clauses'},{'kind':'Perubahan'})
