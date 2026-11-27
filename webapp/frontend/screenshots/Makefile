SHELL := /bin/bash
.SHELLFLAGS := -ec
FRONTEND := $(abspath ..)
export PLAYWRIGHT_BROWSERS_PATH := $(CURDIR)/node_modules/.cache/ms-playwright
NODE_ENV_SETUP = export NVM_DIR="$$HOME/.nvm"; if [ -s "$$NVM_DIR/nvm.sh" ]; then . "$$NVM_DIR/nvm.sh" && nvm use --silent "$$(cat $(FRONTEND)/.nvmrc)"; fi

.PHONY: lock install serve capture check format lint
lock:
	$(NODE_ENV_SETUP); npm install --package-lock-only --ignore-scripts

install:
	$(NODE_ENV_SETUP); $(MAKE) -C ../.. reqs-fe-ci
	$(NODE_ENV_SETUP); npm ci
	$(NODE_ENV_SETUP); npx playwright install chromium

serve:
	$(NODE_ENV_SETUP); cd $(FRONTEND) && pnpm exec vite --host 127.0.0.1 --port 4173 --strictPort

capture:
	$(NODE_ENV_SETUP); npx playwright test

check:
	$(NODE_ENV_SETUP); SCREENSHOTS_CHECK=1 npx playwright test

format:
	$(NODE_ENV_SETUP); cd .. && pnpm exec prettier --write screenshots/*.mjs screenshots/*.json

lint:
	$(NODE_ENV_SETUP); for file in *.mjs; do node --check "$$file" || exit; done
	$(NODE_ENV_SETUP); cd .. && pnpm exec prettier --check screenshots/*.mjs screenshots/*.json
