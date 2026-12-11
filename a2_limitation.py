import argparse
import csv
import json
from datetime import date, datetime, timedelta


OUTPUT_COLUMNS = (
    "case_id",
    "appeal_type",
    "order_date",
    "excluded_days",
    "raw_last_day",
    "deadline",
    "status",
    "day_count",
    "note",
)


def parse_order_date(text):
    """Read a DD-MM-YYYY date. An empty field returns None."""
    text = text.strip()
    if not text:
        return None

    parsed = datetime.strptime(text, "%d-%m-%Y").date()

    # strptime accepts single-digit days and months. The input requires two.
    expected = f"{parsed.day:02d}-{parsed.month:02d}-{parsed.year:04d}"
    if text != expected:
        raise ValueError("Expected DD-MM-YYYY")

    return parsed


def calculate_deadline(order_date, allowed_days, copy_days, holidays):
    """Return the raw last day and the first open day on or after it."""
    raw_last_day = order_date + timedelta(days=allowed_days + copy_days)
    deadline = raw_last_day

    while True:
        is_sunday = deadline.weekday() == 6
        is_second_saturday = deadline.weekday() == 5 and 8 <= deadline.day <= 14

        if is_sunday or is_second_saturday or deadline in holidays:
            deadline += timedelta(days=1)
        else:
            return raw_last_day, deadline


def evaluate_order(row, rules, holidays, today):
    """Validate one input row and return its output fields."""
    appeal_type = row["appeal_type"].strip()

    result = dict.fromkeys(OUTPUT_COLUMNS, "")
    result["case_id"] = row["case_id"]
    result["appeal_type"] = appeal_type
    result["status"] = "DATA_ERROR"

    # Preserve a valid order date in the output even if another field fails.
    try:
        order_date = parse_order_date(row["order_date"])
    except ValueError:
        order_date = None

    if order_date is not None:
        result["order_date"] = order_date.isoformat()

    if appeal_type not in rules:
        result["note"] = "UNKNOWN_APPEAL_TYPE"
        return result

    if order_date is None:
        result["note"] = "BAD_DATE"
        return result

    try:
        applied = parse_order_date(row["copy_applied_on"])
        ready = parse_order_date(row["copy_ready_on"])
        filed = parse_order_date(row["filed_on"])
    except ValueError:
        result["note"] = "BAD_DATE"
        return result

    if (applied is None) != (ready is None):
        result["note"] = "COPY_DATES_INCOMPLETE"
        return result

    copy_days = 0
    if applied is not None and ready is not None:
        if applied < order_date or ready < applied:
            result["note"] = "COPY_DATES_INVALID"
            return result

        # Both the application date and the ready date count.
        copy_days = (ready - applied).days + 1

    if filed is not None and filed < order_date:
        result["note"] = "FILED_BEFORE_ORDER"
        return result

    raw_last_day, deadline = calculate_deadline(
        order_date, rules[appeal_type], copy_days, holidays
    )

    if filed is None:
        comparison_date = today
        status = "OPEN" if today <= deadline else "EXPIRED"
    else:
        comparison_date = filed
        status = "IN_TIME" if filed <= deadline else "DELAYED"

    result.update(
        excluded_days=copy_days,
        raw_last_day=raw_last_day.isoformat(),
        deadline=deadline.isoformat(),
        status=status,
        day_count=abs((deadline - comparison_date).days),
    )
    return result


def main():
    parser = argparse.ArgumentParser(description="Calculate appeal deadlines.")
    parser.add_argument("--orders", required=True)
    parser.add_argument("--holidays", required=True)
    parser.add_argument("--rules", required=True)
    parser.add_argument("--today", required=True, type=date.fromisoformat)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    with open(args.rules, encoding="utf-8-sig") as file:
        rules = json.load(file)

    with open(args.holidays, encoding="utf-8-sig", newline="") as file:
        holidays = {
            date.fromisoformat(row["date"].strip())
            for row in csv.DictReader(file)
        }

    with (
        open(args.orders, encoding="utf-8-sig", newline="") as source,
        open(args.output, "w", encoding="utf-8", newline="") as output,
    ):
        reader = csv.DictReader(source)
        writer = csv.DictWriter(output, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()

        for row in reader:
            result = evaluate_order(row, rules, holidays, args.today)
            writer.writerow(result)


if __name__ == "__main__":
    main()