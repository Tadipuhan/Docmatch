import copy
import os
import pytest
from test_template_validation_183663 import sample
from docmatch_app.templates.template_validation import validate_sample, passed_record

@pytest.mark.parametrize("fault",["rows","review","errors","preview","identity","expected"])
def test_incomplete_evidence_rejected(sample,fault):
    p,t,out=sample
    r=validate_sample(p,t,{"Shipper":"COMPANY ABC","Invoice Number":"INV123"},out)
    assert r["ready"]
    assert passed_record(r,t,True)
    if fault=="rows":r["rows"].pop()
    elif fault=="review":r["reviews"]=1
    elif fault=="errors":r["errors"]=1
    elif fault=="preview":r["preview"]=False
    elif fault=="identity":r["template_id"]="other"
    elif fault=="expected":r["rows"][0]["expected"]=None
    with pytest.raises(ValueError):passed_record(r,t,True)

def test_hardlink_source_protected(sample):
    p,t,out=sample
    try:os.link(p,out)
    except OSError:pytest.skip("hardlinks unavailable")
    before=p.read_bytes()
    with pytest.raises(ValueError):validate_sample(p,t,{},out)
    assert p.read_bytes()==before
