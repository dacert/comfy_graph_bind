# Commands used in this repository

## Environment
```bash
python3 -m venv .venv
source .venv/bin/activate
```

## Install (editable + dev deps)
```bash
pip install -e ".[dev]"
pip install ty
```

## Lint / format
```bash
ruff check .
ruff format .
```

## Type check
```bash
QT_QPA_PLATFORM=offscreen python -m ty check src tests
```

## Tests
```bash
QT_QPA_PLATFORM=offscreen pytest -v
```

## Run example
```bash
python examples/dialog_demo.py path/to/workflow.json
```

## Update submodule
```bash
git submodule update --remote vendor/litegraph_py
```
