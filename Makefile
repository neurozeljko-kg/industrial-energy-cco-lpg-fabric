PYTHON ?= /opt/anaconda3/bin/python

.PHONY: phase1 phase2 phase3 phase4 phase5 phase6 verify-all test ts-test serve clean

phase1:
	$(PYTHON) scripts/check_phase1.py

phase2:
	$(PYTHON) scripts/verify_phase2.py

phase3:
	$(PYTHON) scripts/verify_phase3.py

phase4:
	$(PYTHON) scripts/verify_phase4.py

phase5:
	$(PYTHON) scripts/verify_phase5.py

phase6:
	$(PYTHON) scripts/verify_phase6.py

verify-all: phase1 phase2 phase3 phase4 phase5 test ts-test phase6

test:
	$(PYTHON) -m pytest -q tests/

ts-test:
	cd clients/ts-mcp-client && npm run typecheck && npm test

serve:
	$(PYTHON) -m uvicorn service.api:app --host 0.0.0.0 --port 8000 --reload

clean:
	find . -name ".DS_Store" -delete
	find . -type d \( -name "__pycache__" -o -name ".pytest_cache" \) -exec rm -rf {} +
