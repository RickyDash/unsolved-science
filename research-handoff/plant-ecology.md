# Quantitative plant ecology handoff

## Branches ready for the authorized Mac submission path

| Card | Fork branch and commit | Local checks | Upstream |
| --- | --- | --- | --- |
| BIO-10032 | [Ontario ring vegetation](https://github.com/RickyDash/unsolved-science/tree/research/bio-10032-ontario-canopy), [39a8e70](https://github.com/RickyDash/unsolved-science/commit/39a8e70d6d72107af6c6bf7f87b5ec40d079ae44) | Project submission and repro manifest passed. A second download reproduced contrasts.csv byte for byte. Independent polygon rasterization reproduced all 168 medians and pixel counts. | GitHub denied the Cloud integration's createPullRequest operation. [Open the upstream comparison on the Mac](https://github.com/Okidoki9903/unsolved-science/compare/main...RickyDash:unsolved-science:research/bio-10032-ontario-canopy?expand=1). |
| BIO-10075 | [Norwegian grassland field holdout](https://github.com/RickyDash/unsolved-science/tree/research/bio-10075-threed-fertile-taxa), [cd54ef5](https://github.com/RickyDash/unsolved-science/commit/cd54ef5371e957a9a3c484937a1bebd5d3ef878b) | Submission and manifest passed. All three result files reproduced byte for byte. An independent regression reproduced all fourteen held-out estimates and both post-only errors. | [Open the upstream comparison on the Mac](https://github.com/Okidoki9903/unsolved-science/compare/main...RickyDash:unsolved-science:research/bio-10075-threed-fertile-taxa?expand=1). |

Each branch is based on upstream main. The comparison links target Okidoki9903/unsolved-science, with the head on RickyDash/unsolved-science. Submit as a draft for domain review. The archived observations and the prospective test appear separately in each contribution.

## BIO-10032

The GSC inventory maps a regional population and reports prior vegetation work on seven Quebec rings. The two-site Ontario follow-up uses later airborne lidar at locations fixed from separate historical field records. The mean rim minus the two flank medians was +0.299 m at Bean and −0.420 m at Thorn North. A strict local minimum occurred at one of eight nominal crossings and zero of eight under an independent interpolation of station positions. The test concerns canopy geometry. Ring formation remains open. [GSC inventory](https://doi.org/10.4095/210206) · [Merged audit #369](https://github.com/Okidoki9903/unsolved-science/pull/369) · [Field archive](https://ruor.uottawa.ca/handle/10393/23205)

The native persistent goal reported active. The project prior-art commands available at base 54eb6fad take a question JSON file as a positional argument. Both offline and online modes ran before analysis. The optional offline index was empty and some online APIs returned 403, 404 or 429. Exact-question primary-source searches and upstream issue, PR, claim, verified-result, and Graveyard checks supplemented the tool reports.

## BIO-10075

In ThreeD v003, the response was the change in the count of visibly fertile vascular taxa per 25 cm square turf. The seven positive-nitrogen, transplanted, intensively clipped targets at each origin were withheld. Transferring the unfertilized interaction gave errors of 3.43 and 7.57 taxa per turf, versus 2.71 and 3.71 when predicting no change. A final-census-only analysis gave 1.24 and 5.81. Reproductive structures were counted at one visit per year. These data do not identify viable seed production. [Field descriptor](https://doi.org/10.1038/s41597-025-06503-6) · [Archived field data](https://doi.org/10.5281/zenodo.17301125) · [Merged audit #3084](https://github.com/Okidoki9903/unsolved-science/pull/3084)

## Search in progress

BIO-10078 has an open, substantive population-density statement. The next screen concerns density-dependent recruitment or mortality in repeated forest inventories. Prior fork work on this card concerned Soay sheep.
