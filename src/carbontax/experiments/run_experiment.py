"""Run one analysis experiment from config/analysis/ — switch by commenting/uncommenting."""

from carbontax.experiments.experiment import Experiment
from carbontax.utils.logger import setup_logging

CONFIG_PATH = "config/analysis/legacy_baseline.yaml"
# CONFIG_PATH = "config/analysis/source_aligned_baseline.yaml"
# CONFIG_PATH = "config/analysis/source_aligned_operational.yaml"
# CONFIG_PATH = "config/analysis/source_aligned_new_combustion.yaml"
# CONFIG_PATH = "config/analysis/source_aligned_tiers.yaml"


def main() -> None:
    setup_logging()
    print(Experiment(CONFIG_PATH).run())


if __name__ == "__main__":
    main()
