import copy
from pathlib import Path
import pytest
from docmatch_app.templates.comparison_settings import default_rule,compare_values,validate_rule,validate_rules,resolve_alias
from docmatch_app.templates.template_catalog import default_catalog,duplicate_template,empty_catalog,read_catalog,write_catalog

def rule(field,**kwargs):
    r=default_rule(field);r.update(kwargs);return r

@pytest.mark.parametrize('field,a,b,options,status',[
 ('Shipper','Company ABC\nIndonesia','COMPANY ABC Indonesia',{'ignore_case':True,'collapse_whitespace':True},'match'),
 ('Shipper','A, B','A B',{'ignore_punctuation':True,'collapse_whitespace':True},'match'),
 ('Invoice Number','26BY2MY1A','26BX2MY2A',{},'different'),
 ('Booking Number','ABC-123','ABC123',{},'different'),
 ('Gross Weight','17,388.650 KGS','17.38865 MT',{'mode':'weight'},'match'),
 ('Gross Weight','17,388.650 KGS','17.388,655 KG',{'mode':'weight','examined_format':'comma','tolerance':.005},'within_tolerance'),
 ('Gross Weight','17,388.650 KGS','17.388,656 KG',{'mode':'weight','examined_format':'comma','tolerance':.005},'different'),
 ('Gross Measurement','65.6100 M3','65610 L',{'mode':'volume'},'match'),
 ('Gross Measurement','65.610 CBM','65.615 m³',{'mode':'volume','tolerance':.005},'within_tolerance'),
 ('Gross Weight','1,500 KG','1.500 KG',{'mode':'weight','examined_format':'comma'},'match'),
 ('Gross Weight','1,50 KG','1 KG',{'mode':'weight'},'invalid'),
 ('Gross Weight','1 KG / 2 KG','1 KG',{'mode':'weight'},'invalid'),
 ('Gross Weight','123','123',{'mode':'weight'},'invalid'),
 ('Quantity','1,210 PCS','1210 PIECES',{'mode':'count'},'match'),
 ('Quantity','1210 PCS','1210 PACKAGES',{'mode':'count'},'invalid'),
 ('Quantity','1.5 PCS','1.5 PCS',{'mode':'count'},'invalid'),
 ('Quantity','1210 PCS','1211 PCS',{'mode':'count'},'different'),
 ('Shipper','','',{},'missing'),
 ('Shipper','','',{'required':False},'not_compared'),
 ('Shipper','A','',{'required':False},'missing'),
 ('Invoice Number','A 12','A 12',{'validator':'identifier'},'invalid'),
 ('HS Code','4011.80-010','4011.80-010',{'validator':'hs_code'},'match'),
 ('HS Code','ABC','ABC',{'validator':'hs_code'},'invalid'),
])
def test_comparison(field,a,b,options,status):
    assert compare_values(field,rule(field,**options),a,b)['status']==status

@pytest.mark.parametrize('field,opts',[('Invoice Number',{'ignore_punctuation':True}),('Booking Number',{'mode':'weight'}),('Quantity',{'mode':'count','tolerance':1}),('Gross Weight',{'mode':'weight','tolerance':float('nan')}),('Gross Weight',{'mode':'weight','ignore_case':True}),('Shipper',{'aliases':['ABC','abc:']}),('Shipper',{'aliases':['Shipper']}),('Gross Weight',{'mode':'weight','tolerance':True})])
def test_invalid_rules(field,opts):
    with pytest.raises(ValueError):validate_rule(rule(field,**opts),field)

def test_alias_conflict_and_resolution():
    fields=['Shipper','Consignee'];rules={'Shipper':rule('Shipper',aliases=['SHIPPER/EXPORTER'])}
    assert resolve_alias(' shipper/exporter: ',rules,fields)=='Shipper'
    assert resolve_alias('Unrecognized',rules,fields) is None
    rules['Consignee']=rule('Consignee',aliases=['SHIPPER/EXPORTER'])
    with pytest.raises(ValueError):validate_rules(rules,fields)
    rules['Consignee']=rule('Consignee',aliases=['Shipper'])
    with pytest.raises(ValueError):validate_rules(rules,fields)

def test_roundtrip_and_rejected_write(tmp_path):
    base=next(t for t in default_catalog() if t['id']=='one-standard');orig=copy.deepcopy(base);draft=duplicate_template(base);data=empty_catalog();data['drafts']=[draft];p=tmp_path/'catalog.json'
    write_catalog(p,data);assert read_catalog(p)==data  # old schema without rules
    draft['comparison_rules']={'Gross Weight':rule('Gross Weight',mode='weight',tolerance=.01)};write_catalog(p,data);assert read_catalog(p)==data and base==orig
    clone=duplicate_template(draft);clone['comparison_rules']['Gross Weight']['tolerance']=1;assert draft['comparison_rules']['Gross Weight']['tolerance']==.01
    before=p.read_bytes();draft['comparison_rules']['Unknown']=rule('Unknown')
    with pytest.raises(ValueError):write_catalog(p,data)
    assert p.read_bytes()==before

def test_qt_editor_smoke(monkeypatch):
    monkeypatch.setenv('QT_QPA_PLATFORM','offscreen');pytest.importorskip('PySide6')
    from PySide6.QtWidgets import QApplication
    from docmatch_app.ui.template_manager.comparison_editor import ComparisonRulesEditor
    app=QApplication.instance() or QApplication([]);t=duplicate_template(next(t for t in default_catalog() if t['id']=='one-standard'));ui=ComparisonRulesEditor(None,t)
    ui.field.setCurrentText('Gross Weight');ui.mode.setCurrentIndex(ui.mode.findData('weight'));ui.tolerance.setValue(.01);ui.reference.setPlainText('12.000 KG');ui.examined.setPlainText('12.005 KGS');ui.run_test();assert 'DALAM TOLERANSI' in ui.result.toPlainText();ui.field.setCurrentText('Shipper');assert ui.rules['Gross Weight']['tolerance']==.01
    ui.aliases.setPlainText('SHIPPER/EXPORTER');ui.alias_test.setText('shipper/exporter:');ui.run_alias();assert 'Shipper' in ui.alias_result.text();ui.save();assert 'comparison_rules' not in t
