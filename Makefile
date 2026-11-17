.PHONY: check test build
check: test build
test:
	cd backend && uv sync -q --frozen --extra agent && uv run -q pytest -q
build:
	cd frontend && npm ci --silent && npm run build --silent
