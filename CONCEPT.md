# MediStock Africa: product concept

How MediStock works, who uses it, and where its limits are. The code that goes with this document is `medistock.py`.

---

## 1. Two straight answers

### Can it see a demand spike coming and move stock before it hits?

Partly. Being honest about this matters more than overselling it to the judges.

**What the case data supports.** We tested whether respiratory illness *leads* ICU pressure, which is what a true early warning would need. It doesn't. The lag runs equally in both directions:

- respiratory illness last quarter vs ICU this quarter: r = 0.54 (all 212 regions) and 0.63 (32 countries);
- ICU last quarter vs respiratory illness this quarter: r = 0.55 (regions) and 0.63 (countries).

Adding respiratory illness to a model that already knows this quarter's ICU level barely helps: the explained variance of next quarter's ICU goes from R² 0.659 to 0.665 across all regions (notebook section 7). So the 0.63 one-quarter figure is real, but it reflects both measures staying high together, not one leading the other.

What the backtest in `medistock.py` does show:

- **Surges last.** When a region's demand runs 15% above its 4-quarter average, the next quarter is still high 91% of the time (53 surge flags, 2019 to 2024).
- **True early hints are weak.** Of 44 surges, 19 had a smaller 5%+ rise the quarter before. But 364 such small rises happened in total, and only 19 (5%) turned into a surge.

So in this data, MediStock can **catch a surge in its first quarter and pre-position stock for the quarters that follow**. It can't reliably call a surge a quarter before it starts. A small rise becomes a "watch" flag, never an automatic order.

**What the case data can't support.** The dataset has no seasonality by design, and quarterly data is too coarse for outbreaks that build over weeks. It also holds no stock data, so every stock figure is simulated.

**What would give real early warning.** Weekly disease surveillance would. Most African countries already run the WHO Integrated Disease Surveillance and Response (IDSR) system, and 32 countries had a weekly or monthly bulletin by the time of the 2019 review ([IDSR status review](https://pmc.ncbi.nlm.nih.gov/articles/PMC6615866)). Linking those weekly case counts, plus known seasonal patterns such as malaria or flu seasons, is the version-2 path to warnings weeks ahead. We haven't tested that here.

### Should MediStock run deliveries, or hand them to people who already do?

**Hand them off.** MediStock recommends and records. The national or regional medical store moves the stock.

Why:

1. **The trucks and routes already exist.** In Ethiopia, the Integrated Pharmaceutical Logistics System is the main way all public facilities get essential medicines from their main supplier ([Chagni hospitals study](https://www.dovepress.com/integrated-pharmaceutical-logistics-system-implementation-in-chagni-pr-peer-reviewed-fulltext-article-JMDH)). Kenya's KEMSA is mandated to procure, store and distribute to public facilities in all 47 counties, and says counties now get supplies within four working days ([World Bank blog](https://blogs.worldbank.org/en/nasikiliza/kenyas-medical-supply-agency-transforms-to-improve-service-delivery-and-save-lives)). A transfer can ride on a run that's already scheduled.
2. **The missing piece is deciding, not driving.** Uganda has had a national redistribution strategy since 2012 (revised 2018), yet only about a third of surveyed facilities in Mbale district followed it ([Kyalisiima et al., 2023](https://doi.org/10.1186/s40545-023-00545-0)). Knowing what to move, from where, to where and by when is the gap MediStock fills.
3. **Chain of custody, cold chain and liability** sit with licensed supply agencies. A hackathon app shouldn't take that on.
4. **Proof of delivery already exists in some places.** KEMSA tracks last-mile deliveries with an e-POD app ([Kenya News Agency](https://www.kenyanews.go.ke/?p=68211)). MediStock should read those confirmations, not rebuild them.

---

## 2. The problem it fixes

Medicines expire on one shelf while the same medicine runs out a few hours' drive away. Both happen at once, inside the same public system.

- In Dessie, Ethiopia, public-facility wastage was 3.68% of value, and expiry caused 92% of it ([PLOS ONE, 2021](https://doi.org/10.1371/journal.pone.0259160)). Three more Ethiopian studies put it at 4.87%, 5.0% and 6.3% ([IPRP, 2023](https://doi.org/10.2147/IPRP.S415375) has the highest).
- In eight KwaZulu-Natal facilities, stockouts hit 85.6% of medicines studied, overstocking 50.6% and expiry-related waste 15.2%. Overstocking correlated with expiry waste, and the authors called redistribution a viable fix ([Mabizela et al., 2023](https://doi.org/10.1186/s12913-023-10096-4)).
- Weak supply chain management, poor storage and oversupply drive expiry in Western Ethiopia ([BMC HSR, 2023](https://doi.org/10.1186/s12913-023-09776-y)).

**What already exists.** Store-level systems such as Dagu, Open mSupply and OpenLMIS record stock and raise alerts. The closest tool to ours is Macro-Eyes STRIATA, which uses machine learning to forecast demand and advise on reallocating supply, and is used by governments including Nigeria and Sierra Leone ([MIT Solve](https://solve.mit.edu/solutions/41086)). Our difference is simple, checkable rules and a pharmacist's approval on every move. We haven't proven that works better; a pilot would.

This is SDG 12 in plain terms. Less product thrown away means less money wasted and less pharmaceutical waste to dispose of, and patients get the medicine that was already bought.

---

## 3. Who uses it

This is the target design. In the hackathon demo, the pharmacist approves and the observer can only view; everything else here comes in a pilot.

| User | What they need | What they can do in MediStock |
|---|---|---|
| **District / regional pharmacist** (main user) | Know which items are about to expire or run out in their regions, and what to do about it | See alerts and recommendations for their own regions; approve, edit or reject transfers and orders |
| **Regional medical store / hub manager** (e.g. an EPSS hub or KEMSA zone) | A clear list of approved moves they can fit onto existing delivery runs | See approved requests for their area; set a dispatch date; mark as dispatched |
| **Facility store keeper** | Little extra work | Stock and expiry data come from their existing stock records or LMIS; they confirm receipt (or e-POD does) |
| **National supply chain officer** | Spot surges and repeated shortages across the country; fix the next order cycle | Country-wide view of surges, urgent orders and waste; export for quantification; no approval rights at district level |
| **Ministry / partner observer** | Evidence that waste is falling | Read-only dashboards and the audit log |

Nobody sees patient-level data. MediStock only ever handles stock records and aggregate health signals.

---

## 4. Features

### Hackathon MVP (built)

- **Demand forecast** per region and medicine, using Holt's smoothing. Driven by population and health signals from the case data (respiratory illness for amoxicillin, diabetes for metformin, cardiovascular disease for amlodipine).
- **Surge flag** when demand is 15%+ above its 4-quarter average. The plan then assumes the surge holds for another quarter, which the backtest supports (91%).
- **Watch flag** for smaller rises. Shown, but nothing is ordered from it.
- **Expiry rescue:** first-expiry-first-out simulation finds batches that will expire unused and sends them to same-country regions short of that item. Only batches with 2+ quarters left are moved.
- **Surge pre-positioning:** regions in a surge get stock from same-country regions holding more than a quarter's lead time plus a quarter's safety stock.
- **Order requests:** whatever transfers can't cover becomes an order to the medical store, marked urgent in a surge.
- **Minimum move size**, so tiny transfers aren't worth a trip.
- **Approval step.** In the web demo a pharmacist approves and an observer can only view. A real version would log every approval.
- **Backtest** that reports how reliable the surge rules have been.
- **Quarter replay** in the web app: pick any quarter from 2019 to 2024 and see what MediStock would have recommended using only the data known at the time. The app reads the engine's exported results, so its numbers always match `medistock.py`.
- **Forecast model comparison:** naive vs Holt's smoothing vs a linear regression trained on past data only. Holt wins overall (4.35% error vs 4.51% naive); nothing beats naive for amoxicillin during the surge.
- **Automated tests:** 31 for the engine rules (transfers stay in-country, donors keep safety stock, no future data is used, models only learn from the past, prices come from the cited table) and 8 browser tests for the app.
- **Real reference data:** UNICEF prices and shelf life drive every dollar figure, and the simulated waste (4.1%) is checked against four published Ethiopian waste rates (3.68% to 6.3%) in the app and the notebook.

### Version 2 (pilot)

- Read real stock, consumption, batch and expiry data from the country's LMIS (for example DHIS2-based systems).
- Monthly or weekly data instead of quarterly.
- Weekly IDSR case counts and seasonal patterns as true leading indicators.
- Transport cost and distance check: only move stock when its value clearly beats the trip cost.
- Feed approved moves into the medical store's route planning; read e-POD receipts back.
- Cold-chain rules (insulin, vaccines) and controlled-medicine rules.
- SMS or WhatsApp alerts for pharmacists with weak internet.

### Later

- Learn from rejected recommendations to tune the thresholds.
- Correct for stock-outs that hide true demand (see risks).
- Feed national quantification, so the next order is smaller where waste keeps happening.

---

## 5. Workflow, step by step

Again, the target design. The demo covers steps 1 to 5 and the approval in step 6.

1. **Data in.** Each week or month, stock on hand, batches, expiry dates and consumption arrive from the LMIS. Health signals come from routine reporting. (In the demo: case-data signals plus simulated stock.)
2. **Forecast.** Each region and medicine gets a next-period forecast and a surge or watch status.
3. **Stock check.** Use stock first-expiry-first-out against the forecast to find (a) units that will expire unused, (b) the gap to cover lead time plus safety stock, and (c) spare stock above that.
4. **Recommend.** The cheapest fix comes first:
   1. expiry rescue (stock that would be wasted anyway);
   2. surge pre-position (spare stock from calm regions);
   3. order from the medical store (urgent in a surge, routine otherwise).
5. **Alert.** The district pharmacist sees a short list, most valuable first, each with a one-line reason.
6. **Decide.** The pharmacist approves, edits the quantity, or rejects with a reason code: already moved, quality problem, no transport, forecast looks wrong, or other.
7. **Hand off.** Approved transfers go to the regional medical store's queue. The hub manager fits them onto a scheduled run and sets a dispatch date.
8. **Dispatch and receipt.** The hub marks the transfer dispatched. The receiving facility, or e-POD, confirms the quantity received.
9. **Close the loop.** Stock records update at both ends. The audit log keeps who approved what and when.
10. **Learn.** Rejections and forecast errors are reviewed each cycle:
    - "Forecast looks wrong": check the data, adjust thresholds.
    - "No transport": offer the next-best donor, or wait for the next run.
    - "Quality problem": flag the batch and exclude it.

**If a recommendation is rejected,** nothing moves. The reason is logged, and MediStock offers the next option (a different donor, or an order). It never re-raises the same suggestion unchanged in the next cycle.

---

## 6. Data

| Needed in real life | Source | In the hackathon demo |
|---|---|---|
| Stock on hand, by batch, with expiry date | LMIS / stock cards | **Simulated** |
| Monthly consumption, losses and adjustments | LMIS | Built from case-data health signals x usage rates (assumed) |
| Days out of stock | LMIS | Not available |
| Lead times and delivery schedules | Medical store | Fixed at one quarter (assumed) |
| Distances and transport cost | Medical store routes | Not available (regions are fictional); transfers stay in-country |
| Health signals: population, respiratory illness, diabetes, cardiovascular disease, ICU occupancy | DHIS2 / HMIS, IDSR | **Case dataset** (synthetic) |
| Unit prices, shelf life | Medical store price list | **Real, cited:** UNICEF Supply Catalogue indicative prices and shelf life (`data/external/`) |

**What a pilot would measure:**

- expired stock as % of stock value (baseline vs pilot);
- stockout rate and days out of stock for tracked items;
- % of recommendations approved, and the main rejection reasons;
- time from approval to receipt;
- forecast error per item;
- surge flag hit rate (did the next period stay high?);
- value saved per transfer vs transport cost.

---

## 7. Risks and limits

- **Stock-outs hide real demand.** When a shelf is empty, recorded use drops, so the forecast learns too low a number. Research on essential-medicine forecasting calls this demand censoring and drops stock-out periods from training ([arXiv, 2026](https://arxiv.org/pdf/2607.20542)). The pilot should do the same, and should record days out of stock.
- **Transport can cost more than the medicine.** The MVP only enforces a minimum move size. Version 2 needs a value-vs-cost check.
- **False alarms.** The weak hint signal (5% hit rate in the backtest) is shown as "watch" only. Surge flags trigger moves, but a person still approves.
- **Nationwide surges.** If every region surges at once, there's no spare stock to move. In the demo, 2020 Q2 flagged 26 of 28 regions. MediStock then turns the need into urgent orders and alerts the national officer rather than pretending transfers can fix it.
- **Data quality and delays.** Stock cards aren't always up to date. Only about two-thirds of the hospitals in one Addis Ababa study updated bin cards immediately after each transaction ([AAU thesis](https://etd.aau.edu.et/bitstreams/221cd322-10a7-46ac-bde7-9811c96620a1/download)). Recommendations should show how old the data is.
- **Gaming.** A facility might over-report need to receive stock. Receipts and consumption checks in the audit trail limit this.
- **Rules on moving medicines:** cold chain, controlled drugs, donor-funded programme stock that can't be mixed. Version 2 adds item-level rules.
- **This demo's numbers are not evidence.** The case data is synthetic and the stock is simulated. Only the waste benchmarks come from real studies.
