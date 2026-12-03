"""Draw the two report pages (same layout as the Power BI report) from the pipeline output.

Usage: python report_pages.py --data output --out ../images
"""
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, Rectangle

for f in font_manager.findSystemFonts():
    if "Inter" in f:
        font_manager.fontManager.addfont(f)
plt.rcParams.update({"font.family": "Inter", "font.size": 10})

INK, MUTED, LINE = "#252423", "#605e5c", "#e1dfdd"
NAVY, RED, BLUE, SLATE, ORANGE = "#1f2a44", "#e0262b", "#118dff", "#5f6b84", "#f97a1f"


def esc(s):
    return str(s).replace("$", r"\$")


def m(v, d=2):
    return f"${v/1e6:.{d}f}M"


def load(d):
    d = Path(d)
    ts = pd.read_csv(d / "fact_timesheets.csv", parse_dates=["week_commencing"])
    inv = pd.read_csv(d / "fact_invoices.csv", parse_dates=["invoice_date"])
    proj = pd.read_csv(d / "dim_projects.csv")
    ent = pd.read_csv(d / "dim_entities.csv").set_index("entity_code")
    gl = pd.read_csv(d / "fact_gl_revenue.csv")
    keep = ["project_id", "entity_code", "clean_service_line"]
    ts = ts.merge(proj[keep], on="project_id")
    inv = inv.merge(proj[keep], on="project_id")
    ts["year"], inv["year"] = ts.week_commencing.dt.year, inv.invoice_date.dt.year
    gl["year"] = gl.period_month.str[:4].astype(int)
    return ts, inv, ent, gl


# ---------- page furniture ----------
def frame(fig, title):
    fig.text(0.025, 0.925, title, fontsize=19, weight="bold", color=INK)
    for i, y in enumerate(["2024", "2025"]):
        x = 0.615 + i * 0.075
        fig.patches.append(Rectangle((x, 0.895), 0.075, 0.07, transform=fig.transFigure,
                                     fc="#c8c6c4" if y == "2025" else "white", ec="#8a8886", lw=1))
        fig.text(x + 0.0375, 0.93, y, ha="center", va="center", fontsize=9, color=INK)
    fig.text(0.785, 0.95, "Entity", fontsize=10, color=INK)
    fig.patches.append(Rectangle((0.785, 0.895), 0.19, 0.035, transform=fig.transFigure, fc="white", ec="#8a8886", lw=1))
    fig.text(0.79, 0.912, "All", fontsize=9, color=INK, va="center")
    fig.text(0.968, 0.915, "v", fontsize=9, color=INK, va="center", ha="right")


def cards(fig, items):
    w, gap, x0 = 0.95 / len(items), 0.004, 0.02
    for i, (value, label) in enumerate(items):
        x = x0 + i * w
        fig.patches.append(FancyBboxPatch((x + gap, 0.73), w - 2 * gap, 0.13, transform=fig.transFigure,
                                          boxstyle="round,pad=0,rounding_size=0.008", fc="white", ec=LINE, lw=1.2))
        fig.text(x + w / 2, 0.81, esc(value), ha="center", va="center", fontsize=27, weight="bold", color=INK)
        fig.text(x + w / 2, 0.755, label, ha="center", va="center", fontsize=11, color=MUTED)


def heading(fig, x, y, title, sub):
    fig.text(x, y, title, fontsize=13, color=INK, weight="medium")
    fig.text(x, y - 0.015, esc(sub), fontsize=9.5, color=MUTED, va="top", linespacing=1.4)


def clean(ax):
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)


def table(fig, rect, cols, rows, total, widths):
    ax = fig.add_axes(rect); ax.axis("off"); ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    xs, acc = [], 0
    for wdt in widths:
        xs.append(acc); acc += wdt
    xs = [x / acc for x in xs] + [1.0]
    h = 1 / (len(rows) + 2)

    def put(vals, y, bold=False):
        for i, v in enumerate(vals):
            right = i >= 2
            x = xs[i + 1] - 0.008 if right else xs[i] + 0.004
            ax.text(x, y, esc(v), ha="right" if right else "left", va="center", fontsize=10,
                    weight="bold" if bold else "normal", color=INK)
    put(cols, 1 - h / 2, bold=True)
    ax.plot([0, 1], [1 - h, 1 - h], color=BLUE, lw=1.2)
    for r, row in enumerate(rows):
        y = 1 - h * (r + 1.5)
        put(row, y)
        if r < len(rows) - 1:
            ax.plot([0, 1], [y - h / 2] * 2, color=LINE, lw=0.8)
    ax.plot([0, 1], [h, h], color=BLUE, lw=1.2)
    put(total, h / 2, bold=True)


# ---------- pages ----------
def summary(ts, inv):
    y5, i5 = ts[ts.year == 2025], inv[inv.year == 2025]
    rev, cost = i5.invoice_amount.sum(), y5.known_cost_usd.sum()
    con = y5[y5.engagement_type == "Contract"]
    return dict(rev=rev, cost=cost, gm=rev - cost, gmp=(rev - cost) / rev * 100,
                con_h=con.hours.sum(), hours=y5.hours.sum(), con_pct=con.hours.sum() / y5.hours.sum() * 100,
                positions=con.staff_id.nunique())


def kpis(fig, s):
    cards(fig, [(m(s["rev"]), "Total Invoiced Revenue"), (m(s["cost"]), "Known Delivery Cost"),
                (m(s["gm"]), "Known Gross Margin ($)"), (f"{s['gmp']:.2f}%", "Known Gross Margin (%)"),
                (f"{s['con_pct']:.2f}%", "Contractor Ratio %")])


def page1(ts, inv, ent, out):
    s = summary(ts, inv)
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    frame(fig, "Corbel Group — FY2025 Executive Performance Summary")
    kpis(fig, s)

    rev = inv.groupby("year").invoice_amount.sum()
    cost = ts.groupby("year").known_cost_usd.sum()
    heading(fig, 0.025, 0.675, "YoY Financial Divergence (FY2024 vs FY2025)",
            f"Revenue grew +{(rev[2025]/rev[2024]-1)*100:.1f}% ({m(rev[2025]-rev[2024])}), but direct delivery costs "
            f"escalated +{(cost[2025]/cost[2024]-1)*100:.1f}% ({m(cost[2025]-cost[2024])}),\ncausing profit collapse.")
    ax = fig.add_axes([0.06, 0.42, 0.36, 0.18]); clean(ax)
    for off, ser, c, lab in [(-0.2, rev, NAVY, "Total Invoiced Revenue"), (0.2, cost, RED, "Known Delivery Cost")]:
        bars = ax.bar([0 + off, 1 + off], [ser[2024] / 1e6, ser[2025] / 1e6], width=0.4, color=c, label=lab)
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.8, esc(f"${b.get_height():.0f}M"),
                    ha="center", fontsize=9, color=MUTED)
    ax.set_xticks([0, 1], ["2024", "2025"], fontsize=9, color=MUTED); ax.set_yticks([])
    ax.set_ylim(0, 38); ax.set_xlim(-0.9, 1.9)
    ax.set_xlabel("Year", fontsize=9, color=INK)
    ax.set_ylabel(esc("Revenue and cost ($M)"), fontsize=9, color=INK)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.6, 1.0), ncol=2, fontsize=9, handlelength=0.8,
              handletextpad=0.4)

    y5, i5 = ts[ts.year == 2025], inv[inv.year == 2025]
    e = (i5.groupby("entity_code").invoice_amount.sum().to_frame("rev")
         .join(y5.groupby("entity_code")[["hours", "known_cost_usd", "imputed_cost_usd"]].sum())
         .join(y5[y5.engagement_type == "Contract"].groupby("entity_code").hours.sum().rename("con"))
         .join(ent.entity_name))
    e["gm"] = e.rev - e.known_cost_usd
    e["gmp"] = e.gm / e.rev * 100
    e["igm"] = e.rev - e.imputed_cost_usd
    low = e.gmp.idxmin()
    heading(fig, 0.53, 0.675, "FY2025 Gross Margin % by Entity",
            f"{low} ({e.loc[low,'entity_name'].replace('Corbel ','')}) recorded lowest margin at "
            f"{e.loc[low,'gmp']:.2f}% due to senior grade over-allocation.")
    ax = fig.add_axes([0.70, 0.42, 0.25, 0.18]); clean(ax)
    srt = e.sort_values("gmp")
    ax.barh(srt.entity_name, srt.gmp, color=BLUE, height=0.75)
    for i, v in enumerate(srt.gmp):
        ax.text(v + 0.3, i, f"{v:.1f}%", va="center", fontsize=9, color=MUTED)
    ax.set_xticks([]); ax.tick_params(axis="y", labelsize=9, labelcolor=INK)

    heading(fig, 0.025, 0.335, "Entity Operational & Delivery Performance Matrix",
            "Detailed breakdown of revenue, hours, contractor mix, direct cost, and gross margin by entity.")
    rows = [[c, r.entity_name, f"${r.rev:,.0f}", f"{r.hours:,.0f}", f"{r.con:,.0f}", f"${r.known_cost_usd:,.0f}",
             f"${r.gm:,.0f}", f"{r.gmp:.2f}%", f"${r.igm:,.0f}"] for c, r in e.iterrows()]
    t = e.sum(numeric_only=True)
    total = ["Total", "", f"${t.rev:,.0f}", f"{t.hours:,.0f}", f"{t.con:,.0f}", f"${t.known_cost_usd:,.0f}",
             f"${t.gm:,.0f}", f"{t.gm/t.rev*100:.2f}%", f"${t.igm:,.0f}"]
    table(fig, [0.025, 0.04, 0.95, 0.24],
          ["Entity Code", "Name", "Revenue", "Total Delivery Hours", "Contractor Hours", "Known Delivery Cost",
           "Margin ($)", "Margin (%)", "Imputed Gross Margin ($)"], rows, total,
          [0.8, 2.2, 1.1, 1.4, 1.2, 1.4, 1.1, 0.9, 1.8])
    fig.savefig(out / "page1_executive_summary.png", facecolor="white")
    plt.close(fig)


def page2(ts, inv, ent, gl, out):
    s = summary(ts, inv)
    fig = plt.figure(figsize=(16, 9), dpi=120, facecolor="white")
    frame(fig, "Corbel Group — Service Line Leakage & GL Audit")
    kpis(fig, s)

    y5, i5 = ts[ts.year == 2025], inv[inv.year == 2025]
    sl = (i5.groupby("clean_service_line").invoice_amount.sum().to_frame("rev")
          .join(y5.groupby("clean_service_line")[["hours", "known_cost_usd"]].sum()))
    sl["gm"] = sl.rev - sl.known_cost_usd
    sl["gmp"] = sl.gm / sl.rev * 100
    sl = sl.sort_values("gmp")
    da = sl.loc["Data & Analytics"]
    heading(fig, 0.025, 0.675, "FY2025 Gross Margin % by Service Line",
            f"PROFIT LEAKAGE: Data & Analytics delivered {da.hours/1e3:.1f}K hours at an untenable "
            f"{da.gmp:.2f}% margin\n(${da.gm/1e3:.1f}K gross profit).")
    ax = fig.add_axes([0.15, 0.37, 0.30, 0.22]); clean(ax)
    ax.barh(sl.index, sl.gmp, color=[RED if n == "Data & Analytics" else SLATE for n in sl.index], height=0.75)
    for i, v in enumerate(sl.gmp):
        ax.text(v + 0.3, i, f"{v:.1f}%", va="center", fontsize=9, color=MUTED)
    ax.set_xticks([]); ax.tick_params(axis="y", labelsize=9, labelcolor=INK)

    heading(fig, 0.53, 0.675, "FY2025 Delivery Hours by Engagement Type",
            f"{s['con_h']:,.0f} Contractor Hours ({s['con_pct']:.2f}%) logged across {s['positions']} uncosted positions.")
    ax = fig.add_axes([0.62, 0.355, 0.18, 0.25])
    perm = s["hours"] - s["con_h"]
    ax.pie([s["con_h"], perm], colors=[ORANGE, NAVY], startangle=90, counterclock=False,
           wedgeprops=dict(width=0.38, edgecolor="white", linewidth=1))
    ax.annotate(f"{s['con_h']/1e3:.1f}K ({s['con_pct']:.2f}%)", xy=(-0.18, 0.97), xytext=(-1.25, 1.1),
                fontsize=8.5, color=MUTED, arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6))
    ax.annotate(f"{perm/1e3:.1f}K ({100-s['con_pct']:.2f}%)", xy=(0.3, -0.95), xytext=(0.65, -1.2),
                fontsize=8.5, color=MUTED, arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.6))
    fig.text(0.69, 0.33, "engagement_type", fontsize=9, weight="bold", color=INK)
    for x, c, lab in [(0.775, NAVY, "Permanent"), (0.835, ORANGE, "Contract")]:
        fig.patches.append(plt.Circle((x, 0.336), 0.004, transform=fig.transFigure, color=c))
        fig.text(x + 0.008, 0.33, lab, fontsize=9, color=INK)

    g = gl[gl.year == 2025].groupby("entity_code").revenue_recognised.sum()
    v = i5.groupby("entity_code").invoice_amount.sum().to_frame("rev").join(g).join(ent.entity_name)
    v["var"] = v.rev - v.revenue_recognised
    v["pct"] = v["var"] / v.revenue_recognised * 100
    top = v["var"].idxmax()
    heading(fig, 0.025, 0.28, "Entity Billing vs GL Revenue Reconciliation",
            f"{top} shows a {m(v.loc[top,'var'])} ({v.loc[top,'pct']:.1f}%) billing lag vs GL recognition "
            f"due to Q1 deferred reversals.")
    rows = [[c, r.entity_name, f"${r.rev:,.0f}", f"${r.revenue_recognised:,.0f}", f"{r.pct:.2f}%",
             f"${r['var']:,.0f}"] for c, r in v.iterrows()]
    t = v.sum(numeric_only=True)
    total = ["Total", "", f"${t.rev:,.0f}", f"${t.revenue_recognised:,.0f}",
             f"{t['var']/t.revenue_recognised*100:.2f}%", f"${t['var']:,.0f}"]
    table(fig, [0.025, 0.03, 0.95, 0.19],
          ["Entity Code", "Name", "Revenue", "GL Recognised Revenue", "Billing vs GL Variance (%)",
           "Billing vs GL Variance ($)"], rows, total, [0.8, 2.4, 1.3, 1.7, 1.8, 1.8])
    fig.savefig(out / "page2_service_lines_and_ledger.png", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", default="output")
    p.add_argument("--out", default="../images")
    a = p.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ts, inv, ent, gl = load(a.data)
    page1(ts, inv, ent, out)
    page2(ts, inv, ent, gl, out)
    print("Saved report pages to", out)
