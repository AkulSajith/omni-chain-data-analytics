# Attribution

Omni Chain includes code derived from **OmniPrice: Autonomous Price Intelligence & Real-Time Retail Arbitrage
Engine**, maintained by OnePersonAI/AkshatRaj00:

- Source: <https://github.com/AkshatRaj00/omniprice>
- Imported baseline commit: `c7e0e3adb0bc6a02fa5cedda35642076ff652cc5`
- Original licence: Apache License 2.0

The imported baseline was subsequently modified for reproducibility, safety, testing and academic analytics.
This notice must remain with redistributed derived code. The team must also cite datasets, papers, libraries and
external implementations in the final report according to university policy.

## Retail transaction dataset

Chen, D. (2015). **Online Retail** [Dataset]. UCI Machine Learning Repository.
<https://doi.org/10.24432/C5BW33>. Licensed under **CC BY 4.0**; free to access.
The user approved this source for local pipeline development on 6 November 2026.
Raw and processed records are not redistributed in this repository. The pipeline
normalizes, validates, deduplicates and exports this source as documented in
[DATA_PIPELINE.md](DATA_PIPELINE.md). Synthetic test records are authored for this
project and are not UCI records. The source licence does not change the Apache 2.0
licence of the project code.

The pipeline uses Python's standard library (including SQLite) and **openpyxl**
(MIT licence, <https://openpyxl.readthedocs.io/>). No paid service is used.
