import argparse
import json
import re
from datetime import datetime
from pathlib import Path

from bs4 import BeautifulSoup


JUDGE_TITLES = re.compile(
    r"\b(?:HON['’]BLE|SHRI|SMT|MR|MS|DR|JUSTICE)\b\.?",
    re.IGNORECASE,
)


def parse_hearing_date(text):
    """Parse dates such as 17-03-2025 and 5th May 2025."""
    text = " ".join(text.split())

    if re.fullmatch(r"\d{2}-\d{2}-\d{4}", text):
        return datetime.strptime(text, "%d-%m-%Y").date()

    text = re.sub(r"^(\d{1,2})(st|nd|rd|th)\b", r"\1", text, flags=re.I)
    return datetime.strptime(text, "%d %B %Y").date()


def is_hidden(row):
    """Check the row and its parents for hiding rules used by this page."""
    for element in [row, *row.parents]:
        style = "".join(element.get("style", "").lower().split())
        if element.has_attr("hidden") or "gone" in element.get("class", []):
            return True
        if "display:none" in style or "visibility:hidden" in style:
            return True
    return False


def table_fields(page, table_id):
    """Map each label in a two-column table to its value cell."""
    fields = {}
    for row in page.select(f"#{table_id} tr"):
        cells = row.find_all("td", recursive=False)
        if len(cells) == 2:
            label = cells[0].get_text(" ", strip=True)
            fields[label] = cells[1]
    return fields


def party_names(cell):
    names = []
    for item in cell.find_all("li"):
        text = item.get_text(" ", strip=True)
        name = re.sub(r"^\d+\s*[.)]\s*", "", text).strip()
        if name:
            names.append(name)
    return names


def advocate_names(cell):
    # Each <br> in the supplied page separates advocate names.
    for line_break in cell.find_all("br"):
        line_break.replace_with("\n")

    names = []
    for line in cell.get_text().splitlines():
        name = re.sub(r"^ADV\.\s*", "", line.strip(), flags=re.I)
        name = " ".join(name.upper().split())
        if name:
            names.append(name)
    return names


def hearing_summary(page):
    total_listings = 0
    hearing_dates = []
    judges = []
    adjournments = 0
    latest_hearing = None
    latest_next_text = ""

    for row in page.select("#hearing-history tr"):
        cells = row.find_all("td", recursive=False)
        if not cells or is_hidden(row):
            continue

        total_listings += 1
        business = cells[4].get_text(" ", strip=True)
        if re.search(r"\bCANCELLED\b", business, re.I):
            continue

        hearing_date = parse_hearing_date(cells[1].get_text(strip=True))
        hearing_dates.append(hearing_date)

        judge_text = cells[2].get_text(" ", strip=True)
        judge = " ".join(JUDGE_TITLES.sub(" ", judge_text).upper().split())
        if judge and judge not in judges:
            judges.append(judge)

        if "ADJOURN" in business.upper():
            adjournments += 1

        # On a tie, the row appearing later in the file supplies Next Date.
        if latest_hearing is None or hearing_date >= latest_hearing:
            latest_hearing = hearing_date
            latest_next_text = cells[5].get_text(" ", strip=True)

    hearing_dates.sort()
    gaps = [
        (later - earlier).days
        for earlier, later in zip(hearing_dates, hearing_dates[1:])
    ]

    next_date = None
    if latest_next_text.upper() not in {"", "--", "NOT FIXED"}:
        next_date = parse_hearing_date(latest_next_text).isoformat()

    return {
        "total_listings": total_listings,
        "effective_hearings": len(hearing_dates),
        "first_hearing_date": hearing_dates[0].isoformat() if hearing_dates else "",
        "last_hearing_date": hearing_dates[-1].isoformat() if hearing_dates else "",
        "judges": judges,
        "adjournments": adjournments,
        "longest_gap_days": max(gaps, default=0),
        "next_date": next_date,
    }


def main():
    parser = argparse.ArgumentParser(description="Read a saved case-history page.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    html = args.input.read_text(encoding="utf-8-sig")
    page = BeautifulSoup(html, "html.parser")

    case = table_fields(page, "case-info")
    parties = table_fields(page, "party-info")

    result = {
        "case_number": case["Case No."].get_text(" ", strip=True),
        "cnr": case["CNR"].get_text(" ", strip=True),
        **hearing_summary(page),
        "petitioners": party_names(parties["Petitioner(s)"]),
        "respondents": party_names(parties["Respondent(s)"]),
        "petitioners_advocates": advocate_names(parties["Petitioner Advocate(s)"]),
    }

    with args.output.open("w", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
        output.write("\n")


if __name__ == "__main__":
    main()