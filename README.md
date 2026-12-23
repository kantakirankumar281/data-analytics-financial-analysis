# Financial analysis of retail sales and refunds

**Project author** · Kiran Kumar Kanta

**[Download the interactive dashboard](https://github.com/kantakirankumar281/data-analytics-financial-analysis/raw/refs/heads/main/dashboard.html)** and open the saved HTML file in a browser. Filter by category or channel to compare monthly sales, refund shares and duplicate adjustments. The dashboard works offline using a 2025 snapshot aggregated from this project's order file.

Counting all 24,120 rows in the simulated 2025 order extract would overstate net sales by **$10,202.30**. This analysis traces the difference to repeated records, then examines how refunds affected sales across months and product categories.

## Business problem

How much did duplicate records inflate net sales? Once those records are removed, did higher December sales translate into more revenue after refunds?

## Objectives

- Validate order IDs, dates, amounts and refund reasons.
- Trace discrepancies to the source and reconcile the corrected totals.
- Compare refund dollars with sales volume across months and categories.

## Data and tools

[orders.csv](data/orders.csv) is the unmodified simulated order extract from the retail returns portfolio project (Python generator seed 417). It covers five product categories and two channels. Each order represents one item. The fields are order ID, purchase date, category, channel, price paid, refund and reason. Amounts are in US cents.

Python and Pandas validate the records. SQLite calculates monthly changes and ranks segments. NumPy weights the baseline by sales dollars. Matplotlib produces the charts.

## Workflow

Data preparation → Validation → SQL analysis → Python analysis → Findings

The [validation code](src/analyze.py) flags exact copies before standardizing category labels. It rejects conflicting IDs, invalid dates, missing required values and partial refunds. A blank reason is allowed only for an order with no refund.

The [SQL views](sql/performance.sql) use LAG to calculate monthly changes and DENSE_RANK to rank refund amounts. Python checks the sales, refunds, order counts and net sales from both views against the cleaned orders. The [notebook](notebooks/review.ipynb) walks through the resulting tables.

## Findings

### Repeated orders inflated net sales

| Record set | Rows | Sales | Refunds | Net sales |
|---|---:|---:|---:|---:|
| Source | 24,120 | $2,223,472.00 | $330,712.80 | $1,892,759.20 |
| Extra copies | 120 | $11,578.20 | $1,375.90 | $10,202.30 |
| Unique orders | 24,000 | $2,211,893.80 | $329,336.90 | $1,882,556.90 |

Removing the extra copies reduces both sales and refunds. The difference between those adjustments explains the full change in net sales. The [exception list](reports/duplicates.csv) records the line number of each extra copy, counting the header as line one.

### Higher December sales did not carry through to net sales

From November to December, sales increased by $5,313.50 but refunds increased by $5,594.20. Net sales fell by **$280.70**.

![Refund dollars as a percentage of monthly sales](visuals/refunds.png)

Refunds represented 14.28% of sales in January–October, 16.67% in November and 19.22% in December. Applying the earlier rate to each holiday month's sales gives a combined difference of **$13,436.79** above the benchmark. This comparison holds the refund share constant. Product mix and seasonal changes could explain part of the difference.

### Two segments accounted for half of refunds

Online denim and sneakers accounted for $167,073.70, or 50.73% of all refunds. Online sneakers had higher sales, yet online denim had more refund dollars and a higher refund share of sales (27.84% versus 18.82%).

![Refund dollars by channel and category](visuals/segments.png)

## Recommendations

Check incoming batches for repeated IDs before closing each month. Route conflicting records to review and keep an exception log. Start the refund review with online denim and sneakers, comparing return reasons and product mix before changing the returns policy.

## Reproduce the analysis

Use Python 3.11 from the repository root in an environment with the packages in [requirements.txt](requirements.txt).

```sh
python -m pip install -r requirements.txt
python src/analyze.py build
python -m unittest discover -s src -v
```

Choose a new output folder for each run. The script creates reports and visuals inside it and leaves the checked-in files alone. The [reports](reports/) store money in cents and percentages on a 0–100 scale. January has no previous month for comparison. The notebook is optional.

## Scope

The simulation deliberately increases holiday return risk. Refunds are assigned to the purchase month because settlement dates are unavailable. This is an internal reconciliation of a single extract. Bank deposits, payment processor records and costs are unavailable, so the analysis cannot establish cash balances, profit or recoverable losses.
