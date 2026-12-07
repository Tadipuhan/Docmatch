import time, statistics, tempfile, fitz, hashlib
from pathlib import Path
from docmatch_app.documents.references.pl_si_reference import extract_pl_si,additional_claims
from docmatch_app.core.comparison.waybill_rules import compare_waybills
from docmatch_app.annotations.matched_values import match_marks
from docmatch_app.annotations.inline_correction_callouts import write_inline_corrections
si,pl,swb=[Path('/mnt/data')/n for n in ('SI_26BX7CL1.pdf','PL_26BX7CL1.pdf','SWB_26BX7CL1 (DRAFT).pdf')]
ref,_=extract_pl_si(si,pl); matches=[]
diffs,locs=compare_waybills(None,swb,profile='waybill_maersk',reference_records=ref,matched_locations=matches); additional_claims(swb,'waybill_maersk',ref,matched_locations=matches)
d=diffs[0]; hits=locs[0][1]['hits']; marks=[dict(h,id=1) for h in hits]
pair=dict(id=1,kind=d.kind,old=d.examined_text,new=d.reference_text,address=True,full_reference=d.reference_text)
group=dict(page=0,field=d.field,numbers=[1],text=d.reference_text,anchor=list(fitz.Rect(hits[0]['rect'])),profile='waybill_maersk',key=d.field,strike_pairs=[pair]); times=[]
import inspect
kw={'preview_only':True} if 'preview_only' in inspect.signature(write_inline_corrections).parameters else {}
with tempfile.TemporaryDirectory() as tmp:
 for i in range(6):
  t=time.perf_counter()
  with fitz.open(swb) as doc: write_inline_corrections(doc,[group],marks,Path(tmp)/'out.pdf',match_checks=match_marks(matches,side='exam'),**kw)
  times.append(time.perf_counter()-t)
 with fitz.open(Path(tmp)/'out.pdf') as doc: print('median',statistics.median(times[1:]),'pixels', [hashlib.sha256(p.get_pixmap(matrix=fitz.Matrix(2,2)).samples).hexdigest() for p in doc])
