import pymupdf as fitz
from docmatch_app.ui.template_studio.independent_validation import validate, fingerprint

def test_scoped_validation(tmp_path):
    t=dict(id='draft-test',name='Test',profile='waybill_gsl',kind='BL / SWB',notes='',builtin=False,fields=[dict(name='Shipper',regions=[[0,.05,.08,.3,.18]])])
    paths=[]
    for value in ['ALPHA','BETA']:
        p=tmp_path/(value+'.pdf')
        with fitz.open() as d:
            d.new_page(width=600,height=600).insert_text((60,80),value);d.save(p)
        paths.append((p,{'Shipper':value}))
    assert validate(t,'Extraction',paths)['status']=='PASS'
    assert validate(t,'Extraction',[(paths[0][0],{})])['status']=='BLOCKED'
    assert validate(t,'Extraction',[(paths[0][0],{'Shipper':'BETA'})])['status']=='FAIL'
    assert validate(t,'Extraction',[paths[0],paths[0]])['status']=='BLOCKED'
    assert validate(t,'Layout')['status']=='PASS'
    assert validate(t,'Annotation',paths)['status']=='BLOCKED'
    before=fingerprint(t,'Extraction'); t['annotation_layouts']={}; assert fingerprint(t,'Extraction')==before
    t['kind']='SI'; assert validate(t,'Layout')['status']=='BLOCKED'
    assert not validate(t,'Extraction',paths)['production_allowed']
