# Corbel Group: revenue up 16%, gross profit down 35%

Corbel Group is a professional services company with three businesses: engineering, advisory and facilities. In FY2025 it billed more than ever, and made far less money. The CEO asked two questions: how did each part of the business really perform, and can we rely on the numbers?

I worked through the data, found three reasons the margin fell, and wrote a one-page recommendation for the CEO.

*This started as a take-home case study for an analyst role. I've changed the company, names, region and currency, and scaled every amount by the same factor. The percentages, findings and recommendation are exactly as I found them.*

## What I found

| | FY2024 | FY2025 | Change |
| --- | ---: | ---: | ---: |
| Invoiced revenue | $26.29M | $30.44M | +15.8% |
| Delivery labour cost | $16.85M | $24.30M | +44.2% |
| Gross profit | $9.44M | $6.14M | −35.0% |
| Gross margin | 35.9% | 20.2% | −15.7 pts |

![FY2025 summary: revenue, cost, margin by business](images/page1_executive_summary.png)

Costs grew almost three times faster than revenue. Three things explain most of it.

**1. One service line barely made money.** Data & Analytics billed $2.09M but took 36,418 hours to deliver, leaving an 8.7% margin ($181K). The other service lines made between 17% and 27%.

**2. Contractor costs weren't in the books.** 41,222 contractor hours, 8.6% of all delivery time, had no cost rate in the timesheets, so they looked free. I costed them at the average permanent rate for the same grade. That adds about $2.27M of cost and takes the real margin down to 12.7%.

**3. Billing and the ledger didn't agree.** Invoices came to $2.55M (9.1%) more than the revenue recorded in the general ledger. Almost all of it, $2.36M, was in Corbel Engineering Services, where billing ran 24.1% ahead of the ledger. The ledger shows negative adjustments in January, which points to timing and reversals rather than missing revenue. I flagged it to be confirmed with finance rather than guessing.

![Service line margins, contractor share and billing vs ledger](images/page2_service_lines_and_ledger.png)

*I built the original report in Power BI. These two pages are redrawn in Python from the renamed data, so the figures match the write-up.*

## What I recommended

I gave the CEO three options:

- **A. Keep going as is.** Margin keeps falling.
- **B. Targeted fixes (recommended):**
  - keep contractor hours under 5% of delivery
  - set a 15% minimum margin on Data & Analytics bids
  - rebalance senior and junior staff in Advisory, the lowest-margin business at 16.6%
- **C. Freeze all contractor work now.** It risks breaking client contracts.

Option B was estimated to recover $2.3M–$3.0M of gross profit within six months. The success measure was group margin back above 28.5%, owned by the COO. The full memo is [here](docs/memo.md).

## How I worked

1. **Checked the data before using it.** I looked at row counts, keys and empty values in all eight tables, and found four problems:
    - entity codes with stray spaces, which silently broke joins
    - the same service line under two names (M&E and Mechanical & Electrical; Consulting and Advisory)
    - project statuses written two ways
    - 2,984 contractor timesheet rows with no cost rate
2. **Fixed what I could and kept the rest visible.** I cleaned the codes and names. For the missing contractor costs I kept two versions of margin, as recorded and with contractors costed, so the gap is shown instead of hidden.
3. **Built a star schema** (5 dimensions, 4 fact tables) and wrote the measures in DAX: known vs estimated margin, contractor share, year-on-year change, and billing vs ledger.
4. **Built a two-page Power BI report and a one-page CEO memo,** leading with the conclusion and options, and including what I wasn't sure of.

## What I'd say the data can't support

- The real contractor cost. I used permanent rates as a stand-in, and contractor rates are usually higher, so $2.27M is likely a floor.
- The full cause of the billing gap. That needs the finance team's journal entries, not just the summary ledger.

## Files

| Folder | What's in it |
| --- | --- |
| [`python/`](python/margin_pipeline.py) | Data checks, cleaning, the FY2025 analysis, the export for Power BI, and the two report pages |
| [`sql/`](sql/01_schema_transformation.sql) | The same cleaning and the billing vs ledger reconciliation in SQL |
| [`powerbi/`](powerbi/dax_measures.dax) | DAX measures |
| [`docs/`](docs/memo.md) | The CEO memo |

The case data itself isn't included.

---

**Maaz Bin Salman**, Senior Data Analyst · [Portfolio](https://maazbinsalman.github.io) · [LinkedIn](https://www.linkedin.com/in/maazbinsalman/)
