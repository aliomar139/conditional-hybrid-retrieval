# Tests

These cover routing, calibration, coverage features, export logic and dataset
downloads. They use small stand-in data and do not download a model. From
`cascaded-blended-rag/`, with `requirements/benchmark.txt` installed:

```bash
python -m unittest discover -s tests
```

`tools/check_repository.py` is separate. It checks paths, file sizes, syntax
and frozen fingerprints.
