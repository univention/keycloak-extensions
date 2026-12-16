# Running Tests

This directory contains tests for the keycloak-extensions handler module. Follow these steps to run the tests:

## Setup

Install the handler's locked dependencies and the test tools of its `dev` group with [uv](https://docs.astral.sh/uv/),
from the repository root:

```bash
uv sync --project handler
source handler/.venv/bin/activate
```

## Running Tests

To run all tests:

```bash
# Make sure the virtual environment is activated
pytest tests/handler
```

To run a specific test file:

```bash
pytest tests/handler/test_notifier.py
```

To run a specific test:

```bash
pytest tests/handler/test_notifier.py::test_notify_new_logins
```

To show output during test execution:

```bash
pytest tests/handler/test_notifier.py -v
```

## Debug Output

To show print statements and other output during tests:

```bash
pytest tests/handler/test_notifier.py -s
```

## Troubleshooting

If you encounter module import errors, you may need to set the `PYTHONPATH` environment variable:

```bash
# On Linux/macOS:
PYTHONPATH=$(pwd) pytest tests/handler/
```
