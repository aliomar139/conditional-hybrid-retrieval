# Third-party models, data and fonts

The [MIT license](LICENSE) covers the code and text written for this project. It does not cover the items below, which keep their own terms.

| Item | Used for | Terms |
|:--|:--|:--|
| [SPLADE, `naver/splade-cocondenser-ensembledistil`](https://huggingface.co/naver/splade-cocondenser-ensembledistil) | Sparse neural search | CC BY-NC-SA 4.0, **non-commercial** |
| [MiniLM, `all-MiniLM-L6-v2`](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Dense search | Apache 2.0 |
| [SciFact](https://huggingface.co/datasets/allenai/scifact) | Demo abstracts and claims | CC BY-NC 2.0 on its dataset card, **non-commercial**. The [BEIR copy](https://huggingface.co/datasets/BeIR/scifact) is listed as CC BY-SA 4.0 |
| Newsreader and IBM Plex Sans | Demo, slides and paper | SIL Open Font License, texts in [`final_results/assets/fonts/`](final_results/assets/fonts/) |

Two files in this repository contain material from these sources. `demo/web/recorded.json` holds SciFact claims, titles and shortened abstracts, and `demo/index/` holds numbers computed from SciFact abstracts by MiniLM and SPLADE. Treat both as non-commercial. The models and full datasets are downloaded from their publishers when you run the code. Using the demo or the SPLADE retriever commercially would need other models and data, or permission from their owners.
