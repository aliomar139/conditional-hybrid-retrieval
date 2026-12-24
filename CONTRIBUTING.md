# Contributing

## Set up

Python 3.12, from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r demo/requirements.txt -r requirements/benchmark.txt httpx
```

## Test

```bash
python tools/check_repository.py
python -m unittest discover -s demo/tests
cd cascaded-blended-rag && python -m unittest discover -s tests
```

None of these download a model. GitHub runs the same checks on Linux and Windows for every pull request.

## Where things are

| Folder | What it holds | What a change affects |
|:--|:--|:--|
| `cascaded-blended-rag/src/` | Searches, gate and fusion | Everything. Most files are frozen, see below |
| `cascaded-blended-rag/experiments/` | Numbered experiment scripts | The results they produced |
| `cascaded-blended-rag/results/` | Saved reports and gate weights | The paper's evidence. Do not edit by hand |
| `demo/engine.py`, `demo/app.py` | Runs the frozen cascade and serves it | The live demo |
| `demo/web/` | The page, in plain HTML, CSS and JavaScript | Live and published pages |
| `demo/record.py` | Writes `demo/web/recorded.json` | Every number on the published page |
| `final_results/` | Paper, slides and figures | The published site copies the paper and slides |
| `docs/` | Manuscript, findings and history | Reading only |

## Frozen files

The paper's results are tied to the exact bytes of the source files that produced them. `tools/check_repository.py` compares their fingerprints and fails if one changed, even by a line ending. To change how a search works, add a new file and a new experiment instead of editing the old one.

## Change the demo

Run `python demo/app.py` and open http://localhost:8000. After changing anything that affects results or times, run `python demo/record.py` on a quiet computer and commit the new `recorded.json`. To see the published version, run `python demo/build_site.py`, then `python -m http.server -d _site`.
