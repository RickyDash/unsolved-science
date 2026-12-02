# When does a beta-cell detection test flag artificial donor groups?

A cell-level Fisher test reported a difference in MAFA detection for 60.0% and 50.0% of balanced donor relabellings in two archived islet studies, at a nominal 5% threshold. Calibrating the same pooled detection difference by reassigning donors gave 2.9% and 4.8%. MAFA was designated as primary in the public protocol before scoring. Both datasets contributed all their originally annotated beta cells. [Protocol commit](https://github.com/RickyDash/unsolved-science/commit/035e4aceefc27c00d82a76a93d3089c3073de0df)

| Study | Donors | Beta cells | MAFA positive | Pooled-cell Fisher | Donor permutation, pooled difference | Donor permutation, equal-donor difference |
|---|---:|---:|---:|---:|---:|---:|
| GSE86469 | 8 | 264 | 194 | 42/70 | 2/70 | 2/70 |
| E-MTAB-5061 | 10 | 270 | 234 | 126/252 | 12/252 | 10/252 |

The denominators count every labelled assignment of half the donors to group A. A group and its complement are both included. Every donor contributes exactly the same cells under every assignment. The outcomes and the unequal cell yields already exist in the data. Only the artificial group labels change. The fractions are exact for a uniformly sampled assignment from this finite set, so binomial intervals that treat the assignments as independent experiments would be inappropriate.

## What accounts for the discrepancy?

The cell test forms a 2 × 2 table of detection by group. Its reference distribution treats cells as exchangeable at fixed margins. The actual intervention in this check assigns labels to entire donors. The middle result uses the same observed pooled difference and conditions on the assignment design. At fixed margins the probability-ordered Fisher tail and an absolute-difference tail can also order asymmetric tables differently. A post-protocol sensitivity check used the absolute pooled difference for both reference distributions. Permuting cells then rejected 42/70 and 128/252 MAFA assignments, compared with 2/70 and 12/252 when permuting donors. This holds the statistic and tail ordering fixed. The rightmost result gives each donor equal weight within its group. Individual MAFA-positive fractions ranged from 3/10 to 66/71 in GSE86469 and from 5/12 to 34/34 in E-MTAB-5061. [Donor counts](donors.tsv)

Among non-diabetic donors alone, Fisher flagged 8/10 and 8/20 assignments, respectively. Both donor tests flagged zero. The smallest attainable two-sided donor P value is at least 1/10 with five donors and at least 2/20 with six equally split donors, so this subset cannot detect a difference at 5% with either randomization test.

The additional genes show the limits of generalization. INS was detected in every included beta cell and produced zero rejections for all three tests in both studies. The pooled-cell results for UCN3 were 0/70 and 58/252. These are gene-wise calibration results. The five secondary outcomes were fixed in advance and are reported descriptively. [All 24 results](summary.tsv)

## Proposed verification for LIFE-20040

For Challenge II benchmarks that evaluate between-donor changes in detection, require a negative control that reassigns the condition at the documented experimental unit, preserves each donor's cells and retains each archive separately. Publish the label space, the statistic, the weighting, ties and the number of rejections at the stated cutoff. Compare a submitted method with a donor-level reference and report the discrete resolution. This exercise supplies such a reference for two human islet archives. The donor reference's finite-sample size bound follows from its construction. The new measurements are the calibration of the cell test on these specific archives and the matched-statistic comparison. [Challenge II](https://doi.org/10.1186/s13059-020-1926-6)

Pseudoreplication in single-cell differential expression and sample-aware differential detection are established problems. Prior work examined technical variation in beta-cell measurements, including MAFA, and the original GSE86469 publication compared findings across islet studies. This audit measures exact null rejection frequencies in the deposited data. The earlier catalog PR for LIFE-20040 investigated synthetic integration and over-smoothing. [Pseudoreplication study](https://doi.org/10.1038/s41467-021-21038-1) · [Differential detection workflows](https://pmc.ncbi.nlm.nih.gov/articles/PMC12502395/) · [Islet transcriptome reanalysis](https://doi.org/10.2337/dbi18-0019) · [Prior catalog PR](https://github.com/Okidoki9903/unsolved-science/pull/2438)

## Provenance and limitations

GSE86469 supplies the RSEM expected-count matrix and the GEO series matrix with sample title, donor and original cell type. E-MTAB-5061 supplies the SDRF and the integer count block after the RPKM columns in the processed archive. All 638 and 3,514 matrix cell identifiers, respectively, joined uniquely. Filtering on the authors' beta label retained 264 and 270 cells. For GSE86469 the script uses fixed HGNC-to-Ensembl gene mappings. Reproduction downloads the four public files and checks each SHA-256. Only aggregate donor counts, join counts and results are included here. The `D` labels are local to each archive. [GEO record](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE86469) · [GEO publication](https://doi.org/10.1101/gr.212720.116) · [ArrayExpress record](https://www.ebi.ac.uk/biostudies/arrayexpress/studies/E-MTAB-5061) · [ArrayExpress publication](https://doi.org/10.1016/j.cmet.2016.08.020) · [HGNC](https://www.genenames.org/) · [NCBI policies](https://www.ncbi.nlm.nih.gov/home/about/policies/) · [EMBL-EBI terms](https://www.ebi.ac.uk/about/terms-of-use/)

The positive-count endpoint depends on measurement depth and quantification. Unobserved RNA cannot distinguish low abundance from technical loss. The artificial labels identify no disease effect. These two deposited study cohorts establish repetition across study collections. Public donor identifiers do not establish person-level disjointness between independent deposits. The audit evaluates the three prespecified tests and one additional reference distribution on six genes in one annotated cell type. It makes no performance claim about other estimators, other tissues, or the authors' original disease analyses.

## Reproduction

From this directory, use Python 3.12 and `curl`. The archive download is approximately 174 MB. The first command installs the dependencies for the independent numerical check. The main analysis uses Python's standard library.

```sh
python -m pip install -r requirements.txt
python audit.py --data-dir cache --out run
python verify.py run
```

`run/assignments.tsv` records every group and the three prespecified P values and the additional cell-permutation P value as exact fractions. The other three TSVs must match the checked-in outputs byte for byte. The verifier also rebuilds each pooled Fisher P value with SciPy and both donor reference distributions by independent matrix operations. The post-protocol reference uses SciPy hypergeometric probabilities as a separate check. All 8,448 numerical comparisons agreed. A separate input extraction using pandas matched the donor totals and all six detection counts for each donor. Two complete reruns produced identical files, including all 2,112 assignment rows. The site manifest checker validates the package and its hashes. Scientific acceptance remains with the reviewers.
