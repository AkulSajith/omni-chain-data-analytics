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

H&M Group. (2022). **H&M Personalized Fashion Recommendations** [Competition
dataset]. Kaggle. <https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations>.
The competition rules allow non-commercial academic research and education and
restrict redistribution/sharing of the data. Teammates must access it under those
terms; dataset files and row-level extracts are not included in this repository.
See [DATA_PIPELINE.md](DATA_PIPELINE.md) for the schema mapping and assumptions.

Chen, D. (2015). **Online Retail** [Dataset]. UCI Machine Learning Repository.
<https://doi.org/10.24432/C5BW33>. Licensed under **CC BY 4.0**; free to access.
This was the project's first pipeline source; it is retained in code and historical
validation documentation but is no longer used for omnichannel analysis. The UCI
pipeline and test fixture are documented separately from the selected H&M source.
Dataset terms do not change the Apache 2.0 licence of project code.

The pipeline uses Python's standard library (including SQLite) and **openpyxl**
(MIT licence, <https://openpyxl.readthedocs.io/>). No paid service is used.
