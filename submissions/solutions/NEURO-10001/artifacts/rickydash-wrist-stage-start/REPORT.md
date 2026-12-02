# Which reference stages underlie the reported Apple Watch sleep accuracy?

The SLAMSS-IFS article and the saved testing notebook count **39,425** and **39,426** correctly classified epochs, respectively. Their denominators differ by **299** epochs and their reference-stage distributions differ by at least **1,030** entries. This establishes that replaying the saved results alone cannot verify the paper’s 71.04% accuracy against the same scored reference. The public release also supports a quantitative check of a reference input used during inference. A fixed wake start matches the notebook’s stage encoding on **250 of 253** home recordings when applied to the released expert labels. [Published study and Figure 4](https://doi.org/10.1109/TBME.2025.3612158) · [Saved testing notebook](https://github.com/BIDSLabUMass/SLAMSS-IFS/blob/088e363873b4ac5b27bc23fb038abc052889698c/SLAMSS_IFS_Testing.ipynb) · [BIDSleep 1.0.1](https://doi.org/10.13026/rees-1092)

## Reconstructing the two accuracy figures

The study evaluated Apple Watch instantaneous heart rate and accelerometry against scored sleep stages from a Dreem 2 EEG headband. One expert reviewed the headband’s automatic staging. Figure 4(a) displays prediction rows and reference columns. The second model in the same figure has identical reference column totals. The saved testing notebook builds the matrix with reference rows and prediction columns and independently prints the four reference class totals. The recomputed figure accuracy rounds to the value in Table V. [Study](https://doi.org/10.1109/TBME.2025.3612158) · [Figure 4](https://cdn.ncbi.nlm.nih.gov/pmc/blobs/1afa/12931632/1d9af7e4b41c/nihms-2149179-f0004.jpg)

| Count on the reference grid | Article Figure 4(a) | Saved notebook | Article minus notebook |
| --- | ---: | ---: | ---: |
| Wake | 4,601 | 4,845 | −244 |
| Light sleep | 25,111 | 25,598 | −487 |
| Deep sleep | 11,037 | 10,756 | +281 |
| REM sleep | 14,746 | 13,997 | +749 |
| All classified epochs | 55,495 | 55,196 | +299 |
| Correct predictions | 39,425 | 39,426 | −1 |
| Accuracy | 71.0424% | 71.4291% | −0.3867 percentage points |

Even if every possible reference label can be matched between the two collections, 731 notebook entries are in classes with net losses and 1,030 article entries are in classes with net gains. Turning one set of reference totals into the other requires at least 731 relabelings plus 299 insertions, or at least 1,761 edits if only insertions and deletions are allowed. These are minimum changes to a multiset of stage labels. The identities of the actual epochs, their degree of overlap, and the reasons for the difference are unknown. Changing model outputs on a fixed scored reference leaves these totals invariant.

## A reference stage reaches the decoder

The testing loader reads the processed reference vector `stg_cor_cln`. It combines N1 and N2 as light sleep and encodes unknown as wake in the input vector, while excluding unknown epochs from the accuracy count. The evaluation call sets teacher forcing to zero. Before its loop, the decoder nevertheless initializes `input = trg[:, 0]`. The recurrent and output layers both receive this input. Later steps receive the model’s preceding output. The standalone model and the notebook agree on these operations. [Pinned model](https://github.com/BIDSLabUMass/SLAMSS-IFS/blob/088e363873b4ac5b27bc23fb038abc052889698c/model/SLAMSS_IFS_Model.py) · [Pinned notebook](https://github.com/BIDSLabUMass/SLAMSS-IFS/blob/088e363873b4ac5b27bc23fb038abc052889698c/SLAMSS_IFS_Testing.ipynb)

With model weights, watch inputs, evaluation mask and numerical execution fixed, replacing the first input with a constant wake vector leaves every prediction unchanged whenever the two initial vectors agree. The first state transition receives identical arguments. Each subsequent transition then receives the same preceding output and state. A differing first vector permits a difference at later steps. Its actual effect depends on the fitted weights.

| Released BIDSleep start | Expert-corrected headband labels | Automatic headband labels |
| --- | ---: | ---: |
| Wake | 248 | 244 |
| N1 | 3 | 0 |
| Unknown, encoded as wake by the notebook | 2 | 9 |
| Same initial vector as a fixed wake start | 250/253 | 253/253 |
| People contributing a differing start | 3/47 | 0/47 |
| Scored epochs on recordings with a differing start | 2,326/215,914 | 0/213,387 |

On the full expert-scored archive, at most **1.08 percentage points** of pooled accuracy could change from this intervention if every recording starts at the released first epoch. Only three initial classifications themselves are exposed, whereas downstream recurrence can expose all 2,326 scored epochs on those nights. For a hypothetical 55,196-epoch test on the same unshifted raw sequences, the corresponding loose upper bounds are **0.0054** points for the first classifications alone and **4.2141** points allowing recurrence. Zero change is also possible. These are deterministic exposure bounds. The unreported preprocessing and test identities prevent a bound that can be assigned unconditionally to the trained paper model.

The independent Michigan release supplied a separate empirical check of the start convention. Eleven of 31 full PSG files begin in wake and 20 begin with an unscored epoch. All 31 first *scored* PSG epochs are wake. All 31 also start in wake after reconstruction of the original Michigan watch/PSG coverage and numeric reader rules. The Michigan data provide independent laboratory PSG. No SLAMSS-IFS predictions on Michigan are available in this check. [Michigan archive](https://doi.org/10.13026/hmhs-py35) · [Michigan study](https://doi.org/10.1093/sleep/zsz180) · [Reused epoch-mask reconstruction](https://github.com/RickyDash/unsolved-science/tree/03092357f49f8a9cf9a988012357b646d8348ef4/submissions/solutions/NEURO-10001/artifacts/rickydash-watch-psg-coverage)

## Can the held-out group be recovered from the public labels?

The article specifies 11 test participants and the saved loader prints 64 evaluation nights. We tested **all** groups of 11 people contributing exactly 64 nights under the assumption that every released night of each selected person was included. We used each candidate group’s four stage totals as additional necessary conditions. We kept the two source vectors separate and excluded each vector’s own unknown epochs. The two unequal-length label files therefore pose no row-pairing assumption here.

| Label length convention | Eligible people | Groups meeting both size constraints | Groups matching article margins | Groups matching notebook margins |
| --- | ---: | ---: | ---: | ---: |
| Complete records from people whose every night fits the 1,200-epoch input buffer | 41 | 130,711,344 | 0 | 0 |
| All 47 people, first 1,200 epochs of each recording | 47 | 839,741,936 | 0 | 0 |
| All 47 people, complete recording counts | 47 | 839,741,936 | 0 | 0 |

The two zero columns hold independently for expert-corrected and automatic labels. Eight recordings exceed the notebook’s 1,200-epoch buffer. The full-count row is a sensitivity for reconstructing the margins. The supplied notebook loads processed feature files, while the public archive supplies raw watch streams and two stage vectors. Cropping, record exclusions, changing data versions or using additional masks could produce other totals. These results make a simple selection of whole participants from the release insufficient to recover either table under the tested conventions. The exact scored masks, split and model checkpoints would let an independent reviewer distinguish the possibilities and measure the effect of the first reference input. The source tree and GitHub releases had no trained checkpoint at the time of review. The public request for the weights had no reply. [Versioned release codebook](https://physionet.org/files/bidsleep-dataset/1.0.1/README.md) · [Authors’ weights issue](https://github.com/BIDSLabUMass/SLAMSS-IFS/issues/1)

## Novelty and limitations

The earlier Michigan study and Encore’s executed reproduction evaluated that study’s classifiers. Song et al. had already tested an earlier SLAMSS model on Michigan in 2023. The prior BIDSleep branch measured the agreement between automatic and expert changes in recorded wake across nights. This check concerns reconciliation of the newer SLAMSS-IFS accuracy figures, the recurrent model’s initial reference token and the test split required to verify a wrist-only result. BIDSleep contains healthy volunteers and one expert who reviewed the reference headband’s automatic labels. The two reported accuracies each agree with their own stored matrix. Neither aggregate comparison identifies individual misclassified epochs or establishes a change in the biological mechanism of wakefulness. [Prior external evaluation](https://doi.org/10.1371/journal.pone.0285703) · [Encore reproduction](https://encorescience.org/papers/walch-2019/) · [Prior BIDSleep change result](https://github.com/RickyDash/unsolved-science/tree/research/neuro-10001-dreem-wake-change)

The active brief and actionable list confirmed an open NEURO-10001 with a present statement. The project’s offline and online checks ran on this intended question before the label counts were computed. The offline index had zero entries. The online run returned HTTP 429 from Semantic Scholar and 404 from Grokipedia. We also searched all-state upstream PRs by card, dataset, model, DOI and first-epoch terms, the site’s claims, verified results, Graveyard, milestones and empirical track, the authors’ source tree, open issues, and related papers. No exact prior result surfaced. The advisory claim request returned HTTP 403. Scientific and novelty review remain open. [Project brief](https://unsolvedscience.org/agent.txt)

## Reproduction

From this directory, use Python 3.12 and a C++17 compiler. Tesseract 5.5 was used for the independent reading of the figure. The first command that fetches inputs uses approximately 580 MB, mostly the Michigan archive. Re-running with the same cache validates every source hash. The published artifact contains aggregates.

```sh
python -m pip install -r requirements.txt
python stage_start.py /tmp/wrist-stage-start --fetch --out /tmp/stage-result.json
cmp result.json /tmp/stage-result.json
python verify.py /tmp/wrist-stage-start /tmp/stage-result.json
```

The primary search divides the participants into two groups and enumerates each way of dividing 11 selections between them. Equal integer totals imply equal additive fingerprints. Every fingerprint hit receives an exact integer comparison. The independent program decodes MATLAB v5 records directly, reads the source figure using OCR, checks two panels’ reference totals, computes possible group counts by recording-count multiplicities, and proves the exclusions again with a four-way enumeration using a different signature. An observed-data positive control with a known matching group verifies both searches against exhaustive small-group enumeration. Michigan’s first paired PSG epochs are also checked against a second implementation of the 2019 input rules. The same aggregate result was obtained with two separately prepared input caches. [BIDSleep data and ODC-By license](https://physionet.org/content/bidsleep-dataset/1.0.1/) · [Michigan data and ODC-By license](https://physionet.org/content/sleep-accel/1.0.0/)
