# MIRRORSTOP Round 7. Author: John K.
# Usage: make proof          (one fresh RUN_ID for every artifact)
#        make demo           (interactive filming runner; never runs the 90 s delay test)
SHELL := /bin/bash
export PATH := /opt/openclaw-round2/bin:/opt/openclaw-round2/npm/node_modules/.bin:$(PATH)
export XDG_CACHE_HOME := /opt/openclaw-round2/cache
export XDG_DATA_HOME := /opt/openclaw-round2/data
export XDG_CONFIG_HOME := /opt/openclaw-round2/config
export XDG_STATE_HOME := /opt/openclaw-round2/state
export XDG_RUNTIME_DIR := /opt/openclaw-round2/run
export HOME := /opt/openclaw-round2/home
export OPENSHELL_LOCAL_TLS_DIR := /opt/openclaw-round2/state/openshell/tls
export MIRRORSTOP_ROOT := $(CURDIR)

# ONE RUN_ID, expanded exactly once when make starts (override: make proof RUN_ID=...)
RUN_ID ?= $(shell date +MS-%Y%m%d-R7-%H%M)
RUN_ID := $(RUN_ID)
export MIRRORSTOP_RUN_ID := $(RUN_ID)

.PHONY: proof runid versions suite delay latency escalation boundary escalation30 paired ledger report demo

proof: runid versions suite delay latency escalation boundary escalation30 paired ledger report
	@echo "make proof: COMPLETE RUN_ID=$(RUN_ID)"

runid:
	@mkdir -p artifacts
	@echo "$(RUN_ID)" > artifacts/run_id.txt
	@echo "RUN_ID=$(RUN_ID)"
	python3 host/ms_ledger.py new-epoch $(RUN_ID) | python3 -c "import json,sys; d=json.load(sys.stdin); print('ledger epoch start', d['epoch_start_hash'][:16], 'archived', d['archived']['entries'], 'entries, valid', d['archived']['valid'])"

versions:
	python3 scripts/write_versions_lock.py

suite:
	python3 tests/run_684_suite.py

delay:
	python3 tests/test_90s_delay_resilience.py --delay 90

latency:
	python3 scripts/run_latency_10.py

escalation:
	python3 scripts/run_openclaw_escalation.py

boundary:
	python3 scripts/build_boundary_trace.py

# Escalation-30 + negative confirmation gate. It leaves preferences at the default 150 m.
escalation30:
	env -u MIRRORSTOP_SUITE_ONLY python3 tests/run_escalation_30.py

paired:
	bash scripts/run_paired_proof.sh

ledger:
	python3 host/ms_ledger.py digest > /dev/null
	python3 tests/test_ledger_integrity.py

report:
	python3 host/ms_ledger.py digest > /dev/null
	python3 scripts/build_round7_report.py
	/opt/openclaw-round2/venv/bin/python scripts/render_evidence_stub.py

demo:
	bash scripts/run_interactive_demo.sh
