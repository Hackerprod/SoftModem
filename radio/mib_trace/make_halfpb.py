# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generate the half correction control from the unchanged drift receiver."""
import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile

SOURCE = Path(__file__).resolve().with_name("driftpb_main.c")


def generate(source):
    """Check every edit before replacing the staging file."""
    edits = (
        ("    float first;\n", ""),
        ("    if (state->count == drift_window) state->first = cfo[2];\n", ""),
        ("    cfo[3] = cfo[0] + (cfo[2] - state->first);",
         """    cfo[3] = cfo[0] + 0.5f * (cfo[2] - cfo[0]);
    /* Classify the unrounded median only when the window is complete. */
    r->high = cfo[2] >= 2450.0f;"""),
        ("int med_mhz, delta_mhz;", "int med_mhz, half_mhz, high;"),
        ("r->delta_mhz =", "r->half_mhz ="),
        (" delta_mhz=%d fstd=", " half_mhz=%d high=%d fstd="),
        ("r->delta_mhz, r->fstd", "r->half_mhz, r->high, r->fstd"),
        (".delta_mhz = INT_MIN,", ".half_mhz = INT_MIN, .high = 0,"),
    )
    for old, new in edits:
        if source.count(old) != 1:
            raise ValueError(f"Unexpected drift receiver layout at {old!r}")
        source = source.replace(old, new)
    if "state->first" in source or "delta_mhz" in source:
        raise ValueError("Obsolete drift fields remain")
    return source


def main():
    """Write only the requested staging app_main.c after successful validation."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.name != "app_main.c" or target.resolve().parent == SOURCE.parent or target.is_symlink():
        parser.error("Expected a separate staging app_main.c")
    content = generate(SOURCE.read_text(encoding="ascii"))
    with NamedTemporaryFile(dir=target.parent, delete=False) as temporary:
        path = Path(temporary.name)
    try:
        path.write_bytes(content.encode("ascii"))
        path.replace(target)
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
