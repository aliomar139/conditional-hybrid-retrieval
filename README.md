# Conditional Hybrid Retrieval

**A search pipeline that runs keyword search first, then decides whether slower neural search is worth the time for that query.**

[![Tests](https://github.com/aliomar139/conditional-hybrid-retrieval/actions/workflows/tests.yml/badge.svg)](https://github.com/aliomar139/conditional-hybrid-retrieval/actions/workflows/tests.yml)

![The demo: a claim is searched, the gate compares the predicted gain with its limit, and the skipped steps are shown](docs/images/demo.gif)

[**Open the demo**](https://aliomar139.github.io/conditional-hybrid-retrieval/) · [Paper](final_results/conditional_retrieval_paper.pdf) · [Slides](https://aliomar139.github.io/conditional-hybrid-retrieval/final_results/conditional_retrieval.html) · [Four-page summary](final_results/research_showcase_4page.pdf)

The online demo replays real results for 300 test claims. To search for anything you like, run it on your computer.

## Run it

You need Python 3.12 and about 4 GB of free disk space. No GPU is needed.

```bash
git clone https://github.com/aliomar139/conditional-hybrid-retrieval.git
cd conditional-hybrid-retrieval
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r demo/requirements.txt
python demo/app.py
```

Then open http://localhost:8000. The first start downloads the models and data (about 600 MB). There is also a [Dockerfile](demo/Dockerfile), with its commands at the top.

## How it works

![A query goes through indexed BM25 and an 11-feature gate. A low predicted gain returns the BM25 results. A higher one also runs dense and SPLADE search and combines the rankings](final_results/assets/pipeline.png)

Hybrid search usually runs every retriever for every query and combines the rankings. We asked whether each query needs that.

1. **BM25** (keyword search) runs first. We wrote an indexed version that gives the same scores much faster.
2. **The gate**, a small Ridge regression, reads 11 cheap features such as the top scores and how rare the words are. It predicts how much recall the neural searches would add.
3. **Below a limit**, the BM25 results are returned. **Above it**, MiniLM dense search and SPLADE also run, and reciprocal rank fusion combines all three rankings.

The gate was trained once on NFCorpus and then frozen. Every other dataset uses it without retraining.

## What we measured

Each row compares against full fusion with the same fast BM25, so the gain comes from the gate alone. Times are from a T4 GPU.

| Dataset | Method | Recall@100 kept | Speed |
|:--|:--|--:|--:|
| TREC-COVID, all 50 queries | **Cascade, main setting (99% aim)** | 96.68% | **1.24x** |
| | SPLADE alone | 104.69% | 1.73x |
| SQuAD, 256 sampled questions | **Cascade, main setting (99% aim)** | 100.00% | **1.04x** |
| | Cascade, fastest setting (90% aim) | 99.22% | 1.59x |
| | SPLADE alone | 98.83% | 1.74x |

**The cascade beats full fusion on time, but it is not always the best choice.** On TREC-COVID, SPLADE alone was faster and found more. The gate also missed its 99% aim there. The main setting was fixed before the final timing runs, but by then we already knew the TREC-COVID recall results.

The [results guide](final_results/README.md) lists every setting, and the [paper](final_results/conditional_retrieval_paper.pdf) explains the method and limits.

## Limits

- We measured finding documents. We did not measure the quality of answers written from them.
- This is our own Python version with MiniLM and SPLADE. It is not the Elasticsearch and ELSER system of the [Blended RAG paper](https://arxiv.org/abs/2404.07220) that we started from, and the speeds do not compare with that system.
- Full NQ and HotpotQA runs have not been done.

## Reproduce the results

To rebuild the paper's figures from the saved reports, without a GPU or any dataset:

```bash
pip install -r requirements/analysis.txt
python cascaded-blended-rag/experiments/32_prepare_report_assets.py
```

The [reproduction guide](docs/reproducibility/README.md) covers new measurements, which we ran on [Kaggle](notebooks/README.md).

| Folder | Contents |
|:--|:--|
| [`demo/`](demo/) | The page, its server and the recorded results |
| [`cascaded-blended-rag/`](cascaded-blended-rag/README.md) | Search code, 32 numbered experiments, saved results and tests |
| [`final_results/`](final_results/README.md) | Paper, slides and figures |
| [`docs/`](docs/README.md) | Manuscript, findings and project history |
| [`notebooks/`](notebooks/README.md) | Kaggle workflows |

To work on the code, start with [CONTRIBUTING.md](CONTRIBUTING.md).

## Authors and license

Ali Omar, Abdallah Mestrah and Abbas Yazbek. Supervised by Dr. Ahmad Abboud, Lebanese University.

The code is under the [MIT license](LICENSE). SPLADE and SciFact, which the demo uses, are for non-commercial use only. See [THIRD_PARTY.md](THIRD_PARTY.md).
