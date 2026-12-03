"""
Corbel Group: data quality checks, cleaning and FY2025 analysis.

Steps
  1. Audit the 8 raw tables (row counts, key uniqueness, nulls)
  2. Clean: trim entity codes, merge duplicate service lines,
     cost contractor hours at the average permanent rate for the same grade
  3. Analyse FY2025: entity performance, service line margins,
     FY2024 vs FY2025 trend, invoices vs general ledger
  4. Export a star schema as CSV files for Power BI

Usage
  python margin_pipeline.py --db corbel_group.db --out output

The source data came with the original case study and is not included in this repo.
"""

import argparse
import os
import sqlite3

import pandas as pd

RAW_TABLES = [
    "entities", "clients", "projects", "staff",
    "timesheets", "invoices", "invoice_lines", "gl_revenue_summary",
]

SERVICE_LINE_MAP = {"M&E": "Mechanical & Electrical", "Consulting": "Advisory"}


# ---------------------------------------------------------------- 1. Audit

def audit_raw_tables(conn):
    """Row counts, primary key uniqueness and null cells for every raw table."""
    rows = []
    for table in RAW_TABLES:
        df = pd.read_sql_query(f"SELECT * FROM {table}", conn)
        key_cols = [c for c in df.columns if "id" in c.lower() or "code" in c.lower()]
        key = key_cols[0] if key_cols else df.columns[0]
        rows.append({
            "table": table,
            "rows": len(df),
            "key": key,
            "unique_keys": df[key].nunique(),
            "key_is_unique": len(df) == df[key].nunique(),
            "null_cells": int(df.isnull().sum().sum()),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- 2. Clean

def load_and_clean(conn):
    """Load the raw tables and fix the three data quality issues found in the audit."""
    t = {name: pd.read_sql_query(f"SELECT * FROM {name}", conn) for name in RAW_TABLES}

    # Stray spaces in entity codes break joins between tables
    for name in ["entities", "projects", "staff", "gl_revenue_summary"]:
        t[name]["entity_code"] = t[name]["entity_code"].str.strip()

    # Two service lines were recorded under two names each
    t["projects"]["clean_service_line"] = t["projects"]["service_line"].replace(SERVICE_LINE_MAP)

    # Contractor timesheet rows have no cost rate.
    # Fill them with the average permanent cost rate for the same grade,
    # and keep both versions of cost so the report can show the difference.
    ts = t["timesheets"].merge(
        t["staff"][["staff_id", "grade", "engagement_type"]], on="staff_id", how="left"
    )
    perm_rate_by_grade = (
        ts[ts["engagement_type"] == "Permanent"].groupby("grade")["cost_rate"].mean()
    )
    ts["imputed_cost_rate"] = ts["cost_rate"].fillna(ts["grade"].map(perm_rate_by_grade)).fillna(0.0)
    ts["known_cost_usd"] = ts["hours"] * ts["cost_rate"].fillna(0.0)
    ts["imputed_cost_usd"] = ts["hours"] * ts["imputed_cost_rate"]
    t["timesheets"] = ts

    print(f"Contractor timesheet rows costed by grade: {ts['cost_rate'].isnull().sum():,}")
    return t


# ---------------------------------------------------------------- 3. Analyse

def analyse(t):
    projects = t["projects"][["project_id", "entity_code", "clean_service_line"]]
    invoices, ts = t["invoices"], t["timesheets"]

    inv_25 = invoices[invoices["invoice_date"].str.startswith("2025")].merge(projects, on="project_id")
    ts_25 = ts[ts["week_commencing"].str.startswith("2025")].merge(projects, on="project_id")

    # A. Entity performance
    revenue = inv_25.groupby("entity_code")["invoice_amount"].sum().rename("revenue")
    delivery = ts_25.groupby("entity_code").agg(
        hours=("hours", "sum"),
        known_cost=("known_cost_usd", "sum"),
        imputed_cost=("imputed_cost_usd", "sum"),
    )
    delivery["contractor_hours"] = (
        ts_25[ts_25["engagement_type"] == "Contract"].groupby("entity_code")["hours"].sum()
    )
    entity = pd.concat([revenue, delivery], axis=1).reset_index()
    entity["known_margin_pct"] = (entity["revenue"] - entity["known_cost"]) / entity["revenue"] * 100
    entity["imputed_margin_pct"] = (entity["revenue"] - entity["imputed_cost"]) / entity["revenue"] * 100

    # B. Service line margins
    sl_rev = inv_25.groupby("clean_service_line")["invoice_amount"].sum().rename("revenue")
    sl_del = ts_25.groupby("clean_service_line").agg(hours=("hours", "sum"), known_cost=("known_cost_usd", "sum"))
    service = pd.concat([sl_rev, sl_del], axis=1).reset_index()
    service["margin_usd"] = service["revenue"] - service["known_cost"]
    service["margin_pct"] = service["margin_usd"] / service["revenue"] * 100

    # C. FY2024 vs FY2025
    def year_totals(year):
        rev = invoices.loc[invoices["invoice_date"].str.startswith(year), "invoice_amount"].sum()
        cost = ts.loc[ts["week_commencing"].str.startswith(year), "known_cost_usd"].sum()
        return {"revenue": rev, "delivery_cost": cost, "gross_profit": rev - cost,
                "gross_margin_pct": (rev - cost) / rev * 100}
    trend = pd.DataFrame({"FY2024": year_totals("2024"), "FY2025": year_totals("2025")})
    trend["change_pct"] = (trend["FY2025"] / trend["FY2024"] - 1) * 100
    trend.loc["gross_margin_pct", "change_pct"] = trend.loc["gross_margin_pct", "FY2025"] - trend.loc["gross_margin_pct", "FY2024"]

    # D. Invoices vs general ledger
    gl = t["gl_revenue_summary"]
    gl_25 = gl[gl["period_month"].str.startswith("2025")].groupby("entity_code")["revenue_recognised"].sum()
    recon = pd.concat([revenue, gl_25], axis=1).reset_index()
    recon["variance_usd"] = recon["revenue"] - recon["revenue_recognised"]
    recon["variance_pct"] = recon["variance_usd"] / recon["revenue_recognised"] * 100

    return {
        "FY2025 entity performance": entity,
        "FY2025 service line margins": service.sort_values("margin_pct"),
        "FY2024 vs FY2025": trend,
        "FY2025 invoices vs general ledger": recon,
    }


# ---------------------------------------------------------------- 4. Export

def export_star_schema(t, out_dir):
    """Write the cleaned tables as a star schema (5 dimensions, 4 facts) for Power BI."""
    os.makedirs(out_dir, exist_ok=True)
    dates = pd.date_range("2024-01-01", "2025-12-31", freq="D")
    dim_date = pd.DataFrame({
        "date_key": dates.strftime("%Y%m%d").astype(int),
        "full_date": dates.strftime("%Y-%m-%d"),
        "year": dates.year,
        "quarter": "Q" + dates.quarter.astype(str),
        "month_num": dates.month,
        "month_name": dates.strftime("%B"),
        "year_month": dates.strftime("%Y-%m"),
    })
    tables = {
        "dim_entities": t["entities"],
        "dim_clients": t["clients"],
        "dim_projects": t["projects"][["project_id", "client_id", "entity_code", "project_name",
                                       "clean_service_line", "start_date", "end_date",
                                       "contract_value", "status"]],
        "dim_staff": t["staff"],
        "dim_date": dim_date,
        "fact_invoices": t["invoices"],
        "fact_invoice_lines": t["invoice_lines"],
        "fact_timesheets": t["timesheets"],
        "fact_gl_revenue": t["gl_revenue_summary"],
    }
    for name, df in tables.items():
        df.to_csv(os.path.join(out_dir, f"{name}.csv"), index=False)
        print(f"Exported {name}.csv ({len(df):,} rows)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, help="path to the case database")
    parser.add_argument("--out", default="output", help="folder for the CSV exports")
    args = parser.parse_args()

    pd.set_option("display.float_format", lambda x: f"{x:,.2f}")
    with sqlite3.connect(args.db) as conn:
        print("\nRaw table audit\n", audit_raw_tables(conn).to_string(index=False))
        tables = load_and_clean(conn)

    for title, df in analyse(tables).items():
        print(f"\n{title}\n{df.to_string()}")

    print()
    export_star_schema(tables, args.out)


if __name__ == "__main__":
    main()
