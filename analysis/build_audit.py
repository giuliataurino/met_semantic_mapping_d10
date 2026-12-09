"""Build docs/semantic-analysis.html (the metadata audit) from analysis/audit_template.html and the analysis data,
and publish the per-object rows the page's browser loads (docs/objects.json).

    MET_CSV=/path/to/MetObjects.csv python analysis/analyze.py   # analysis/out/summary.json, objects.json
    MET_CSV=/path/to/MetObjects.csv python analysis/survey.py    # analysis/out/survey.json
    python analysis/build_audit.py                                 # docs/semantic-analysis.html, docs/objects.json
"""
import json
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOCS = HERE.parent / "docs"


def main() -> None:
    summary = (HERE / "out" / "summary.json").read_text(encoding="utf-8")
    survey = (HERE / "out" / "survey.json").read_text(encoding="utf-8")
    pack = lambda t: json.dumps(json.loads(t), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (HERE / "audit_template.html").read_text(encoding="utf-8")
    html = html.replace("__SUMMARY__", pack(summary), 1).replace("__SURVEY__", pack(survey), 1)
    (DOCS / "semantic-analysis.html").write_text(html, encoding="utf-8")
    shutil.copyfile(HERE / "out" / "objects.json", DOCS / "objects.json")
    print(f"wrote docs/semantic-analysis.html ({len(html) / 1024:.0f} KB) and docs/objects.json")


if __name__ == "__main__":
    main()
