"""Modul-Einstieg für `python3 -m aggregator`."""

from __future__ import annotations

from aggregator.cli import haupt


def haupteinstieg(argv: list[str] | None = None) -> int:
    return haupt(argv)


if __name__ == "__main__":
    raise SystemExit(haupteinstieg())
