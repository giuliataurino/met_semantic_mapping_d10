# Met department 10 (Egyptian Art): diagnostics, field survey, semantic analysis, vector space.
# Workflow: harvest -> snapshot -> field survey -> analysis -> vector space -> site.

PYTHON ?= python
DEPT ?= 10

.PHONY: help setup serve harvest snapshot survey vectors site vocab static test all

help:
	@echo "make setup      install (pdm, or pip with requirements files)"
	@echo "make serve      run the local diagnostics UI on http://127.0.0.1:8000"
	@echo "make harvest    harvest the department from the Met API (analysis/out/met_dept$(DEPT).jsonl)"
	@echo "make snapshot   publish the harvest for the site (docs/data/dept$(DEPT))"
	@echo "make survey     field survey and documentation topology (docs/data/fields/survey.json)"
	@echo "make vectors    build and test the vector space (docs/data/vectors; downloads two models)"
	@echo "make site       rebuild the front page and the audit (index.html, docs/semantic-analysis.html) from analysis/out"
	@echo "make vocab      look the department's unmapped terms up in the Getty AAT (met_harvester/aat_extended.json)"
	@echo "make static     rebuild docs/diagnostics.html from diagnostics/index.html"
	@echo "make test       run the tests"

setup:
	pdm install -G analysis -G embeddings || $(PYTHON) -m pip install -r analysis/requirements.txt -r diagnostics/requirements-dev.txt

serve:
	$(PYTHON) diagnostics/server.py

harvest:
	$(PYTHON) analysis/fetch_api.py --department $(DEPT)

snapshot:
	$(PYTHON) analysis/publish_snapshot.py --department $(DEPT)

survey:
	$(PYTHON) analysis/field_survey.py

vectors:
	$(PYTHON) analysis/vector_space.py --sample 3000

site:
	$(PYTHON) analysis/build_site.py
	$(PYTHON) analysis/build_audit.py

vocab:
	$(PYTHON) analysis/aat_extend.py

static:
	$(PYTHON) diagnostics/build_static.py

test:
	$(PYTHON) -m pytest -q diagnostics

all: survey vectors static
