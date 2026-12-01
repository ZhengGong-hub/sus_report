"""Build the V3 findings report (figures + LaTeX → PDF) from the saved result files in data/."""
from pathlib import Path
import subprocess

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA, FIG = HERE / 'data', HERE / 'figures'
FIG.mkdir(exist_ok=True)
BLUE, LIGHT, RED, GREY, ORANGE, GREEN = '#1f5a8c', '#4a90c2', '#b2182b', '#7a7a7a', '#d77920', '#2e7d4f'
plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False, 'figure.dpi': 150})
# Main specification: window 1, lag 1. Window 3 (lag 1) is a robustness check. Lag 2 is not used.


def stars(p): return '***' if p < .01 else '**' if p < .05 else '*' if p < .1 else ''


def save(fig, name):
    fig.tight_layout()
    fig.savefig(FIG / f'{name}.pdf', bbox_inches='tight')
    plt.close(fig)


# Robustness batteries come from two result files with different variant names; normalise them.
VARIANT_KEY = {'base: sector+year FE': 'base', 'base': 'base', 'sector x year FE': 'sector x year', 'sector x year': 'sector x year',
               'firm trend (firm+year FE)': 'firm trend', 'firm trend': 'firm trend', 'no controls': 'no controls',
               'leave-one-sector-out (max coef / max p)': 'leave-one-sector-out', 'leave-one-sector-out': 'leave-one-sector-out', 'LEAD placebo (X at t+1)': 'LEAD placebo', 'LEAD placebo': 'LEAD placebo'}
ROWS = [('base', 1, 'Base: sector + year FE (w1)'), ('sector x year', 1, 'Sector × year FE'), ('firm trend', 1, 'Firm-specific trends'),
        ('no controls', 1, 'No controls'), ('leave-one-sector-out', 1, 'Leave-one-sector-out (weakest)'),
        ('base', 3, 'Window 3 (base)'), ('LEAD placebo', 1, 'LEAD placebo (X at t+1)')]


def battery(df):
    d = df.copy()
    d['key'] = d.variant.map(VARIANT_KEY)
    return d[d.key.notna()]


def battery_table(df, series):
    lines = [r'\begin{tabular}{l' + 'r' * len(series) + '}\\toprule', 'Specification & ' + ' & '.join(s[2] for s in series) + r'\\\midrule']
    for key, w, label in ROWS:
        cells = []
        for y, _, _ in series:
            r = df[df.y.eq(y) & df.key.eq(key) & df.window.eq(w)]
            if r.empty:
                cells.append('')
                continue
            r = r.iloc[0]
            sw = '' if np.isnan(r.get('switchers', np.nan)) else f" [{int(r.switchers)}]"
            cells.append(f'{r.coef:.3f}{stars(r.p)}' + ('' if np.isnan(r.se) else f' ({r.se:.3f})') + sw)
        if any(cells):
            lines.append(label.replace('×', r'$\times$') + ' & ' + ' & '.join(cells) + r'\\')
    return '\n'.join(lines + [r'\bottomrule\end{tabular}'])


def sample_line(df, y):
    r = df[df.y.eq(y) & df.key.eq('base') & df.window.eq(1)].iloc[0]
    return f'{int(r.n):,} firm-years, {int(r.firms):,} firms, {int(r.switchers):,} switching firms'


# ── Set-up: what V3 extracts ───────────────────────────────────────────────────────────
dist = pd.read_csv(DATA / 'action_distribution.csv')
LABELS = {'own_operations': 'Own operations', 'other_parties': 'Other parties', 'unclear': 'Unclear',
          'newly_operational': 'Newly operational', 'ongoing_operational': 'Ongoing', 'operational_timing_unclear': 'Operational, timing unclear',
          'planned_underway': 'Planned / underway', 'stationary_combustion': 'Stationary combustion', 'mobile_combustion': 'Mobile combustion',
          'process_emissions': 'Process', 'fugitive_emissions': 'Fugitive', 'purchased_energy': 'Purchased energy', 'other': 'Other'}
fig, axes = plt.subplots(1, 4, figsize=(7.6, 2.1))
for ax, (field, title) in zip(axes, [('tier1', 'Tier 1 scope'), ('actor', 'Actor'), ('implementation', 'Implementation'), ('source_type', 'Source type')]):
    t = dist[dist.field.eq(field)].sort_values('count')
    ax.barh([LABELS.get(v, v) for v in t.value], t['count'] / t['count'].sum() * 100, color=BLUE)
    ax.set_title(title, fontsize=8.5); ax.tick_params(labelsize=7); ax.set_xlabel('% of actions', fontsize=7)
save(fig, 'setup_dimensions')
n_actions = int(dist[dist.field.eq('tier1')]['count'].sum())

# ── R1: renewable purchases → market-based S2, location-based placebo ───────────────────
follow = battery(pd.read_csv(DATA / 'follow_tests.csv'))
r1 = follow[follow.test.eq('R1')]
R1_SERIES = [('intensity_ghg_scope_2_market_based', BLUE, 'Market-based S2'), ('intensity_ghg_scope_2_location_based', GREY, 'Location-based S2 (placebo)')]

# ── R2: S2 actions → S1 growth ─────────────────────────────────────────────────────────
robust = battery(pd.read_csv(DATA / 'robust_all_values.csv'))
robust = robust[robust.lag.eq(1)]
r2 = robust[robust.finding.eq('s2_on_s1')]
R2_SERIES = [('intensity_ghg_scope_1', BLUE, 'S1 intensity'), ('absolute_ghg_scope_1', RED, 'Absolute S1')]

# ── R3: event studies for S1 events defined by different attributes ───────────────────
fig, ax = plt.subplots(figsize=(7.2, 1.8))
years = np.arange(2014, 2023)
E = 2018
firms = [('Adopting firm', {2015: 'no', 2016: 'no', 2017: 'no', 2018: 'yes', 2019: 'yes', 2020: 'no', 2021: 'yes', 2022: 'yes'}),
         ('Comparison firm\n(never reports it)', {2016: 'no', 2017: 'no', 2019: 'no', 2020: 'no', 2021: 'no', 2022: 'no'})]
for row, (name, reports) in enumerate(firms):
    yy = 1 - row
    ax.plot([years[0] - .4, years[-1] + .4], [yy, yy], color=GREY, lw=.8)
    ax.text(years[0] - .7, yy, name, ha='right', va='center', fontsize=8)
    for yr in years:
        status = reports.get(yr)
        if status is None:
            ax.plot(yr, yy, 'o', mfc='white', mec=GREY, ms=6)
        else:
            ax.plot(yr, yy, 's', color=RED if status == 'yes' else '#9ab7d3', mec='black', mew=.4, ms=8)
ax.axvspan(E - .5, E + .5, color=RED, alpha=.08)
ax.annotate('event: first report containing the action,\nafter earlier reports without it', xy=(E, 1.12), xytext=(E + 1.2, 1.45),
            fontsize=7.5, color=RED, arrowprops=dict(arrowstyle='->', color=RED, lw=.8))
ax.set_xticks(years, [f'{k:+d}' if k else '0' for k in years - E], fontsize=7.5)
ax.set_xlabel('Event time k (years from the event); the outcome is observed every year')
ax.set_xlim(years[0] - 4.2, years[-1] + .6); ax.set_ylim(-.5, 1.8); ax.set_yticks([]); ax.spines[['left']].set_visible(False)
ax.plot([], [], 's', color='#9ab7d3', mec='black', mew=.4, label='report without the action')
ax.plot([], [], 's', color=RED, mec='black', mew=.4, label='report with the action')
ax.plot([], [], 'o', mfc='white', mec=GREY, label='no report')
ax.legend(frameon=False, fontsize=7.5, ncol=3, loc='upper center', bbox_to_anchor=(.5, -.36))
save(fig, 'r3_design')

ev = pd.read_csv(DATA / 'event_defs.csv')
DEFS = [('Any S1 mention', 'Any S1 mention'), ('Own operations', 'Own operations'), ('Operational (any timing)', 'Operational (any timing)'),
        ('Planned / underway', 'Planned / underway'), ('Newly operational', 'Newly operational'),
        ('Credible new project', 'Newly operational, own,\nspecific source')]
fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.6), sharey=True)
for ax, (label, col, title) in zip(axes, [('Any S1 mention', BLUE, '(a) First mention of any S1 action'),
                                          ('Newly operational', RED, '(b) First newly operational S1 action')]):
    e = ev[ev.label.eq(label)].sort_values('k')
    s_ = pd.Series(list(e.did2s) + [0.], list(e.k) + [-1]).sort_index()
    v = pd.Series(list(e.se2) + [0.], list(e.k) + [-1]).sort_index()
    ax.fill_between(s_.index, s_ - 1.96 * v, s_ + 1.96 * v, color=col, alpha=.13)
    ax.plot(s_.index, s_, 'o-', color=col, ms=3)
    ax.axhline(0, color='black', lw=.6); ax.axvline(-.5, color=GREY, lw=.6, ls=':')
    r = e.iloc[0]
    ax.set_title(f'{title}\n{int(r.treated)} adopters, {int(r.never)} comparison firms', fontsize=8)
    ax.set_xlabel('Years relative to event (k)')
axes[0].set_ylabel('ln S1 intensity vs k = −1')
save(fig, 'r3_defs')

# ── R4: naive S1 dummies (window 1 main) ───────────────────────────────────────────────
search = pd.read_csv(DATA / 's1_search_results.csv')
search = search[search.action_measure.eq('dummy') & search.lag.eq(1)]
t1 = search[search.window.eq(1)]; ts1 = t1.coef / t1.se
t3 = search[search.window.eq(3)]; ts3 = t3.coef / t3.se
fig, ax = plt.subplots(figsize=(6.4, 2.2))
ax.hist(ts1, bins=np.arange(-4, 5, .25), color=BLUE, alpha=.8, edgecolor='white')
g = np.linspace(-4, 4.5, 200)
ax.plot(g, len(ts1) * .25 * np.exp(-g ** 2 / 2) / np.sqrt(2 * np.pi), color=GREY, lw=1.2, label='Expected under no effect (N(0,1))')
for c in (-1.96, 1.96):
    ax.axvline(c, color=RED, ls=':', lw=.8)
ax.set_xlabel('t-statistic of S1 measure on ln S1 intensity (100 regressions, window 1)'); ax.set_ylabel('Count')
ax.legend(frameon=False, fontsize=8)
save(fig, 'r4_search')
R4 = dict(n1=len(ts1), neg1=int((ts1 < -1.96).sum()), pos1=int((ts1 > 1.96).sum()), neg3=int((ts3 < -1.96).sum()), pos3=int((ts3 > 1.96).sum()),
          sw_lo=int(t1.switchers.min()), sw_hi=int(t1.switchers.max()))

# ── Section 4: what the new attributes add ─────────────────────────────────────────────
coh = pd.read_csv(DATA / 'attribute_coherence.csv', header=[0, 1], index_col=0)
ORDER = ['S1', 'S2', 'S3U', 'S3D', 'CDR']
actor = coh['actor'].loc[ORDER, ['own_operations', 'other_parties', 'unclear']] * 100
src = coh['source_type'].loc[ORDER, ['stationary_combustion', 'mobile_combustion', 'process_emissions', 'fugitive_emissions', 'purchased_energy', 'other', 'unclear']] * 100
fig, axes = plt.subplots(1, 2, figsize=(7.6, 2.2), gridspec_kw={'width_ratios': [1, 2.1]})
for ax, m, title in [(axes[0], actor, '(a) Actor, % of actions in each scope'), (axes[1], src, '(b) Source type, % of actions in each scope')]:
    ax.imshow(m.to_numpy(), cmap='Blues', vmin=0, vmax=100, aspect='auto')
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            v = m.iat[i, j]
            ax.text(j, i, f'{v:.0f}', ha='center', va='center', fontsize=7.5, color='white' if v > 60 else 'black')
    ax.set_xticks(range(m.shape[1]), [LABELS.get(c, c).replace(' combustion', '\ncombustion').replace('Purchased energy', 'Purchased\nenergy').replace('Own operations', 'Own\noperations').replace('Other parties', 'Other\nparties') for c in m.columns], fontsize=7)
    ax.set_yticks(range(len(ORDER)), ORDER, fontsize=8); ax.set_title(title, fontsize=8.5); ax.spines[:].set_visible(False)
save(fig, 'attr_coherence')

rates = pd.read_csv(DATA / 'follow_rates.csv')
cats = rates[rates.category.ne('ALL') & rates.n_plans.ge(50)].sort_values(['scope', 'delivered'])
NICE = {'direct_energy_efficiency': 'Direct energy efficiency', 'fuel_switching': 'Fuel switching', 'onsite_renewables_direct': 'On-site renewables (S1)',
        'fgas_substitution': 'F-gas substitution', 'methane_fugitive': 'Methane / fugitive', 'process_emissions': 'Process emissions',
        'electrification': 'Electrification', 'other_direct_action': 'Other direct action', 'ppa': 'PPA', 'rec_goo': 'RECs / GOs',
        'renewable_electricity_general': 'Renewable electricity (general)', 'purchased_energy_efficiency': 'Purchased energy efficiency',
        'onsite_renewables_purchased': 'On-site renewables (S2)', 'other_purchased_energy_action': 'Other purchased-energy action'}
fig, ax = plt.subplots(figsize=(6.8, 3.1))
yy = np.arange(len(cats))
ax.barh(yy + .2, cats.delivered * 100, height=.38, color=BLUE, label='planned at t−1 → operational at t')
ax.barh(yy - .2, cats.base_rate * 100, height=.38, color='#c7c7c7', label='no plan at t−1 → operational at t (base rate)')
ax.set_yticks(yy, [f"{NICE[c]} ({s}, n={n})" for c, s, n in zip(cats.category, cats.scope, cats.n_plans)], fontsize=7.5)
ax.set_xlabel('% of firm-category pairs'); ax.legend(frameon=False, fontsize=7.5, ncol=2, loc='lower center', bbox_to_anchor=(.35, 1.0))
save(fig, 'attr_follow')
f_all = rates[rates.category.eq('ALL')].set_index('scope')

dims = pd.read_csv(DATA / 'dims_tests.csv')
dims = dims[dims.lag.eq(1) & dims.variant.eq('base')]
deliver = follow[follow.test.str.startswith('deliver')]


def split_cell(test, target, y, w):
    r = dims[dims.test.eq(test) & dims.target.eq(target) & dims.y.eq(y) & dims.window.eq(w)].iloc[0]
    return f'{r.coef:.3f}{stars(r.p)} [{int(r.switchers)}]'


def deliver_cell(test, y, key, w=1):
    r = deliver[deliver.test.eq(test) & deliver.y.eq(y) & deliver.key.eq(key) & deliver.window.eq(w)].iloc[0]
    return f'{r.coef:.3f}{stars(r.p)} [{int(r.switchers)}]'


split_lines = [r'\begin{tabular}{llrr}\toprule', r'Outcome & Measure & Window 1 (main) & Window 3\\\midrule']
for test, y, targets, res in [('R1_split', 'intensity_ghg_scope_2_market_based', [('RE operational', 'renewables, operational'), ('RE planned', 'renewables, planned'), ('operational - planned', 'operational $-$ planned')], r'$\Delta\ln$ S2 market'),
                              ('R2_split', 'intensity_ghg_scope_1', [('S2 own, operational', 'S2, own, operational'), ('S2 planned', 'S2, planned'), ('S2 other parties', 'S2, other parties'), ('own operational - planned', 'own operational $-$ planned')], r'$\Delta\ln$ S1 intensity')]:
    for i, (target, nice) in enumerate(targets):
        split_lines.append(f"{res if i == 0 else ''} & {nice} & {split_cell(test, target, y, 1)} & {split_cell(test, target, y, 3)}\\\\")
    split_lines.append(r'\addlinespace')
deliv_rows = [('deliver_S1', 'intensity_ghg_scope_1', 'Delivered S1 plan', r'$\Delta\ln$ S1 intensity'),
              ('deliver_S1', 'absolute_ghg_scope_1', 'Delivered S1 plan', r'$\Delta\ln$ absolute S1'),
              ('deliver_S2', 'intensity_ghg_scope_1', 'Delivered S2 plan', r'$\Delta\ln$ S1 intensity')]
split_lines.append(r'\midrule Outcome & Delivery measure & Base (w1) & Sector$\times$year / lead placebo\\\midrule')
for test, y, lab, res in deliv_rows:
    split_lines.append(f"{res} & {lab} & {deliver_cell(test, y, 'base')} & {deliver_cell(test, y, 'sector x year')} / {deliver_cell(test, y, 'LEAD placebo')}\\\\")
tables = {'TSPLIT': '\n'.join(split_lines + [r'\bottomrule\end{tabular}'])}

# ── Tables for R1, R2, R3 ──────────────────────────────────────────────────────────────
tables['T1'] = battery_table(r1, R1_SERIES)
tables['T2'] = battery_table(r2, R2_SERIES)
ev_rows = []
for label, _ in DEFS:
    e = ev[ev.label.eq(label)]
    r, k0 = e.iloc[0], e[e.k.eq(0)].iloc[0]
    k4 = e[e.k.eq(4)].iloc[0]
    ev_rows.append(f"{dict(DEFS)[label].replace(chr(10), ' ')} & {int(r.treated):,} & {int(r.never):,} & {int(r.n):,} & {r.pretrend_did2s:.3f} & {k0.did2s:.3f}{stars(k0.p2)} & {k4.did2s:.3f}{stars(k4.p2)}\\\\")
tables['T3'] = '\n'.join([r'\begin{tabular}{lrrrrrr}\toprule',
                          r'First event & Adopters & Comparison & Firm-years & Pre-trend $p$ & $k{=}0$ & $k{=}+4$\\\midrule',
                          *ev_rows, r'\bottomrule\end{tabular}'])

tex = (HERE / 'report_template.tex').read_text()
for key, value in tables.items():
    tex = tex.replace(f'%%{key}%%', value)
subs = {'NACTIONS': f'{n_actions:,}', 'R4N': R4['n1'], 'R4NEG': R4['neg1'], 'R4POS': R4['pos1'], 'R4NEG3': R4['neg3'], 'R4POS3': R4['pos3'],
        'R4SW': f"{R4['sw_lo']}--{R4['sw_hi']}", 'R1SAMPLE': sample_line(r1, 'intensity_ghg_scope_2_market_based'),
        'R2SAMPLE': sample_line(r2, 'intensity_ghg_scope_1'),
        'FS1': f"{f_all.loc['S1', 'delivered'] * 100:.0f}", 'FS2': f"{f_all.loc['S2', 'delivered'] * 100:.0f}",
        'FN1': f"{int(f_all.loc['S1', 'n_plans']):,}", 'FN2': f"{int(f_all.loc['S2', 'n_plans']):,}"}
for key, value in subs.items():
    tex = tex.replace(f'%%{key}%%', str(value))
assert '%%' not in tex.replace('\\%', ''), 'unfilled placeholder'
(HERE / 'v3_findings.tex').write_text(tex)
for _ in range(2):
    subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', 'v3_findings.tex'], cwd=HERE, check=True, stdout=subprocess.DEVNULL)
for ext in ('aux', 'log', 'out'):  # LaTeX by-products; the .tex and .pdf are kept
    (HERE / f'v3_findings.{ext}').unlink()
print(HERE / 'v3_findings.pdf')
