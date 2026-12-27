# Contributing to gitxray

Thanks for your interest in contributing to **gitxray**!

## Development Setup

```bash
git clone https://github.com/glen354/gitxray.git
cd gitxray
pip install -e .
```

`gitxray` has **zero runtime dependencies** — keep it that way so it stays fast and portable in any environment.

## Running Tests

```bash
python -m unittest discover -s tests -v
```

## Guidelines

1. Keep modules small, typed, and readable using only the Python 3.9+ standard library.
2. Add unit or integration tests in `tests/` for every new analyzer metric or CLI flag.
3. Run `gitxray .` against a real repository before opening a pull request.
