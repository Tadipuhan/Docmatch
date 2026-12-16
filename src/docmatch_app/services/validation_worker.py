"""Isolated template validation worker, private JSON IPC."""
import json
from pathlib import Path
def main(request,response):
    from docmatch_app.templates.template_validation import validate_sample
    try:
        path,template,expected,output,*options=json.loads(Path(request).read_text(encoding='utf-8'))
        payload=dict(ok=True,report=validate_sample(Path(path),template,expected,Path(output),extraction_only=bool(options and options[0])))
    except Exception as exc:
        payload=dict(ok=False,error=str(exc))
    target=Path(response);temp=target.with_suffix('.tmp')
    temp.write_text(json.dumps(payload,ensure_ascii=False),encoding='utf-8');temp.replace(target)
