CDM_ENV_FILE ?= .env

reqs-fe:
	export NVM_DIR="$$HOME/.nvm" && \
	[ -s "$$NVM_DIR/nvm.sh" ] && . "$$NVM_DIR/nvm.sh" && \
	cd frontend && \
	rm -rf node_modules && \
	nvm use && \
	pnpm install

reqs-fe-ci:
	cd frontend && pnpm install --frozen-lockfile

format:
	export NVM_DIR="$$HOME/.nvm" && \
	[ -s "$$NVM_DIR/nvm.sh" ] && . "$$NVM_DIR/nvm.sh" && \
	cd frontend && \
	nvm use && \
	pnpm format
	uv run ruff format service/ worker/
	uv run ruff check --fix service/ worker/

check-format-ci:
	uv run ruff format --check service/ worker/
	uv run ruff check service/ worker/
	cd frontend && pnpm format:check

lint:
	uv run ruff check service/ worker/
	uv run ty check service/ worker/

start-backend:
	source .env.sh && uv run uvicorn service.main:app --host 0.0.0.0 --port 8000 --reload

start-mcp:
	bash -c 'set -a; source .env; set +a; uv run python -m service.mcp_server'

build-mcp: build-frontend
	docker build --tag cdmserver:local --file Dockerfile ..

check-compose:
	CDM_ENV_FILE="$(CDM_ENV_FILE)" docker compose config --quiet

start-frontend:
	cd frontend && pnpm start

build-frontend:
	rm -rf assets/* templates/index.html
	export NVM_DIR="$$HOME/.nvm" && \
	[ -s "$$NVM_DIR/nvm.sh" ] && . "$$NVM_DIR/nvm.sh" && \
	cd frontend && \
	nvm use && \
	pnpm build
	mkdir -p assets && cp -r frontend/build/assets/. assets/
	cp frontend/build/index.html templates/index.html

build-frontend-ci:
	rm -rf assets/* templates/index.html
	cd frontend && pnpm build
	mkdir -p assets && cp -r frontend/build/assets/. assets/
	cp frontend/build/index.html templates/index.html

docker-compose: build-frontend
	docker compose up --build

bump:
	uv version --bump $(filter-out $@,$(MAKECMDGOALS))
