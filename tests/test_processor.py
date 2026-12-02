import csv
import os
import tempfile
import unittest

from telecom_dump_counter.processor import (
    detect_required_columns,
    load_distinct_values,
    process_csv,
)


class RequiredColumnsTests(unittest.TestCase):
    def test_header_matching_ignores_case_and_repeated_whitespace(self):
        indexes = detect_required_columns(
            [" msisdn ", "CAMPAIGN   NAME", "Offer Name", "Region"]
        )
        self.assertEqual(indexes, {"msisdn": 0, "campaign": 1, "offer": 2})

    def test_duplicate_normalized_headers_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate column header"):
            detect_required_columns(
                ["MSISDN", " msisdn ", "Campaign Name", "Offer Name"]
            )

    def test_missing_required_header_is_reported(self):
        with self.assertRaisesRegex(ValueError, "Offer Name"):
            detect_required_columns(["MSISDN", "Campaign Name"])


class CsvProcessingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.input_path = os.path.join(self.temp_dir.name, "dump.csv")
        self.output_path = os.path.join(self.temp_dir.name, "summary.csv")
        with open(self.input_path, "w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output)
            writer.writerow(["MSISDN", "Campaign Name", "Offer Name", "Region"])
            writer.writerows([
                ["111", "Spring", "Welcome", "North"],
                ["111", "Spring", "Welcome", "North"],
                ["222", "Spring", "Welcome", "North"],
                ["111", "Spring", "Welcome", "South"],
                ["", "Spring", "Welcome", "North"],
                ["333", "Summer", "Bonus", "East"],
            ])

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_distinct_values_are_sorted_and_non_empty(self):
        self.assertEqual(
            load_distinct_values(self.input_path, 3),
            ["East", "North", "South"],
        )

    def test_counts_unique_msisdns_by_campaign_offer_and_source_value(self):
        result = process_csv(
            self.input_path,
            self.output_path,
            3,
            [" north ", "SOUTH"],
            "Region",
        )

        self.assertEqual(result.processed_rows, 6)
        self.assertEqual(result.matching_rows, 5)
        self.assertEqual(result.unique_taker_records, 3)
        self.assertEqual(result.combinations, 2)

        with open(self.output_path, "r", encoding="utf-8-sig", newline="") as source:
            rows = list(csv.reader(source))
        self.assertEqual(
            rows,
            [
                ["Campaign Name", "Offer Name", "Region", "TG/Taker Count"],
                ["Spring", "Welcome", "North", "2"],
                ["Spring", "Welcome", "South", "1"],
            ],
        )
        self.assertFalse(os.path.exists(self.output_path + ".processing.db"))

    def test_invalid_row_width_reports_data_row_number(self):
        with open(self.input_path, "a", encoding="utf-8", newline="") as output:
            output.write("444,Spring\n")
        with self.assertRaisesRegex(ValueError, "data row 8"):
            process_csv(
                self.input_path,
                self.output_path,
                3,
                ["North"],
                "Region",
            )


if __name__ == "__main__":
    unittest.main()
