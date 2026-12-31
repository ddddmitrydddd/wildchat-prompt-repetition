# Repeated prompt families and recorded follow-up in WildChat

Companion materials for the three-page manuscript, 30 December 2026. [Paper](WildChat_Manuscript.pdf) · [Editable text](WildChat_Manuscript.md) · [Verification record](review.txt). The Markdown presents Figure 1 as numeric tables. The Markdown and PDF sources are separate snapshots. The Python source for the paper contains static text and fixed table entries. The bar chart reads the replication summary directly. Regenerating the PDF alone does not validate the analysis.

## Reproduce the numbers

Run from this folder with Python 3.12. The analysis used Python 3.12.16 on Linux. The commands below use a Unix shell.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests
python reproduce.py
python verify.py
```

The offline command regenerates both main summaries in temporary storage, comparing parsed JSON to the archived versions. The verification script separately calculates group differences, the exact sign probability, marker counts, leave-one-group-out results and secondary checks from aggregate cells. Compare its output to verification.txt. Run without Python optimization because verification uses assertions. To verify the original package before changing any files, run `sha256sum -c SHA256SUMS` on Linux.

## Re-extract from source

```sh
python reproduce.py --fetch
```

This command requires HTTPS access to Hugging Face and redirects with byte ranges supported. It uses the stored sampling frame, regenerates both draws, checks Parquet footer hashes and reads the selected columns into temporary files. It compares both fresh audits and summaries with the archived JSON. It uses a new output directory to avoid silently resuming completed checkpoints. Access, server limits and sufficient temporary disk space can affect completion. No individual transcript is distributed here.

The exploratory 322-record observation on page 2 came from file index 5, group 55, already included in discovery. The original selection is post hoc. To rebuild that separate diagnostic, run these commands in a working copy because they overwrite diagnostic outputs.

```sh
python src/template_probe.py --single 5 --out results/template_probe_high.json
python src/analyze_template_probe.py
```

## Evidence and scope

- The source is [AI2 WildChat-1M](https://huggingface.co/datasets/allenai/WildChat-1M/tree/f12f35c1a0a6084770f68fa40a6167d36b1984e1). See Zhao et al. (2024), https://arxiv.org/abs/2405.01470. The source provider's terms apply separately.
- results/pinned_frame.json records file sizes, row groups and footer hashes. The main audits include the planned and observed groups. The two analyzed samples use seeds 2026122903 and 2026122905. Ignore earlier feasibility draws in the frame when counting records.
- docs/replication_plan.md preserves the original internal test plan. Its timing is self-documented. The marker exclusion contrasts are secondary. The leave-one-group-out check was added during review. The exploratory discovery stage used legacy model labels that collapse versioned names. No manuscript finding requires discovery-stage model adjustment.
- src/pilot.py defines literal word rules. The label source_request includes technical meanings. No ratings of intent or people are provided. The semantic development scripts support synthetic tests only in this package. They are unnecessary for reproduction and should not be run to acquire text for this analysis.
- The analyses weight records equally within each pooled comparison. One sampled group per file in each phase limits inference to the broader release. The sign tests give each qualifying group one vote. Details of the three planned comparisons are in the paper and plan.
- Optional typesetting uses `python paper.py` with Liberation Serif and Sans installed at /usr/share/fonts/truetype/liberation. Adjust that path for other systems. The typesetting step writes WildChat_Manuscript.pdf.

The package contains selected source, tests, aggregate data and the original plan. Earlier working drafts and unrelated exploratory outputs are omitted.
