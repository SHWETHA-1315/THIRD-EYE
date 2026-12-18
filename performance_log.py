"""Fault-isolated CSV logging for non-critical performance diagnostics."""
import csv
from pathlib import Path


def append_performance_sample(path, elapsed_s, measured_fps, timing):
    """Append one sample using every timing key, avoiding DictWriter extras errors.

    If a pre-existing CSV has a different schema, write to a versioned sibling
    instead of corrupting rows or interrupting the camera loop.
    """
    path = Path(path)
    row = {
        "elapsed_s": round(float(elapsed_s), 1),
        "fps": round(float(measured_fps), 1),
        **{key: timing[key] for key in sorted(timing)},
    }
    fields = list(row.keys())

    if path.exists() and path.stat().st_size:
        with path.open("r", encoding="utf-8", newline="") as existing:
            old_fields = next(csv.reader(existing), [])
        if old_fields != fields:
            base = path.with_name(f"{path.stem}-v2{path.suffix}")
            candidate = base
            index = 3
            while candidate.exists():
                with candidate.open("r", encoding="utf-8", newline="") as existing:
                    candidate_fields = next(csv.reader(existing), [])
                if candidate_fields == fields:
                    break
                candidate = path.with_name(f"{path.stem}-v{index}{path.suffix}")
                index += 1
            path = candidate

    is_new = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        if is_new:
            writer.writeheader()
        writer.writerow(row)
    return path
