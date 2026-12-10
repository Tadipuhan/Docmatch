"""Stable display hierarchy for stage-one findings (not export IDs)."""
from collections import defaultdict

def finding_labels(diffs):
    groups = defaultdict(list)
    for index, diff in enumerate(diffs):
        groups[diff.field or "Lainnya"].append(index)
    return {index: (f"{indices[0]+1}.{ordinal}" if len(indices)>1 else str(index+1))
            for indices in groups.values() for ordinal,index in enumerate(indices,1)}

def ordered_locations(marks, finding_id):
    return sorted((m for m in marks if m.get("id")==finding_id),
                  key=lambda m: (m["page"], m["rect"][1], m["rect"][0]))
