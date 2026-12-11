import argparse
import csv
import json
import re
from collections import Counter


REASONS = (
    "MISSING_TYPE",
    "UNKNOWN_TYPE",
    "BAD_NUMBER_YEAR",
    "BAD_YEAR_FORMAT",
    "NUMBER_ZERO",
    "YEAR_OUT_OF_RANGE",
)

OUTPUT_COLUMNS = ("id", "raw_case_no", "bench", "canonical", "status", "reason")


def type_key(text):
    """Turn a case-type spelling into a key used for matching."""
    words = re.findall(r"[A-Z]+", text.upper())
    return "".join(word for word in words if word not in {"NO", "NUMBER", "OF"})


def load_types(path):
    """Map each spelling in the supplied JSON file to its official code."""
    with open(path, encoding="utf-8-sig") as file:
        case_types = json.load(file)

    lookup = {}
    for code, aliases in case_types.items():
        for name in [code, *aliases]:
            lookup[type_key(name)] = code
    return lookup


def normalize_case(raw_case_no, type_lookup):
    """Return (canonical, reason). Stop at the first failed rule."""
    key = type_key(raw_case_no)
    if not key:
        return "", "MISSING_TYPE"
    if key not in type_lookup:
        return "", "UNKNOWN_TYPE"

    digit_groups = re.findall(r"[0-9]+", raw_case_no)
    if len(digit_groups) != 2:
        return "", "BAD_NUMBER_YEAR"

    number_text, year_text = digit_groups
    if len(year_text) not in (2, 4):
        return "", "BAD_YEAR_FORMAT"

    # Removing leading zeros also makes an all-zero number empty.
    number = number_text.lstrip("0")
    if not number:
        return "", "NUMBER_ZERO"

    year = int(year_text)
    if len(year_text) == 2:
        year += 2000 if year <= 26 else 1900

    if not 1950 <= year <= 2026:
        return "", "YEAR_OUT_OF_RANGE"

    return f"{type_lookup[key]}/{number}/{year}", ""


def main():
    parser = argparse.ArgumentParser(description="Normalize court case numbers.")
    parser.add_argument("--input", required=True)
    parser.add_argument("--types", required=True)
    parser.add_argument("--out-csv", required=True)
    parser.add_argument("--out-json", required=True)
    args = parser.parse_args()

    type_lookup = load_types(args.types)
    counts = Counter()
    groups = {}

    with (
        open(args.input, encoding="utf-8-sig", newline="") as source,
        open(args.out_csv, "w", encoding="utf-8", newline="") as output,
    ):
        reader = csv.DictReader(source)
        writer = csv.DictWriter(output, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()

        for row in reader:
            bench = " ".join(row["bench"].split()).upper()
            canonical, reason = normalize_case(row["raw_case_no"], type_lookup)
            status = "INVALID" if reason else "VALID"

            writer.writerow({
                "id": row["id"],
                "raw_case_no": row["raw_case_no"],
                "bench": bench,
                "canonical": canonical,
                "status": status,
                "reason": reason,
            })

            counts[reason or "VALID"] += 1
            if status == "VALID":
                group_key = (bench, canonical)
                groups.setdefault(group_key, []).append(int(row["id"]))

    # Dictionary order preserves the first appearance of each group.
    duplicates = []
    for (bench, canonical), ids in groups.items():
        if len(ids) >= 2:
            duplicates.append({
                "bench": bench,
                "canonical": canonical,
                "ids": ids,
            })

    with open(args.out_json, "w", encoding="utf-8") as output:
        json.dump(duplicates, output, indent=2)
        output.write("\n")

    print("VALID", counts["VALID"])
    for reason in REASONS:
        print(reason, counts[reason])


if __name__ == "__main__":
    main()