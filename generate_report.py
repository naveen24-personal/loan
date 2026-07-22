#!/usr/bin/env python3
"""Generate mobile-friendly loan_report.html from payments.txt

Usage:
    python generate_report.py
    python generate_report.py path/to/payments.txt
"""

from __future__ import annotations

import html
import json
import re
import sys
from collections import OrderedDict
from datetime import date
from pathlib import Path

LINE_RE = re.compile(
    r"^(?P<name>.+?)\s*-\s*(?P<date>[^:]+):\s*"
    r"(?P<before>[\d,]+)\s*-\s*(?P<amount>[\d,]+)\s*=\s*(?P<after>[\d,]+)\s*$",
    re.IGNORECASE,
)


def parse_amount(value: str) -> int:
    return int(value.replace(",", "").replace(" ", ""))


def format_inr(amount: int) -> str:
    """Indian-style grouping: 9,89,381"""
    sign = "-" if amount < 0 else ""
    n = abs(amount)
    s = str(n)
    if len(s) <= 3:
        return f"{sign}{s}"
    last3 = s[-3:]
    rest = s[:-3]
    parts = []
    while rest:
        parts.append(rest[-2:])
        rest = rest[:-2]
    grouped = ",".join(reversed(parts)) + "," + last3
    return f"{sign}{grouped}"


def normalize_name(name: str) -> str:
    return " ".join(name.strip().split()).casefold()


def parse_payments(text: str) -> list[dict]:
    rows: list[dict] = []
    for line_no, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line:
            continue
        match = LINE_RE.match(line)
        if not match:
            raise ValueError(f"Could not parse line {line_no}: {raw}")

        name = " ".join(match.group("name").strip().split())
        date_label = " ".join(match.group("date").strip().split())
        before = parse_amount(match.group("before"))
        amount = parse_amount(match.group("amount"))
        after = parse_amount(match.group("after"))

        if before - amount != after:
            print(
                f"Warning line {line_no}: {before} - {amount} != {after} "
                f"(using file balance {after})"
            )

        rows.append(
            {
                "name": name,
                "nameKey": normalize_name(name),
                "date": date_label,
                "paid": amount,
                "before": before,
                "balance": after,
            }
        )
    return rows


def build_person_totals(rows: list[dict]) -> list[dict]:
    totals: OrderedDict[str, dict] = OrderedDict()
    for row in rows:
        key = row["nameKey"]
        if key not in totals:
            totals[key] = {"name": row["name"], "nameKey": key, "total": 0, "count": 0}
        totals[key]["total"] += row["paid"]
        totals[key]["count"] += 1
        if row["name"][0].isupper() and not totals[key]["name"][0].isupper():
            totals[key]["name"] = row["name"]
    return list(totals.values())


def render_html(rows: list[dict], people: list[dict], opening: int, remaining: int) -> str:
    total_paid = sum(r["paid"] for r in rows)
    people_sorted = sorted(people, key=lambda p: (-p["total"], p["name"].casefold()))
    generated = date.today().isoformat()

    data_json = json.dumps(
        {
            "opening": opening,
            "remaining": remaining,
            "totalPaid": total_paid,
            "rows": rows,
            "people": people_sorted,
        },
        ensure_ascii=False,
    )

    chip_buttons = [
        '<button type="button" class="chip active" data-filter="all">All</button>'
    ]
    for person in people_sorted:
        label = html.escape(person["name"])
        key = html.escape(person["nameKey"], quote=True)
        chip_buttons.append(
            f'<button type="button" class="chip" data-filter="{key}">{label}</button>'
        )

    person_cards = []
    for person in people_sorted:
        key = html.escape(person["nameKey"], quote=True)
        name = html.escape(person["name"])
        person_cards.append(
            f'<button type="button" class="person-card" data-filter="{key}">'
            f'<div class="pc-name">{name}</div>'
            f'<div class="pc-total">₹ {format_inr(person["total"])}</div>'
            f'<div class="pc-count">{person["count"]} payment'
            f'{"s" if person["count"] != 1 else ""}</div>'
            f"</button>"
        )

    table_rows = []
    for idx, row in enumerate(rows, start=1):
        table_rows.append(
            "<tr "
            f'data-name="{html.escape(row["nameKey"], quote=True)}" '
            f'data-paid="{row["paid"]}">'
            f"<td class=\"num\">{idx}</td>"
            f"<td><div class=\"who\">{html.escape(row['name'])}</div>"
            f"<div class=\"when\">{html.escape(row['date'])}</div></td>"
            f'<td class="paid-amt">₹ {format_inr(row["paid"])}</td>'
            f'<td class="balance col-balance">₹ {format_inr(row["balance"])}</td>'
            "</tr>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
  <meta name="theme-color" content="#0c1218" />
  <meta name="apple-mobile-web-app-capable" content="yes" />
  <title>Loan Payment Report</title>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Manrope:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <style>
    :root {{
      --ink: #0c1218;
      --panel: rgba(18, 28, 38, 0.78);
      --line: rgba(214, 232, 224, 0.14);
      --text: #e8f0eb;
      --muted: #93a59b;
      --mint: #6fd6b6;
      --mint-deep: #3a9e82;
      --sand: #e4d5b8;
      --danger: #f0a0a0;
      --soft: rgba(111, 214, 182, 0.08);
      --radius: 14px;
      --font-display: "Fraunces", Georgia, serif;
      --font-body: "Manrope", system-ui, sans-serif;
      --shadow: 0 18px 40px rgba(0, 0, 0, 0.28);
      --ease: cubic-bezier(0.22, 1, 0.36, 1);
      --safe-bottom: env(safe-area-inset-bottom, 0px);
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    [hidden] {{ display: none !important; }}

    body {{
      margin: 0;
      min-height: 100vh;
      font-family: var(--font-body);
      color: var(--text);
      background: var(--ink);
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
      -webkit-tap-highlight-color: transparent;
      padding: 16px 12px calc(28px + var(--safe-bottom));
    }}

    .bg-mesh {{
      position: fixed;
      inset: 0;
      z-index: -2;
      background:
        radial-gradient(ellipse 80% 55% at 10% -10%, rgba(111, 214, 182, 0.22), transparent 55%),
        radial-gradient(ellipse 60% 50% at 90% 10%, rgba(228, 213, 184, 0.12), transparent 50%),
        radial-gradient(ellipse 70% 60% at 50% 110%, rgba(58, 158, 130, 0.18), transparent 55%),
        linear-gradient(165deg, #0a1016 0%, #121c26 45%, #0d151c 100%);
    }}

    .report {{
      width: min(960px, 100%);
      margin: 0 auto;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 18px;
      overflow: hidden;
      backdrop-filter: blur(18px);
      box-shadow: var(--shadow);
      animation: rise 0.7s var(--ease) both;
    }}

    @keyframes rise {{
      from {{ opacity: 0; transform: translateY(14px); }}
      to {{ opacity: 1; transform: none; }}
    }}

    .cover {{
      background: linear-gradient(120deg, #2a9e82, #1d7a66 55%, #245a70);
      color: #fff;
      padding: 28px 22px 24px;
    }}

    .brand {{
      font-family: var(--font-display);
      font-size: 0.95rem;
      color: rgba(255,255,255,0.85);
      margin-bottom: 10px;
    }}

    .cover-title {{
      font-family: var(--font-display);
      font-size: clamp(1.55rem, 5.5vw, 2.15rem);
      font-weight: 700;
      line-height: 1.15;
      margin-bottom: 8px;
      letter-spacing: -0.02em;
    }}

    .cover .meta {{
      opacity: 0.92;
      font-size: 0.95rem;
      margin-top: 4px;
    }}

    .badge {{
      display: inline-block;
      margin-top: 14px;
      background: rgba(255,255,255,0.16);
      border: 1px solid rgba(255,255,255,0.28);
      border-radius: 999px;
      padding: 6px 14px;
      font-weight: 700;
      font-size: 0.85rem;
    }}

    .cards {{
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 12px;
      padding: 18px 16px 6px;
    }}

    .card {{
      border: 1px solid var(--line);
      border-radius: 14px;
      padding: 10px;
      background: rgba(8, 14, 20, 0.35);
    }}

    .card .inner {{
      background: var(--soft);
      border-radius: 12px;
      padding: 14px 10px;
      text-align: center;
    }}

    .card .big {{
      font-size: clamp(1.25rem, 5vw, 1.7rem);
      font-weight: 800;
      letter-spacing: -0.02em;
      font-variant-numeric: tabular-nums;
    }}

    .card .lbl {{
      color: var(--muted);
      font-size: 0.78rem;
      margin-top: 6px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}

    .mint {{ color: var(--mint); }}
    .sand {{ color: var(--sand); }}
    .danger {{ color: var(--danger); }}

    .filter-bar {{
      position: sticky;
      top: 0;
      z-index: 20;
      background: rgba(12, 18, 24, 0.92);
      backdrop-filter: blur(12px);
      border-top: 1px solid var(--line);
      border-bottom: 1px solid var(--line);
      padding: 14px 16px;
    }}

    .filter-title {{
      font-size: 0.92rem;
      font-weight: 700;
      margin-bottom: 10px;
      color: var(--sand);
    }}

    .chips {{
      display: flex;
      gap: 8px;
      overflow-x: auto;
      padding-bottom: 2px;
      -webkit-overflow-scrolling: touch;
      scrollbar-width: thin;
    }}

    .chip {{
      flex: 0 0 auto;
      border: 1px solid var(--line);
      background: rgba(255,255,255,0.04);
      color: var(--text);
      border-radius: 999px;
      padding: 10px 14px;
      font-size: 0.9rem;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
      font-family: inherit;
    }}

    .chip.active {{
      background: var(--mint);
      border-color: var(--mint);
      color: #0c1218;
    }}

    .paid-hero {{
      display: none;
      margin: 16px 16px 0;
      border: 1px solid rgba(111, 214, 182, 0.35);
      background: linear-gradient(160deg, rgba(111,214,182,0.16), rgba(58,158,130,0.08));
      border-radius: 16px;
      padding: 18px 16px;
      text-align: center;
    }}

    .paid-hero.show {{ display: block; }}

    .paid-hero .ph-label {{
      color: var(--muted);
      font-size: 0.92rem;
      margin-bottom: 4px;
    }}

    .paid-hero .ph-name {{
      font-family: var(--font-display);
      font-size: clamp(1.2rem, 4.5vw, 1.55rem);
      margin-bottom: 8px;
      color: var(--sand);
    }}

    .paid-hero .ph-amount {{
      font-size: clamp(1.9rem, 8vw, 2.7rem);
      font-weight: 800;
      color: var(--mint);
      letter-spacing: -0.03em;
      font-variant-numeric: tabular-nums;
    }}

    .paid-hero .ph-count {{
      margin-top: 6px;
      color: var(--muted);
      font-size: 0.9rem;
    }}

    section {{
      padding: 20px 16px 8px;
    }}

    .sec-head {{
      display: flex;
      align-items: center;
      gap: 10px;
      border-bottom: 1px solid var(--line);
      padding-bottom: 10px;
      margin-bottom: 14px;
    }}

    .sec-head .num {{
      width: 28px;
      height: 28px;
      border-radius: 8px;
      background: linear-gradient(120deg, #2a9e82, #1d7a66);
      color: #fff;
      display: grid;
      place-items: center;
      font-weight: 800;
      font-size: 0.85rem;
      flex: 0 0 auto;
    }}

    .sec-head h2 {{
      font-family: var(--font-display);
      font-size: 1.15rem;
      font-weight: 700;
      flex: 1;
    }}

    .person-grid {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 10px;
    }}

    .person-card {{
      text-align: left;
      border: 1px solid var(--line);
      background: rgba(8, 14, 20, 0.4);
      border-radius: 14px;
      padding: 14px 16px;
      color: inherit;
      cursor: pointer;
      font-family: inherit;
      transition: border-color 0.2s var(--ease), transform 0.2s var(--ease);
    }}

    .person-card:active {{ transform: scale(0.985); }}
    .person-card.active {{
      border-color: var(--mint);
      background: rgba(111, 214, 182, 0.1);
    }}

    .pc-name {{
      font-weight: 700;
      font-size: 1rem;
      margin-bottom: 4px;
    }}

    .pc-total {{
      font-size: 1.35rem;
      font-weight: 800;
      color: var(--mint);
      font-variant-numeric: tabular-nums;
    }}

    .pc-count {{
      color: var(--muted);
      font-size: 0.82rem;
      margin-top: 2px;
    }}

    .table-wrap {{
      border: 1px solid var(--line);
      border-radius: 14px;
      overflow: hidden;
      background: rgba(8, 14, 20, 0.35);
    }}

    .tscroll {{ overflow: auto; -webkit-overflow-scrolling: touch; }}

    table.dtab {{
      border-collapse: collapse;
      width: 100%;
      font-size: 0.92rem;
    }}

    table.dtab th,
    table.dtab td {{
      border-bottom: 1px solid var(--line);
      padding: 12px 10px;
      text-align: left;
      vertical-align: top;
    }}

    table.dtab th {{
      background: rgba(111, 214, 182, 0.1);
      color: var(--sand);
      font-weight: 700;
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      position: sticky;
      top: 0;
    }}

    table.dtab td.num {{
      color: var(--muted);
      width: 36px;
      font-variant-numeric: tabular-nums;
    }}

    table.dtab th.right,
    table.dtab td.right,
    .paid-amt,
    .balance {{
      text-align: right;
      white-space: nowrap;
      font-variant-numeric: tabular-nums;
    }}

    .paid-amt {{ color: var(--mint); font-weight: 800; }}
    .balance {{ font-weight: 700; color: var(--text); }}
    .who {{ font-weight: 700; line-height: 1.25; }}
    .when {{ color: var(--muted); font-size: 0.82rem; margin-top: 3px; }}

    tbody tr:nth-child(even) td {{ background: rgba(255,255,255,0.02); }}
    tbody tr.hidden {{ display: none; }}
    body.filter-mode .col-balance {{ display: none; }}

    .empty {{
      display: none;
      text-align: center;
      padding: 22px 12px;
      color: var(--muted);
    }}
    .empty.show {{ display: block; }}

    .final-box {{
      margin: 8px 16px 18px;
      border: 1px solid rgba(240, 160, 160, 0.35);
      background: rgba(240, 160, 160, 0.08);
      border-radius: 16px;
      padding: 18px 16px;
      text-align: center;
    }}

    .final-box .fl {{
      color: var(--muted);
      font-size: 0.92rem;
      margin-bottom: 4px;
    }}

    .final-box .fv {{
      font-size: clamp(1.8rem, 7vw, 2.4rem);
      font-weight: 800;
      color: var(--danger);
      font-variant-numeric: tabular-nums;
    }}

    footer {{
      padding: 18px 16px 24px;
      color: var(--muted);
      font-size: 0.85rem;
      border-top: 1px solid var(--line);
      text-align: center;
      line-height: 1.5;
    }}

    @media (min-width: 700px) {{
      .cards {{ grid-template-columns: repeat(3, 1fr); padding: 22px 24px 8px; }}
      .cover {{ padding: 36px 40px 30px; }}
      section {{ padding: 24px 24px 10px; }}
      .filter-bar {{ padding: 16px 24px; }}
      .person-grid {{ grid-template-columns: repeat(2, 1fr); }}
      .paid-hero, .final-box {{ margin-left: 24px; margin-right: 24px; }}
      footer {{ padding-left: 24px; padding-right: 24px; }}
    }}

    @media print {{
      body {{ background: #fff; color: #111; padding: 0; }}
      .bg-mesh {{ display: none; }}
      .report {{ box-shadow: none; border-color: #ddd; background: #fff; }}
      .cover {{ -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
      .filter-bar {{ position: static; }}
    }}
  </style>
</head>
<body>
  <div class="bg-mesh" aria-hidden="true"></div>

  <div class="report">
    <div class="cover">
      <div class="brand">Naveen · Loan Ledger</div>
      <div class="cover-title">Loan Payment Report</div>
      <div class="meta">Tap a name to see <b>how much was paid to them</b></div>
      <span class="badge">{len(rows)} payments · {len(people_sorted)} people · updated {generated}</span>
    </div>

    <div class="cards" id="summaryCards">
      <div class="card">
        <div class="inner">
          <div class="big sand" id="openingAmount">₹ {format_inr(opening)}</div>
          <div class="lbl">Starting Loan</div>
        </div>
      </div>
      <div class="card">
        <div class="inner">
          <div class="big mint" id="paidAmount">₹ {format_inr(total_paid)}</div>
          <div class="lbl" id="paidLabel">Total Paid</div>
        </div>
      </div>
      <div class="card" id="remainingCard">
        <div class="inner">
          <div class="big danger" id="remainingAmount">₹ {format_inr(remaining)}</div>
          <div class="lbl">Still Remaining</div>
        </div>
      </div>
    </div>

    <div class="filter-bar">
      <div class="filter-title">Filter by name · పేరు ఎంచుకోండి</div>
      <div class="chips" id="chips">
        {''.join(chip_buttons)}
      </div>
    </div>

    <div class="paid-hero" id="paidHero">
      <div class="ph-label">ఈ వ్యక్తికి చెల్లించిన మొత్తం · Amount paid to</div>
      <div class="ph-name" id="phName"></div>
      <div class="ph-amount" id="phAmount"></div>
      <div class="ph-count" id="phCount"></div>
    </div>

    <section id="peopleSection">
      <div class="sec-head">
        <div class="num">1</div>
        <h2>Paid by person · వ్యక్తి వారీగా</h2>
      </div>
      <div class="person-grid" id="personGrid">
        {''.join(person_cards)}
      </div>
    </section>

    <section>
      <div class="sec-head">
        <div class="num">2</div>
        <h2 id="paymentsHeading">All payments · అన్ని చెల్లింపులు</h2>
      </div>
      <div class="table-wrap">
        <div class="tscroll">
          <table class="dtab">
            <thead>
              <tr>
                <th>#</th>
                <th>Name / Date</th>
                <th class="right">Amount Paid</th>
                <th class="right col-balance">Balance Left</th>
              </tr>
            </thead>
            <tbody id="rows">
              {''.join(table_rows)}
            </tbody>
          </table>
        </div>
        <div class="empty" id="empty">No payments for this name.</div>
      </div>
    </section>

    <div class="final-box" id="finalBox">
      <div class="fl">ఇప్పుడు మిగిలిన అప్పు · Remaining loan now</div>
      <div class="fv">₹ {format_inr(remaining)}</div>
    </div>

    <footer>
      Tap a person card or name chip to see <b>only amount paid to them</b>.<br />
      పేరు నొక్కితే ఆ వ్యక్తికి చెల్లించిన మొత్తం మాత్రమే కనిపిస్తుంది.
    </footer>
  </div>

  <script id="report-data" type="application/json">{data_json}</script>
  <script>
    (function () {{
      const data = JSON.parse(document.getElementById("report-data").textContent);
      const peopleMap = Object.fromEntries(data.people.map((p) => [p.nameKey, p]));
      const chips = document.getElementById("chips");
      const personGrid = document.getElementById("personGrid");
      const rows = Array.from(document.querySelectorAll("#rows tr"));
      const paidHero = document.getElementById("paidHero");
      const paidAmount = document.getElementById("paidAmount");
      const paidLabel = document.getElementById("paidLabel");
      const remainingCard = document.getElementById("remainingCard");
      const finalBox = document.getElementById("finalBox");
      const peopleSection = document.getElementById("peopleSection");
      const paymentsHeading = document.getElementById("paymentsHeading");
      const empty = document.getElementById("empty");

      function formatInr(n) {{
        const sign = n < 0 ? "-" : "";
        const s = String(Math.abs(n));
        if (s.length <= 3) return sign + s;
        const last3 = s.slice(-3);
        let rest = s.slice(0, -3);
        const parts = [];
        while (rest.length) {{
          parts.unshift(rest.slice(-2));
          rest = rest.slice(0, -2);
        }}
        return sign + parts.join(",") + "," + last3;
      }}

      function setFilter(key) {{
        document.body.classList.toggle("filter-mode", key !== "all");

        chips.querySelectorAll(".chip").forEach((btn) => {{
          btn.classList.toggle("active", btn.dataset.filter === key);
        }});
        personGrid.querySelectorAll(".person-card").forEach((btn) => {{
          btn.classList.toggle("active", btn.dataset.filter === key);
        }});

        let visible = 0;
        let paidSum = 0;
        rows.forEach((tr) => {{
          const show = key === "all" || tr.dataset.name === key;
          tr.classList.toggle("hidden", !show);
          if (show) {{
            visible += 1;
            paidSum += Number(tr.dataset.paid || 0);
          }}
        }});
        empty.classList.toggle("show", visible === 0);

        if (key === "all") {{
          paidHero.classList.remove("show");
          remainingCard.hidden = false;
          finalBox.hidden = false;
          peopleSection.hidden = false;
          paidLabel.textContent = "Total Paid";
          paidAmount.textContent = "₹ " + formatInr(data.totalPaid);
          paymentsHeading.textContent = "All payments · అన్ని చెల్లింపులు";
          return;
        }}

        const person = peopleMap[key];
        if (!person) return;

        // Show ONLY amount paid to this person — never remaining loan.
        remainingCard.hidden = true;
        finalBox.hidden = true;
        peopleSection.hidden = true;

        paidHero.classList.add("show");
        document.getElementById("phName").textContent = person.name;
        document.getElementById("phAmount").textContent = "₹ " + formatInr(person.total);
        document.getElementById("phCount").textContent =
          person.count + (person.count === 1 ? " payment" : " payments") +
          " · sum of rows below = ₹ " + formatInr(paidSum);

        paidLabel.textContent = "Paid to this person";
        paidAmount.textContent = "₹ " + formatInr(person.total);
        paymentsHeading.textContent = "Payments to " + person.name;
      }}

      function onFilterClick(event) {{
        const btn = event.target.closest("[data-filter]");
        if (!btn) return;
        setFilter(btn.dataset.filter);
        paidHero.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
      }}

      chips.addEventListener("click", onFilterClick);
      personGrid.addEventListener("click", onFilterClick);
    }})();
  </script>
</body>
</html>
"""


def main() -> int:
    script_dir = Path(__file__).resolve().parent
    txt_path = Path(sys.argv[1]) if len(sys.argv) > 1 else script_dir / "payments.txt"
    out_paths = [
        script_dir / "loan_report.html",
        script_dir / "index.html",  # Render / static host root
    ]

    if not txt_path.exists():
        print(f"ERROR: payments file not found: {txt_path}")
        return 1

    rows = parse_payments(txt_path.read_text(encoding="utf-8"))
    if not rows:
        print("ERROR: no payment rows found")
        return 1

    people = build_person_totals(rows)
    opening = rows[0]["before"]
    remaining = rows[-1]["balance"]
    total_paid = sum(r["paid"] for r in rows)
    html_out = render_html(rows, people, opening, remaining)

    for out_path in out_paths:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(html_out, encoding="utf-8")
        print(f"Updated: {out_path}")

    print(f"Payments: {len(rows)}")
    print(f"People:   {len(people)}")
    print(f"Opening:  Rs {format_inr(opening)}")
    print(f"Paid:     Rs {format_inr(total_paid)}")
    print(f"Left:     Rs {format_inr(remaining)}")
    print()
    print("Totals by name:")
    for person in sorted(people, key=lambda p: (-p["total"], p["name"].casefold())):
        print(f"  {person['name']}: Rs {format_inr(person['total'])} ({person['count']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
