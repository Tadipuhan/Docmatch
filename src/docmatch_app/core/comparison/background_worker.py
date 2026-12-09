"""Isolated Waybill comparison process. Internal trusted IPC only."""
import pickle
from pathlib import Path

DIAGNOSTICS = ("GSL_SKIPPED_FIELDS", "GSL_DIAGNOSTICS", "REFERENCE_NEEDS_REVIEW",
               "REFERENCE_EXTRACTION_DIAGNOSTICS")

from docmatch_app.utils.performance import measure as _perf_measure

@_perf_measure("comparison.background_worker.execute")
def execute(request):
    from docmatch_app.core.comparison import waybill_rules as rules
    matched = []
    args, kwargs = request
    diffs, locations = rules.compare_waybills(*args, **kwargs, matched_locations=matched)
    return diffs, locations, matched, {name: getattr(rules, name) for name in DIAGNOSTICS}

def main(directory):
    directory = Path(directory)
    try:
        with (directory / "request.pkl").open("rb") as stream:
            request = pickle.load(stream)
        result = (True, execute(request))
    except Exception as exc:
        result = (False, str(exc))
    with (directory / "result.pkl").open("wb") as stream:
        pickle.dump(result, stream)
    return 0
