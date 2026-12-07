from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pymupdf as fitz
from docmatch_app.annotations.inline_correction_callouts import layout_callouts, write_inline_corrections

def test_one_local_address_card(tmp_path):
    with fitz.open() as doc:
        p=doc.new_page(width=595,height=842)
        values=['PT. BRIDGESTONE TIRE INDONESIA','KAWASAN INDUSTRI SURYACIPTA.','JL. SURYA UTAMA KAV 8-13,','KEL. KUTAMEKAR, KEC. CIAMPEL. SH>']
        for i,line in enumerate(values): p.insert_text((30,79+i*10),line,fontname='cour',fontsize=9)
        for i,line in enumerate(['BRIDGESTONE CORPORATION','1-1 KYOBASHI 3-CHOME, CHUO-KU,','TOKYO','104-8340, JAPAN']): p.insert_text((30,149+i*10),line,fontname='cour',fontsize=9)
        p.insert_text((344,85),'BOOKING NO.',fontsize=8)
        p.insert_text((344,100),'EXPORT REFERENCES',fontsize=8)
        note='PT. BRIDGESTONE TIRE INDONESIA\nKAWASAN INDUSTRI SURYACIPTA.\nJL. SURYA UTAMA KAV 8-13,\nKEL. KUTAMEKAR, KEC. CIAMPEL,\nKAB. KARAWANG\nPROP. JAWA BARAT 41363\nPHONE NO. : (+62-267) 440 201\nTax ID : 001.000.118.8-092.000'
        group=dict(page=0,field='Shipper',numbers=[1],anchor=p.search_for('PT.')[0],text=note,profile='waybill_one')
        cards,height=layout_callouts(p,[group]); c=cards[0]
        assert c.rect.x1 < .57*595 and c.rect.y0 < 100
        assert c.rect.x0-c.anchor.x1 <= 10
        assert not any(c.rect.intersects(fitz.Rect(w[:4])) for w in p.get_text('words'))
        assert ''.join(c.lines).replace(' ','') == note.replace('\n','').replace(' ','')
        assert height==842
        target=tmp_path/'near.pdf'; write_inline_corrections(doc,[group],[],target)
        with fitz.open(target) as out: assert '001.000.118.8-092.000' in out[0].get_text()
