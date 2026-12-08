import fitz
from docmatch_app.annotations.selective_strikes import strike_rects, changed_tokens
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections

def test_meratus_selective_native(tmp_path):
    with fitz.open() as doc:
        p=doc.new_page(width=641,height=828)
        for y,t in [(80,'MERATUS KARIMUN'),(140,'904 PIECES'),(200,'BRIDGESTONE BRAND TIRES'),(260,'GI058E')]:p.insert_text((60,y),t)
        cases=[('MERATUS KARIMUN','MERATUS KAIMANA','KARIMUN'),('904 PIECES','549 PIECES','904'),('BRIDGESTONE BRAND TIRES','BRIDGESTONE BRAND NEW TIRES',None),('GI058E','GI090E','58')]
        groups=[];marks=[]
        for i,(old,new,expected) in enumerate(cases,1):
            anchor=p.search_for(old)[0]; scoped=[dict(id=i,page=0,kind='Perubahan',rect=anchor)]
            pair=dict(id=i,kind='Perubahan',old=old,new=new)
            actual=strike_rects(p,[pair],scoped,meratus=True)
            if expected:
                assert len(actual)==1
                assert abs(actual[0].x0-p.search_for(expected)[0].x0)<.1
                assert abs(actual[0].x1-p.search_for(expected)[0].x1)<.1
            else: assert not actual
            marks+=scoped;groups.append(dict(page=0,key=str(i),field='Field '+str(i),text=new,numbers=[i],anchor=anchor,profile='waybill_meratus',strike_pairs=[pair]))
        target=tmp_path/'out.pdf';write_inline_corrections(doc,groups,marks,target)
        with fitz.open(target) as out:
            assert out[0].rect==p.rect
            lines=[item for d in out[0].get_drawings() if abs(d.get('width',0)-.85)<.01 for item in d['items'] if item[0]=='l']
            assert len(lines)==3

def test_meratus_duplicate_and_missing_punctuation():
    assert changed_tokens('PORT PORT','PORT',meratus=True)[1]=={1:[0,1,2,3]}
    assert not changed_tokens('PT','PT.',meratus=True)[1]
