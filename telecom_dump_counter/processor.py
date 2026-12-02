import csv
import os
import sqlite3

BATCH_SIZE = 50000
UPDATE_INTERVAL = 50000
MAX_FILTER_VALUES = 50000


def detect_required_columns(headers):
    """Find required data columns by header name, not by fixed position."""
    normalized = {}
    for index, header in enumerate(headers):
        key = " ".join(header.strip().casefold().split())
        if key in normalized:
            raise ValueError(f"Duplicate column header found: {header}")
        normalized[key] = index

    required = {
        "MSISDN": "msisdn",
        "Campaign Name": "campaign name",
        "Offer Name": "offer name",
    }

    missing = [name for name, key in required.items() if key not in normalized]
    if missing:
        raise ValueError(
            "Required column header(s) not found: " + ", ".join(missing) +
            "\n\nThe CSV can contain any number of columns, but these headers "
            "are required for taker counting."
        )

    return {
        "msisdn": normalized["msisdn"],
        "campaign": normalized["campaign name"],
        "offer": normalized["offer name"],
    }


def load_distinct_values(input_path, filter_index):
    """Read distinct, non-empty values from the selected CSV column."""
    values = set()

    with open(input_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file)
        header = next(reader, None)

        if header is None:
            raise ValueError("The input CSV is empty.")

        detect_required_columns(header)

        if filter_index >= len(header):
            raise ValueError("The selected filter column does not exist in this CSV.")

        for row_number, row in enumerate(reader, start=2):
            if len(row) != len(header):
                raise ValueError(
                    f"Invalid column count at data row {row_number}. "
                    f"Expected {len(header)}, found {len(row)}."
                )

            value = row[filter_index]
            if value:
                values.add(value)

                if len(values) > MAX_FILTER_VALUES:
                    raise ValueError(
                        f"This field contains more than {MAX_FILTER_VALUES:,} distinct values.\n"
                        "Choose a field with fewer distinct values."
                    )

    return sorted(values, key=str.casefold)


def process_csv(input_path, output_path, filter_index, filter_values,
                filter_header, progress_callback=None, status_callback=None):
    """
    Count unique MSISDNs by Campaign Name, Offer Name and selected filter value.
    Matching is case-insensitive and ignores surrounding whitespace.
    """
    db_path = output_path + ".processing.db"
    conn = None

    try:
        normalized_values = {value.strip().casefold() for value in filter_values}

        conn = sqlite3.connect(db_path)
        conn.execute("PRAGMA journal_mode = OFF")
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute("PRAGMA temp_store = FILE")
        conn.execute("PRAGMA cache_size = -64000")

        conn.execute("""
            CREATE TABLE unique_takers (
                campaign TEXT NOT NULL,
                offer TEXT NOT NULL,
                filtered_value TEXT NOT NULL,
                msisdn TEXT NOT NULL,
                PRIMARY KEY (campaign, offer, filtered_value, msisdn)
            ) WITHOUT ROWID
        """)
        conn.commit()

        file_size = os.path.getsize(input_path)
        processed = matched = inserted = 0
        batch = []

        with open(input_path, "r", encoding="utf-8-sig", newline="") as file:
            reader = csv.reader(file)
            header = next(reader, None)

            if header is None:
                raise ValueError("The input CSV is empty.")

            column_indices = detect_required_columns(header)
            if filter_index >= len(header):
                raise ValueError("The selected filter column does not exist in this CSV.")

            for row in reader:
                processed += 1

                if len(row) != len(header):
                    raise ValueError(
                        f"Invalid column count at data row {processed + 1}. "
                        f"Expected {len(header)}, found {len(row)}."
                    )

                filtered_value = row[filter_index]
                if filtered_value.strip().casefold() not in normalized_values:
                    continue

                matched += 1
                msisdn = row[column_indices["msisdn"]]
                campaign = row[column_indices["campaign"]]
                offer = row[column_indices["offer"]]

                if msisdn == "":
                    continue

                batch.append((campaign, offer, filtered_value, msisdn))

                if len(batch) >= BATCH_SIZE:
                    before = conn.total_changes
                    conn.executemany(
                        "INSERT OR IGNORE INTO unique_takers VALUES (?, ?, ?, ?)",
                        batch
                    )
                    inserted += conn.total_changes - before
                    conn.commit()
                    batch.clear()

                if processed % UPDATE_INTERVAL == 0 and progress_callback:
                    percentage = min(99, (file.buffer.tell() / file_size) * 100)
                    progress_callback(percentage, processed, matched)

            if batch:
                before = conn.total_changes
                conn.executemany(
                    "INSERT OR IGNORE INTO unique_takers VALUES (?, ?, ?, ?)",
                    batch
                )
                inserted += conn.total_changes - before
                conn.commit()

        if status_callback:
            status_callback("Generating final output...")

        with open(output_path, "w", encoding="utf-8-sig", newline="") as output:
            writer = csv.writer(output)
            writer.writerow([
                "Campaign Name", "Offer Name", filter_header, "TG/Taker Count"
            ])

            cursor = conn.execute("""
                SELECT campaign, offer, filtered_value, COUNT(*)
                FROM unique_takers
                GROUP BY campaign, offer, filtered_value
                ORDER BY campaign, offer, filtered_value
            """)

            combinations = 0
            while True:
                records = cursor.fetchmany(10000)
                if not records:
                    break
                writer.writerows(records)
                combinations += len(records)

        conn.close()
        conn = None
        os.remove(db_path)

        return {
            "processed": processed,
            "matched": matched,
            "unique_takers": inserted,
            "combinations": combinations,
            "output_path": output_path,
        }

    except Exception:
        if conn is not None:
            conn.close()
        raise
