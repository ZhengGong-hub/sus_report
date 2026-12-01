"""V3 findings study: one research panel from batch_folder/trucost_v3, then every analysis the report shows."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyfixest as pf
from scipy import stats

from carbontax.config import load_run_config
from carbontax.experiments.measures import build_measures, validate_measures
from carbontax.paths import analysis_dir, parsed_csv
from carbontax.postprocessing.source_aligned import FIELDS
from carbontax.regression.panel_builder import PanelBuilder
import carbontax.regression.regressor as regressor_module

RUN = 'trucost_v3'
RUN_CONFIG = 'config/run_trucost_v3.yaml'
TAXONOMY = 'src/carbontax/definitions/source_aligned/taxonomy.json'
OPER = ['newly_operational', 'ongoing_operational', 'operational_timing_unclear']
SPECIFIC_SRC = ['stationary_combustion', 'mobile_combustion', 'process_emissions', 'fugitive_emissions']
RE_CATS = ['ppa', 'rec_goo', 'renewable_electricity_general']
SCOPES = ['s1', 's2', 's3u', 's3d', 'cdr']
ALL_VARIANTS = ['base', 'sector x year', 'firm trend', 'no controls', 'leave-one-sector-out', 'LEAD placebo']
EVENT_DEFS = [('measure_s1_any', 'Any S1 mention'), ('measure_s1_own_any', 'Own operations'),
              ('measure_s1_oper_any', 'Operational (any timing)'), ('measure_s1_new_any', 'Newly operational'),
              ('measure_s1_cred_new_any', 'Credible new project'), ('measure_s1_planned_any', 'Planned / underway')]
EVENT_LO, EVENT_HI, BOOTSTRAP_DRAWS, BOOTSTRAP_SEED = -4, 4, 199, 0


def m(**where):
    # one measure: listed fields restricted, every other field `all`
    return {'where': {f: where.get(f, 'all') for f in FIELDS}, 'aggregation': 'any'}


def term(name: str) -> str:
    return f'measure_{name}_any'


def study_measures() -> dict:
    tax = json.loads(Path(TAXONOMY).read_text())['measure_scope']
    S1 = dict(tier1=['S1'])
    measures = {
        # scope dummies (R2) and S1 by stage / actor / source (R3, failures)
        's1': m(**S1), 's2': m(tier1=['S2']), 's3u': m(tier1=['S3U']), 's3d': m(tier1=['S3D']), 'cdr': m(tier1=['CDR']),
        's1_new': m(**S1, implementation=['newly_operational']), 's1_ongoing': m(**S1, implementation=['ongoing_operational']),
        's1_tunclear': m(**S1, implementation=['operational_timing_unclear']), 's1_oper': m(**S1, implementation=OPER),
        's1_planned': m(**S1, implementation=['planned_underway']), 's1_own': m(**S1, actor=['own_operations']),
        's1_cred_new': m(**S1, actor=['own_operations'], implementation=['newly_operational'], source_type=SPECIFIC_SRC),
        # renewable purchases (R1) and the attribute splits (Section 4.3)
        're_instr': m(tier2=RE_CATS), 're_oper': m(tier2=RE_CATS, implementation=OPER),
        're_planned': m(tier2=RE_CATS, implementation=['planned_underway']),
        's2_own_oper': m(tier1=['S2'], actor=['own_operations'], implementation=OPER),
        's2_planned': m(tier1=['S2'], implementation=['planned_underway']), 's2_others': m(tier1=['S2'], actor=['other_parties']),
    }
    # own actions by category and stage: the basis for plan → delivery tracking (Section 4.2)
    for t, s in tax.items():
        if s in ('S1', 'S2'):
            measures[f'plan_{t}'] = m(tier2=[t], actor=['own_operations'], implementation=['planned_underway'])
            measures[f'oper_{t}'] = m(tier2=[t], actor=['own_operations'], implementation=OPER)
    # the 100 simple S1 measures of R4: actor × stage × source, plus each S1 category
    actors = {'own': ['own_operations'], 'anyactor': 'all'}
    stages = {'new': ['newly_operational'], 'ongoing': ['ongoing_operational'], 'tunclear': ['operational_timing_unclear'],
              'oper': OPER, 'newong': ['newly_operational', 'ongoing_operational'], 'planned': ['planned_underway'], 'anyimpl': 'all'}
    sources = {'stat': ['stationary_combustion'], 'mob': ['mobile_combustion'], 'comb': ['stationary_combustion', 'mobile_combustion'],
               'proc': ['process_emissions'], 'fug': ['fugitive_emissions'], 'anysrc': 'all'}
    for a, av in actors.items():
        for i, iv in stages.items():
            for src, sv in sources.items():
                measures[f'q_{a}_{i}_{src}'] = m(**S1, actor=av, implementation=iv, source_type=sv)
    for t, s in tax.items():
        if s == 'S1':
            measures[f'q_t2_{t}'] = m(**S1, tier2=[t])
            measures[f'q_t2own_{t}'] = m(**S1, tier2=[t], actor=['own_operations'])
    return measures


class V3Study:
    def __init__(self):
        self.cfg = load_run_config(RUN_CONFIG)
        self.out = Path(analysis_dir(RUN, 'v3_findings'))
        self.panel_path = self.out / 'regression' / 'panel.csv'
        self.measures = study_measures()
        validate_measures(self.measures, 'source_aligned')
        self.search_terms = [term(k) for k in self.measures if k.startswith('q_')]

    # ── panel ─────────────────────────────────────────────────────────────────────────
    def build_panel(self) -> None:
        chunks = pd.read_csv(parsed_csv(RUN), usecols=['filingId', 'chunk_ids', 'prompt_tokens', 'actions_json', 'validation_status'],
                             dtype={'filingId': 'string', 'chunk_ids': 'string'}, low_memory=False)
        frame = build_measures(chunks, self.measures, 'source_aligned')
        PanelBuilder(RUN, self.cfg['regression']['panel'], self.cfg['data'], chunk_frame=frame,
                     flag_cols=[c for c in frame if c.startswith('measure_')], output_dir=str(self.out),
                     preserve_missing=True).run()

    def load_panel(self) -> None:
        if not self.panel_path.exists():
            raise FileNotFoundError(f'{self.panel_path} missing; set REBUILD_PANEL = True')
        self.panel = pd.read_csv(self.panel_path, dtype={'companyid': 'string'}, low_memory=False)
        self.follow_rates = self._add_delivery_measures()
        # estimation panel: the paper pipeline's sector mapping and financial controls
        self.reg = regressor_module.Regressor(RUN, dict(self.cfg['regression']['specs']), output_dir=str(self.out), families={'probe': []})
        self.reg.min_switchers = 0  # switching firms are reported per coefficient instead
        est = self.reg._add_sector(self.panel.copy())
        self.est_panel, _, _ = self.reg.factor_controls.attach(est)

    # ── estimation sample: exactly the frame the paper pipeline estimates on ──────────
    def sample(self, y: str, window: int, lag: int, transform: str, terms: list[str]):
        # Regressor._estimate builds the lagged, winsorized complete-case sample and hands it to
        # fe_ols; we take that frame by wrapping fe_ols, so the study uses the paper's own sample rules.
        captured = {}
        original = regressor_module.fe_ols

        def keep(frame, y_col, xs, fe, cluster):
            captured['d'] = frame.copy()
            captured['controls'] = [x for x in xs if not x.startswith('measure_')]
            return original(frame, y_col, xs, fe, cluster)

        regressor_module.fe_ols = keep
        self.reg.custom_regressors = {'probe': terms}
        fe = ['companyid', 'year'] if transform == 'log' else ['sector', 'year']
        self.reg._estimate(self.est_panel, y, 'probe', window, lag, fe, transform, regression_mode='pooled', action_measure='dummy')
        regressor_module.fe_ols = original
        return captured.get('d'), captured.get('controls', [])

    @staticmethod
    def fit(d, terms, controls, fe):
        ctrl = [c for c in controls if d[c].std() > 0]
        f = pf.feols(f"dep_y ~ {' + '.join(terms + ctrl)} | {' + '.join(fe)}", data=d, vcov={'CRV1': 'companyid'}, fixef_rm='singleton')
        names = list(f._coefnames)
        return f, pd.Series(f.coef().values, names), pd.DataFrame(f._vcov, names, names)

    @staticmethod
    def combo(b, V, weights, df):
        # linear combination w·b (a coefficient or a contrast) with its clustered SE
        w = pd.Series(weights).reindex(b.index, fill_value=0.0)
        est, se = float(w @ b), float(np.sqrt(w @ V @ w))
        return est, se, 2 * stats.t.sf(abs(est / se), df)

    @staticmethod
    def switchers(d, names):
        return min(int((d.groupby('companyid')[term(k)].nunique() > 1).sum()) for k in names)

    # ── robustness battery (growth regressions, lag 1) ────────────────────────────────
    def battery(self, xs, targets, outcomes, plan, extra=None) -> list[dict]:
        # plan: {window: [variants]}; targets: {label: {measure: weight}}
        terms = [term(x) for x in xs]
        rows = []
        for y in outcomes:
            for window, variants in plan.items():
                d, controls = self.sample(y, window, 1, 'delta_log', terms)
                if d is None or len(d) < 50:
                    continue
                d['sector_year'] = d.sector.astype(str) + '_' + d.year.astype(str)
                for variant in variants:
                    for label, wts in targets.items():
                        row = dict(extra or {}, target=label, y=y, window=window, lag=1, variant=variant)
                        rows.append({**row, **self._variant(d, controls, y, window, terms, wts, variant)})
        return rows

    def _variant(self, d, controls, y, window, terms, wts, variant) -> dict:
        wt = {term(k): v for k, v in wts.items()}
        if variant == 'leave-one-sector-out':  # the weakest result when any one sector is dropped
            loo = [self.combo(*self.fit(d[d.sector.ne(s)], terms, controls, ['sector', 'year'])[1:], wt, d[d.sector.ne(s)].companyid.nunique() - 1)
                   for s in d.sector.dropna().unique()]
            return dict(coef=max(c for c, _, _ in loo), se=np.nan, p=max(p for _, _, p in loo), n=np.nan, firms=np.nan, switchers=np.nan)
        if variant == 'LEAD placebo':  # next year's disclosure must not predict this year's growth
            d, controls = self.sample(y, window, -1, 'delta_log', terms)
        fe = {'sector x year': ['sector_year'], 'firm trend': ['companyid', 'year']}.get(variant, ['sector', 'year'])
        f, b, V = self.fit(d, terms, [] if variant == 'no controls' else controls, fe)
        est, se, p = self.combo(b, V, wt, d.companyid.nunique() - 1)
        return dict(coef=est, se=se, p=p, n=f._N, firms=d.companyid.nunique(), switchers=self.switchers(d, wts),
                    treated_share=float(d[term(list(wts)[0])].mean()))

    # ── plan → delivery tracking (window-1 report years) ─────────────────────────────
    def _add_delivery_measures(self) -> pd.DataFrame:
        tax = json.loads(Path(TAXONOMY).read_text())['measure_scope']
        cats = {s: [t for t, v in tax.items() if v == s] for s in ('S1', 'S2')}
        w1 = self.panel[self.panel.window.eq(1)]
        cols = [term(f'{k}_{t}') for s in cats for t in cats[s] for k in ('plan', 'oper')]
        rep = w1[w1.n_chunks.gt(0) & w1[cols].notna().all(axis=1)][['companyid', 'year'] + cols]
        prev = rep.assign(year=rep.year + 1)
        pair = rep.merge(prev, on=['companyid', 'year'], suffixes=('', '_prev'))  # reports in t-1 and t
        rows = []
        for s, ts in cats.items():
            for t in ts:
                pl, op = term(f'plan_{t}'), term(f'oper_{t}')
                planned = pair[pair[pl + '_prev'].eq(1)]
                fresh = pair[pair[pl + '_prev'].eq(0) & pair[op + '_prev'].eq(0)]
                rows.append(dict(scope=s, category=t, n_plans=len(planned), delivered=planned[op].mean(),
                                 still_planned=(planned[pl].eq(1) & planned[op].eq(0)).mean(),
                                 dropped=(planned[pl].eq(0) & planned[op].eq(0)).mean(), base_rate=fresh[op].mean(), n_fresh=len(fresh)))
        rates = pd.DataFrame(rows)
        for s, ts in cats.items():
            pl, op = [term(f'plan_{t}') for t in ts], [term(f'oper_{t}') for t in ts]
            hit = sum(pair[a + '_prev'].eq(1) & pair[b].eq(1) for a, b in zip(pl, op)) > 0
            has = pair[[c + '_prev' for c in pl]].eq(1).any(axis=1)
            rates = pd.concat([rates, pd.DataFrame([dict(scope=s, category='ALL', n_plans=int(has.sum()), delivered=hit[has].mean())])])
            pair[term(f'prevplan_{s.lower()}')] = has.astype(float)
            pair[term(f'deliv_{s.lower()}')] = hit.astype(float)
        new = [c for c in pair if c.startswith(('measure_prevplan', 'measure_deliv'))]
        self.panel = self.panel.merge(pair[['companyid', 'year'] + new].assign(window=1), on=['companyid', 'year', 'window'],
                                      how='left', validate='many_to_one')
        return rates

    # ── event study around a firm's first report of an action ────────────────────────
    def event_study(self, measure: str, y: str, label: str) -> pd.DataFrame:
        ks = [k for k in range(EVENT_LO, EVENT_HI + 1) if k != -1]
        ev = {k: f'ev_m{-k}' if k < 0 else f'ev_p{k}' for k in ks}
        rhs = ' + '.join(ev.values())
        p = self.panel[self.panel.window.eq(1)]
        rep = p[p.n_chunks.gt(0) & p[measure].notna()]
        firms = pd.concat([rep[rep[measure].eq(1)].groupby('companyid').year.min().rename('E'),
                           rep.groupby('companyid').year.min().rename('F'), rep.groupby('companyid').size().rename('nrep')], axis=1)
        treated = firms[firms.E.notna() & (firms.E > firms.F)]   # adopters: an earlier report without the action
        never = firms[firms.E.isna() & (firms.nrep >= 2)]       # comparison: ≥2 reports, never the action
        d = p[p.companyid.isin(treated.index.union(never.index)) & p[y].gt(0)].merge(treated.E, left_on='companyid', right_index=True, how='left')
        d['rel'] = (d.year - d.E).clip(EVENT_LO, EVENT_HI).fillna(-1000).astype(int)
        d['treat'] = (d.E.notna() & (d.year >= d.E)).astype(int)
        d['ly'] = np.log(d[y])
        for k, name in ev.items():
            d[name] = d.rel.eq(k).astype(int)
        tw = pf.feols(f'ly ~ {rhs} | companyid + year', data=d, vcov={'CRV1': 'companyid'})
        out = tw.tidy()[['Estimate', 'Std. Error', 'Pr(>|t|)']].round(3)
        out.index = [ks[list(ev.values()).index(i)] for i in out.index]
        out = out.rename(columns={'Estimate': 'twfe', 'Std. Error': 'se', 'Pr(>|t|)': 'p'})
        # Gardner two-stage: firm/year effects from untreated rows only (each firm and year needs one)
        core = d[['companyid', 'year', 'ly', 'treat'] + list(ev.values())]
        for _ in range(3):
            core = core[core.companyid.isin(core[core.treat.eq(0)].companyid) & core.year.isin(core[core.treat.eq(0)].year)]
        core = core.reset_index(drop=True)
        est = self._gardner(core, ks, ev)
        rng = np.random.default_rng(BOOTSTRAP_SEED)
        groups = {f: g for f, g in core.groupby('companyid')}
        ids = core.companyid.unique()
        draws = [self._gardner(pd.concat([groups[f].assign(companyid=f'{f}_{i}') for i, f in enumerate(rng.choice(ids, len(ids)))],
                                         ignore_index=True), ks, ev) for _ in range(BOOTSTRAP_DRAWS)]
        se2 = pd.DataFrame(draws).std()
        out = out.join(pd.DataFrame({'did2s': est.round(3), 'se2': se2.round(3), 'p2': (2 * stats.norm.sf((est / se2).abs())).round(3)}))
        out = out.sort_index()
        leads = [k for k in (-4, -3, -2) if k in out.index and out.loc[k, 'se2'] > 0]
        V2 = pd.DataFrame(draws).cov()
        bl = out.loc[leads, 'did2s'].to_numpy()
        pre2 = stats.chi2.sf(bl @ np.linalg.pinv(V2.loc[leads, leads].to_numpy()) @ bl, len(leads))
        names = list(tw._coefnames); b = pd.Series(tw.coef().values, names); V = pd.DataFrame(tw._vcov, names, names)
        lk = [ev[k] for k in leads if ev[k] in names]
        pre1 = stats.chi2.sf(b[lk].values @ np.linalg.pinv(V.loc[lk, lk].values) @ b[lk].values, len(lk))
        return out.reset_index().rename(columns={'index': 'k'}).assign(
            label=label, measure=measure, y=y, treated=len(treated), never=len(never), n=len(d), pretrend_twfe=pre1, pretrend_did2s=pre2)

    @staticmethod
    def _gardner(core, ks, ev):
        f = pf.feols('ly ~ 1 | companyid + year', data=core[core.treat.eq(0)])
        fe = f.fixef()
        resid = core.ly - core.companyid.map(fe['C(companyid)']) - core.year.map({int(float(k)): v for k, v in fe['C(year)'].items()})
        ok = resid.notna()
        X = core.loc[ok, list(ev.values())].to_numpy(float)
        return pd.Series(np.linalg.lstsq(np.c_[np.ones(len(X)), X], resid[ok].to_numpy(), rcond=None)[0][1:], index=ks)

    # ── the analyses, one data file each ─────────────────────────────────────────────
    def action_tables(self, data: Path) -> None:
        p = pd.read_csv(parsed_csv(RUN), usecols=['actions_json', 'validation_status'], low_memory=False)
        acts = pd.DataFrame([a for s in p.loc[p.validation_status.eq('valid'), 'actions_json'] for a in json.loads(s)])
        rows = [dict(field=f, value=k, count=int(v)) for f in ['tier1', 'actor', 'implementation', 'source_type', 'tier2']
                for k, v in acts[f].value_counts().items()]
        pd.DataFrame(rows).to_csv(data / 'action_distribution.csv', index=False)
        pd.concat({f: pd.crosstab(acts.tier1, acts[f], normalize='index') for f in ['actor', 'source_type', 'implementation']},
                  axis=1).to_csv(data / 'attribute_coherence.csv')

    def r1_and_delivery(self, data: Path) -> None:
        w1 = ['base', 'sector x year', 'firm trend', 'no controls', 'LEAD placebo']
        rows = self.battery(['re_instr'], {'renewable purchases': {'re_instr': 1}},
                            ['intensity_ghg_scope_2_market_based', 'intensity_ghg_scope_2_location_based'], {1: w1, 3: ['base']}, {'test': 'R1'})
        rows += self.battery(['deliv_s1', 'prevplan_s1'] + SCOPES, {'delivered S1 plan': {'deliv_s1': 1}},
                             ['intensity_ghg_scope_1', 'absolute_ghg_scope_1'], {1: w1}, {'test': 'deliver_S1'})
        rows += self.battery(['deliv_s2', 'prevplan_s2'] + SCOPES, {'delivered S2 plan': {'deliv_s2': 1}},
                             ['intensity_ghg_scope_1', 'absolute_ghg_scope_1', 'intensity_ghg_scope_2_market_based'], {1: w1}, {'test': 'deliver_S2'})
        pd.DataFrame(rows).to_csv(data / 'follow_tests.csv', index=False)
        self.follow_rates.to_csv(data / 'follow_rates.csv', index=False)

    def r2_and_failures(self, data: Path) -> None:
        S1 = ['intensity_ghg_scope_1', 'absolute_ghg_scope_1']
        plan = {1: ALL_VARIANTS, 3: ALL_VARIANTS}
        rows = self.battery(SCOPES, {'S2 actions': {'s2': 1}}, S1, plan, {'finding': 's2_on_s1'})
        rows += self.battery(['s1', 's1_cred_new'], {'credible new premium': {'s1_cred_new': 1}}, S1, plan, {'finding': 'credible_new_premium'})
        rows += self.battery(['s1_new', 's1_ongoing', 's1_tunclear', 's1_planned'], {'new - planned': {'s1_new': 1, 's1_planned': -1}},
                             S1, plan, {'finding': 'new_minus_planned'})
        pd.DataFrame(rows).to_csv(data / 'robust_all_values.csv', index=False)

    def attribute_splits(self, data: Path) -> None:
        plan = {1: ['base'], 3: ['base']}
        rows = self.battery(['re_oper', 're_planned'], {'RE operational': {'re_oper': 1}, 'RE planned': {'re_planned': 1},
                            'operational - planned': {'re_oper': 1, 're_planned': -1}},
                            ['intensity_ghg_scope_2_market_based'], plan, {'test': 'R1_split'})
        rows += self.battery(['s1', 's3u', 's3d', 'cdr', 's2_own_oper', 's2_planned', 's2_others'],
                             {'S2 own, operational': {'s2_own_oper': 1}, 'S2 planned': {'s2_planned': 1}, 'S2 other parties': {'s2_others': 1},
                              'own operational - planned': {'s2_own_oper': 1, 's2_planned': -1}},
                             ['intensity_ghg_scope_1'], plan, {'test': 'R2_split'})
        pd.DataFrame(rows).to_csv(data / 'dims_tests.csv', index=False)

    def event_studies(self, data: Path) -> None:
        pd.concat([self.event_study(mz, 'intensity_ghg_scope_1', label) for mz, label in EVENT_DEFS]).to_csv(data / 'event_defs.csv', index=False)

    def s1_search(self, data: Path) -> None:
        rows = []
        for window in (1, 3):
            for t in self.search_terms:
                d, controls = self.sample('intensity_ghg_scope_1', window, 1, 'log', [t])
                f, b, V = self.fit(d, [t], controls, ['companyid', 'year'])
                rows.append(dict(term=t, window=window, lag=1, action_measure='dummy', coef=b[t], se=float(np.sqrt(V.loc[t, t])),
                                 p=f.pvalue()[t], n_obs=f._N, n_firms=int(f._data['companyid'].nunique()),  # firms after singleton removal, as in the paper pipeline
                                 switchers=int((d.groupby('companyid')[t].nunique() > 1).sum())))
        pd.DataFrame(rows).to_csv(data / 's1_search_results.csv', index=False)
