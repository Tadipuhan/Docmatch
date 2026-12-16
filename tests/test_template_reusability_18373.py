import copy
import json
import os
from pathlib import Path
import pymupdf as fitz
import pytest
from docmatch_app.templates.template_catalog import default_catalog, duplicate_template, write_catalog, read_catalog, validate_catalog
from docmatch_app.templates.template_validation import validate_sample, passed_record, file_hash
from docmatch_app.templates.template_integration import check_template, compatible_templates, override_records, protected_words
from docmatch_app.templates.template_reusability import build_signature, verify_reuse


def form(path, value='ABC123', *, shift=0, missing=False, extra=False, carrier='CMA CGM', pages=1, width=600, clip=False):
    with fitz.open() as doc:
        p=doc.new_page(width=width,height=800)
        for x,y,t in [(40,30,'SEA WAYBILL'),(300,30,carrier),(40,60,'SHIPPER'),(40,80,'COMPANY A'),(40,120,'CONSIGNEE'),(40,140,'COMPANY B'),(40,180,'NOTIFY PARTY'),(40,200,'COMPANY C'),(40,250,'PORT OF LOADING'),(40,270,'JAKARTA'),(250,250,'PORT OF DISCHARGE'),(250,270,'SINGAPORE'),(400,180,'NUMBER OF ORIGINAL WAYBILLS'),(400,60+shift,'WAYBILL NUMBER')]:
            if missing and t=='PORT OF DISCHARGE':continue
            p.insert_text((x,y),t,fontsize=9)
        p.insert_text((400 if not clip else 555,80),value,fontsize=10)
        if extra:p.insert_text((400,110),'WAYBILL NUMBER',fontsize=9)
        for _ in range(pages-1):doc.new_page(width=width,height=800)
        doc.save(path)
    return path


@pytest.fixture
def reusable(tmp_path,monkeypatch):
    # Synthetic carrier adapter exercises guard independently of fixed real ANL coordinates.
    from docmatch_app.core.comparison import waybill_rules as w
    def baseline(path,chosen,profile):
        with fitz.open(path) as d:
            words=[dict(word=v[4],rect=fitz.Rect(v[:4]),page=0) for v in d[0].get_text('words') if 65<v[1]<85 and v[0]>390]
        return {'Waybill Number':dict(text=' '.join(v['word'] for v in words),words=words,valid=bool(words))}
    monkeypatch.setattr(w,'extract',baseline)
    p=form(tmp_path/'sample.pdf')
    t=duplicate_template(default_catalog()[0]);t['fields']=[dict(name='Waybill Number',regions=[[0,390/600,65/800,570/600,90/800]])]
    report=validate_sample(p,t,{'Waybill Number':'ABC123'},tmp_path/'preview.pdf');assert report['ready'],report
    t['validation']=passed_record(report,t,True,reuse_pdf=p)
    return p,t,report


def test_reuse_new_value_and_snapshot(reusable,tmp_path):
    p,t,r=reusable;q=form(tmp_path/'new.pdf','XYZ987',shift=.5)
    assert file_hash(p)!=file_hash(q)
    snap=check_template(t,t['profile'],q)
    assert snap['_runtime_pdf_sha256']==file_hash(q)
    assert snap['validation']==t['validation'] and '_runtime_pdf_sha256' not in t
    assert override_records(snap,t['profile'],q,{'Waybill Number'})['Waybill Number']['text']=='XYZ987'
    assert protected_words(snap,q,{'Waybill Number'})[0]
    q2=form(tmp_path/'other.pdf','NEW123')
    with pytest.raises(ValueError,match='berubah'):check_template(snap,t['profile'],q2)
    with pytest.raises(ValueError):validate_catalog({'schema_version':1,'drafts':[snap]})
    assert check_template(t,t['profile'],p)==t


@pytest.mark.parametrize('opts',[{'shift':4},{'missing':True},{'extra':True},{'carrier':'MSC Mediterranean Shipping Company S.A.'},{'pages':2},{'width':610},{'clip':True},{'value':' '}])
def test_reject_incompatible(reusable,tmp_path,opts):
    p,t,r=reusable;q=form(tmp_path/'different.pdf',**opts)
    with pytest.raises(ValueError):check_template(t,t['profile'],q)
    catalog=tmp_path/'catalog.json';write_catalog(catalog,{'schema_version':1,'drafts':[t]})
    assert compatible_templates(t['profile'],q,{'Waybill Number'},catalog)==[]


def test_legacy_and_opt_in(reusable,tmp_path):
    p,t,r=reusable;q=form(tmp_path/'new.pdf','XYZ987');legacy=copy.deepcopy(t);legacy['validation']=passed_record(r,legacy,True)
    assert 'layout' not in legacy['validation']
    with pytest.raises(ValueError):check_template(legacy,legacy['profile'],q)
    with pytest.raises(ValueError):passed_record(r,t,True,reuse_pdf=q)
    catalog=tmp_path/'catalog.json';write_catalog(catalog,{'schema_version':1,'drafts':[t]})
    assert read_catalog(catalog)['drafts']==[t]
    assert compatible_templates(t['profile'],q,{'Waybill Number'},catalog)==[t]
    assert not compatible_templates(t['profile'],q,{'Shipper'},catalog)
    assert 'ABC123' not in json.dumps(t['validation']['layout'])
    assert 'XYZ987' not in json.dumps(t['validation']['layout'])
    assert 'validation' not in duplicate_template(t)


def test_config_and_signature_invalid(reusable,tmp_path):
    p,t,r=reusable;q=form(tmp_path/'new.pdf','XYZ987');changed=copy.deepcopy(t);changed['fields'][0]['regions'][0][1]+=.001
    with pytest.raises(ValueError):check_template(changed,t['profile'],q)
    for bad in [None,{},dict(t['validation']['layout'],version=2),dict(t['validation']['layout'],anchors={'shipper':[0,0,1,1]})]:
        changed=copy.deepcopy(t);changed['validation']['layout']=bad
        with pytest.raises(ValueError):validate_catalog({'schema_version':1,'drafts':[changed]})


def test_crosscheck_refuses_wrong_text_and_position(reusable,tmp_path,monkeypatch):
    p,t,r=reusable;q=form(tmp_path/'new.pdf','XYZ987')
    from docmatch_app.core.comparison import waybill_rules as w
    original=w.extract
    for change in ['text','rect','valid']:
        def wrong(*args):
            result=original(*args);record=result['Waybill Number']
            if change=='text':record['text']='WRONG'
            elif change=='rect':record['words'][0]['rect']+= (0,20,0,20)
            else:record['valid']=False
            return result
        monkeypatch.setattr(w,'extract',wrong)
        with pytest.raises(ValueError):check_template(t,t['profile'],q)


def test_mutation_during_guard(reusable,tmp_path,monkeypatch):
    p,t,r=reusable;q=form(tmp_path/'new.pdf','XYZ987')
    from docmatch_app.core.comparison import waybill_rules as w
    original=w.extract
    def mutate(*args):
        records=original(*args);q.write_bytes(q.read_bytes()+b'\n');return records
    monkeypatch.setattr(w,'extract',mutate)
    with pytest.raises(ValueError,match='berubah'):check_template(t,t['profile'],q)


def test_actual_anl_distinct_documents(tmp_path):
    root=Path(os.environ.get('DOCMATCH_DETECTION_SAMPLES','/mnt/data'))
    names=['ANL_DRAFT SWB 26BX3AL1A.pdf','ANL_DRAFT SWB 26BX3AL5F.pdf','ANL_SWB_26B63EM4 (DRAFT).pdf']
    paths=[root/n for n in names]
    if not all(p.exists() for p in paths):pytest.skip('Optional original PDFs not shipped')
    t=duplicate_template(default_catalog()[0]);t['fields']=[f for f in t['fields'] if f['name']=='Waybill Number']+[{'name':'Consignee','regions':[[0,11/595,93/842,155/595,145/842]]}]
    first_address='BRIDGESTONE AUSTRALIA LIMITED.\n210 GREENHILL ROAD, EASTWOOD\nSOUTH AUSTRALIA 5063 AUSTRALIA\nDELIVER TO BRIDGESTONE\nAUSTRALIA LTD. **'
    report=validate_sample(paths[0],t,{'Waybill Number':'KTJ0315847','Consignee':first_address},tmp_path/'preview.pdf');assert report['ready']
    t['validation']=passed_record(report,t,True,reuse_pdf=paths[0])
    for p,expected in zip(paths[1:],['KTJ0315726','KTJ0314419']):
        snap=check_template(t,t['profile'],p)
        records=override_records(snap,t['profile'],p,{'Waybill Number','Consignee'})
        assert records['Waybill Number']['text']==expected
        assert records['Consignee']['text']==(first_address if p==paths[1] else 'BRIDGESTONE MINING SOLUTIONS\nAUSTRALIA PTY LTD\nLEVEL 4, 5 MURRAY ROSE AVENUE,\nSYDNEY OLYMPIC PARK NSW 2127\nAUSTRALIA')
        from docmatch_app.core.comparison.waybill_rules import compare_waybills
        matches=[]
        diffs,locs=compare_waybills(None,p,{'Waybill Number'},profile=t['profile'],reference_records={'Waybill Number':{'text':expected,'words':records['Waybill Number']['words'],'valid':True}},matched_locations=matches,template_override=snap)
        assert not diffs and matches[0]['examined_text']==expected
    # Real cross-carrier Type3 remains exact-sample only.
    evg=root/'SWB 26BY2MY1A (DRAFT).pdf'
    if evg.exists():
        ev=duplicate_template(next(t for t in default_catalog() if t['id']=='evg-type3'))
        with pytest.raises(ValueError):build_signature(evg,ev)


def test_ui_and_build_wiring():
    root=Path(__file__).resolve().parents[1]
    assert 'reuse_pdf=self.source if (self.reuse.isChecked() or self.preserve_reuse) else None' in (root/'src/docmatch_app/ui/template_manager/validation_editor.py').read_text(encoding="utf-8")
    assert 'self._review_reused_template(t,pdf)' in (root/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding="utf-8")
    assert '--hidden-import docmatch_app.templates.template_reusability' in (root/'scripts/build/build_portable.bat').read_text(encoding="utf-8")


def test_export_and_worker_hash_gate(reusable,tmp_path):
    from docmatch_app.templates.template_integration import ensure_active_pdf
    from docmatch_app.annotations.inline_correction_callouts import run_inline_worker
    p,t,r=reusable;q=form(tmp_path/'new.pdf','XYZ987');snap=check_template(t,t['profile'],q)
    digest=ensure_active_pdf(snap,q)
    manifest=tmp_path/'manifest.json';target=tmp_path/'out.pdf';layout=tmp_path/'out.json'
    manifest.write_text(json.dumps(dict(source=str(q),source_sha256=digest,target=str(target),layout_target=str(layout),groups=[],marks=[])))
    assert run_inline_worker(manifest)==0 and target.exists()
    target.unlink();q.write_bytes(q.read_bytes()+b'\n')
    with pytest.raises(ValueError,match='berubah'):ensure_active_pdf(snap,q)
    with pytest.raises(ValueError,match='berubah'):run_inline_worker(manifest)
    assert not target.exists()


def test_export_import_clears_reuse_proof(reusable,tmp_path):
    from docmatch_app.templates.template_lifecycle import export_template,import_template
    p,t,r=reusable;target=tmp_path/'export.json';export_template(target,t,tmp_path/'catalog.json')
    assert 'validation' not in json.loads(target.read_text(encoding="utf-8"))['template']
    assert 'validation' not in import_template(target)
