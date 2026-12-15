"""
Generate a realistic demo data set for Migration Lens.

    python scripts/make_demo_data.py            # writes data/demo/*.csv

Files:

* ``old_org_contacts.csv``      — Contact export from the OLD Salesforce org
  (old field names, dd/mm/yyyy dates, 10-digit mobiles, A/I/P/S/X status codes,
  a mostly empty Fax column).
* ``new_org_contacts_export.csv`` — Contact export from the NEW org after a load
  (new API names, ISO dates, +91 mobiles, full picklist labels).

Defects planted on purpose so every screen has something to show:

* 5 contacts never made it into the new org (missing),
* 2 contacts exist only in the new org (extra),
* 6 e-mail addresses were mangled during the load,
* 4 cities were renamed (Bombay → Mumbai style),
* 3 contacts carry status code ``X`` that has no picklist value.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
ROWS = 400

FIRST = ["Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ishaan", "Ananya", "Diya",
         "Saanvi", "Aadhya", "Kiara", "Myra", "Priya", "Rohan", "Sneha", "Kavya", "Neha", "Rahul",
         "Pooja", "Amit", "Siddharth", "Meera", "Tanvi", "Nikhil", "Isha", "Varun", "Riya", "Karan"]
LAST = ["Sharma", "Patil", "Kulkarni", "Deshmukh", "Joshi", "Iyer", "Reddy", "Nair", "Gupta", "Mehta",
        "Shah", "Pawar", "Jadhav", "Bhosale", "Rao", "Menon", "Chavan", "Shinde", "Verma", "Kapoor"]
CITIES = ["Pune", "Nashik", "Mumbai", "Nagpur", "Aurangabad", "Bengaluru", "Hyderabad", "Chennai"]
RENAMED = {"Mumbai": "Bombay", "Bengaluru": "Bangalore", "Chennai": "Madras"}
STATUS_LABEL = {"A": "Active", "I": "Inactive", "P": "Pending", "S": "Suspended"}


def build(out_dir: Path) -> tuple[Path, Path]:
    rng = random.Random(SEED)
    out_dir.mkdir(parents=True, exist_ok=True)

    source_rows: list[dict[str, str]] = []
    for i in range(1, ROWS + 1):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        dob = date(1960, 1, 1) + timedelta(days=rng.randint(0, 16000))
        status = rng.choices(["A", "I", "P", "S"], weights=[60, 25, 10, 5])[0]
        source_rows.append({
            "Id": f"003OLD{i:05d}",
            "First_Name": first,
            "Last_Name": last,
            "Email_Address": f"{first}.{last}{i}@example.in".lower(),
            "Mobile_No": f"9{rng.randint(100000000, 999999999)}",
            "DOB": dob.strftime("%d/%m/%Y"),
            "Status": status,
            "City": rng.choice(CITIES),
            "Fax": "" if rng.random() > 0.03 else f"020{rng.randint(1000000, 9999999)}",
        })
    for idx in (17, 140, 301):  # unknown status code
        source_rows[idx]["Status"] = "X"

    target_rows: list[dict[str, str]] = []
    missing = set(rng.sample(range(ROWS), 5)) - {17, 140, 301}
    bad_email = set(rng.sample(range(ROWS), 6)) - missing
    for i, r in enumerate(source_rows):
        if i in missing:
            continue
        email = r["Email_Address"]
        if i in bad_email:
            email = email.replace("@example.in", "@exmaple.in")
        target_rows.append({
            "Legacy_Id__c": r["Id"],
            "FirstName": r["First_Name"],
            "LastName": r["Last_Name"],
            "Email": email,
            "MobilePhone": f"+91 {r['Mobile_No']}",
            "Birthdate": "-".join(reversed(r["DOB"].split("/"))),
            "Member_Status__c": STATUS_LABEL.get(r["Status"], ""),
            "MailingCity": r["City"],
        })
    renamed = 0
    for t in target_rows:
        if renamed < 4 and t["MailingCity"] in RENAMED:
            t["MailingCity"] = RENAMED[t["MailingCity"]]
            renamed += 1
    for n in (1, 2):  # contacts created directly in the new org
        target_rows.append({
            "Legacy_Id__c": f"003NEW{n:05d}", "FirstName": "Walk-in", "LastName": f"Patient {n}",
            "Email": f"walkin{n}@example.in", "MobilePhone": f"+91 98{n}0000000",
            "Birthdate": "1990-01-01", "Member_Status__c": "Pending", "MailingCity": "Pune",
        })

    src_path = out_dir / "old_org_contacts.csv"
    tgt_path = out_dir / "new_org_contacts_export.csv"
    for path, rows in ((src_path, source_rows), (tgt_path, target_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    return src_path, tgt_path


if __name__ == "__main__":
    s, t = build(Path(__file__).resolve().parent.parent / "data" / "demo")
    print(f"wrote {s}\nwrote {t}")
