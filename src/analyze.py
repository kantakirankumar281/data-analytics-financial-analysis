"""Reconcile simulated order values and report refund exposure by purchase cohort."""
import argparse
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter, StrMethodFormatter
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIELDS = "id purchased category channel paid_cents refund_cents reason".split()
AMOUNTS = ["paid_cents", "refund_cents"]


def validate(raw):
    if list(raw) != FIELDS or raw.empty or raw.isna().any().any():
        raise ValueError("Missing data or unexpected order schema")
    if not raw.id.str.fullmatch(r"O[0-9]{6}").all():
        raise ValueError("Invalid order ID")
    dates = pd.to_datetime(raw.purchased, format="%Y-%m-%d", errors="coerce")
    if not (dates.dt.year.eq(2025) & dates.dt.strftime("%Y-%m-%d").eq(raw.purchased)).all():
        raise ValueError("Expected valid 2025 purchase dates")
    for field in AMOUNTS:
        if not raw[field].str.fullmatch(r"[0-9]{1,10}").all():
            raise ValueError(f"Invalid integer cents in {field}")
    repeated = raw.duplicated()
    frame = raw.astype({field: "int64" for field in AMOUNTS})
    frame["category"] = frame.category.str.strip().str.title()
    valid = (
        frame.category.isin(["Denim", "Bags", "Sneakers", "Outerwear", "Knitwear"])
        & frame.channel.isin(["Web", "Store"])
        & frame.paid_cents.gt(0)
        & (frame.refund_cents.eq(0) | frame.refund_cents.eq(frame.paid_cents))
        & frame.reason.isin(["", "Preference", "Damage", "Fit"])
        & frame.reason.eq("").eq(frame.refund_cents.eq(0))
    )
    if not valid.all():
        raise ValueError(f"{(~valid).sum()} invalid orders or refund reasons")
    if frame.loc[~repeated, "id"].duplicated().any():
        raise ValueError("Conflicting records for the same ID require review")
    return frame, repeated


def totals(rows):
    sales, refunds = rows[AMOUNTS].sum()
    return [len(rows), sales, refunds, sales - refunds]


def analyze(raw):
    frame, repeated = validate(raw)
    orders = frame.loc[~repeated]
    audit = pd.DataFrame(
        [totals(rows) for rows in (frame, frame[repeated], orders)],
        index=["source", "extra copies", "unique orders"],
        columns=["orders", "sales_cents", "refunds_cents", "net_cents"],
    ).rename_axis("stage").reset_index()
    with sqlite3.connect(":memory:") as db:
        orders.to_sql("orders", db, index=False)
        db.executescript((ROOT / "sql/performance.sql").read_text())
        monthly = pd.read_sql_query("SELECT * FROM monthly", db)
        segments = pd.read_sql_query("SELECT * FROM segments", db)
    if monthly.month.tolist() != [f"2025-{i:02}" for i in range(1, 13)]:
        raise ValueError("Monthly comparisons require all twelve purchase months")
    for table in (monthly, segments):
        if table[list(audit)[1:]].sum().tolist() != totals(orders):
            raise ArithmeticError("SQL totals differ from order records")
    # Hold the January–October refund share fixed to isolate the change in dollars.
    baseline, holiday = monthly.iloc[:10], monthly.iloc[10:].copy()
    rate = np.average(baseline.refunds_cents / baseline.sales_cents,
                      weights=baseline.sales_cents)
    holiday["baseline_pct"] = round(100 * rate, 4)
    holiday["above_baseline_cents"] = np.rint(
        holiday.refunds_cents - holiday.sales_cents * rate
    ).astype("int64")
    exceptions = frame.loc[repeated, ["id", *AMOUNTS]].copy()
    exceptions.insert(0, "source_line", np.flatnonzero(repeated) + 2)
    return dict(reconciliation=audit, duplicates=exceptions, monthly=monthly,
                segments=segments, holiday=holiday)


def plot_results(tables, folder):
    monthly, holiday = tables["monthly"], tables["holiday"]
    fig, ax = plt.subplots(figsize=(9, 4.2), layout="constrained")
    ax.plot(pd.to_datetime(monthly.month).dt.strftime("%b"), monthly.refund_pct,
            color="#056e71", marker="o", linewidth=2.4)
    ax.axhline(holiday.baseline_pct.iloc[0], color="#945227", linestyle="--",
               label="Jan–Oct weighted average")
    ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.set(title="Refunds as a share of sales by purchase month", ylabel="Refund share",
           xlabel="Purchase month · 2025", ylim=(0, monthly.refund_pct.max() * 1.2))
    ax.legend(loc="lower left", frameon=False)
    save_chart(fig, ax, folder / "refunds.png")

    ranked = tables["segments"].iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    bars = ax.barh(ranked.channel + " / " + ranked.category, ranked.refunds_cents / 100,
                   color="#176478", height=.62)
    ax.bar_label(bars, labels=[f"${v/100:,.0f}" for v in ranked.refunds_cents], padding=5)
    ax.xaxis.set_major_formatter(StrMethodFormatter("${x:,.0f}"))
    ax.margins(x=.18)
    ax.set(title="Refund dollars by channel and product category", xlabel="2025 refunds (USD)")
    save_chart(fig, ax, folder / "segments.png")


def save_chart(fig, ax, path):
    ax.spines[["top", "right"]].set_visible(False)
    ax.title.set_fontweight("bold")
    ax.title.set_color("#16334a")
    ax.title.set_y(1.03)
    fig.savefig(path, dpi=135)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for results")
    destination = parser.parse_args().output
    raw = pd.read_csv(ROOT / "data/orders.csv", dtype=str, keep_default_na=False)
    tables = analyze(raw)
    destination.mkdir(exist_ok=False)
    for name in ("reports", "visuals"):
        (destination / name).mkdir()
    for name, table in tables.items():
        table.to_csv(destination / "reports" / f"{name}.csv", index=False)
    plot_results(tables, destination / "visuals")
    print(tables["reconciliation"].to_string(index=False))


if __name__ == "__main__":
    main()
