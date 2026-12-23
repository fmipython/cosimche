# Lint, format and type check, fixing what can be fixed
lint:
    uv run ruff check --fix
    uv run ruff format
    uv run ty check

# Same checks as `lint`, but without changing any files (used in CI)
lint-check:
    uv run ruff check
    uv run ruff format --check
    uv run ty check

# Run the test suite
test:
    uv run pytest
