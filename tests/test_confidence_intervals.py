import unittest

import numpy as np
import pandas as pd
import pyfixest as pf

from carbontax.regression.estimator import fe_ols


class ConfidenceIntervalsTest(unittest.TestCase):
    def test_intervals_match_estimator_for_robust_and_clustered_models(self):
        rng = np.random.default_rng(91)
        x = rng.normal(size=120)
        d = pd.DataFrame({"companyid": np.repeat(np.arange(20), 6),
                          "x": x, "y": .4*x + rng.normal(size=120)})
        for cluster in [None, "companyid"]:
            with self.subTest(cluster=cluster):
                actual, _ = fe_ols(d, "y", ["x"], [], cluster)
                fit = pf.feols("y ~ x", data=d, vcov={"CRV1": cluster} if cluster else "HC1")
                ref95 = fit.tidy().loc[actual.term]
                ref90 = fit.tidy(alpha=.10).loc[actual.term]
                np.testing.assert_allclose(actual.ci90_low, ref90["5.0%"])
                np.testing.assert_allclose(actual.ci90_high, ref90["95.0%"])
                np.testing.assert_allclose(actual.ci_low, ref95["2.5%"])
                np.testing.assert_allclose(actual.ci_high, ref95["97.5%"])
                self.assertTrue((actual.ci_low <= actual.ci90_low).all())
                self.assertTrue((actual.ci90_high <= actual.ci_high).all())
                np.testing.assert_allclose(actual.p, ref95["Pr(>|t|)"])
