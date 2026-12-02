# Does a calf-muscle response identify which children reach a harder balance challenge?

Among 14 children with unilateral cerebral palsy, three stopped before the fourth platform challenge and 11 reached it. A fixed score for persistent calf-muscle activation at the first challenge ranked the early stopper higher in **16 of 33** child pairs. The resulting area under the receiver operating characteristic curve (AUC) was **0.485** (95% stratified bootstrap interval 0.000 to 0.909). The same score distinguished the broader cerebral-palsy group from typically developing children in 308 of 400 pairs (AUC 0.770). The clinical group difference was detectable. Individual balance performance within the unilateral group remains poorly determined. [Source study](https://doi.org/10.1371/journal.pcbi.1012209) · [Versioned data](https://doi.org/10.5281/zenodo.8220096)

## A measured functional reference

Willaert and colleagues tested standing balance on an instrumented platform that translated and rotated through four increasingly difficult levels. Each level called for eight perturbations. The protocol stopped escalation when a child took a protective step in more than three of the eight perturbations. For children with spastic cerebral palsy (CP), electrodes on the clinically more affected leg recorded muscle activity. The study separately recorded platform onsets and motion. We used the first-level EMG as the measurement candidate and the presence of a later, fourth-level platform onset as the functional endpoint. Attempting level four records progression under this protocol. The archive cannot establish success at level four or future falls. [Methods](https://pmc.ncbi.nlm.nih.gov/articles/PMC11206838/) · [Source processing code](https://github.com/WillaertJente/RotationalPerturbations/tree/a598258cd2acd6d512efdaea29396f7acef5fa74)

The 2024 study found that children with CP reduced calf-muscle activation less than typically developing children between two response intervals. A subsequent paper described the relation of antagonist co-activation to stepping by visual inspection and tested its association with other muscle and kinematic outcomes. We tested a related, individual-level question using a within-muscle change and a separately recorded event. This score differs from the follow-up paper's measure of overlap between two muscles. Crenshaw and colleagues studied stepping thresholds with an independent treadmill protocol. [Willaert et al., 2024](https://doi.org/10.1371/journal.pcbi.1012209) · [Willaert et al., 2025](https://doi.org/10.1152/jn.00568.2024) · [Crenshaw et al.](https://doi.org/10.1111/dmcn.14500)

## Comparing two children

The first-level workbook gives baseline-subtracted EMG in the original early interval (150–250 ms after platform onset) and late interval (250–400 ms). For each plantar flexor, with early value $E$ and late value $L$, we calculated $(L-E)/(|L|+|E|)$, assigning zero if both values were zero. We averaged the available values from lateral gastrocnemius, medial gastrocnemius and soleus, requiring at least two muscles. A larger score indicates a more persistent late response under this definition. Multiplying both readings by any positive constant leaves the score unchanged. This cancels the original muscle-specific scaling based on the maximum across the session. The source averages come from non-stepping trials at level one. [Source methods and Fig. 5](https://pmc.ncbi.nlm.nih.gov/articles/PMC11206838/) · [Analysis plan](plan.txt)

For each early stopper we compared their score with every child who reached level four. AUC gives credit for a higher score and half credit for a tie. The direction, muscles, time bins and formula were fixed before computing comparisons. The primary analysis fitted no threshold. Participant-level score ranks were compared to 12 decimal places to treat numerically equivalent values as ties.

| Comparison | Participants on each side | Pairs with higher score in the first group | AUC (95% interval) | Exact two-sided p |
| --- | --- | --- | --- | --- |
| Unilateral CP, stopped early vs reached level four | 3 vs 11 | 16/33 | 0.485 (0.000–0.909) | 1.000 |
| All CP, stopped early vs reached level four | 5 vs 15 | 50/75 | 0.667 (0.347–0.947) | 0.306 |
| CP vs typically developing, irrespective of progression | 20 vs 20 | 308/400 | 0.770 (0.615–0.903) | 0.0029 |

There were no ties on the primary continuous score. For unilateral CP, removing one child at a time gave AUCs from 0.318 to 0.727. Counting only the fraction of muscles whose late response equalled or exceeded the early response gave 0.515 (10 wins, 14 ties and 9 losses). Requiring all three muscles left 13 unilateral participants and yielded 0.467. The primary interval is consistent with weak discrimination and with large effects in either direction. The 33 comparisons share 14 children. For the intervals we resampled people within the two groups (20,000 draws, seed 20772). The exact tests permute group labels at their observed totals, with ties retained. [All nine comparisons](result.json)

## Checking exposure against the recordings

Each of 40 public participant ZIPs contains an onset workbook listing eight possible perturbations per level. A positive numeric onset of any trial counted as exposure. For every participant and level, this agreed with the presence of a raw C3D recording. The six released center-of-mass and ankle kinematic summaries also agreed on level-four availability for all 40 people. Individual recorded levels contained four, seven or eight positive onset entries. Per-trial protective-step labels are unavailable in these records. [Source files](https://doi.org/10.5281/zenodo.8220096)

| Recording source | CP levels 1, 2, 3, 4 | Typically developing levels 1, 2, 3, 4 |
| --- | --- | --- |
| Platform onsets confirmed by raw C3D file presence | 20, 16, 16, 15 | 20, 20, 20, 20 |
| Numeric values in the kinematic summary workbooks | 20, 15, 15, 15 | 20, 19, 20, 20 |

At level three, one more child with CP had a recorded perturbation than the participation description in the paper implies. The summary workbooks contain no numeric estimate for that child's level-three response. Two other level-two recordings also lack numeric summary values. These discrepancies leave the fourth-level endpoint identical under both sources. At intermediate levels, a missing summary alone cannot identify who was exposed. [Published participation counts](https://pmc.ncbi.nlm.nih.gov/articles/PMC11206838/) · [Aggregate source check](result.json)

The supplement reports 14 hemiplegic and six diplegic children. The public codes directly match all 14 hemiplegic and five diplegic children to the sensor archive. One archived child with CP enters only the all-CP comparison because their code did not match the clinical table. All 40 archived participants had at least two usable calf-muscle channels at level one. The clinical sample comprised ambulatory children at GMFCS levels I and II. Age, strength, spasticity, fear of falling and individual strategies may affect the response. This is a within-cohort test of a gross-motor measurement for HLTH-20772. Lesion origin, tract organization, treatment effects, recovery across visits and community falls require additional information. [Clinical Table A](https://journals.plos.org/ploscompbiol/article/file?type=supplementary&id=10.1371/journal.pcbi.1012209.s001)

## Reproduce

Run from this directory with Python 3.12.14. The data are credited to Jente Willaert and the study team. The versioned Zenodo record and the article supplement use CC BY 4.0. The downloader reads the three complete summary workbooks and the clinical supplement. For the participant ZIPs it fetches only the final 65,536 bytes of each. Those ranges contain the central directories and the complete onset workbooks. Together the ranges total 2.50 MiB. The lock records the published full-archive MD5s, range SHA-256s and extracted workbook SHA-256s. [Source lock](source-lock.json) · [Reproducibility manifest](repro.json)

```sh
python -m pip install -r requirements.txt
python analysis.py
python verify.py
```

The second program independently reads underlying Office XML, joins the clinical table, counts actual onset entries and derives the statistics with a separate rank calculation. Two fresh source reads produced byte-identical aggregate output. [Analysis](analysis.py) · [Independent check](verify.py)

## Prior art

On 2 December 2026 the project listed HLTH-20772 as open with a substantive statement. The prior-art tools returned zero strong hits. The offline index held zero entries. Four online services were unavailable. Upstream all-state searches for Willaert, the Zenodo record, the article number, reactive balance and plantar flexor returned no PR. Card-specific matches concerned the card introduction, a synthetic-model audit, a copy of that audit and the existing wrist-to-hand-assessment PR. The site's verified results, Graveyard, milestones and empirical track had no match for this study or method. The advisory claim identified the existing RickyDash wrist PR. The search establishes a distinct measurement check within the sources examined. [Existing wrist PR](https://github.com/Okidoki9903/unsolved-science/pull/3956) · [Closed card audit](https://github.com/Okidoki9903/unsolved-science/pull/2482) · [Open card](https://unsolvedscience.org/problems/#HLTH-20772)
