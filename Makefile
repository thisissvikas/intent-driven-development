UV ?= uv
INTENT ?= IDD-002
OUT ?= .idd/review
PY := $(UV) run --locked python

.PHONY: setup run test check verify review-ai review demo-baseline demo-failure demo-success demo-next-change demo clean

setup:
	$(UV) sync --locked

run:
	$(UV) run --locked uvicorn app.main:app --host 127.0.0.1

test:
	$(PY) -m pytest tests

check:
	$(UV) run --locked ruff format --check .
	$(UV) run --locked ruff check .
	$(PY) -m verification.generate_report --validate-only
	$(PY) -m pytest -q verification/test_tooling.py

verify:
	$(PY) -m verification.generate_report --intent "$(INTENT)" --out "$(OUT)"

review-ai:
	$(UV) run --locked --extra ai python -m verification.qualitative_review --out "$(OUT)"

review:
	@status=0; $(PY) -m verification.generate_report --intent "$(INTENT)" --out "$(OUT)" || status=$$?; \
		if [ "$$status" -lt 2 ]; then \
			if [ "$${IDD_AI_REVIEW_ENABLED:-false}" = true ]; then \
				$(MAKE) review-ai OUT="$(OUT)" || exit $$?; \
			else \
				$(PY) -m verification.qualitative_review --out "$(OUT)" || exit $$?; \
			fi; \
		fi; exit "$$status"

demo-baseline:
	$(PY) -m examples.demo baseline

demo-failure:
	$(PY) -m examples.demo failure

demo-success:
	$(PY) -m examples.demo success

demo-next-change:
	$(PY) -m examples.demo next-change

demo:
	$(PY) -m examples.demo all

clean:
	$(PY) -m examples.demo clean
