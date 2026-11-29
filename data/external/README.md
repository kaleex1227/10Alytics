# External reference data

`external_reference.csv` holds the real, published figures MediStock uses. Everything else about stock (levels, batches, expiry dates) is still simulated, because the case data has no stock fields.

Columns: `item, country, value, unit, year, source_name, source_url, notes`

## What the engine uses

| Rows | Used for |
|---|---|
| `price_per_pack: <medicine>` | Price per pack of 100 in `medistock.py`. Every dollar value in the app, README and deck uses these. |
| `shelf_life_months: <medicine>` | Caps simulated expiry dates. All three are 36 months (12 quarters), longer than the simulated 1 to 8 quarters, so the cap never bites. It is there so a shorter-lived medicine added later can't get an impossible expiry date. |
| `waste_rate_pct` | Compared with the simulated waste rate in the app (Method tab), the notebook (section 8c) and the README. |
| Everything else | Context only. Units differ (share of items, a money total, availability), so these are never compared with the simulated waste rate. |

## Sources and how much to trust them

| Figure | Publisher | Year | Primary? | Confidence |
|---|---|---|---|---|
| Prices and shelf life, 3 medicines | UNICEF Supply Division catalogue | read 28 Nov 2026 | Yes (UNICEF's own catalogue) | High for the figure itself. These are indicative prices for UNICEF procurement, without freight, duty or local mark-up, so they are a floor, not what a district store pays. |
| 3.68% waste, Dessie, Ethiopia | PLOS ONE (peer reviewed) | 2021 | Yes | High |
| 4.87% waste, Jimma Zone hospitals, Ethiopia | Peer-reviewed journal (PubMed Central) | 2024 | Yes | High |
| 5.0% expiry, Western Ethiopia | BMC Health Services Research | 2023 | Yes | High |
| 6.3% waste, Ethiopia (3-year average) | Integrated Pharmacy Research and Practice | 2023 | Yes | High |
| 15.2% of medicines with expiry wastage, 85.6% with a stockout, KwaZulu-Natal | BMC Health Services Research | 2023 | Yes | High, but it counts items, not value, and covers one district |
| RWF 6.05 billion expired at the central store, 2014 to 2018, Rwanda | Rwanda Journal of Medicine and Health Sciences | 2021 | Yes | High for the value; there's no rate to compare |
| 34.3% essential drug availability in primary facilities, Nigeria | National Bureau of Statistics survey, read through TheCable news report | 2023 | No (secondary) | Medium |
| 52% service readiness in health centres (77% hospitals), pooled across 10 countries | Bulletin of the WHO | 2017 | Yes | High, but pooled, so not a per-country figure |

## Cleaning steps

1. Kept only official catalogues and peer-reviewed studies; one news-reported government figure (Nigeria) is kept and marked medium confidence.
2. Converted every price to USD per pack of 100 tablets, the unit the engine already used. All three UNICEF items are sold as 10x10 blister packs, so no conversion was needed beyond checking the pack size on each page.
3. Converted shelf life from years to months where the page gave years (3 years = 36 months). The engine divides by 3 to get quarters.
4. Split figures by what they measure (value wasted, items affected, money total, availability) and gave each kind its own `item` name, so nothing with different units is averaged or compared by mistake.
5. Did not average the four Ethiopian rates: they cover different years, facility types and definitions. We show them as a range (3.68% to 6.3%).
6. Recorded the year of each figure. UNICEF pages give no price date, so the year is the date we read the page.

## What we looked for and couldn't verify

- **A value-based waste rate for Kenya, Malawi, Nigeria, Rwanda, South Africa or Uganda.** A Kenyan minister was quoted in the press giving a 32% expiry rate against a global 3% to 5%, but we could not find the underlying report, so it is left out. The Uganda study in the Bulletin of the WHO (2010) reports how outlets dispose of expired stock, not a rate.
- **Per-country availability of these three exact medicines.** The SARA and SPA surveys report availability for long lists of medicines and the WHO paper pools 10 countries, so we only use the pooled readiness score as context.
- **An MSH International Medical Products Price Guide figure for amoxicillin 250mg.** The MSH table we found gives metformin 500mg at 1.50 US cents per tablet (2015), close to UNICEF's 1.66 cents, which is a useful cross-check. But it lists amoxicillin at 500mg only, so we used UNICEF for all three.
