# MediStock Africa

**Spot medicine that will expire, catch demand surges early, and move stock to where it's needed before anything is wasted.**

10Alytics Global Hackathon 2026, Track 1: Health, SDG 12 (Responsible Consumption and Production)

**Team Trial and Error:** Alex Lee, Stephane Nassif, Azuokuwa Michael Nwokeocha

**Live demo:** https://kaleex1227.github.io/10Alytics/, **Demo video:** [`media/MediStock_Africa_demo.mp4`](media/MediStock_Africa_demo.mp4), **How we worked with the data:** [`METHODS.md`](METHODS.md)

![MediStock Africa app, decisions as of 2020 Q4](media/app_screenshot.jpg)

> **Read this first.** The health signals come from the 10Alytics case dataset, which is synthetic. Stock levels and expiry dates are simulated, because the case data has none. Medicine prices and the waste benchmarks are real and cited. Every screen and chart says which is which.

## Quick start

You need Python 3.11 or newer (we tested on 3.13).

```bash
pip install -r requirements.txt

python medistock.py          # decisions for 2020 Q4, plus the backtest and model comparison
python check_data.py         # every data check and cleaning count from METHODS.md
python -m pytest -q          # engine tests (browser tests run too if Playwright is installed)
```

To see the app, open `index.html` in any browser. It works offline and needs no server.

## How it works

1. **Clean and join** the case tables, and keep the 28 African regions (7 countries, 2018 Q1 to 2024 Q4).
2. **Estimate demand** for three medicines from health signals: respiratory illness for amoxicillin, diabetes for metformin, heart disease for amlodipine.
3. **Forecast** next quarter with Holt's smoothing. It beat a naive forecast and a linear regression in a rolling test (4.35% average error).
4. **Flag surges** when demand is 15% or more above its 4-quarter average. Once flagged, demand stayed high 91% of the time.
5. **Check stock** (simulated) first-expiry-first-out, and find batches that will expire unused.
6. **Recommend**, cheapest first: move expiring stock to a region that needs it, top up surging regions from calm ones, then order. A pharmacist approves every move.

Each step, with the exact rules, the regression equation and a worked example, is in [`METHODS.md`](METHODS.md).

## Deliverables checklist

| Official deliverable | Where to find it |
|---|---|
| 1. Project proposal | This README: problem, objectives and solution below; full detail in `CONCEPT.md` |
| 2. Dataset | `data/` (case dataset and data dictionary); `data/external/` (cited prices, shelf life and waste benchmarks); `app_inputs_africa_regions_2024.csv` and `app_data.json` (processed) |
| 3. Notebook / Python scripts | `notebook/medistock_analysis.ipynb`, `medistock.py`, `check_data.py`; every cleaning step explained in `METHODS.md` |
| 4. Machine learning model | Linear regression trained each quarter on past data, compared with Holt's smoothing and a naive baseline (`compare_forecasts` in `medistock.py`, notebook section 8b; equation and worked example in `METHODS.md` section 4) |
| 5. Interactive dashboard | `index.html`, live online (link at the top) |
| 6. Working prototype | the same web app: forecasts, flags, recommendations and an approval flow |
| 7. Code repository | this repository, with this README explaining how to run and host it |
| 8. Impact assessment | "Impact" section below |
| 9. Final presentation | 12-slide PDF deck, submitted on the portal |
| 10. Demo video | `media/MediStock_Africa_demo.mp4` (82 seconds, 2.1 MB) |

## The problem

Public medical stores in the same country often have the opposite problem at the same time. One region holds medicine that will expire on the shelf, while another runs out.

- In public health facilities in Dessie, Ethiopia, wastage was 3.68% of medicine value, and 92% of it came from expiry ([PLOS ONE, 2021](https://doi.org/10.1371/journal.pone.0259160)).
- In eight KwaZulu-Natal facilities, 85.6% of medicines studied had stockouts while 50.6% were overstocked ([BMC Health Services Research, 2023](https://doi.org/10.1186/s12913-023-10096-4)).
- It's uneven within countries too. Nigeria's 2023 National Health Facility Survey found essential medicines available and unexpired in 53.6% of primary health facilities in Delta State, but only 13.7% in Kebbi State ([National Bureau of Statistics, Nigeria](https://microdata.nigerianstat.gov.ng/index.php/catalog/149)).
- Moving stock between facilities is already allowed. Uganda has had a redistribution strategy since 2012, yet only about a third of facilities in one district followed it ([Kyalisiima et al., 2023](https://doi.org/10.1186/s40545-023-00545-0)). The hard part is knowing what to move, from where, to where, and when.

## What we built

1. **An analysis of the case dataset** (`notebook/medistock_analysis.ipynb`). It answers all five areas in the brief, and tests which signals are strong enough to drive a demand forecast.
2. **`medistock.py`**, a short, readable Python engine. Every quarter it:
   - turns health signals into demand for 3 medicines (respiratory illness for amoxicillin, diabetes for metformin, cardiovascular disease for amlodipine);
   - forecasts next quarter with Holt's smoothing;
   - flags a **surge** when demand is 15%+ above its 4-quarter average; smaller rises show as **watch** only;
   - checks simulated stock oldest-first to find batches that will expire unused;
   - recommends, cheapest first: **expiry rescue**, then **surge pre-position**, then **order** from the medical store (urgent if in a surge);
   - tests itself: a backtest of the surge flag and a comparison of three forecasting models.
3. **A web app** (`index.html`) that shows exactly the engine's results, so the numbers always match. You can replay any quarter from 2019 to 2024. Regions are sorted by urgency, each opens to show its forecast, advice and stock batches, and a district pharmacist approves actions (observers can only view).
4. **Tests:** 31 for the engine rules and 8 browser tests for the app.
5. **`CONCEPT.md`:** users, workflow, delivery hand-off, data needs, pilot metrics and risks.

## What already exists

This isn't a new problem, and we're not the first to work on it.

| Tool | What it does | Where MediStock differs |
|---|---|---|
| Dagu (Ethiopia), Open mSupply, OpenLMIS | Record stock and movements, raise store-level expiry and stockout alerts, turn stock data into orders | MediStock reads that data and suggests transfers between stores |
| [Macro-Eyes STRIATA](https://solve.mit.edu/solutions/41086) | Machine-learning forecasts and advice on reallocating supply, used by governments including Nigeria and Sierra Leone | The closest tool to ours. MediStock uses simple rules a pharmacist can check, and nothing moves without approval |
| Shelf Life, Medrack | Private-pharmacy forecasting; resale of near-expiry stock | MediStock is for public medical stores and facilities |

We haven't shown that our approach beats these. A pilot would have to.

## Real vs simulated: please read

| Part | Source |
|---|---|
| Population, respiratory illness, diabetes and cardiovascular prevalence, 2018 to 2024 | 10Alytics case dataset. **This data is synthetic by design** (see `data/DATA_DICTIONARY.md`). |
| Price per pack of 100, shelf life | **Real, cited.** UNICEF Supply Catalogue indicative prices (amoxicillin 250mg $4.67, metformin 500mg $1.66, amlodipine 5mg $1.91) and shelf life (36 months each). Read from `data/external/external_reference.csv`. |
| Published waste and availability benchmarks | **Real, cited.** Four Ethiopian field studies (3.68% to 6.3% of medicine value wasted), plus South African, Rwandan, Nigerian and multi-country context figures. Same file; see `data/external/README.md`. |
| Stock levels, batches, expiry dates, usage per patient | **Simulated for the demo.** Settings tuned so average waste (4.1% of stock value) sits inside the published Ethiopian range of 3.68% to 6.3%. Because we tuned it, that match is a sanity check, not evidence. |

Region codes like NGA-R02 are the case dataset's regions, not real places. A pilot would use each country's real administrative units: states in Nigeria, counties in Kenya, provinces in South Africa, regions in Ethiopia, and districts in Malawi, Rwanda and Uganda. It would track stock per facility and per batch, not one balance per area. A good first pilot pairs areas far apart on availability, such as Kebbi and Delta in Nigeria.

The case dataset has **no stock, consumption, expiry or procurement fields**. The app shows a "Demo data" banner on every screen, and every notebook chart carries a synthetic-data footer.

## Key findings from the case data

All numbers describe the synthetic scenario, not real countries. Section 9 of the notebook has the method for each.

| Area | Finding |
|---|---|
| Pandemic shock | ICU occupancy rose from 71.0% to 81.2% (mean of 32 countries), up in every country, from +0.3 pts (Australia) to +20.1 pts (Egypt). African countries rose more (+14.3 pts vs +9.0 elsewhere). |
| ED performance | 4-hour performance briefly *improved* in 2020 Q2 (82.2%), then fell to 63.0% in 2022 Q3, during recovery. By 2024 Q4 it was 70.5%, still 9.2 pts below the 79.7% baseline. |
| Respiratory illness | Peaked at 10.92% in 2021 Q1; back at the 8.66% baseline by 2023 Q1. |
| Elective backlog | Mean wait went from 9.5 weeks (2019) to 17.8 weeks (2021). 23 of 32 countries rose by 1.5 to 2.25 times. Sweden, Denmark, Finland and Germany were back within 10% of 2019 by 2022 Q3, Norway by 2022 Q4. |
| UK vs EU waits | UK waits were 198% of their 2019 level in 2024; the EU mean was back to 129%. |
| Spending | The UK spent $4,758 per person on average, 86% of the EU mean ($5,544), in every year. The gap widened from $709 to $855. |
| Workforce | Burnout peaked in 2022 (72.2, up from 57.9 in 2018). Vacancy and burnout are correlated across 1,484 region-years (r = 0.58; within single years r = 0.35 to 0.49), which is correlation, not cause. UK vacancies sat above the EU every year (16.3% vs 9.8% at the 2022 peak). UK burnout fell least of the 19 high-income countries after 2022. |
| Chronic disease | Cardiovascular disease and diabetes rise steadily in every WHO region with no pandemic break. Recorded cancer rose 3.7% in high-income countries and *fell* 11.2% in low-income ones, which more likely reflects missed diagnoses. |
| Demand signal | Respiratory illness moves with ICU occupancy in the same quarter (r = 0.77). It does not lead it: the one-quarter lag is the same in both directions (0.63 each way across countries). |

## How reliable is the surge flag?

We replayed every quarter from 2019 to 2024 (28 regions x 3 medicines):

- **53 surge flags; the next quarter stayed high 91% of the time.** Moving stock early pays off.
- **Small 5%+ rises became a surge only 5% of the time** (19 of 364). They are shown as "watch" and never trigger an order.

So MediStock catches a surge in its first quarter and tops up stock for the rest of it. Warning weeks ahead would need weekly disease surveillance data, which is the pilot step (see CONCEPT.md).

## Which forecasting model?

We compared three models with a rolling test. For every quarter from 2020 Q1 on, each model forecasts the next quarter using only data known at the time.

| Model | Amoxicillin | Metformin | Amlodipine | All medicines |
|---|---|---|---|---|
| Naive (same as last quarter) | **7.21%** | 2.85% | 3.48% | 4.51% |
| Holt's smoothing | 7.57% | **2.41%** | **3.06%** | **4.35%** |
| Linear regression (growth + ICU change) | 7.53% | 2.44% | 3.15% | 4.38% |

Mean absolute % error, lower is better.

- **Holt's smoothing wins overall** and for the steady chronic-disease medicines, so MediStock uses it.
- **For amoxicillin, nothing beats the naive forecast.** Respiratory demand jumped with the pandemic, and no model using past data saw it coming. That is why MediStock flags surges as they start and then plans on the latest level, rather than claiming to predict them.

The regression equation, how it is trained and a worked example are in [`METHODS.md`](METHODS.md#4-forecasting-next-quarter).

## Impact (demo estimate)

In 2020 Q4, mid-surge, across the 28 African regions:

| Metric | Value |
|---|---|
| Stock value that would expire unused | $364k (4.1% of $8.86M held) |
| Expiry rescues | 7 transfers, $180k put to use (49% of the at-risk value) |
| Surge pre-positioning | 4 transfers, $162k sent to surging regions before they run out |
| Urgent orders | 6, where no nearby region had spare stock |
| Packs kept in use without new procurement | about 59,000 packs of 100 saved from expiry, plus about 35,000 moved to surging regions before they run out |

Across all 24 quarters, simulated waste averages 4.1% of stock value and expiry rescues recover about half of it (50%). Dollar values use the cited UNICEF prices; the stock behind them is simulated. For the Health track's question, this is patient capacity: medicine already paid for reaches patients instead of the bin, so the same budget treats more people. These are **simulated estimates**, not measured outcomes. A pilot would measure expired value as % of stock, stockout days, approval rate, time to delivery and cost per transfer from real stock records.

### Environmental impact (estimate)

Expired medicine has to be destroyed. WHO guidance on pharmaceutical waste recommends high-temperature incineration with flue gas treatment, which many districts don't have. When expired stock is dumped or burned at low temperature, antibiotics in particular can add to drug resistance. UNEP's 2026 guidance on unused medicines puts prevention at source first, which is exactly what an expiry rescue does.

We count what stays out of that waste stream as **active ingredient**, because it comes straight from the label with no outside factor: packs x 100 tablets x strength.

| 2020 Q4 | Would expire unused | Kept in use by expiry rescues |
|---|---|---|
| Amoxicillin 250mg (antibiotic) | 1,472 kg | 671 kg |
| Metformin 500mg | 2,452 kg | 1,498 kg |
| Amlodipine 5mg | 2 kg | 1 kg |
| **Total** | **3,926 kg** | **2,170 kg (55%)** |

Across all 24 quarters, rescues keep about 2.1 tonnes of active ingredient a quarter out of disposal on average, about 0.6 tonnes of it antibiotic (`charts/10_environment_estimate.png`, `python make_environment_chart.py`).

This is a floor, not a full count. Whole tablets weigh more than their active ingredient, and blisters and boxes add more again, but we have no verified weights for these exact products, so we leave them out. We give no CO2 figure: we found no verified emission factor for medicine disposal in these countries. Like the dollar figures, it comes from simulated stock (SDG 12.4 and 12.5).

### Simulated waste vs published benchmarks

| | Waste, % of stock value | Source |
|---|---|---|
| MediStock simulation, all 7 countries, 24 quarters | 4.1% | simulated |
| Dessie, Ethiopia, public facilities | 3.68% | real, PLOS ONE 2021 |
| Jimma Zone, Ethiopia, public hospitals | 4.87% | real, peer reviewed 2024 |
| Western Ethiopia, public supply chain | 5.0% (expiry) | real, BMC Health Services Research 2023 |
| Ethiopia, Integrated Pharmacy Research and Practice | 6.3% | real, 2023 |

The overall simulated rate sits inside the published range, and so does every one of the 24 quarters (notebook section 8c, `charts/08_waste_vs_benchmarks.png`). The per-country simulated rates (0% to 6.6%) come from the random stocking pattern, not from anything known about those countries, so we don't compare them country by country. We found no verified value-based waste rate for Kenya, Malawi, Nigeria, Rwanda, South Africa or Uganda (details in `data/external/README.md`).

## Deploy

The app is one self-contained file with no backend, no keys and no external scripts, so any static web host can serve it.

1. Upload the project folder to your host and serve it from the folder root.
2. Open the address you are given and check the app loads.
3. Add the canonical link, `robots.txt` and `sitemap.xml` for that address:
   ```bash
   python build_app.py https://your-address/
   ```
4. Put the live link at the top of this README.

To try it locally, just open `index.html` in a browser.

## Run, rebuild and test

```bash
pip install -r requirements.txt            # Python 3.11+

python medistock.py                        # decisions as of 2020 Q4, plus the backtest
python medistock.py "2024 Q4"              # any other quarter
python medistock.py --export               # writes app_data.json for the app
python build_app.py                        # writes index.html from app/template.html + app_data.json
python build_notebook.py                   # re-runs the analysis, notebook and charts (no Jupyter needed)
python check_data.py                       # prints every data check and cleaning count
python make_regression_chart.py            # redraws charts/09_regression_example.png
python make_environment_chart.py           # redraws charts/10_environment_estimate.png

python -m pytest -q                        # engine tests; browser tests run if Playwright is installed
# browser tests: playwright install chromium (or set CHROME_PATH to a local Chrome)
```

## Repository layout

```
index.html                       the app (built file, a static page, no server needed)
app/template.html                app source
app_data.json                    every quarter's results from medistock.py
medistock.py                     the engine: demand, forecast, surge flag, stock, recommendations, backtest
check_data.py                    prints every data check and cleaning count in METHODS.md
make_regression_chart.py         draws the regression example chart
build_app.py                     builds index.html (and robots.txt, sitemap.xml when given the live URL)
notebook/medistock_analysis.ipynb   analysis of all five brief areas
build_notebook.py, nbexec.py     regenerate the notebook and charts
charts/                          chart images
app_inputs_africa_regions_2024.csv  2024 demand-pressure table for the 28 African regions
data/                            case dataset CSVs and data dictionary (synthetic)
data/external/                   cited prices, shelf life and benchmarks, with cleaning notes
tests/                           pytest tests for the engine and the app (39)
media/                           demo video and app screenshot
METHODS.md                       how we cleaned the data, built demand, forecast and tested, step by step
CONCEPT.md                       users, workflow, delivery hand-off, risks
requirements.txt                 Python packages
LICENSE                          MIT licence for the code
```

## Access and data handling

The demo has no login and stores nothing. The role switch ("District pharmacist" or "Observer") only changes what the screen allows. In production:

- roles would be enforced on the server, scoped to each pharmacist's regions;
- every approval would be written to an audit log;
- the system would read only stock records, never patient data.

## Limits

- Regions are fictional, so transfers are matched within a country, not by road distance or transport cost.
- Quarterly data is coarse. A pilot would use monthly stock data and weekly surveillance.
- Recorded use falls during stockouts, which can hide real demand.
- Usage rates are illustrative. Prices are UNICEF indicative prices, which are lower than what most district stores pay after freight and local mark-ups.

## Sources

- Case dataset and brief: 10Alytics Global Hackathon 2026 (synthetic data; see `data/DATA_DICTIONARY.md`)
- [WHO, Safe management of pharmaceutical waste from health care facilities: global best practices (2025)](https://www.who.int/publications/i/item/9789240106710)
- [UNEP, Safe disposal of unused medicines: a One Health approach for national systems (2026)](https://www.unep.org/topics/chemicals-and-pollution-action/pollution-and-health/antimicrobial-resistance-global-threat-3)
- [Pharmaceuticals wastage and waste management in public health facilities of Dessie, Ethiopia, PLOS ONE (2021)](https://doi.org/10.1371/journal.pone.0259160)
- [UNICEF Supply Catalogue: amoxicillin 250mg dispersible tablets, 10x10](https://supply.unicef.org/s1505043.html), [metformin 500mg, 10x10](https://supply.unicef.org/s1514151.html), [amlodipine 5mg, 10x10](https://supply.unicef.org/s1543751.html) (read 28 Nov 2026)
- [Pharmaceutical waste in Jimma Zone public hospitals, Ethiopia (2024)](https://pmc.ncbi.nlm.nih.gov/articles/PMC10906092/)
- [Medicines wastage and its contributing factors in public health facilities, Ethiopia, Integrated Pharmacy Research and Practice (2023)](https://doi.org/10.2147/IPRP.S415375)
- [Factors contributing to medicine expiry in Rwanda, Rwanda Journal of Medicine and Health Sciences (2021)](https://core.ac.uk/download/478466066.pdf)
- [Service readiness of health facilities in 10 countries including Kenya, Malawi, Rwanda and Uganda, Bulletin of the WHO (2017)](https://pmc.ncbi.nlm.nih.gov/articles/PMC5677617/)
- [NBS health facility survey, Nigeria, as reported by TheCable](https://www.thecable.ng/nbs-only-34-essential-drugs-available-in-nigerias-primary-health-facilities)
- [National Health Facility Survey 2023, National Bureau of Statistics, Nigeria](https://microdata.nigerianstat.gov.ng/index.php/catalog/149)
- [Predictors of medicine redistribution at public healthcare facilities in King Cetshwayo District, KwaZulu-Natal, BMC Health Services Research (2023)](https://doi.org/10.1186/s12913-023-10096-4)
- [Compliance of public health facilities with medicine redistribution guidelines in Mbale district, Uganda (2023)](https://doi.org/10.1186/s40545-023-00545-0)
- [Expired medicines in the public pharmaceutical supply chains of Western Ethiopia, BMC Health Services Research (2023)](https://doi.org/10.1186/s12913-023-09776-y)

## Licence

The code is released under the MIT licence (see [`LICENSE`](LICENSE)). The case dataset belongs to 10Alytics and is included for the hackathon only. The figures in `data/external/` belong to their publishers and are cited row by row.
