# How we worked with the data

This page explains, step by step, what we did to the data, how we did it, and why. It's written so a judge or a first-year student can follow it without reading the code. Where it names a function, that function is in `medistock.py`.

Every number here comes from running the code. Two small scripts let you check them yourself:

```
python check_data.py            # prints every cleaning count and the worked regression example
python make_regression_chart.py # redraws charts/09_regression_example.png
```

---

## 1. The data we used

| Dataset | Where it comes from | Real, synthetic or simulated? | What we use it for |
|---|---|---|---|
| `data/health_performance.csv` | 10Alytics case pack | **Synthetic** (made up for the challenge) | Quarterly health signals per region: respiratory illness, diabetes and heart disease rates, ICU occupancy |
| `data/health_system.csv` | 10Alytics case pack | Synthetic | Region names (like `NGA-R02`) and population |
| `data/country.csv` | 10Alytics case pack | Synthetic | Country name and WHO region, so we can keep Africa |
| `data/date.csv` | 10Alytics case pack | Synthetic | Turns a date number into a label like "2020 Q4" |
| `data/workforce.csv` | 10Alytics case pack | Synthetic | Notebook only (burnout and vacancies) |
| `data/external/external_reference.csv` | UNICEF catalogue, peer-reviewed studies, WHO, Nigeria's statistics bureau | **Real, cited** | Medicine prices, shelf life, published waste rates to check against |
| Stock batches and expiry dates | Made by `simulate_stock()` | **Simulated** | The case data has no stock at all, so we create it to show how the tool works |

The case data is the same for every team and is synthetic by design (see `data/DATA_DICTIONARY.md`). So none of our findings describe real countries. They show the method working.

From `health_performance.csv` MediStock uses only seven columns: `system_id`, `country_id`, `date_id`, `icu_occupancy_pct`, `respiratory_illness_pct`, `diabetes_prevalence_pct` and `cardiovascular_prevalence_pct`.

---

## 2. Cleaning, step by step

The case data turned out to be tidy, but we checked rather than assumed. Here's what `check_data.py` reports.

**Step 1. Read the files and strip the hidden marker.**
*What:* every case file starts with a byte order mark, an invisible character Excel adds.
*How:* we read with `pd.read_csv(..., encoding="utf-8-sig")`, which removes it.
*Why:* without this, the first column name becomes `﻿perf_id` instead of `perf_id`, and joins on it fail quietly.

| File | Rows | Columns | Hidden marker | Missing cells | Duplicate rows |
|---|---|---|---|---|---|
| health_performance.csv | 5,936 | 17 | yes | 0 | 0 |
| health_system.csv | 212 | 7 | yes | 0 | 0 |
| country.csv | 32 | 9 | yes | 0 | 0 |
| date.csv | 28 | 9 | yes | 0 | 0 |
| workforce.csv | 1,484 | 10 | yes | 0 | 0 |

**Step 2. Check for gaps and repeats.**
*What:* the seven columns we use have no missing values, and no region appears twice in the same quarter.
*How:* `isna().sum()` on each column, and `duplicated(subset=["system_id", "date_id"])`.
*Why:* a missing value would break the forecast for that region, and a duplicate would double its demand. We found none, so nothing was filled in or dropped. If a pilot's real data has gaps, this is where we'd handle them.

**Step 3. Join the tables.**
*What:* attach each row's region name, population, country, WHO region and quarter label.
*How:* `load_african_regions()` merges on the shared keys `system_id`, `country_id` and `date_id`. We pull `system_code` (the readable name, like `NGA-R02`) from the system table. An early version forgot that column and crashed, which is how we found it was needed.
*Why:* the performance table only holds ID numbers. People need names, and the population is needed for step 5.
*Check:* 5,936 rows before the joins and 5,936 after, so no row was lost or duplicated.

**Step 4. Keep the African regions.**
*What:* MediStock is for African public supply chains, so we keep rows where `who_region == "African Region"`.
*Result:* 5,936 rows become **784**: 7 countries (Ethiopia, Kenya, Malawi, Nigeria, Rwanda, South Africa, Uganda), 4 regions each, so 28 regions, with 28 quarters each (2018 Q1 to 2024 Q4). Every region has every quarter.

**Step 5. Put the quarters in order.**
*What:* sort by `system_code`, then `date_id`.
*Why:* `date_id` is a plain counting number (1 to 28), so it sorts correctly. The text label "2020 Q4" is only for display, because sorting text can put quarters in the wrong order.

**Step 6. Clean the external figures.**
*What:* we read 15 cited figures from `data/external/external_reference.csv`. None have missing cells, and every row links to an https source.
*How:*
- prices were checked to be per pack of 100 tablets (all three UNICEF items are 10 x 10 blister packs), so they match the unit we use: amoxicillin $4.67, metformin $1.66, amlodipine $1.91;
- shelf life was converted from years to months (3 years = 36 months), then to quarters in code (`shelf_life_months // 3` = 12);
- each figure is tagged by what it measures (`price_per_pack`, `shelf_life_months`, `waste_rate_pct`, and so on), so a share of items is never compared with a share of value.

*Why:* mixing units is the easiest way to get a wrong answer. Full details, sources and confidence levels are in [`data/external/README.md`](data/external/README.md).

---

## 3. From health signals to medicine demand

The case data has no medicine sales, so we estimate demand from how many people are affected. `build_demand()` does this for each region, quarter and medicine:

> **demand (packs of 100) = population x share affected x usage rate**

| Medicine | Health signal | Usage rate (packs per affected person per quarter) |
|---|---|---|
| Amoxicillin 250mg | respiratory illness % | 0.0135 |
| Metformin 500mg | diabetes % x 0.55 | 0.036 |
| Amlodipine 5mg | cardiovascular disease % | 0.027 |

Diabetes is multiplied by 0.55 because the diabetes rate describes adults aged 20 to 79, who are roughly 55% of the population.

**Be clear about this:** the usage rates are our assumptions, not clinical doses. They're set so a region's demand lands in a plausible range for a district store. A real deployment would replace them with each store's actual consumption records. What matters for the method is that demand moves when the health signal moves.

The result is 2,352 rows (28 regions x 28 quarters x 3 medicines), with no missing or zero values.

---

## 4. Forecasting next quarter

We compared three ways to predict next quarter's demand.

**Naive.** Next quarter will be the same as this one. It's the bar every other model has to beat.

**Holt's smoothing** (`holt_forecast()`). It keeps two running numbers: a **level** (where demand is now) and a **trend** (how fast it's changing). Each new quarter updates both:

- new level = 0.5 x actual demand + 0.5 x (old level + old trend)
- new trend = 0.2 x (change in level) + 0.8 x old trend
- forecast = level + trend

`alpha = 0.5` means the level reacts quite quickly to new data. `beta = 0.2` means the trend changes slowly, so one odd quarter doesn't throw it off.

**Linear regression** (`train_linear_model()`). Instead of predicting demand directly, it predicts **growth**, so big and small regions can share one model:

> **next growth = a + b x (last quarter's growth) + c x (change in ICU occupancy)**
>
> **forecast = this quarter's demand x (1 + next growth)**

The numbers `a`, `b` and `c` are found by least squares (`np.linalg.lstsq`), which picks the line that makes the squared errors as small as possible. One model is fitted per medicine, using every region together.

**No peeking at the future.** For each quarter we only train on data known by then, forecast one quarter ahead, record the error, then move forward a quarter and retrain. This is a rolling one-step test (`compare_forecasts()`).

### A worked example: metformin in NGA-R02

Trained on every region up to 2023 Q1 (532 examples), the model came out as:

> next growth = 0.0132 - 0.4507 x last growth - 0.0147 x ICU change

In 2023 Q1, NGA-R02's metformin demand was 56,586 packs. It had fallen 1.18% the quarter before, and ICU occupancy had dropped 8 points (-0.08):

> next growth = 0.0132 - 0.4507 x (-0.0118) - 0.0147 x (-0.08) = **0.0197**
>
> forecast = 56,586 x 1.0197 = **57,702 packs**

The actual 2023 Q2 demand was **57,669**. Holt said 57,328 and naive said 56,586, so in this case the regression was closest.

![The regression line and one-step forecasts for metformin in NGA-R02](charts/09_regression_example.png)

The left panel is the regression line. Each dot is one region in one quarter. The line slopes **down**: a region that jumped last quarter tends to drop back a little the next, and the other way round. That's typical of noisy quarterly data. The right panel shows all three forecasts tracking the actual demand over time.

---

## 5. Judging the models

**The error measure.** For every forecast we take the gap between forecast and actual, divide by the actual, and turn it into a percentage. Then we average all of them. That's the mean absolute percentage error: lower is better, and 4% means "about 4% off on average".

It covers every forecast from 2020 Q2 to 2024 Q4: 19 quarters x 28 regions x 3 medicines = 1,596 forecasts per model.

| Model | All medicines | Amoxicillin | Metformin | Amlodipine |
|---|---|---|---|---|
| Naive | 4.51% | **7.21%** | 2.85% | 3.48% |
| Holt's smoothing | **4.35%** | 7.57% | **2.41%** | **3.06%** |
| Linear regression | 4.38% | 7.53% | 2.44% | 3.15% |

**Why we chose Holt.** It has the lowest error overall and for the two steady medicines. The regression is nearly as good, but it needs retraining and adds ICU data without making things better. Holt is simple, needs no training, and a pharmacist can follow it.

**What none of them can do.** For amoxicillin, the naive forecast wins. Respiratory surges arrive suddenly, and no model here saw them coming. That's why MediStock doesn't sell itself on prediction. It reacts in the first quarter of a surge (next section).

---

## 6. The surge flag, and testing it

**The rule** (`is_surge()`): a region-medicine is in a **surge** when this quarter's demand is at least **1.15 times** the average of the previous four quarters. A rise of 5% or more that isn't a surge is shown as **watch**, and never triggers an order on its own.

**Why 1.15 and four quarters:** four quarters is a full year, so seasonal ups and downs average out. A 15% jump is well above normal noise (the forecast error is about 4%).

**How we tested it** (`backtest()`): we replayed every quarter from 2019 to 2024 for all 28 regions and 3 medicines, using only data known at each point, and asked two questions.

1. **After a surge flag, does demand stay high?** It did in **91%** of the **53** flags: the next quarter was still at least 5% above the pre-surge average. So sending stock early pays off.
2. **Does a small rise warn of a surge a quarter early?** Only **5%** of the time (**19 of 364** small rises). So "watch" is just that, and we don't order on it.

---

## 7. Simulated stock, and checking it against real figures

**Why simulate:** the case data has no stock, batches or expiry dates, and you can't show expiry rescue without them.

**How** (`simulate_stock()`, fixed seed 7 so every run is identical):

- each region and medicine holds between about 0.4 and 5.7 quarters of stock, so some regions have far too much and some too little;
- the stock is split into 2 or 3 batches;
- each batch expires 1 to 8 quarters from now, and never later than the real shelf life of 12 quarters.

**Using stock** (`use_stock_fefo()`): each quarter, demand is met from the batch that expires first ("first expiry, first out", the standard pharmacy rule). Anything still on the shelf when its expiry quarter arrives counts as wasted.

**The check:** over all 24 quarters (2019 Q1 to 2024 Q4), the simulated stock wastes **4.1%** of its value. Four published Ethiopian studies measured **3.68% to 6.3%**, and all 24 quarters fall inside that range (notebook section 8c, `charts/08_waste_vs_benchmarks.png`).

Be fair about what this shows. We tuned the expiry dates with the published figure in view, so the match is a sanity check that the problem isn't exaggerated. It isn't independent proof.

**Environmental estimate** (`make_environment_chart.py`): we turn packs into kilograms of active ingredient using only the label: packs x 100 tablets x strength in mg. In 2020 Q4, 3,926 kg would expire unused and the expiry rescues keep 2,170 kg in use (671 kg amoxicillin, 1,498 kg metformin, 1 kg amlodipine). Across the 24 quarters the average is about 2.1 tonnes a quarter, 0.6 of it antibiotic. Whole tablets and packaging weigh more, but we have no verified weights, so this is a floor. We give no CO2 figure because we found no verified disposal emission factor for these countries.

---

## 8. Limits, honestly

- **The case data is synthetic.** None of the findings describe real countries.
- **Stock is simulated.** The savings figures are estimates of what the method would do, not measured savings.
- **Usage rates are assumptions.** Real consumption records would replace them.
- **Quarterly data is slow.** A real surge can build within weeks. Weekly data would help, and that's a pilot step.
- **No model predicted the respiratory surge.** MediStock reacts in the first quarter instead of claiming to see it coming.
- **Prices are a floor.** UNICEF prices leave out freight, duty and local mark-ups.
- **The waste benchmarks are all from Ethiopia.** We found no verified figure of the same kind for the other six countries.
- **Some things aren't modelled yet:** transport cost per trip, cold chain rules, and stockouts hiding true demand. A pilot would test each.
