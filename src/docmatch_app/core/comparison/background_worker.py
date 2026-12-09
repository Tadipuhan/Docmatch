"""Isolated Waybill comparison process. Internal trusted IPC only."""
import pickle
import os
import tempfile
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
    target = directory / "result.pkl"
    target.unlink(missing_ok=True)
    try:
        with (directory / "request.pkl").open("rb") as stream:
            request = pickle.load(stream)
        result = (True, execute(request))
    except Exception as exc:
        result = (False, str(exc))
    # Publish only complete results; a serialization failure must not leave a partial pickle.
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=directory, prefix=".result-", delete=False) as stream:
            temporary = Path(stream.name)
            pickle.dump(result, stream)
        os.replace(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return 0
