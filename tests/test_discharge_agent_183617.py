import pymupdf as fitz
from docmatch_app.carriers.anl_cnc_cma.anl_form import extract_anl_form
from docmatch_app.core.comparison.waybill_rules import profile_field_names, compare_waybills


def sample(path, cargo='731 TIRES', agent='CMA CGM HONG KONG', heading='DISCHARGE PORT AGENT:'):
    with fitz.open() as d:
        p=d.new_page(width=600,height=800)
        p.insert_text((180,320),cargo,fontsize=9)
        if agent is not None:
            p.insert_text((180,350),heading,fontsize=9)
            p.insert_text((180,365),agent,fontsize=9)
            p.insert_text((180,380),'TEL: 852 3198 1688',fontsize=9)
        d.save(path)


def test_separate_even_when_agent_unchecked(tmp_path):
    path=tmp_path/'a.pdf'; sample(path)
    with fitz.open(path) as d:
        a=extract_anl_form(d, {'Cargo Description','Discharge Port Agent'})
        assert a['Cargo Description']['text']=='731 TIRES'
        assert a['Discharge Port Agent']['text']=='CMA CGM HONG KONG TEL: 852 3198 1688'
        assert extract_anl_form(d, {'Cargo Description'})['Cargo Description']==a['Cargo Description']
        assert not ({tuple(w['rect']) for w in a['Cargo Description']['words']} & {tuple(w['rect']) for w in a['Discharge Port Agent']['words']})
    assert 'Discharge Port Agent' in profile_field_names('waybill_anl')
    assert 'Discharge Port Agent' not in profile_field_names('waybill_one')


def test_agent_missing_heading_preserves_cargo(tmp_path):
    path=tmp_path/'a.pdf'; sample(path,agent=None)
    with fitz.open(path) as d:
        a=extract_anl_form(d, {'Cargo Description','Discharge Port Agent'})
        assert a['Cargo Description']['text']=='731 TIRES'
        assert not a['Discharge Port Agent']['words']


def test_diff_independent(tmp_path,monkeypatch):
    from docmatch_app.core.comparison import waybill_rules as wb
    monkeypatch.setattr(wb,'detect_flexible_pdf',lambda *a:False)
    a=tmp_path/'a.pdf'; b=tmp_path/'b.pdf'
    sample(a,cargo='731 TIRES',agent='CMA CGM HONG KONG'); sample(b,cargo='732 TIRES',agent='OTHER AGENT')
    diffs,locations=compare_waybills(a,b,{'Cargo Description','Discharge Port Agent'})
    assert {x.field for x in diffs}=={'Cargo Description','Discharge Port Agent'}
    for diff,(_,loc) in zip(diffs,locations):
        if diff.field=='Cargo Description':
            assert all(h['rect'].y1<345 for h in loc['hits'])
        else:
            assert all(h['rect'].y0>345 for h in loc['hits'])
    sample(a,agent=None)
    diffs,_=compare_waybills(a,b,{'Cargo Description','Discharge Port Agent'})
    assert all(x.field!='Discharge Port Agent' for x in diffs)
    assert 'Discharge Port Agent' in wb.REFERENCE_NEEDS_REVIEW
