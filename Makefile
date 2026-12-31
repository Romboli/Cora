export PATH := $(CURDIR)/.venv/bin:$(CURDIR)/.tools/bin:$(CURDIR)/node_modules/.bin:$(PATH)
.DEFAULT_GOAL := build
.NOTPARALLEL:
export CORA_GOALS := $(if $(MAKECMDGOALS),$(MAKECMDGOALS),build)
.PHONY: $(CORA_GOALS) run

$(CORA_GOALS): run
	@:

run:
	@python3 scripts/locked.py "$(MAKE)"
