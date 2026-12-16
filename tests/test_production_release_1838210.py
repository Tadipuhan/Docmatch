from scripts.qa.production_release import assess

def test_missing_evidence_holds():
    r=assess(None,None,None,None)
    assert r['status']=='HOLD' and not r['production_certified'] and len(r['blockers'])==4

def test_skipped_regression_holds(tmp_path):
    p=tmp_path/'r.xml'; p.write_text('<testsuite><testcase><skipped/></testcase></testsuite>')
    r=assess(p,None,None,None)
    assert r['regression']==dict(total=1,failed=0,skipped=1,passed=0)
    assert r['status']=='HOLD'
