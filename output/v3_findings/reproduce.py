"""Rebuild the V3 findings from batch_folder/trucost_v3: research panel → data/ → figures and PDF. Run from the repo root."""
from pathlib import Path
import subprocess
import sys

from carbontax.utils.logger import setup_logging
from study import V3Study

# Switches (no command-line arguments): False reuses the research panel from a previous run (~15 min saved).
REBUILD_PANEL = True

HERE = Path(__file__).resolve().parent


def main() -> None:
    if not Path('config/run_trucost_v3.yaml').exists():
        raise FileNotFoundError('Run from the repository root: uv run python output/v3_findings/reproduce.py')
    setup_logging()
    study = V3Study()
    if REBUILD_PANEL:
        study.build_panel()                       # batch_folder/trucost_v3/analysis/v3_findings/regression/panel.csv
    study.load_panel()
    data = HERE / 'data'
    data.mkdir(exist_ok=True)
    study.action_tables(data)                     # Figure 1, Section 4.1
    study.r1_and_delivery(data)                   # R1, Section 4.3 delivery, Section 4.2 rates
    study.r2_and_failures(data)                   # R2, "what did not hold up"
    study.attribute_splits(data)                  # Section 4.3 splits
    study.event_studies(data)                     # R3
    study.s1_search(data)                         # R4
    subprocess.run([sys.executable, str(HERE / 'build_report.py')], check=True)  # figures + v3_findings.pdf


if __name__ == '__main__':
    main()
