# cite-audit

Check that a manuscript's citations and its reference list agree.

Every draft gets the same three mistakes eventually: a citation whose reference
entry is missing, a reference nobody cited, and a year that changed in one place
and not the other. This finds those three in one pass.

It does not check that a source exists, that it says what the sentence claims,
or that the reference is formatted in any particular style. Those are different
problems, and a tool that pretends to solve them gets trusted for something it
cannot do.

## Quick start

```bash
git clone https://github.com/chatgptbyreda-reda/cite-audit.git
cd cite-audit

python3 cite_audit.py --manuscript draft.md
```

```
cited but no reference entry: Ali 2021
year does not match the entry: Jones cited as 2020, listed as 2019
listed but never cited: Nobody 2018
```

Exit code is 1 when something is wrong, 0 when the two lists agree, and 2 when
there is no reference list to compare against.

If the reference list lives in its own file:

```bash
python3 cite_audit.py --manuscript draft.md --references refs.txt
```

Numbered styles:

```bash
python3 cite_audit.py --manuscript draft.md --style numeric
```

```
cited but no reference entry: 4
listed but never cited: 7
```

## What it reads

- **Author-year citations**: `(Smith et al., 2023)`, `(Smith & Jones 2021)`,
  `(Ali and Hassan, 2019a)`. The year suffix (`2019a`) is ignored, because the
  entry and the citation only have to agree on the year.
- **Numeric citations**: `[3]`, `[3, 7]`, `[3-9]`, `[3–9]`.
- **Reference lists**: one entry per line, numbered (`1. Smith, J. (2023). …`)
  or not (`Smith, J. (2023). …`). The surname and the year are what get
  compared; the rest of the entry is not parsed.
- A `References` (or `Bibliography`, `Literature cited`) heading splits the file
  into manuscript and reference list, so one file is enough.

## What it will not do

- **It does not verify the source.** A DOI that does not exist, a paper that was
  retracted, a claim the paper never makes: none of that is visible here. Use
  [retraction-check](https://github.com/chatgptbyreda-reda/retraction-check) and
  [claim-check](https://github.com/chatgptbyreda-reda/claim-check) for those.
- **It does not fix your references.** Rebuilding entries from DOIs is
  [bibclean](https://github.com/chatgptbyreda-reda/bibclean)'s job.
- **It does not understand every name.** A surname with a lowercase particle
  (`van der Berg`) is not recognised, and a citation written without brackets
  (`as Smith 2023 showed`) is not seen. Both are reported as absent rather than
  guessed at, which is the safe direction for a checker: you may get a false
  "uncited", never a false "all clear".
- **It does not know your style.** Vancouver, APA, Harvard: it only compares
  surnames and years (or numbers), so style differences do not matter to it.

## Tests

```bash
python3 -m unittest -v
```

21 tests, standard library only, Python 3.8 or newer. No accounts, no API keys,
no network.

## Licence

MIT. See [LICENSE](LICENSE).
