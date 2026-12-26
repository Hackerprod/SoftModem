"""Select a receive control plan while retaining the existing serial reader."""
import argparse

import collect_probe
from collect_sss import EXTRA, TRACE
from collect_track import TRACK


def main():
    """Limit the selected reset plan to this invocation of the reader."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=("alt", "baseline", "legacy"))
    parser.add_argument("port")
    parser.add_argument("image")
    parser.add_argument("output")
    args = parser.parse_args()
    if args.profile == "alt":
        offsets, schema = (20, -229980) * 3, TRACK
    elif args.profile == "legacy":
        offsets, schema = (16000, 16020) * 3, TRACK
    else:
        offsets, schema = (0, 40), TRACE | EXTRA

    previous = collect_probe.PLAN
    try:
        collect_probe.PLAN = [(offset, "BI") for offset in offsets]
        collect_probe.main(args.port, args.image, args.output, trace_schema=schema)
    finally:
        collect_probe.PLAN = previous


if __name__ == "__main__":
    main()
