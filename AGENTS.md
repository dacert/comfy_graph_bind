# Commands used in this repository

## Install (editable + dev deps)
```bash
pip install -e .
pip install -e ".[dev]"
```

## Lint / format
```bash
ruff check .
ruff format .
```

## Type check
```bash
PYTHONPATH=$(python3 -c "import site; print(site.getusersitepackages())") ty check src tests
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
