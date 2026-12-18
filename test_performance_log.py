import csv
import tempfile
import unittest
from pathlib import Path

from performance_log import append_performance_sample


class PerformanceLogTests(unittest.TestCase):
    def test_new_governor_fields_do_not_crash_csv_writer(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "performance.csv"
            timing = {
                "camera_read_ms": 4.2,
                "face_ms": 17.5,
                "fps_target_min": 22.0,
                "fps_target_max": 38.0,
                "fps_mode": 1,
                "fps_status": "IN RANGE",
                "aux_hands_ms": 3.0,
            }
            result = append_performance_sample(path, 5.0, 31.2, timing)
            self.assertEqual(result, path)
            with path.open(encoding="utf-8", newline="") as source:
                rows = list(csv.DictReader(source))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["fps_target_min"], "22.0")
            self.assertEqual(rows[0]["fps_status"], "IN RANGE")
            self.assertEqual(rows[0]["aux_hands_ms"], "3.0")

    def test_append_same_schema(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "performance.csv"
            timing = {"face_ms": 12.0, "fps_mode": 0}
            append_performance_sample(path, 5, 38, timing)
            append_performance_sample(path, 10, 37, timing)
            with path.open(encoding="utf-8", newline="") as source:
                self.assertEqual(len(list(csv.DictReader(source))), 2)

    def test_old_schema_is_not_corrupted(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "performance.csv"
            path.write_text("elapsed_s,fps,face_ms\n1,30,10\n", encoding="utf-8")
            result = append_performance_sample(path, 5, 32, {"face_ms": 9, "fps_status": "IN RANGE"})
            self.assertNotEqual(result, path)
            with path.open(encoding="utf-8", newline="") as source:
                self.assertEqual(len(list(csv.DictReader(source))), 1)
            with result.open(encoding="utf-8", newline="") as source:
                rows = list(csv.DictReader(source))
            self.assertEqual(rows[0]["fps_status"], "IN RANGE")


if __name__ == "__main__":
    unittest.main()
