# Spin Rate — Client Data Input Specification

Spin Rate ranks items by the gap between **speed** (units per store per week) and
**reach** (ACV%). It consumes the shared POS contract (`lailara_engagement.pos`):
weekly **scans**, the **authorization** log, the **store** dimension, plus a
Spin-Rate-specific **products** file.

It shows **no dollar forecast**: scan data cannot show whether an item keeps its
speed in new stores. Column names are canonical; map your headers in
`engagement.yml`.

## §Scans — weekly POS scan movement (required)
| Column | Type | Required | Used for |
|---|---|---|---|
| `store_id` | identifier (text) | **required** | door counts |
| `sku` | identifier (text) | **required** | per-SKU speed |
| `week_ending` | date | **required** | window + days-in-period |
| `units_sold` | number ≥ 0 | **required** | speed numerator |
| `dollars_sold` | number ≥ 0 | **required** | past sales, shown with their period |

## §Authorizations — the distribution log (required)
`sku`, `store_id`, `authorized_date` (**required**), `deauthorized_date` (optional).
Pairs live on the as-of date count as reach. An item with no live pair is named in
the report and not ranked.

## §Stores — the store dimension (required)
`store_id` (**unique**), `retailer_id`, `chain_name`, `region`, `state`,
`volume_tier` — the tier drives ACV weighting.

## §Products — item master (required for Spin Rate)
| Column | Type | Required | Used for |
|---|---|---|---|
| `sku` | identifier (text) | **required** | join key |
| `product_line` | string | **required** | shown beside each item |

## Required declarations (`basis:`)
- **`week_convention`** — validates every `week_ending` weekday (see the shared
  contract).
- **`scan_basis`**: `retail_scan` | `wholesale`; what `dollars_sold` is measured in.
  Printed beside the sales column and carried into the provenance footer.

Scans grain `(store_id, sku, week_ending)` is validated unique;
`deauthorized_date >= authorized_date` is validated.

## Column mapping (`engagement.yml`)
```yaml
client: {name: Your Brand}
engagement: {id: YB-2026-08}
as_of_date: 2026-06-27
basis:
  week_convention: week_ending_saturday
  scan_basis: retail_scan
inputs:
  scans: client-data/scans.csv
  authorizations: client-data/auth.csv
  stores: client-data/stores.csv
  products: client-data/products.csv
columns:
  store_id: "Store #"
  sku: "Item Code"
  week_ending: "Week Ending"
  units_sold: "Scan Units"
  dollars_sold: "Scan $"
```
