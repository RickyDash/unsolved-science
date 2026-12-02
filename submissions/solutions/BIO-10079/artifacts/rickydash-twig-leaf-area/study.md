# Can twig size predict individual leaf area from one local reference?

A slope measured in 28 tropical fig species reduced the error of predicting one taxon's typical leaf area from another's by 33.9% across three Australian habitats and 32.8% at a New Zealand campus collection. The comparison baseline copied the reference taxon's leaf area. Simple proportionality to twig cross-section gave slightly lower mean absolute log error than the fig slope in both regions. Even with the fig slope, about one comparison in five missed the observed leaf-area ratio by a factor of ten or more. [Panel scores](results/scores.json)

## What was held out

Fan and colleagues measured 250 outer-crown branches from 28 *Ficus* species in a tropical common garden in Yunnan. Their standard major axis slope for individual lamina area against stem cross-section was 0.939 (95% interval 0.800–1.101). They selected current-year shoots after expansion and divided total lamina area by leaf count. Given measured reference leaf area L₁ and two twig cross-sections A₁ and A₂, our forecast for the other taxon is L₁ × (A₂/A₁)^0.939. The local reference supplies the level of the forecast, so the fig study's intercept and the choice of area units cancel in the ratio. The same inputs yield exponents 0 for copying the reference and 1 for proportionality. The fig slope originally described a relationship with error on both axes. It was never optimized for this prediction score. [Fan et al., Table 2 and Figure 1A](https://doi.org/10.3389/fpls.2017.01619) · [Design recorded before scoring](design.md)

Westoby and Wright measured 33 woody taxa at Ku-ring-gai Chase and 11 woodland and 14 mallee taxa at Round Hill. *Philotheca difformis* occurs in both Round Hill habitats, leaving 57 distinct named taxa across 58 records. At Sydney, the investigators sampled three twigs on each of three plants. They measured diameter in the internode just above the most distal branching point and selected an intact mature leaf close to median size on that twig. In the two inland habitats, leaf and twig measurements came from different sampling dates between 1997 and 1999. Their published common slope was 1.80 (95% interval 1.55–2.10). We used that estimate only on the independent Waikato records. [Australian study](https://doi.org/10.1007/s00442-003-1231-6) · [Published Figure 2c](https://link.springer.com/article/10.1007/s00442-003-1231-6/figures/2) · [Versioned Australian archive](https://github.com/traitecoevo/austraits.build/tree/d908635da2ac6b7013c0e4f5b0fc1b608ff33b3e/data/Westoby_2003) · [AusTraits data descriptor](https://doi.org/10.1038/s41597-021-01006-6)

Maurin and Lusk sampled 24 taxa in four genera at the University of Waikato in 2019–2020, including two named subspecies of *Pittosporum pimeleoides*. Most plants grew in a semi-shaded shadehouse, with additional plants in similar campus conditions. One to three individuals represented each taxon. We halved the internode leaf-area value for the eight opposite-leaved *Coprosma* taxa and retained the sum of leaflets for each compound *Sophora* leaf. The authors excluded leaves on short shoots. Their original analyses averaged logged observations. Our calculation uses their printed arithmetic summaries and the circular cross-section at mean internode diameter. [Waikato study and Table 1](https://doi.org/10.26021/930)

## Errors across field panels

Each taxon serves as a reference for every other taxon at its site. The absolute base-10 log error is identical in the two directions, so each unordered pair enters once. Errors are weighted equally across pairs within each panel and equally across the three Australian habitats. The Waikato panel has its own score. The 950 pairs share taxa and sites. The counts describe the comparisons available, with no assumption of 950 independent observations.

| Evaluation panel | Taxon pairs | Copy reference | Fig 0.939 | Proportional 1.0 | Australian 1.80 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Sydney | 528 | 1.074 | 0.630 | 0.611 | — |
| Round Hill woodland | 55 | 0.829 | 0.589 | 0.578 | — |
| Round Hill mallee | 91 | 0.925 | 0.650 | 0.640 | — |
| Australia, equal habitat weight | 674 | 0.943 | 0.623 | 0.610 | — |
| Waikato, all taxa | 276 | 0.975 | 0.655 | 0.640 | 0.567 |
| Waikato, within 11 divaricate taxa | 55 | 0.217 | 0.367 | 0.383 | 0.607 |
| Waikato, within 13 other taxa | 78 | 0.606 | 0.424 | 0.424 | 0.508 |
| Waikato, across growth habits | 143 | 1.468 | 0.892 | 0.856 | 0.583 |

The entries are mean absolute log₁₀ errors. For the fig forecast, 0.623 and 0.655 correspond to geometric mean fold errors of 4.20 and 4.52. In Australia, 28.5% of predictions fell within a factor of two and 20.2% missed by at least tenfold. Waikato gave 26.4% and 22.5%. In Waikato's known divaricate group, the fig correction increased mean absolute log error by 68.8%. Maurin and Lusk had already reported little evidence of a relationship within this architectural group. The external forecast score quantifies the cost of applying the correction there. The papers establishing the underlying correlations and the growth-habit difference are prior art. [Pair-level errors](results/pair-errors.csv) · [Prior-art checks](prior-art.json)

## Sensitivity and interpretation

Removing a whole genus at a time gave reductions versus copying the reference of 32.0–36.4% across Australia and 21.4–39.1% at Waikato. Restricting both stems to 5–75 mm², a conservative interior of the displayed fig range, left 36 Sydney pairs, zero pairs in either inland habitat, and 15 Waikato pairs. The reductions in those surviving panels were 16.8% and 8.4%. Using the square of mean diameter plus the reported diameter variance for Waikato changed fig error from 0.655 to 0.653. The individual diameter values needed for exact average cross-sections are unavailable. [Coverage and sensitivity results](results/scores.json)

Pooled trait differences between growth habits contribute to the Waikato score. Site and ancestry, shoot age, branch order, seasonal sampling and the definition of a typical leaf differ across these studies. Two Australian habitats share one reserve. These summaries do not measure the largest possible leaf on an individual, turgor, mechanical failure or a hydraulic limit. The results quantify prediction error for typical leaf area given measured reference plants. They give no causal estimate of the processes limiting leaf size.

## Independent reproduction

The second implementation used the original Australian author file and text objects from the corrected Waikato PDF. It subtracted taxon residuals in natural logarithms, checked all 3,126 model errors and reproduced regional scores. All 58 Australian cross-sections also matched the publisher's Table 2. The archived leaf means differed from their more precise printed values by at most 0.5 mm². Replacing them with the printed values gave a 33.89% Australian error reduction. A fresh download reproduced the input, both scoring outputs and the independent audit byte for byte. [Independent audit](results/independent.json) · [Australian Table 2](https://link.springer.com/article/10.1007/s00442-003-1231-6/tables/2) · [Source versions, checksums and attribution](sources.json)

Run these commands from this directory. The historical scoring uses the Python standard library. The two table extractors use Poppler 25.03.0 and the Python packages pinned in the requirements file. Six source files are byte-pinned. The two Springer webpages use checksums of the extracted table columns and caption coefficients because the surrounding HTML may change. [Requirements](requirements.txt) · [Manifest](repro.json)

```sh
python analyze.py input/taxa.csv /tmp/twig-leaf-score
python -m unittest -v test_prospective
python fetch.py /tmp/twig-leaf-sources
python extract.py /tmp/twig-leaf-sources /tmp/twig-leaf-input.csv
cmp input/taxa.csv /tmp/twig-leaf-input.csv
cmp results/scores.json /tmp/twig-leaf-score/scores.json
cmp results/pair-errors.csv /tmp/twig-leaf-score/pair-errors.csv
python verify.py /tmp/twig-leaf-sources /tmp/twig-leaf-input.csv /tmp/twig-leaf-score /tmp/twig-leaf-audit.json
cmp results/independent.json /tmp/twig-leaf-audit.json
```

## Prospective prediction

In at least four new, geographically separate natural-vegetation sites, we predict a reduction of at least 20% in mean absolute log error against copying one local reference, with fig error at most 0.05 log₁₀ units above proportionality. Register at least ten woody taxa per site, three or more individually identified mature plants per taxon and exactly three outer-crown twigs per plant. Before opening leaf measurements, freeze the site list, taxon selection, plant and twig IDs, and treatment of phyllodes. Measure the internode above the most distal branch point and one intact fully expanded leaf near median size on each twig, including all leaflets for compound leaves. Average areas within plant and then equally across plants within taxon. Either missed threshold falsifies the joint prediction on a complete registered panel. Missing registered twigs, inadequate coverage and zero reference error leave it inconclusive. Site independence, plant identity and compliance with the field protocol require a field audit.

Supply a register CSV with columns `site,taxon,plant,twig`. The measurements CSV uses the same keys plus `twig_mm2,leaf_mm2`. Run `python prospective.py register.csv measurements.csv` after follow-up. The archived observations are geographically distinct from this as-yet unmeasured field panel. [Prospective scorer](prospective.py) · [Scorer checks](test_prospective.py)
