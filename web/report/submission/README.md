# ClubOps submission report

The report source is [`report.tex`](report.tex). It uses the AUB logo image in
`assets/aub-logo.png` when present and falls back to a logo-free cover if the
asset is unavailable.

From this directory, build the PDF with either:

```sh
tectonic report.tex
```

or:

```sh
latexmk -pdf report.tex
```

The source uses standard LaTeX packages. Its bibliography is written directly
in the LaTeX file, and historical repository citations link to the pinned source
revision `f539a3873aa1dc05f3f2b09c240beced032b1998`.

The AUB logo is extracted with its original transparency from slide 2 of the professor-supplied EECE503P grading slides. It identifies the university on the cover. No slide deck or private club data is included.

The report describes published evidence at the pinned revision; it does not claim the unpublished held-out comparison is verified. Add the authorized final results and recompile when their owner publishes them.

The live-screen appendix uses privacy-reviewed screenshot crops from [the dated evidence gallery](../../evidence/live-2026-12-05/README.md). Compilation must retain that relative directory layout. The originals remain outside Git.

## Report structure and evaluation integration

The main file includes `sections/connected-example.tex`, `sections/adoption.tex`, `sections/operations.tex` and `sections/evaluation.tex`. Tatiana is completing the final evaluation. The evaluation include currently preserves published historical results and verification conditions; replace or supplement it with her verified final tables, complete attempt accounting and error analysis. Update the abstract, limitations, conclusion and README together when integrating those findings. The report does not independently certify that unfinished verification is complete.

The current Freeze 4 protocol is linked separately at revision `4f779df0`, superseding the earlier Freeze 3 protocol. The Grafana snapshot uses its own source/output hash manifest. Final results remain pending integration.
