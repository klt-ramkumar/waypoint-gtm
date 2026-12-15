import re
from urllib.parse import urlsplit
from collections import Counter

SERVICE = {"Self-service": 5, "Enquiry": 3, "Catalogue": 2, "Review": 0}


def score(rows):
    if not rows or len({r["SIREN"] for r in rows}) != len(rows):
        raise ValueError("Expected distinct SIRENs")
    domains = Counter(urlsplit(r["Website"]).hostname for r in rows)
    out = []
    for r in rows:
        if not re.fullmatch("[0-9]{9}", r["SIREN"]):
            raise ValueError("Invalid SIREN")
        service = r["Service"]
        website = urlsplit(r["Website"]).hostname
        objection = r["Commercial_dissemination_objection"].strip().lower() != "false"
        shared = domains[website] > 1 or r["Scope"].startswith("Shared")
        hits = bool(r["Server_names"]) or r["Registry_result"] != "No keyword match"
        missing = not all(
            r[k].strip()
            for k in (
                "Observed",
                "Page",
                "Website",
                "Identity_source",
                "Proposed_MCP_use",
            )
        )
        reasons = []
        if objection:
            reasons.append("Commercial objection or unknown flag")
        if missing or service == "Review":
            reasons.append("Recheck service evidence")
        if shared:
            reasons.append("Check group ownership and merge shared workflow")
        if hits:
            reasons.append("Check MCP publisher or retry search")
        if r["Scope"] not in ("Website evidence only", "Shared group service"):
            reasons.append("Verify regional scope")
        if "legal notice" in r["Observed"].lower():
            reasons.append("Confirm service beyond legal notice")
        # Text cues estimate how specific the observed interaction is. They do not prove an API exists.
        detail = re.search(
            r"\b(availability|dates?|prices?|occupancy|calendar)\b", r["Observed"], re.I
        )
        a = SERVICE[service]
        b = (3 if detail else 1) if a else 0
        value = (a + b) * 10 / 8 if a and not missing else None
        queue = (
            "Excluded"
            if objection
            else (
                "Verify"
                if reasons
                else (
                    "Research first"
                    if value >= 8
                    else "Explore" if value >= 5 else "Later"
                )
            )
        )
        question = {
            "Self-service": "Which system supplies live results, and can it support authorised read-only queries?",
            "Enquiry": "What information is usually missing when a request reaches an adviser?",
            "Catalogue": "How often do the published offers change and who maintains them?",
            "Review": "Is the service currently operating?",
        }[service]
        out.append(
            dict(
                Queue=queue,
                Score=value,
                Action=a,
                Specificity=b,
                Cue=(
                    detail.group().lower()
                    if detail and a
                    else "General action" if a else "Unknown"
                ),
                Next=" / ".join(reasons) or question,
                **r
            )
        )
    return sorted(
        out,
        key=lambda r: (
            ["Research first", "Explore", "Later", "Verify", "Excluded"].index(
                r["Queue"]
            ),
            -(r["Score"] or 0),
            r["Company"],
        ),
    )
