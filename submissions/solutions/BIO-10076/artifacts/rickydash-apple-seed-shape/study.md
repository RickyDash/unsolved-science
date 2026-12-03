# Do apples with adjacent empty seed chambers grow less symmetrically?

Dutch Kanzi apples with exactly three seed-bearing chambers permit a comparison between two arrangements of the same number of occupied chambers. C has three consecutive occupied chambers and two neighboring empty ones. F has two empty chambers separated from one another. Among 104 fruit examined, eight C and ten F fruit could be classified from both their original photographs and CT scans. Mean height symmetry was 0.9257 in C and 0.9232 in F. The small mean difference changed sign when the measurement ring moved farther from the core. These apples give little basis for using either chamber arrangement to rank mature-fruit height symmetry.

## Archived comparison

The primary measure divides the shortest by the longest of 36 local vertical fruit thicknesses measured around a ring at half the fruit radius. A ratio closer to one means more even height. This scanner-axis measure follows the question asked by Sheffield's caliper height index. The original caliper touchpoints are unavailable for these apples. Group summaries are descriptive of the eligible fruit in this single harvest. [Frozen analysis design](retrospective-plan.md) · [Fruit measurements](input/shape.csv) · [All classifications and exclusions](input/roster.csv)

| Exterior measurement | C mean (8 fruit) | F mean (10 fruit) | F minus C | F higher in cross-class pairs |
| --- | ---: | ---: | ---: | ---: |
| Height at 0.50 radius (primary) | 0.9257 | 0.9232 | −0.0025 | 44/80 |
| Height at 0.40 radius | 0.9294 | 0.9238 | −0.0056 | 48/80 |
| Height at 0.60 radius | 0.8964 | 0.9081 | +0.0117 | 49/80 |
| Height at 0.50 radius, 2.0688 mm axial step | 0.9278 | 0.9237 | −0.0041 | 40/80 |
| Width, CT silhouette | 0.9492 | 0.9400 | −0.0092 | 32/80 |
| Width, cut photograph | 0.9442 | 0.9326 | −0.0116 | 33/80 |

The primary ratios ranged from 0.8617 to 0.9728 for C and from 0.8394 to 0.9708 for F. Medians were 0.9245 and 0.9391, respectively. The F fruit had the higher ratio in 44 of 80 comparisons (55%, no ties), even though its class mean was lower. Omitting one fruit at a time gave mean differences from −0.0116 to +0.0068. Each pairing uses one fruit from each class. Many pairs share the same apple. The omission range shows sensitivity to one fruit and does not supply uncertainty across orchards. Width favored C in both sets of images. The within-fruit absolute CT–photograph width-ratio difference averaged 0.0091 and reached 0.0505.

## Which published claims transfer?

Sheffield measured orchard-grown McIntosh fruit in Nova Scotia with calipers and scored the cyclic seed classes, including C and F. He proposed that compensation is limited where empty chambers are adjacent. This suggests higher symmetry for F. In an Italian Gala study, Carisio and colleagues classified fruitlets about 10 mm across as optimally pollinated when at least three occupied chambers were consecutive. Applying that proxy to mature-fruit symmetry would suggest a higher value for C. The Italian study assessed shape in a separate mature-fruit sample. These directional readings do not specify a universal effect size. [Sheffield, 2014](https://doi.org/10.26786/1920-7603(2014)11) · [Carisio et al.](https://doi.org/10.1016/j.scienta.2020.109629) · [Author’s protocol, section 2.2.5](https://tesidottorato.depositolegale.it/bitstream/20.500.14242/198971/1/Phd_Thesis_Final_LucaCarisio.pdf)

Nunes-Silva and colleagues already reported both patterns for 1,803 apples across four Brazilian orchards. Their Table 1 gives mean height ratios of 0.92 for F versus 0.90 for C in Gala and 0.88 versus 0.89 in Fuji. Within each cultivar the table’s multiple-comparison letters overlap for this contrast. The table gives no class-specific sample sizes, and the rounded width ratios coincide within each cultivar. The contribution here is a quantified transfer check in a separately archived Dutch Kanzi harvest, with both core images and exterior measurements available for the same individual fruit. [Brazilian primary table](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/1024612/1/nunessilvaxivenfrutep30jul2015botton0001.pdf) · [Brazilian cultivar study](https://doi.org/10.1007/s13744-020-00762-1) · [Prior-art search and other primary studies](prior-art.json)

## Sample and measurements

Schut and colleagues obtained 120 commercial Kanzi apples from FruitMasters in 2022. The fruit came from orchards around Geldermalsen, Netherlands, and had been harvested at physiological maturity in 2021. The data record specifies eight months of controlled-atmosphere storage. The registration paper gives eight to nine months. The registration release excluded eight fruit for lighting, two for decay and three for cutting damage. The first, middle and last registered fruit by number (9, 65 and 120) were used to develop the measurement protocol. All 104 remaining fruit entered the core screen. The fixed plans and roster fingerprint were made public before comparing class outcomes. [Original scans and photographs](https://doi.org/10.5281/zenodo.8167285) · [Image-registration data](https://doi.org/10.5281/zenodo.8275793) · [Registration methods](https://doi.org/10.1016/j.postharvbio.2024.112814) · [Design record](https://github.com/RickyDash/unsolved-science/commit/a641f4f753f11c93c22801e61034e45e210b1734) · [Frozen classifications](https://github.com/RickyDash/unsolved-science/commit/7e1e59ea1666467b595e9038d37835be7c2537c2)

One Codex reviewer scored cropped photographs and registered CT cores in separately shuffled orders, with rotations and without exterior outlines. The core sequence centered on the source annotation. A developed seed body or a discrete seed-coat boundary inside a recognizable chamber supported occupancy. Air spaces and dark slits alone were insufficient. The five circular positions, including a chamber that contained multiple seeds, defined the class. The two initial readings agreed on 12 exact-three fruit and 49 outside the target. The other 43 had an unresolved grade in at least one reading. The 32 initial agreements on two or fewer chambers also received a review of the available peripheral optical sections.

The 12 provisional exact-three fruit and the 43 unresolved pairs received a finer, separately coded reading of original CT cores every 1.0344 mm through the central 18–70% of the axial series. Original color images covered up to seven roughly 4 mm cuts around the annotated core for 40 fruit. Both original modalities had to agree on C or F for inclusion. A count outside three required agreeing low or high categories. Sixty-two fruit fell outside the target and 24 remained unresolved. The 18 included fruit have visible developed seed structures. Two fruit with three occupied chambers can have different numbers of seeds. The observations identify seed-bearing chambers. They provide no viability or pollen-delivery measurement. Independent readings by a second observer and direct counts at dissection would help quantify classification error. [Reading ledger](input/roster.csv)

Exterior geometry came from full axial CT series, independent of how the seed chambers were classified. The source isotropic spacing was 0.1293 mm. The analysis sampled every eighth axial plane, included the last plane, and used every fourth pixel in each image direction. A Gaussian filter with a two-native-pixel standard deviation preceded a threshold of 0.24 in source intensity units. The largest connected body with enclosed holes filled defined the silhouette. The centroid and area-equivalent radius of its largest section defined the measurement axis and ring. Signed boundary distances interpolated the upper and lower surfaces between planes. The primary measure used the 36 sector medians for the annulus from 0.48 to 0.52 of the equivalent radius. The inner and outer checks shifted the annulus by 0.10 of the radius, and the coarse check used every sixteenth plane. For the transverse check we divided the minimum by the maximum Feret diameter of the largest section. The photographic counterpart used the largest available author-segmented optical silhouette for each fruit. [Exterior calculation](exterior.py) · [Original source versions and checksums](sources.json)

The commercial source, long storage and sampling for a browning study limit transfer to fresh fruit. Orchard, tree, flower position and visitor records are unavailable. The sample cannot separate pollen delivery, genotype, storage and other growing conditions. The scanner axis may differ from the anatomical axis, the cut photographs can miss seeds, and unknown chambers can affect which fruit were classifiable. Tree- or orchard-level precision cannot be derived from these fruit. Both directions occur across these prespecified height comparisons and in the prior Brazilian cultivar means. Applying a consecutive-chamber proxy to the symmetry of a particular stored apple would require stronger evidence.

## A separate prospective field prediction

For fresh Kanzi fruit from at least four independently registered orchards, the prediction is that the equally weighted orchard-mean F-minus-C height ratio will reach +0.010. The threshold lies between zero and the earlier Brazilian Gala contrast. Each orchard needs at least ten fruit and five trees per configuration. Register orchards and trees before bloom, select fruit systematically, and freeze the complete fruit roster before opening the cores. Obtain an axis-aligned scan, then physically dissect every chamber and record total seeds. An eligible orchard-weighted difference below +0.010 falsifies the prediction. Missing registered measurements or insufficient coverage make the trial inconclusive. Testing that prediction requires fresh fruit with orchard and tree identities. [Field protocol](prospective-plan.md) · [Prediction as fixed before opening Dutch results](https://github.com/RickyDash/unsolved-science/commit/e500fa0f6b1bf3ca2f5790fdd7dfa59ee91cd089)

## Reproduce the measurements

From this artifact directory, the first two commands need only Python's standard library. Install the pinned requirements to reconstruct CT surfaces, replay source images and run the independent implementation.

```sh
python analyze.py input /tmp/kanzi-scores.json
python -m unittest test_prospective
python -m pip install -r requirements.txt
python verify.py --output /tmp/kanzi-independent.json
python source_replay.py 10 registered-cores /tmp/kanzi-10-registered
python source_replay.py 10 cores /tmp/kanzi-10-cores
python source_replay.py 10 shape /tmp/kanzi-10-exterior
python source_replay.py 16 photo-width /tmp/kanzi-16-photo
python verify_downloads.py /tmp/kanzi-source-replay /tmp/kanzi-source-replay.json
```

The repository stores the roster with LF line endings. The independent check reconstructs the CRLF serialization and verifies the publicly frozen SHA-256 fingerprint. The roster links each orchard-fruit archive number to its masked P, X, R and Q readings. C and F are the two target configurations, L is at most two occupied chambers, H is at least four and U is unresolved. Blank raw grades identify a review stage that was unnecessary for that fruit. The public replay reconstructs the initial optical and CT crops, original core-only views and exterior masks from the pinned source archives. The raw ZIPs were accessed by byte range. Each requested member passed checks on its name, size and CRC, with the source archives' registered digests recorded separately. A separate nearest-neighbor distance calculation and convex-hull implementation reproduced all 90 CT ratios from 1,362 exterior masks. SQL reproduced all six contrasts. Fresh raw downloads for apples 10 and 16, the lowest-numbered fruit in each class, matched all 148 checked exterior masks. The independently reconstructed widths from the author’s cut-photo masks agreed for all 18 eligible fruit. Original core images for apple 10 can also be recovered and compared against their published hashes. [Full numerical results](results/scores.json) · [Independent checks](results/independent.json) · [Source readback](results/source-replay.json) · [Reproducibility manifest](repro.json)

For the future study, pass the registry JSON and field CSV to the scorer. The registry has an `orchards` list and a `fruit` list of records with `orchard`, `tree` and `fruit` IDs. The field CSV has columns `orchard,tree,fruit,status,carpels,height_ratio`. Store the five chamber positions in circular order, e.g. `10101`. The scorer accepts the statuses `measured`, `anatomically_unscorable` and `missing_measurement`. Keep total seed counts in the field ledger for the specified supplementary description.

```sh
python prospective.py orchard-registry.json field-measurements.csv
```
