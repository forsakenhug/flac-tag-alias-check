from io import BytesIO
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from flac_tag_alias_check import audit, read_tags

def block(kind, payload):
    return bytes([kind]) + len(payload).to_bytes(3, "big") + payload

def packet(*values):
    p = struct.pack("<II", 0, len(values))
    for value in values:
        encoded = value.encode("utf-8")
        p += struct.pack("<I", len(encoded)) + encoded
    return p

def fixture(*values):
    return b"fLaC" + block(0, bytes(34)) + block(132, packet(*values))

def check(*values):
    return audit(read_tags(BytesIO(fixture(*values))))

class Aliases(unittest.TestCase):
    def test_alias_only_is_visible(self):
        report = check("totaltracks=12", "TOTALDISCS=2", "YEAR=1999")
        self.assertEqual(report["track_total"]["preferred"], "TOTALTRACKS")
        self.assertEqual(report["disc_total"]["fields"], {"TOTALDISCS": ["2"]})
        self.assertFalse(report["year"]["conflict"])

    def test_stale_track_total(self):
        row = check("totaltracks=12", "TRACKTOTAL=15")["track_total"]
        self.assertTrue(row["conflict"])
        self.assertEqual(row["preferred"], "TRACKTOTAL")

    def test_same_number_and_same_year_are_not_conflicts(self):
        report = check("TRACKTOTAL=012", "TOTALTRACKS=12", "DATE=1999-09-07", "YEAR=1999")
        self.assertFalse(any(r["conflict"] for r in report.values()))

    def test_duplicate_key_contradiction(self):
        row = check("totaldiscs=2", "TOTALDISCS=3")["disc_total"]
        self.assertTrue(row["conflict"])
        self.assertEqual(row["fields"]["TOTALDISCS"], ["2", "3"])

    def test_unknown_date_is_not_a_guess(self):
        self.assertTrue(check("DATE=1999-99-99")["year"]["unrecognized"])

    def test_invalid_streams(self):
        for raw in (fixture("TOTALTRACKS=12")[:-1],
                    b"OggS" + fixture()[4:],
                    b"fLaC" + block(0, bytes(34)) + block(4, packet()) + block(132, packet())):
            with self.assertRaises(ValueError):
                read_tags(BytesIO(raw))

    def test_cli_and_no_write(self):
        cli = Path(__file__).with_name("flac_tag_alias_check.py")
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "fixture.flac"
            for expected, raw in [(0, fixture("TOTALTRACKS=12")),
                                  (1, fixture("TOTALTRACKS=12", "TRACKTOTAL=15")),
                                  (2, fixture("YEAR=unknown"))]:
                f.write_bytes(raw)
                output = subprocess.run([sys.executable, "-B", str(cli), str(f)], capture_output=True)
                self.assertEqual(output.returncode, expected, output.stderr)
                self.assertEqual(f.read_bytes(), raw)

if __name__ == "__main__":
    unittest.main()
