"""v1.8.36.6: CNC B/L recognition and alternative SI + optional XLS."""
import ast
from pathlib import Path
import sys
import types
import pytest
import pymupdf as fitz

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from docmatch_app.documents.references.flexible_reference import detect_flexible_pdf
from docmatch_app.documents.references.pl_si_reference import extract_pl_si, _si_variant, equivalent
from docmatch_app.documents.excel.xls_support import verify_xls, inspect_xls
from docmatch_app.core.comparison.waybill_rules import extract, compare_waybills

SI=Path('/mnt/data/SI_26BX2HK1 SHIP CO.pdf')
PL=Path('/mnt/data/PL 26BX2HK1.pdf')
SWB=Path('/mnt/data/SWB 26BX2HK1.pdf')
XLS=Path('/mnt/data/SI 26BX2HK1.xls')

@pytest.fixture
def sample():
    if not all(p.exists() for p in (SI,PL,SWB)):
        pytest.skip('Four user samples are not bundled in source archive')
    return SI,PL,SWB


def test_cnc_bol_not_classified_as_flexible_reference(sample):
    _,_,swb=sample
    assert not detect_flexible_pdf(swb,{'Shipper','Consignee','Port of Loading','Port of Discharge'})
    data=extract(swb,{'Shipper','Consignee','Port of Loading','Port of Discharge','Voyage Number'},'waybill_anl')
    assert data['Voyage Number']['text']=='CS10N0N'
    assert 'PT BRIDGESTONE TIRE INDONESIA' in data['Shipper']['text']
    assert data['Consignee']['text'].startswith('TONG SENG CO., LTD.')
    assert data['Port of Loading']['text']=='JAKARTA PORT, INDONESIA'
    assert data['Port of Discharge']['text']=='HONG KONG PORT'


def test_cnc_si_variant_and_correct_pdf_sources(sample):
    si,pl,swb=sample
    with fitz.open(si) as doc:
        assert _si_variant(doc[0])=='CNC'
    data,meta=extract_pl_si(si,pl)
    expect={
        'Booking Number':'ARM0471078',
        'Vessel':'HG SKYLINE',
        'Voyage Number':'CS10N0N',
        'Port of Loading':'JAKARTA PORT, INDONESIA',
        'Port of Discharge':'HONG KONG PORT',
        'Quantity':'731 TIRES',
        'Container & Seal':'GCXU6081722 / M2647663',
        'Invoice Number':'26BX2HK1',
        'Gross Weight':'7,696.784 KGS',
        'Gross Measurement':'73.135 M3',
    }
    assert {k:data[k]['text'] for k in expect}==expect
    assert meta['invoice_on_swb_forbidden']
    assert data['Shipper']['text'].startswith('PT. BRIDGESTONE')
    assert data['Consignee']['text'].startswith('TONG SENG CO., LTD.')
    assert 'HG SKYLINE' not in data['Notify Party']['text']
    assert data['Container & Seal']['source']=='PL'
    assert data['Vessel']['source']=='SI'


def test_cnc_comparison_no_spurious_captions_as_examined_values(sample):
    si,pl,swb=sample
    data,_=extract_pl_si(si,pl)
    selected={'Shipper','Consignee','Notify Party','Vessel','Voyage Number',
              'Port of Loading','Port of Discharge','Container & Seal','Cargo Description'}
    differences,locations=compare_waybills(si,swb,selected=selected,
                                           profile='waybill_anl',reference_records=data)
    fields={d.field for d in differences}
    assert fields=={'Shipper','Consignee','Notify Party','Cargo Description'}
    assert len(differences)==len(locations)
    for diff in differences:
        assert not diff.examined_text.startswith(('VOYAGE NUMBER','EXPORT REFERENCES','FINAL PLACE'))
    assert 'Port of Loading' not in fields and 'Port of Discharge' not in fields
    assert 'Vessel' not in fields and 'Voyage Number' not in fields


def test_booking_is_not_equated_to_bl_number_automatically():
    from docmatch_app.core.comparison.cross_carrier import reference_field_map
    result=reference_field_map({'Waybill Number'},{'Booking Number'})
    assert not result


def test_older_one_si_template_unaffected():
    p=Path('/mnt/data/SI 26YA1A.pdf')
    if not p.exists():pytest.skip('Older user source not bundled')
    with fitz.open(p) as doc:assert _si_variant(doc[0])=='STANDARD'


def test_xls_is_optional_and_legacy_magic_enforced(sample,tmp_path):
    data,meta=extract_pl_si(SI,PL)
    assert meta['si_xls'] is None
    invalid=tmp_path/'bad.xls'; invalid.write_bytes(b'not a spreadsheet')
    with pytest.raises(ValueError,match='valid'):
        verify_xls(invalid)
    if not XLS.exists():pytest.skip('Legacy Excel sample not bundled')
    assert verify_xls(XLS)==XLS
    with_file,with_meta=extract_pl_si(SI,PL,XLS)
    assert with_file['Container & Seal']['text']==data['Container & Seal']['text']
    assert with_meta['si_xls']['path']==str(XLS)
    assert 'parsed' in with_meta['si_xls']


def test_excel_reader_with_stubbed_xlrd_safe_metadata(tmp_path,monkeypatch):
    sample=tmp_path/'valid.xls';sample.write_bytes(bytes.fromhex('d0cf11e0a1b11ae1')+b'payload')
    class Sheet:
        name='SI';nrows=2;ncols=3
        def cell_value(self,r,c):
            return [['Invoice','26BX2HK1',''],['Container','GCXU6081722','']][r][c]
    class Book:
        def sheets(self):return [Sheet()]
        def release_resources(self):pass
    mock=types.SimpleNamespace(open_workbook=lambda *a,**kw:Book())
    monkeypatch.setitem(sys.modules,'xlrd',mock)
    out=inspect_xls(sample)
    assert out['parsed'] is True and 'GCXU6081722' in out['detected_tokens']


def test_ui_excel_callback_and_session_persistence_source():
    source=(ROOT/'src/docmatch_app/ui/inspection/inspection_main.py').read_text(encoding='utf-8')
    ast.parse(source)
    assert 'Upload SI Excel (.xls)' in source
    assert "selected['si_xls']" in source
    assert "'si_excel':fingerprint(self.si_xls_path)" in source
    assert "extract_pl_si(ref,pl,xls)" in source
    assert "extract_pl_si(self.si_path,self.pl_path,self.si_xls_path)" in source


def test_xls_not_silent_pdf_value_override(sample):
    si,pl,_=sample
    data,_=extract_pl_si(si,pl)
    if not XLS.exists():pytest.skip('Excel input unavailable')
    with_excel,meta=extract_pl_si(si,pl,XLS)
    assert {k:v['text'] for k,v in with_excel.items()} == {k:v['text'] for k,v in data.items()}
    assert meta['si_xls'] is not None


def test_anl_combined_weight_compares_columns_without_printed_units(sample):
    import copy
    si,pl,swb=sample
    data,_=extract_pl_si(si,pl)
    same=[]
    differences,_=compare_waybills(si,swb,selected={'Weight & Measurement'},
                                   profile='waybill_anl',reference_records=data,
                                   matched_locations=same)
    assert differences==[]
    assert len(same)==1 and same[0]['field']=='Weight & Measurement'
    wrong=copy.deepcopy(data)
    wrong['Gross Weight']['text']='7,696.785 KGS'
    wrong['Weight & Measurement']['text']='7,696.785 KGS / 73.135 M3'
    diffs,_=compare_waybills(si,swb,selected={'Weight & Measurement'},
                             profile='waybill_anl',reference_records=wrong)
    assert [d.field for d in diffs]==['Weight & Measurement']
