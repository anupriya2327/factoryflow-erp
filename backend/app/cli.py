"""Command line: database reset, seeding and the benchmark.

    python -m app.cli reset                 # schema + section 5 master data + previous-month history
    python -m app.cli reset --no-history    # section 5 master data only
    python -m app.cli reset --benchmark     # ... and run all nine benchmark steps
    python -m app.cli checks                # print benchmark checks against the current database
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from . import benchmark, database
from .seed import reset_schema, seed_history, seed_master


def rebuild(with_history: bool = True, run_benchmark: bool = False, today: date | None = None) -> None:
    reset_schema(database.engine)
    db = database.SessionLocal()
    try:
        seed_master(db, today)
        if with_history:
            seed_history(db, today)
        if run_benchmark:
            benchmark.run_all(db, today)
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def print_checks() -> int:
    db = database.SessionLocal()
    rows = benchmark.checks(db)
    width = max(len(r["check"]) for r in rows)
    for r in rows:
        print(f"{'PASS' if r['pass'] else 'FAIL'}  {r['check']:<{width}}  expected: {r['expected']}\n"
              f"      {'':<{width}}  actual:   {r['actual']}")
    passed = sum(r["pass"] for r in rows)
    print(f"\n{passed}/{len(rows)} benchmark checks passed")
    db.close()
    return 0 if passed == len(rows) else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="factoryflow")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("reset")
    r.add_argument("--no-history", action="store_true")
    r.add_argument("--benchmark", action="store_true")
    sub.add_parser("checks")
    a = p.parse_args(argv)
    if a.cmd == "reset":
        rebuild(with_history=not a.no_history, run_benchmark=a.benchmark)
        print(f"Database ready at {database.engine.url}" + (" with benchmark run" if a.benchmark else ""))
        if a.benchmark:
            return print_checks()
        return 0
    return print_checks()


if __name__ == "__main__":
    sys.exit(main())
