"""Read-only release evidence assessment. Never certifies production automatically."""
import argparse, json, platform, sys, hashlib
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[2]
CHECKS=('dynamic_values','new_layout','annotation_only','stage1_stage2','preview_export','source_integrity','classic_simple')
def assess(xml, windows, uat, catalog):
    blockers=[]; result={}
    try:
        root=ET.parse(xml).getroot(); cases=list(root.iter('testcase'))
        failed=sum(c.find('failure') is not None or c.find('error') is not None for c in cases); skipped=sum(c.find('skipped') is not None for c in cases)
        result['regression']={'total':len(cases),'failed':failed,'skipped':skipped,'passed':len(cases)-failed-skipped}
        if len(cases)<806 or failed or skipped: blockers.append('Full regression incomplete or not clean')
    except (OSError,ET.ParseError,TypeError): blockers.append('Full regression evidence missing or invalid')
    try:
        w=json.loads(Path(windows).read_text(encoding='utf-8'))
        if w.get('platform')!='Windows' or w.get('qt_available') is not True or w.get('regression',{}).get('exit_code')!=0 or not w.get('documents') or any(d.get('unchanged') is not True or d.get('error') for d in w['documents']): blockers.append('Windows diagnostics incomplete')
    except (OSError,ValueError,TypeError,AttributeError): blockers.append('Windows diagnostics missing or invalid')
    try:
        u=json.loads(Path(uat).read_text(encoding='utf-8'))
        if u.get('version')!='1.8.38.2.10.1' or not isinstance(u.get('reviewer'),str) or not u['reviewer'].strip() or any(u.get('checks',{}).get(k)!='PASS' for k in CHECKS): blockers.append('Manual UAT incomplete')
    except (OSError,ValueError,TypeError,AttributeError): blockers.append('Manual UAT missing or invalid')
    try:
        sys.path.insert(0,str(ROOT/'src'))
        from docmatch_app.templates.template_catalog import validate_catalog
        raw=Path(catalog).read_bytes(); validate_catalog(json.loads(raw)); result['catalog_sha256']=hashlib.sha256(raw).hexdigest()
        if Path(catalog).read_bytes()!=raw: blockers.append('Catalog changed during audit')
    except Exception as e: blockers.append('Catalog audit unavailable or invalid: '+type(e).__name__)
    return dict(result, status='HOLD' if blockers else 'READY_FOR_MANUAL_REVIEW', blockers=blockers,production_certified=False)
def main():
    p=argparse.ArgumentParser(); p.add_argument('--xml',type=Path); p.add_argument('--windows',type=Path); p.add_argument('--uat',type=Path); p.add_argument('--catalog',type=Path); p.add_argument('--output',type=Path,required=True); a=p.parse_args()
    r=assess(a.xml,a.windows,a.uat,a.catalog)
    with a.output.open('x',encoding='utf-8') as f: json.dump(r,f,indent=2)
    print(r['status']); return int(bool(r['blockers']))
if __name__=='__main__': raise SystemExit(main())
