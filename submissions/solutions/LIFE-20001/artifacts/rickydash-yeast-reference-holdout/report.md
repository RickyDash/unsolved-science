# How much of a yeast localization reference survives holding out the source paper?

A comparison with Gene Ontology can reuse the very microscopy experiment it is meant to validate. We held out each of two published yeast screens from its own species' archived annotation database. In the May 2026 release, another paper supplied exact direct-assay support for 37.2% of the selected budding-yeast gene-product/term pairs and 8.7% of the fission-yeast pairs. Filtering to experimental evidence alone leaves the source overlap in place. [Budding yeast study](https://doi.org/10.1038/nature02026) · [Fission yeast study](https://doi.org/10.1038/nbt1222) · [Prespecified holdout](https://github.com/RickyDash/unsolved-science/commit/1db538ee07fd966d7c6797d94ab99988dc1f2dba)

| GO release | Screen and reference | Focal pairs | Other paper, exact term | Other paper, identical context and term | Other paper, exact or more specific term |
|---|---|---:|---:|---:|---:|
| 2024-01-17 | Budding yeast, SGD | 1,946 | 684 (35.1%) | 676 | 961 (49.4%) |
| 2024-01-17 | Fission yeast, PomBase | 6,550 | 527 (8.0%) | 421 | 1,027 (15.7%) |
| 2026-05-19 | Budding yeast, SGD | 1,932 | 718 (37.2%) | 708 | 989 (51.2%) |
| 2026-05-19 | Fission yeast, PomBase | 6,279 | 548 (8.7%) | 432 | 1,062 (16.9%) |

For example, the May 2026 budding-yeast mitochondrial term had another exact direct-assay citation for 140/182 products. The fission-yeast cytosol term had one for 29/2,043. A product can appear under several terms. The study-level figures combine pairs, so some compartments contribute many more than others. [All terms and denominators](terms.tsv)

## Design and interpretation

For each publication, start with positive Cellular Component GAF rows coded IDA (direct assay) or HDA (high-throughput direct assay) that explicitly cite its PMID. Count each database/product/subject-taxon/GO-term pair once. Remove every row citing the focal paper. A remaining positive IDA/HDA row can corroborate a pair only if it explicitly cites another PubMed reference. A stricter count also matches the GAF relation, annotation extension and product form exactly. A more permissive count accepts a different direct-assay term for that product when a path of `is_a` or `part_of` relations in that release's Cellular Component ontology leads from it to the target. This last test checks compartment compatibility and disregards other context. The term and one other PMID for each successful match are emitted on rerun. [GAF field specification](https://geneontology.org/docs/go-annotation-file-gaf-format-2.2/) · [GO relations](https://geneontology.org/docs/ontology-relations/)

The May 2026 focal files also contain 110 SGD and 331 PomBase positive Cellular Component rows outside the prespecified IDA/HDA evidence set, all coded EXP. Database releases can change annotations, evidence coding and ontology terms. Each release has its own denominator. The two organisms represent separate experiments and the two snapshots reuse much of the same underlying curation. These are exhaustive counts within each release, so the table reports no sampling intervals across annotation rows. [Counts by release](summary.tsv) · [2024 GO release](https://release.geneontology.org/2024-01-17/) · [2026 GO release](https://release.geneontology.org/2026-05-19/)

## Proposed benchmark check

For an enrichment or gene-set benchmark that treats a curated localization label as external support for a study-derived gene list, carry the source reference through the validation join. Report agreement before and after excluding the source publication, the evidence codes admitted, and whether descendants or context-mismatched annotations count. Publish the testable subset and the circular matches. Earlier catalog work already addressed the choice of background, electronic annotations and dependencies between GO terms. The present measurement addresses overlap between a reference and the source observation. The concentration of functional annotations in a few high-throughput publications is well established. [Catalog source](https://doi.org/10.1093/bioinformatics/bti565) · [Prior catalog audit](https://github.com/Okidoki9903/unsolved-science/pull/452) · [Analysis of high-throughput annotation bias](https://doi.org/10.1371/journal.pcbi.1003063)

The denominator is the subset of labels curated from each focal paper. It cannot establish the coverage or accuracy of the original imaging study, or the false-positive rate of an enrichment test. A missing second citation leaves the annotation unresolved under the selected criterion. A second PMID can reuse a strain collection, images or earlier results. It also can name a different experimental context. The results do not establish independent laboratory confirmation or a difference in accuracy between the two databases.

## Reproduction

Use Python 3.12 and `curl` from this directory. The six source files are archived by the Gene Ontology Consortium and include annotations from SGD and PomBase. URLs, releases, licensing and SHA-256 digests are in `repro.json`. The full bundle downloads about 74 MB. [GO data and attribution](https://geneontology.org/docs/go-citation-policy/) · [GO knowledgebase](https://doi.org/10.1093/genetics/iyad031)

```sh
python -m pip install -r requirements.txt
python audit.py --data-dir cache --out run
python verify.py cache run
```

The main calculation follows ontology edges from specific to general terms. The verification program reads the GAF files again, follows the reversed ontology graph with SciPy, and checks every success and every absence, including the PMID and term supplied for each success. Two full runs produced byte-identical summaries, per-term counts and all 16,707 product/term/release records. The regenerated `run/pairs.tsv` has SHA-256 `f25d27f9d6f005c974dfa4408afca6bcffee72d6700a2e8bec4c45913e419c80`.
