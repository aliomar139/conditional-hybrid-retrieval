"""Assemble the static site: the demo page with recorded results, slides and paper.

    python demo/build_site.py            writes _site/
    python -m http.server -d _site       look at it on http://localhost:8000
"""

from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "_site"
SHARED = (
    "final_results/conditional_retrieval.html",
    "final_results/conditional_retrieval_paper.pdf",
    "final_results/assets/fonts",
    "docs/images/social.png",
)


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    shutil.copytree(ROOT / "demo" / "web", SITE)
    for name in SHARED:
        source, target = ROOT / name, SITE / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
    (SITE / ".nojekyll").touch()
    print("Built", SITE)


if __name__ == "__main__":
    main()
