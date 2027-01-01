# Contributing

Use Python 3.11 or later. Run from the checkout in a fresh virtual environment.

    python -m pip install -e .
    python -m unittest discover -s tests -v
    python examples/quickstart.py
    mac-task-timeline demo

Use synthetic fixtures. Keep the runtime free of third-party dependencies. Include a failing regression test for bug fixes. Explain what changed and which operating systems you actually tested. For sensitive reports, see [SECURITY.md](SECURITY.md).
