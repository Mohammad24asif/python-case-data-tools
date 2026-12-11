# Python Case Data Tools

Three command-line scripts for cleaning case identifiers, calculating deadlines under fictional exercise rules, and summarizing a saved hearing-history HTML page. All demonstration inputs are fictional. The deadline exercise models a specified calendar and is unsuitable for legal filing decisions.

## Quick start

Use Python 3.10 or later. From the project folder on Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe a1_case_normalizer.py --input examples/input/cases.csv --types examples/input/types.json --out-csv normalized.csv --out-json duplicates.json
.\.venv\Scripts\python.exe a2_limitation.py --orders examples/input/orders.csv --holidays examples/input/holidays.csv --rules examples/input/rules.json --today 2025-06-15 --output deadlines.csv
.\.venv\Scripts\python.exe a3_html_scraper.py --input examples/input/hearing_history.html --output out.json
```

On Linux or macOS, use python3 to create the environment and .venv/bin/python for the remaining commands. Only the HTML scraper requires Beautiful Soup. Compare the four generated files against examples/expected/.

## What the examples demonstrate

| Script | Input | Result to inspect |
|---|---|---|
| Case normalizer | CSV with numeric row IDs, bench names and case numbers, plus JSON aliases | Rows 1 and 2 both normalize to RV/42/2024 at HARBOR. Row 3 belongs to HILL and stays outside their duplicate group. |
| Deadline calculator | Orders in DD-MM-YYYY format, holiday dates in ISO format, and allowed days by appeal type | F01 reaches its raw deadline on June 12. A fictional holiday moves the deadline to June 13. Filing on June 11 leaves two days to spare. |
| History scraper | Local HTML containing case-info, party-info and hearing-history tables | Three visible listings give two effective hearings; one was cancelled. The effective hearings are 14 days apart. |

The normalizer reports the first failed validation rule and preserves input order. The deadline calculator includes both copy dates and moves a closed deadline forward across holidays, Sundays and second Saturdays. The scraper expects the example table labels and column order. It handles the hidden attribute, supported inline styles and the gone class.

## Development

Shaik Mohammad Asif used ChatGPT for code generation and debugging and ran the original sample checks locally. This portfolio includes independently constructed fictional examples.
