from nbexec import run
C = []
md = lambda s: C.append(('md', s)); code = lambda s: C.append(('code', s))

md("""# Healthcare Capacity, Supplies and Waste: Analysis Notebook
**10Alytics Global Hackathon 2026, Track 1: Health, SDG 12 (Responsible Consumption and Production)**
Project: **MediStock Africa**, Team Trial and Error (Alex Lee, Stephane Nassif, Azuokuwa Michael Nwokeocha)

Every cleaning step, the demand formula, the regression equation and the backtest are explained in plain words in [`METHODS.md`](../METHODS.md). Run `python check_data.py` to reproduce the counts.

> ⚠️ **Synthetic data.** Every performance, workforce and spending figure in this dataset was simulated for a training challenge. It does not describe any real country or health system. Country names and reference attributes come from public sources. Do not cite these numbers as real-world evidence.

**Contents**
1. Data load and checks
2. The pandemic shock in acute care
3. The elective backlog and who recovered
4. Health spending
5. The workforce under strain
6. Long-running disease trends
7. What this data cannot show: supplies, waste, procurement
8. From analysis to MediStock: demand signals for African regions
9. Method notes""")

code("""import pandas as pd, numpy as np, matplotlib.pyplot as plt
from pathlib import Path
DATA = Path('data') if Path('data').exists() else Path('../data')
CHARTS = DATA.parent / 'charts'; CHARTS.mkdir(exist_ok=True)

read = lambda f: pd.read_csv(DATA / f, encoding='utf-8-sig')   # files carry a BOM
country, date, system = read('country.csv'), read('date.csv'), read('health_system.csv')
perf, wf = read('health_performance.csv'), read('workforce.csv')

# House style: warm cream ground, cocoa ink, one accent per message
INK, ACC, ACC2, MUTE, BG = '#493A35', '#C2551F', '#2F6F73', '#B4A79F', '#FFF9F4'
plt.rcParams.update({'figure.facecolor': BG, 'axes.facecolor': BG, 'axes.edgecolor': MUTE,
    'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK, 'text.color': INK,
    'axes.spines.top': False, 'axes.spines.right': False, 'font.size': 10,
    'axes.titleweight': 'bold', 'axes.titlesize': 12, 'axes.titlelocation': 'left'})
FOOTER = 'Synthetic data: simulated for the 10Alytics 2026 training challenge. Not real-world evidence.'
def finish(fig, name, y=-0.02):
    fig.text(0.01, y, FOOTER, fontsize=7.5, color='#8A7B73', ha='left')
    fig.savefig(CHARTS / f'{name}.png', dpi=160, bbox_inches='tight')

print({k: v.shape for k, v in dict(country=country, date=date, system=system, perf=perf, wf=wf).items()})""")

md("""## 1. Data load and checks
Before measuring anything, check the grain promised by the data dictionary: 212 regions x 28 quarters for performance, 212 x 7 survey years for workforce, no gaps and no duplicate keys.""")

code("""checks = {
  'perf rows = 212 x 28': len(perf) == 212 * 28,
  'perf unique region-quarter': not perf.duplicated(['system_id', 'date_id']).any(),
  'workforce rows = 212 x 7': len(wf) == 212 * 7,
  'workforce date is always Q4': wf.merge(date, on='date_id').quarter.eq(4).all(),
  'no nulls anywhere': int(perf.isna().sum().sum() + wf.isna().sum().sum()) == 0,
  'fact country matches region country': (perf.merge(system, on='system_id', suffixes=('', '_s'))
                                           .eval('country_id == country_id_s').all()),
}
for k, v in checks.items(): print(f'{"PASS" if v else "FAIL"}  {k}')

# Join everything once. Country figures are population-weighted means of their regions,
# because regions differ in size (a Rural region holds a quarter of a Metropolitan one).
P = (perf.merge(date, on='date_id').merge(system[['system_id', 'system_code', 'population_thousands', 'area_type']], on='system_id')
         .merge(country, on='country_id'))
W = wf.merge(system[['system_id', 'population_thousands']], on='system_id').merge(country, on='country_id')

def wmean(df, cols, by):
    return (df.groupby(by).apply(lambda g: pd.Series({c: np.average(g[c], weights=g.population_thousands) for c in cols}),
                                 include_groups=False).reset_index())
EU = country.loc[country.is_eu_member, 'country_name'].tolist()
print('EU members in dataset:', len(EU))""")

md("""## 2. The pandemic shock in acute care
**Cut:** country population-weighted mean ICU occupancy per quarter, then averaged over the Pre-Pandemic (2018 Q1 to 2020 Q1) and Acute Pandemic (2020 Q2 to 2021 Q3) phases. The cross-country figure gives each of the 32 countries equal weight.""")

code("""cq = wmean(P, ['icu_occupancy_pct', 'ed_4hr_pct', 'respiratory_illness_pct', 'elective_wait_weeks'],
           ['country_name', 'date_id']).merge(date, on='date_id')
icu = cq.groupby(['country_name', 'pandemic_phase']).icu_occupancy_pct.mean().unstack()
icu['change_pts'] = icu['Acute Pandemic'] - icu['Pre-Pandemic']
icu = icu.sort_values('change_pts')
print(f"ICU occupancy, mean of 32 countries: {icu['Pre-Pandemic'].mean():.1f}% pre-pandemic -> "
      f"{icu['Acute Pandemic'].mean():.1f}% acute (+{icu.change_pts.mean():.1f} pts)")
print(f"Rise ranged from +{icu.change_pts.min():.1f} pts ({icu.change_pts.idxmin()}) "
      f"to +{icu.change_pts.max():.1f} pts ({icu.change_pts.idxmax()})")
af = country.loc[country.who_region == 'African Region', 'country_name']
print(f"African Region average rise: +{icu.loc[af, 'change_pts'].mean():.1f} pts vs "
      f"+{icu.drop(af).change_pts.mean():.1f} pts elsewhere")

fig, ax = plt.subplots(figsize=(8, 8.5))
y = np.arange(len(icu))
ax.hlines(y, icu['Pre-Pandemic'], icu['Acute Pandemic'], color=MUTE, lw=2)
ax.scatter(icu['Pre-Pandemic'], y, color=MUTE, zorder=3, label='Pre-Pandemic')
ax.scatter(icu['Acute Pandemic'], y, color=ACC, zorder=3, label='Acute Pandemic')
ax.set_yticks(y, icu.index); ax.set_xlabel('Average ICU occupancy (%)')
ax.set_title('ICU occupancy rose in every country; the rise ranged from <1 to 20 points')
ax.legend(frameon=False, loc='lower right'); finish(fig, '01_icu_shock')""")

code("""q = cq.groupby(['date_id', 'year_quarter', 'pandemic_phase'])[['ed_4hr_pct', 'respiratory_illness_pct', 'icu_occupancy_pct']].mean().reset_index()
low = q.loc[q.ed_4hr_pct.idxmin()]
base = q[q.pandemic_phase == 'Pre-Pandemic']
print(f"ED 4-hour: pre-pandemic mean {base.ed_4hr_pct.mean():.1f}%; lowest {low.ed_4hr_pct:.1f}% in {low.year_quarter} "
      f"({low.pandemic_phase} phase); 2024 Q4 {q.ed_4hr_pct.iloc[-1]:.1f}%, still {base.ed_4hr_pct.mean() - q.ed_4hr_pct.iloc[-1]:.1f} pts below baseline")
print(f"ED 4-hour briefly IMPROVED in 2020 Q2 ({q.ed_4hr_pct.iloc[9]:.1f}%) before falling")
resp_base = base.respiratory_illness_pct.mean()
back = q[(q.date_id > 10) & (q.respiratory_illness_pct <= resp_base + 0.05)].iloc[0]
print(f"Respiratory illness: baseline {resp_base:.2f}%, peak {q.respiratory_illness_pct.max():.2f}% in "
      f"{q.loc[q.respiratory_illness_pct.idxmax(), 'year_quarter']}; back within 0.05 pts of baseline by {back.year_quarter}")

phase_spans = q.groupby('pandemic_phase').date_id.agg(['min', 'max'])
fig, axes = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True)
for ax, col, lab, colr in [(axes[0], 'ed_4hr_pct', 'ED seen within 4 hours (%)', ACC),
                           (axes[1], 'respiratory_illness_pct', 'Respiratory illness consultations (%)', ACC2)]:
    for ph, shade in [('Acute Pandemic', '#F3DCCB'), ('Recovery', '#F7EBE0')]:
        ax.axvspan(phase_spans.loc[ph, 'min'] - .5, phase_spans.loc[ph, 'max'] + .5, color=shade, lw=0)
    ax.plot(q.date_id, q[col], color=colr, lw=2.2); ax.set_ylabel(lab)
axes[0].set_title('ED performance bottomed out in the Recovery phase, after respiratory illness had peaked')
axes[0].annotate(f'Low: {low.ed_4hr_pct:.1f}%\\n{low.year_quarter}', (low.date_id, low.ed_4hr_pct),
                 xytext=(low.date_id + 2.5, low.ed_4hr_pct + 4), arrowprops=dict(arrowstyle='-', color=INK))
axes[1].set_xticks(q.date_id[::4], q.year_quarter[::4]); axes[1].text(11, q.respiratory_illness_pct.min(), 'shaded: Acute, then Recovery', fontsize=8)
finish(fig, '02_ed_respiratory')""")

md("""**Reading it.** The acute phase drove ICU occupancy up everywhere, but the ED story lags: 4-hour performance actually *improved* in 2020 Q2 (in this scenario, plausibly fewer attendances) and only hit its low in the Recovery phase, after respiratory illness had already come down. By 2024 Q4 it had still not returned to the pre-pandemic level.""")

md("""## 3. The elective backlog and who recovered
**Cut:** population-weighted country mean of median elective wait, averaged over the four quarters of each calendar year.""")

code("""cy = wmean(P, ['elective_wait_weeks', 'health_spend_per_capita_usd'], ['country_name', 'year'])
ew = cy.pivot(index='country_name', columns='year', values='elective_wait_weeks')
ew['ratio_21_19'] = ew[2021] / ew[2019]
print(f"Mean of 32 countries: {ew[2019].mean():.1f} weeks (2019) -> {ew[2021].mean():.1f} weeks (2021), x{ew.ratio_21_19.mean():.2f}")
bins = pd.cut(ew.ratio_21_19, [0, 1.5, 1.75, 2.25, 4], labels=['<1.5x', '1.5-1.75x', '1.75-2.25x', '>2.25x'])
print('Countries by 2021/2019 ratio:', bins.value_counts().sort_index().to_dict())
print(f"{bins.isin(['1.5-1.75x', '1.75-2.25x']).sum()} of 32 countries saw waits rise by 1.5x to 2.25x, a broadly similar shock.")
print('Smallest rises:', ew.ratio_21_19.nsmallest(4).round(2).to_dict())
print('Largest rises:', ew.ratio_21_19.nlargest(3).round(2).to_dict())""")

code("""five = ['Sweden', 'Norway', 'Denmark', 'Finland', 'Germany']
n5 = cq[cq.country_name.isin(five) & (cq.year >= 2021)].pivot(index='date_id', columns='country_name', values='elective_wait_weeks')
labels = date.set_index('date_id').year_quarter
for c in five:
    s = n5[c]; pre19 = ew.loc[c, 2019]
    back = s[s <= pre19 * 1.10]
    print(f"{c:8s} 2021 Q1 {s.iloc[0]:.1f} wks -> 2024 Q4 {s.iloc[-1]:.1f} wks; 2019 level {pre19:.1f}; "
          f"within 10% of 2019 from {labels[back.index[0]] if len(back) else 'never'}")

uk_eu = pd.DataFrame({'United Kingdom': ew.loc['United Kingdom', range(2018, 2025)],
                      'EU members (mean of 10)': ew.loc[EU, range(2018, 2025)].mean()})
idx = uk_eu / uk_eu.loc[2019] * 100
print(pd.concat([uk_eu.round(1), idx.round(0).add_suffix(' (2019=100)')], axis=1).to_string())

fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
for c, col in zip(five, [ACC, ACC2, '#7A5C9A', '#B08A2E', INK]):
    axes[0].plot(n5.index, n5[c], lw=2, label=c, color=col)
axes[0].set_xticks(n5.index[::4], labels[n5.index[::4]]); axes[0].set_ylabel('Median elective wait (weeks)')
axes[0].set_title('Nordics + Germany: back near 2019 levels by late 2022'); axes[0].legend(frameon=False)
axes[1].plot(idx.index, idx['United Kingdom'], color=ACC, lw=2.5, marker='o', label='United Kingdom')
axes[1].plot(idx.index, idx['EU members (mean of 10)'], color=MUTE, lw=2.5, marker='o', label='EU members (mean of 10)')
axes[1].axhline(100, color=INK, lw=.8, ls=':'); axes[1].set_ylabel('Elective wait, 2019 = 100')
axes[1].set_title('UK waits stayed near double 2019; EU fell back'); axes[1].legend(frameon=False, loc='upper left')
finish(fig, '03_elective_backlog')""")

md("""**Reading it.** The 2021 shock was broadly shared, but recovery split. Sweden, Norway, Denmark, Finland and Germany returned close to their 2019 waits within about 18 months. In this scenario the UK did not: its 2024 waits are still about twice 2019, while the EU average is back to roughly 1.3×.""")

md("""## 4. Health spending
**Cut:** population-weighted country mean of annualised spend per person (USD), by calendar year; EU = simple mean of the 10 EU members.""")

code("""sp = cy.pivot(index='country_name', columns='year', values='health_spend_per_capita_usd')
t = pd.DataFrame({'UK': sp.loc['United Kingdom'], 'EU mean': sp.loc[EU].mean()})
t['gap_usd'] = t.UK - t['EU mean']; t['UK_as_%_of_EU'] = t.UK / t['EU mean'] * 100
print(t.round(0).to_string())
print(f"\\nWhole period 2018-2024: UK ${t.UK.mean():,.0f} vs EU ${t['EU mean'].mean():,.0f} per person "
      f"({t.UK.mean() / t['EU mean'].mean() * 100:.0f}% of EU). Gap widened from ${-t.gap_usd.iloc[0]:,.0f} to ${-t.gap_usd.iloc[-1]:,.0f}.")
print('EU range in 2024:', sp.loc[EU, 2024].min().round(0), 'to', sp.loc[EU, 2024].max().round(0),
      '| UK above Spain and Italy only:', sorted(sp.loc[EU, 2024][sp.loc[EU, 2024] < sp.loc['United Kingdom', 2024]].index))

fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(t.index, t['EU mean'], color=MUTE, lw=2.5, marker='o', label='EU members (mean of 10)')
ax.plot(t.index, t.UK, color=ACC, lw=2.5, marker='o', label='United Kingdom')
ax.fill_between(t.index, t.UK, t['EU mean'], color=ACC, alpha=.08)
ax.set_ylabel('Health spend per person (USD/yr)'); ax.legend(frameon=False)
ax.set_title('UK spends about 86% of the EU average per person, every year')
finish(fig, '04_spending')""")

md("""## 5. The workforce under strain
**Cut:** annual staff survey (Q4 fieldwork). Year figures are the mean of 32 population-weighted country values. The vacancy and burnout relationship uses every region-year (n = 1,484).""")

code("""cw = wmean(W, ['burnout_index', 'vacancy_rate_pct'], ['country_name', 'survey_year'])
yr = cw.groupby('survey_year')[['burnout_index', 'vacancy_rate_pct']].mean()
print(yr.round(1).to_string())
print(f"Burnout peaked in {yr.burnout_index.idxmax()} at {yr.burnout_index.max():.1f} (from {yr.burnout_index.iloc[0]:.1f} in 2018)")
r = W.vacancy_rate_pct.corr(W.burnout_index)
slope, icpt = np.polyfit(W.burnout_index, W.vacancy_rate_pct, 1)
within = W.groupby('survey_year').apply(lambda g: g.vacancy_rate_pct.corr(g.burnout_index), include_groups=False)
print(f"Vacancy vs burnout, all region-years: r = {r:.2f} (r² = {r*r:.2f}); +10 burnout points ~ +{slope*10:.1f} pts vacancy")
print(f"Within single years r ranges {within.min():.2f}-{within.max():.2f}: the link is not only a shared time trend")
print('Correlation, not cause: the data cannot say whether burnout drives vacancies or the reverse.')

vac = cw.pivot(index='country_name', columns='survey_year', values='vacancy_rate_pct')
print('\\nVacancy %:', pd.DataFrame({'UK': vac.loc['United Kingdom'], 'EU mean': vac.loc[EU].mean()}).round(1).T.to_string())
bo = cw.pivot(index='country_name', columns='survey_year', values='burnout_index')
HI = country.query("income_group == 'High income' and country_name != 'United Kingdom'").country_name
d_uk, d_hi = bo.loc['United Kingdom', 2024] - bo.loc['United Kingdom', 2022], (bo.loc[HI, 2024] - bo.loc[HI, 2022])
print(f"\\nBurnout 2022->2024: UK {d_uk:+.1f}; other high-income {d_hi.mean():+.1f} (range {d_hi.min():+.1f} to {d_hi.max():+.1f}). "
      f"UK improved least of all {len(HI)+1} high-income countries: {d_uk > d_hi.max()}")

fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
axes[0].scatter(W.burnout_index, W.vacancy_rate_pct, s=8, alpha=.35, color=ACC2, lw=0)
xs = np.linspace(W.burnout_index.min(), W.burnout_index.max(), 50); axes[0].plot(xs, slope * xs + icpt, color=ACC, lw=2)
axes[0].set_xlabel('Burnout index (0-100)'); axes[0].set_ylabel('Vacancy rate (%)')
axes[0].set_title(f'Higher burnout, more vacancies (r = {r:.2f}, n = {len(W):,})')
axes[1].plot(bo.columns, bo.loc[HI].mean(), color=MUTE, lw=2.5, marker='o', label='Other high-income (mean of 18)')
axes[1].plot(bo.columns, bo.loc['United Kingdom'], color=ACC, lw=2.5, marker='o', label='United Kingdom')
axes[1].set_ylabel('Burnout index'); axes[1].legend(frameon=False)
axes[1].set_title('Burnout peaked in 2022; UK came down half as fast')
finish(fig, '05_workforce', y=-0.06)""")

md("""## 6. Long-running disease trends
**Cut:** country population-weighted yearly means, then a simple mean of countries within each WHO region. Note that Eastern Mediterranean (Egypt) and South-East Asia (India) are single countries here.""")

code("""cyd = wmean(P, ['cardiovascular_prevalence_pct', 'diabetes_prevalence_pct', 'cancer_incidence_per_100k'],
            ['country_name', 'year']).merge(country, on='country_name')
for col in ['cardiovascular_prevalence_pct', 'diabetes_prevalence_pct']:
    t = cyd.groupby(['who_region', 'year'])[col].mean().unstack()
    t['change_pts'] = t[2024] - t[2018]
    print(col); print(t[[2018, 2024, 'change_pts']].round(2).to_string(), '\\n')
pand = cyd.groupby('year')[['cardiovascular_prevalence_pct', 'diabetes_prevalence_pct']].mean().diff().round(3)
print('Year-on-year change, all countries (no pandemic kink):'); print(pand.T.to_string())

ca = cyd[cyd.income_group.isin(['High income', 'Low income'])].groupby(['income_group', 'year']).cancer_incidence_per_100k.mean().unstack(0)
print(f"\\nRecorded cancer incidence per 100k: High income {ca['High income'].iloc[0]:.0f} -> {ca['High income'].iloc[-1]:.0f} "
      f"({(ca['High income'].iloc[-1] / ca['High income'].iloc[0] - 1) * 100:+.1f}%); "
      f"Low income {ca['Low income'].iloc[0]:.0f} -> {ca['Low income'].iloc[-1]:.0f} ({(ca['Low income'].iloc[-1] / ca['Low income'].iloc[0] - 1) * 100:+.1f}%)")

fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
regs = sorted(cyd.who_region.unique()); cols = [ACC, ACC2, '#7A5C9A', '#B08A2E', INK, MUTE]
for ax, col, ttl in [(axes[0], 'cardiovascular_prevalence_pct', 'Cardiovascular (% population)'),
                     (axes[1], 'diabetes_prevalence_pct', 'Diabetes (% adults 20-79, age-adjusted)')]:
    t = cyd.groupby(['who_region', 'year'])[col].mean().unstack(0)
    for reg, cc in zip(regs, cols): ax.plot(t.index, t[reg], color=cc, lw=2, label=reg.replace(' Region', ''))
    ax.set_title(ttl)
axes[0].legend(frameon=False, fontsize=8, loc='upper left', bbox_to_anchor=(0, -0.12), ncol=3)
axes[2].plot(ca.index, ca['High income'], color=ACC2, lw=2.5, marker='o', label='High income')
axes[2].plot(ca.index, ca['Low income'], color=ACC, lw=2.5, marker='o', label='Low income')
axes[2].set_yscale('log'); from matplotlib.ticker import ScalarFormatter, NullFormatter; axes[2].yaxis.set_major_formatter(ScalarFormatter()); axes[2].yaxis.set_minor_formatter(NullFormatter()); axes[2].set_yticks([50, 100, 200, 400, 700]); axes[2].set_title('Recorded cancer per 100k (log scale)'); axes[2].legend(frameon=False)
fig.suptitle('Chronic disease climbs steadily everywhere; recorded cancer falls in low-income countries', x=.01, y=1.04, ha='left', fontweight='bold')
finish(fig, '06_disease_trends', y=-0.14)""")

md("""**Reading it.** Cardiovascular disease and diabetes rise in a straight line in every WHO region, with no pandemic kink: this is a metric the pandemic did *not* move. Recorded cancer incidence is about nine times higher in high-income countries and is *falling* in low-income ones. "Recorded" is the key word: a falling rate where diagnostic capacity is thin more likely reflects missed diagnoses than less cancer. The data cannot separate the two, so we flag it rather than claim a cause.

These steady chronic-disease trends matter for MediStock: chronic medicines (antihypertensives, insulin, metformin) have predictable, rising demand, which is exactly the kind a forecast can plan for and the kind where overstock and expiry are avoidable.""")

md("""## 7. What this data cannot show: supplies, waste, procurement
The brief asks for visuals on **supply availability, wastage and procurement, and environmental impact**. We checked every column against the data dictionary: **there is no stock, consumption, expiry, procurement or waste field** in any table. Rather than invent them, we:
- use the capacity and demand signals the data *does* hold (ICU occupancy, respiratory illness, chronic disease prevalence, population, spend) as the **demand drivers**, and
- show in the MediStock prototype what a stock-and-expiry layer would add, using a **clearly labelled simulated layer** with parameters taken from published field studies (Section 9).

The next cell tests whether respiratory illness is a usable demand signal, and whether it gives any early warning.""")

code("""# Does respiratory illness move with ICU pressure? And does it LEAD it (useful for early warning)?
rq = cq.sort_values(['country_name', 'date_id']).copy()
g = rq.groupby('country_name')
rq['icu_prev'], rq['resp_prev'] = g.icu_occupancy_pct.shift(1), g.respiratory_illness_pct.shift(1)
demean = lambda col: rq[col] - rq.groupby('country_name')[col].transform('mean')  # remove country-level differences
same = demean('respiratory_illness_pct').corr(demean('icu_occupancy_pct'))
resp_leads = demean('resp_prev').corr(demean('icu_occupancy_pct'))
icu_leads = demean('icu_prev').corr(demean('respiratory_illness_pct'))
print(f'Same quarter: r = {same:.2f}')
print(f'Respiratory last quarter -> ICU this quarter: r = {resp_leads:.2f}')
print(f'ICU last quarter -> respiratory this quarter: r = {icu_leads:.2f}')
print('The lag runs equally both ways, so respiratory illness moves WITH acute pressure but does not lead it.')
print('Use it as a same-quarter demand signal; early warning needs other data (see CONCEPT.md).')""")

code("""# The same lead/lag check across all 212 regions, plus a simple regression test:
# does knowing this quarter's respiratory illness help predict next quarter's ICU, once we know this quarter's ICU?
R = perf.merge(system[['system_id']], on='system_id').sort_values(['system_id', 'date_id'])
R['resp_prev'] = R.groupby('system_id').respiratory_illness_pct.shift(1)
R['icu_prev'] = R.groupby('system_id').icu_occupancy_pct.shift(1)
R['icu_next'] = R.groupby('system_id').icu_occupancy_pct.shift(-1)
lagged = R.dropna(subset=['resp_prev'])
print(f"Regions: respiratory last quarter vs ICU now   r = {lagged.resp_prev.corr(lagged.icu_occupancy_pct):.2f}")
print(f"Regions: ICU last quarter vs respiratory now   r = {lagged.icu_prev.corr(lagged.respiratory_illness_pct):.2f}")

def r_squared(frame, columns):
    X = np.column_stack([np.ones(len(frame))] + [frame[c] for c in columns])
    fit = np.linalg.lstsq(X, frame.icu_next, rcond=None)[0]
    return 1 - (frame.icu_next - X @ fit).var() / frame.icu_next.var()

ahead = R.dropna(subset=['icu_next'])
print(f"Next quarter's ICU explained by this quarter's ICU:                 R2 = {r_squared(ahead, ['icu_occupancy_pct']):.3f}")
print(f"... plus this quarter's respiratory illness:                        R2 = {r_squared(ahead, ['icu_occupancy_pct', 'respiratory_illness_pct']):.3f}")""")

md("""## 8. From analysis to MediStock: demand pressure in the 28 African regions
MediStock targets facilities in the 7 African Region countries. The table ranks their regions on the pressure signals we just validated. This is what the prototype reads as its demand input.""")

code("""afr = P[P.who_region == 'African Region']
last4 = afr[afr.date_id >= 25]  # 2024 Q1-Q4
pressure = last4.groupby(['system_code', 'country_name', 'area_type']).agg(
    pop_k=('population_thousands', 'first'), beds=('beds_per_1000', 'mean'), icu=('icu_occupancy_pct', 'mean'),
    resp=('respiratory_illness_pct', 'mean'), diab=('diabetes_prevalence_pct', 'mean'), cvd=('cardiovascular_prevalence_pct', 'mean'),
    spend=('health_spend_per_capita_usd', 'mean')).reset_index()
z = lambda s: (s - s.mean()) / s.std()
pressure['pressure_score'] = (z(pressure.icu) + z(pressure.resp) - z(pressure.beds)).round(2)  # more demand, less capacity
print(pressure.sort_values('pressure_score', ascending=False).head(10).round(2).to_string(index=False))
pressure.to_csv(DATA.parent / 'app_inputs_africa_regions_2024.csv', index=False)
print('\\nSaved app_inputs_africa_regions_2024.csv for the prototype.')""")

md("""## 8b. Which forecasting model? (naive vs Holt vs linear regression)
MediStock needs a demand forecast for next quarter. We tested three models with a rolling test: for every quarter from 2020 Q1 on, each model forecasts the **next** quarter using only data known at the time, and we record the error. The code lives in `medistock.py` (`compare_forecasts`), so the notebook and the app use exactly the same method.

- **Naive:** next quarter = this quarter.
- **Holt's smoothing:** tracks a level and a trend.
- **Linear regression:** a trained model that predicts next quarter's growth from this quarter's growth and the change in ICU occupancy.""")

code("""import sys
sys.path.insert(0, str(DATA.parent))
import medistock as ms
ms.DATA_FOLDER = str(DATA) + '/'
demand = ms.build_demand(ms.load_african_regions())

overall = ms.compare_forecasts(demand)
by_medicine = {m: ms.compare_forecasts(demand[demand.medicine == m]) for m in demand.medicine.unique()}
table = pd.DataFrame({**by_medicine, 'All medicines': overall}).T
print('Mean absolute % error, forecasting next quarter (lower is better):')
print(table.round(2).to_string())

fig, ax = plt.subplots(figsize=(9, 4))
models = list(overall)
x = np.arange(len(table.index))
for k, (m, col) in enumerate(zip(models, [MUTE, ACC2, ACC])):
    ax.bar(x + (k - 1) * 0.26, table[m], width=0.26, color=col, label=m)
ax.set_xticks(x, table.index); ax.set_ylabel('Forecast error (%)')
ax.set_title('Holt is best for chronic medicines; nothing beats "same as last quarter" for amoxicillin')
ax.legend(frameon=False, fontsize=8.5); finish(fig, '07_forecast_models')""")

md("""**Reading it.** All three models are close, at about 4.4 to 4.5% average error. Holt's smoothing wins for metformin and amlodipine, whose demand grows steadily. For amoxicillin, the naive forecast wins: respiratory demand jumps with the pandemic, and no model using past data saw the jump coming. That is why MediStock does not try to predict surges. It catches them in their first quarter (the surge flag) and then plans on the latest level, which the backtest shows holds 91% of the time.""")

md("""## 8c. Simulated waste vs real, published waste rates

The case data has no stock, so MediStock simulates it. Here we check the simulation against **real** figures. Prices and shelf life come from the UNICEF Supply Catalogue, and the waste rates from four published Ethiopian field studies. All of them sit in `data/external/external_reference.csv`, with sources and cleaning notes in `data/external/README.md`.

Only value-based waste rates are compared. The South African figure (15.2% of medicines affected by expiry) counts items, not value, so it is kept as context and left out of this chart.""")

code("""reference = ms.load_external_reference()
published = reference[reference.item == 'waste_rate_pct'][['country', 'value', 'year', 'source_name']]
print('REAL, published waste rates (% of medicine value):')
print(published.to_string(index=False))

rows = []
for quarter in demand.drop_duplicates('date_id').sort_values('date_id').quarter.iloc[4:]:
    position, actions, expiring_value = ms.run_quarter(demand, quarter)
    held = (position.on_hand * position.price).sum()
    rows.append({'quarter': quarter, 'expiring': expiring_value, 'held': held})
sim = pd.DataFrame(rows)
sim['waste_pct'] = 100 * sim.expiring / sim.held
overall = 100 * sim.expiring.sum() / sim.held.sum()
low, high = published.value.min(), published.value.max()
print()
print(f'SIMULATED waste, all 7 countries, {len(sim)} quarters: {overall:.2f}% of stock value')
print(f'Published Ethiopian range: {low}% to {high}%  ->  inside range: {low <= overall <= high}')

fig, ax = plt.subplots(figsize=(9, 3.8))
x = np.arange(len(sim))
ax.axhspan(low, high, color=ACC2, alpha=0.13, lw=0)
ax.text(len(sim) - 0.5, high - 0.15, f'Published, Ethiopia: {low}% to {high}% (real)', ha='right', va='top', fontsize=8.5, color=INK)
ax.plot(x, sim.waste_pct, color=ACC, lw=2, marker='o', ms=4)
ax.text(len(sim) - 1, sim.waste_pct.iloc[-1] - 0.35, 'MediStock (simulated)', ha='right', va='top', fontsize=8.5, color=INK)
ax.set_xticks(x[::4], sim.quarter.iloc[::4]); ax.set_ylim(0, 8); ax.set_ylabel('Waste, % of stock value')
ax.grid(axis='y', color=MUTE, alpha=0.3, lw=0.6)
ax.set_title('Simulated waste stays inside the published range in all 24 quarters')
fig.text(0.01, -0.02, 'Waste line: simulated stock on synthetic case data. Shaded band: real, published Ethiopian studies (2021-2024).', fontsize=7.5, color='#8A7B73', ha='left')
fig.savefig(CHARTS / '08_waste_vs_benchmarks.png', dpi=160, bbox_inches='tight')
inside = ((sim.waste_pct >= low) & (sim.waste_pct <= high)).sum()
print(f'Quarters inside the published range: {inside} of {len(sim)}')""")

md("""**Reading it.** Averaged over all quarters, the simulated stock wastes about 4.1% of its value, inside the 3.68% to 6.3% range that four Ethiopian studies measured, and every single quarter falls inside it too. So the size of the problem MediStock fixes in the demo is realistic, not inflated. Bear in mind we tuned the simulated expiry dates with the Dessie figure in view, so this is a sanity check, not independent proof. Two more cautions. First, the per-country simulated rates come from a random stocking pattern, not from anything known about those countries, so we don't compare them country by country. Second, we found no verified value-based waste rate for Kenya, Malawi, Nigeria, Rwanda, South Africa or Uganda. A pilot's first job would be to measure one.""")

md("""## 9. Method notes
| Headline | Measure | Filter / period | Formula |
|---|---|---|---|
| ICU shock | `icu_occupancy_pct` | Pre-Pandemic vs Acute Pandemic phases | Country = population-weighted mean of regions per quarter; phase mean of quarters; cross-country = simple mean of 32 |
| ED low point | `ed_4hr_pct` | All 28 quarters | Mean of 32 country values per quarter |
| Respiratory return | `respiratory_illness_pct` | After 2020 Q2 | First quarter within 0.05 pts of the pre-pandemic mean |
| Elective shock | `elective_wait_weeks` | 2019 vs 2021 calendar years | Ratio 2021 / 2019 per country |
| Nordic recovery | `elective_wait_weeks` | 2021 Q1 to 2024 Q4 | First quarter within 10% of the country's 2019 mean |
| UK vs EU waits / spend / vacancies | as named | 2018 to 2024 | EU = simple mean of 10 EU members; UK = population-weighted mean of 12 regions |
| Burnout peak | `burnout_index` | Survey years 2018 to 2024 | Mean of 32 country values |
| Vacancy vs burnout | both | all 1,484 region-years | Pearson r, OLS slope; also r within each year |
| Burnout after 2022 | `burnout_index` | 2022 vs 2024 | UK vs 18 other high-income countries |
| Disease trends | prevalence / incidence | 2018 vs 2024 | WHO-region mean of country values |
| Forecast comparison | demand per region and medicine | forecasts of 2020 Q2 to 2024 Q4 | Rolling one-step-ahead test; mean absolute % error; linear model refit each quarter on past data only |
| Demand pressure (app input) | ICU, respiratory, beds | 2024 Q1, Q4 | z(ICU) + z(resp) - z(beds), African regions only |

**Caveats.** Synthetic data: findings describe this scenario, not real health systems. Correlations are not causes. Crude rates (CVD, cancer, mortality) are not age-standardised, so older countries look worse. Two WHO regions are single countries.

**External data (real, cited, see `data/external/`):** UNICEF Supply Catalogue indicative prices per pack of 100 (amoxicillin 250mg $4.67, metformin 500mg $1.66, amlodipine 5mg $1.91) and shelf life (36 months each); published waste rates from Ethiopia of 3.68% (PLOS ONE, 2021, doi:10.1371/journal.pone.0259160), 4.87% (Jimma Zone, 2024), 5.0% (BMC Health Services Research, 2023, doi:10.1186/s12913-023-09776-y) and 6.3% (Integrated Pharmacy Research and Practice, 2023, doi:10.2147/IPRP.S415375).""")

ns = run(C, 'notebook/medistock_analysis.ipynb')
