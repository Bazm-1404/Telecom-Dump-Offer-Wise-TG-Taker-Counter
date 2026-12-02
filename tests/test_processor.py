import csv
import tempfile
import unittest
from pathlib import Path

from telecom_dump_counter.processor import (
    detect_required_columns,
    load_distinct_values,
    process_csv,
)


class ProcessorTests(unittest.TestCase):
    def test_detect_required_columns_ignores_case_and_spacing(self):
        result = detect_required_columns(["MSISDN", " campaign   name ", "OFFER NAME"])
        self.assertEqual(result, {"msisdn": 0, "campaign": 1, "offer": 2})

    def test_detect_required_columns_reports_missing_headers(self):
        with self.assertRaises(ValueError):
            detect_required_columns(["MSISDN", "Campaign Name"])

    def test_distinct_values(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.csv"
            with source.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["MSISDN", "Campaign Name", "Offer Name", "Group"])
                writer.writerows([
                    ["1", "Campaign A", "Offer A", "TG"],
                    ["2", "Campaign A", "Offer A", "Taker"],
                    ["3", "Campaign A", "Offer A", "TG"],
                ])
            self.assertEqual(set(load_distinct_values(str(source), 3)), {"TG", "Taker"})

    def test_process_counts_unique_msisdn_case_insensitively(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.csv"
            output = Path(folder) / "output.csv"
            with source.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["MSISDN", "Campaign Name", "Offer Name", "Group"])
                writer.writerows([
                    ["1", "Campaign A", "Offer A", "TG"],
                    ["1", "Campaign A", "Offer A", "TG"],
                    ["2", "Campaign A", "Offer A", "TG"],
                    ["3", "Campaign A", "Offer A", "Taker"],
                ])

            result = process_csv(
                str(source), str(output), 3, ["tg"], "Group"
            )
            self.assertEqual(result["unique_takers"], 2)
            with output.open(newline="", encoding="utf-8-sig") as file:
                rows = list(csv.reader(file))
            self.assertEqual(rows[1], ["Campaign A", "Offer A", "TG", "2"])


if __name__ == "__main__":
    unittest.main()
