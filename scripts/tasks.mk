export PYTHONPATH := scripts:.:$(PYTHONPATH)
ifdef FAMILY
export CORA_FAMILY := $(FAMILY)
endif
.NOTPARALLEL:
.PHONY: setup docs specimen build metadata test proof subsets quality release clean browser

setup: ## Install the pinned development tools
	bash scripts/setup.sh

docs: specimen ## Generate family documentation and Google Fonts article
	python scripts/documentation.py

build: ## Compile the family and refresh the distribution
	python scripts/build.py

specimen: ## Render the family specimen
	python scripts/specimen.py

metadata: ## Synchronize source metadata and license headers
	python scripts/metadata.py

test: ## Lint, run pytest and shape the corpus
	ruff check scripts tests
	ruff format --check scripts tests
	python -m pytest
	python scripts/corpus.py

proof: ## Generate the offline proof and language inventory
	python scripts/proof.py

browser: proof ## Verify the proof in Chrome and WebKit
	node tests/proof.cjs

subsets: build ## Stage Google Fonts and check subset delivery
	$(MAKE) -f scripts/tasks.mk docs
	python scripts/stage.py
	python scripts/subset_review.py
	python tests/subset_review_test.py

quality: subsets ## Generate the offline Google Fonts dashboard
	python tests/bakery.py
	python scripts/subset_review.py --full
	python scripts/qa_summary.py

release: ## Verify and package in isolation without publishing
	python scripts/release.py

ifdef CORA_REVISION
.PHONY: verify-release
verify-release: quality
	$(MAKE) -f scripts/tasks.mk test
	python tests/spacing.py fonts Build/work/spacing.json
	python tests/documents.py
	$(MAKE) -f scripts/tasks.mk browser
	python scripts/release.py --package
	python scripts/assets.py
	gitleaks dir --redact=100 --max-archive-depth=4 --no-banner Build/work/assets
endif

clean: ## Remove local Build/work outputs
	python -c "from outputs import clean; clean()"

.PHONY: help
help:
	@awk -F '(:[^#]*## )' '/^[a-z]+:.*## / {printf "  make %-10s %s\n", $$1, $$2}' scripts/tasks.mk

.PHONY: lint check push-check audit
lint: ## Check source policy, format, scripts and workflows
	ruff check scripts tests
	ruff format --check scripts tests
	prettier --check scripts/proof.html tests/proof.cjs package.json README.md AGENTS.md documentation/GoogleFonts.md
	shellcheck scripts/*.sh sources/*.sh
	actionlint
	pre-commit validate-config
	python scripts/privacy.py index
	python scripts/repository.py

check: lint ## Check types, architecture, dead code and duplication
	mypy scripts tests
	vulture scripts tests --min-confidence 90
	jscpd --min-lines 10 --min-tokens 95 --threshold 0 scripts tests/*.py tests/*.swift tests/*.cjs

push-check: check ## Verify outgoing history and fast engineering regressions
	python -m pytest tests/test_repository.py tests/test_commits.py tests/test_metadata.py
	python scripts/documentation.py --check

audit: ## Scan tracked history and dependency locks for security findings
	gitleaks git --redact=100 --no-banner --log-opts=--all .
	npm audit
	python scripts/audit.py
