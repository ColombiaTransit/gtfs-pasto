import struct
import unittest
from audit_ruti_realtime import hbc_strings, crosswalk


class AuditTests(unittest.TestCase):
    def test_string_table(self):
        blob = bytearray(135)
        blob[:8] = bytes.fromhex("c61fbc03c103191f")
        struct.pack_into("<I", blob, 8, 96)
        struct.pack_into("<8I", blob, 32, len(blob), 0, 0, 0, 0, 1, 0, 3)
        struct.pack_into("<I", blob, 128, 3 << 24)
        blob[132:] = b"abc"
        self.assertEqual(list(hbc_strings(blob)), ["abc"])

    def test_invalid_bundle(self):
        with self.assertRaises(ValueError):
            list(hbc_strings(b"invalid"))

    def test_crosswalk(self):
        p = [{"pattern_id": "p", "route_id": "C01", "stop_id": "s"},
             {"pattern_id": "q", "route_id": "C01", "stop_id": "missing"},
             {"pattern_id": "q", "route_id": "C02", "stop_id": "s"}]
        out = crosswalk(p, [{"route_id": "C01"}, {"route_id": "C02"}], [{"stop_id": "s"}])
        self.assertEqual(out["pattern_to_route"], {"p": "C01"})
        self.assertEqual(out["invalid_or_ambiguous_patterns"], ["q"])
        self.assertEqual(out["missing_stop_ids"], ["missing"])


if __name__ == "__main__":
    unittest.main()
