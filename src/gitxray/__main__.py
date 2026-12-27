"""Allow running gitxray via `python -m gitxray`."""

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
