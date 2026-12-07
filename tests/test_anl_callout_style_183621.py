from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from docmatch_app.annotations.inline_correction_callouts import _should_strike_mark, _leader_distance_limit


def test_anl_fields_use_callout_with_selective_strike():
    group = {'profile': 'waybill_anl', 'field': 'Cargo Description'}
    mark = {'kind': 'Perubahan'}
    assert _should_strike_mark(group, mark) is True
    group['field'] = 'Container & Seal'
    assert _should_strike_mark(group, mark) is True


def test_anl_limits_leader_distance():
    assert _leader_distance_limit({'profile': 'waybill_anl'}) == _leader_distance_limit({'profile': 'waybill_one'})
