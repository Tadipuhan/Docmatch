import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_opt_in_profiling_preserves_result(tmp_path):
    code = """
import hashlib, pickle
from pathlib import Path
from docmatch_app.core.comparison.background_worker import execute
from docmatch_app.utils.performance import report
import json
p = Path('tests/fixtures')
result = execute(((str(p/'ANL_CNC_CMA_A_Surat_Naratif.pdf'), str(p/'ANL_CNC_CMA_B_Tabel_Konfirmasi.pdf')), {'profile':'waybill_anl'}))
print(json.dumps({'digest':hashlib.sha256(repr(result).encode()).hexdigest(), 'report':report()}))
"""
    env = dict(os.environ, PYTHONPATH=str(ROOT/'src'), PYTHONHASHSEED='0', DOCMATCH_PROFILE_DIR=str(tmp_path))
    def run(enabled):
        env['DOCMATCH_PROFILE'] = str(enabled)
        output = subprocess.check_output([sys.executable, '-c', code], cwd=ROOT, env=env, text=True)
        return json.loads(output.splitlines()[-1])
    off, on = run(0), run(1)
    assert off['digest'] == on['digest']
    assert not off['report']['functions']
    rows = on['report']['functions']
    assert rows['comparison.waybill_rules.compare_waybills']['calls'] == 1
    assert rows['comparison.background_worker.execute']['calls'] == 1
    assert all(v['errors'] == 0 for v in rows.values())
