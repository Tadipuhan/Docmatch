"""Summarize available reports without treating missing evidence as passing."""
import json, xml.etree.ElementTree as ET
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
def main():
    report={}
    for name in ("full_regression_results.xml","curated_regression_results.xml"):
        p=ROOT/name
        if not p.exists(): report[name]={"status":"missing"}; continue
        root=ET.parse(p).getroot()
        suites=[root] if root.tag=="testsuite" else list(root.findall("testsuite"))
        report[name]={k:sum(int(s.get(k,0)) for s in suites) for k in ("tests","failures","errors","skipped")}
    for name in ("regression_benchmark_results.json","preview_regression_results.json"):
        p=ROOT/name
        report[name]=json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"status":"missing"}
    (ROOT/"consolidated_regression_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
if __name__=="__main__": main()
