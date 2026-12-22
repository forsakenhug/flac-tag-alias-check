"""Read native FLAC tags and report conflicting aliases without editing files."""
import argparse
from datetime import date
from io import BytesIO
import json
from pathlib import Path
import re
import sys

GROUPS = {
    "track_total": ("TRACKTOTAL", "TOTALTRACKS"),
    "disc_total": ("DISCTOTAL", "TOTALDISCS"),
    "year": ("DATE", "YEAR"),
}
KEYS = {key for group in GROUPS.values() for key in group}

def take(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise ValueError("truncated FLAC metadata")
    return data

def packet(data):
    stream = BytesIO(data)
    def size():
        return int.from_bytes(take(stream, 4), "little")
    take(stream, size()).decode("utf-8")
    count = size()
    if count > (len(data) - stream.tell()) // 4:
        raise ValueError("invalid comment count")
    selected = {}
    for _ in range(count):
        entry = take(stream, size()).decode("utf-8")
        key, sep, value = entry.partition("=")
        if not sep or not re.fullmatch(r"[ -<>-}]+", key):
            raise ValueError("invalid Vorbis comment field")
        key = key.upper()
        if key in KEYS:
            selected.setdefault(key, []).append(value)
    if stream.read(1):
        raise ValueError("extra bytes after FLAC comments")
    return selected

def read_tags(stream):
    if take(stream, 4) != b"fLaC":
        raise ValueError("expected a native FLAC stream")
    file_end = stream.seek(0, 2)
    stream.seek(4)
    tags = None
    first = True
    while True:
        header = take(stream, 4)
        kind = header[0] & 127
        length = int.from_bytes(header[1:], "big")
        if (first and (kind, length) != (0, 34)) or kind == 127:
            raise ValueError("invalid FLAC metadata header")
        first = False
        if stream.tell() + length > file_end:
            raise ValueError("truncated FLAC metadata block")
        if kind == 4:
            if tags is not None:
                raise ValueError("multiple Vorbis comment blocks")
            tags = packet(take(stream, length))
        else:
            stream.seek(length, 1)
        if header[0] & 128:
            return tags or {}

def normalized(group, value):
    if group != "year":
        if re.fullmatch(r"[0-9]+", value) and (number := value.lstrip("0")):
            return number
        return None
    if not re.fullmatch(r"[0-9]{4}(?:-[0-9]{2}(?:-[0-9]{2})?)?", value):
        return None
    try:
        date.fromisoformat(value + {4: "-01-01", 7: "-01", 10: ""}[len(value)])
    except ValueError:
        return None
    return value[:4]

def audit(tags):
    report = {}
    for group, names in GROUPS.items():
        values = {key: tags[key] for key in names if key in tags}
        if values:
            normalized_values = [normalized(group, v) for rows in values.values() for v in rows]
            report[group] = {
                "fields": values,
                "preferred": next(iter(values)),
                "conflict": len({v for v in normalized_values if v is not None}) > 1,
                "unrecognized": None in normalized_values,
            }
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    try:
        with args.path.open("rb") as stream:
            report = audit(read_tags(stream))
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    if any(row["conflict"] for row in report.values()):
        return 1
    return 2 if any(row["unrecognized"] for row in report.values()) else 0

if __name__ == "__main__":
    sys.exit(main())
