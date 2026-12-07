"""Заполняет справочники и по запросу синтетическими пользователями с историей обучения."""

import argparse
import json
from pathlib import Path

from app.config import get_settings
from app.seed.demo_data import DEFAULT_SEED, DEFAULT_USERS

DATA = Path(__file__).with_name("data.json")


def _non_negative(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed development data")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="also create personas and background users with learning history",
    )
    parser.add_argument(
        "--users",
        type=_non_negative,
        help=f"number of background users, requires --demo (default: {DEFAULT_USERS})",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="requires --demo: delete mock users (verified personas and the reserved email "
        "domain) before seeding",
    )
    parser.add_argument(
        "--seed",
        type=int,
        help=f"random seed, requires --demo (default: {DEFAULT_SEED})",
    )
    args = parser.parse_args()

    if not args.demo:
        given = [
            flag
            for flag, used in (
                ("--reset", args.reset),
                ("--users", args.users is not None),
                ("--seed", args.seed is not None),
            )
            if used
        ]
        if given:
            parser.error(f"{', '.join(given)} requires --demo")

    if get_settings().app_env != "dev":
        raise SystemExit("Seeding is allowed only when APP_ENV=dev")

    from app.seed.runner import seed

    data = json.loads(DATA.read_text(encoding="utf-8"))
    summary = seed(
        data,
        include_demo=args.demo,
        users=DEFAULT_USERS if args.users is None else args.users,
        reset=args.reset,
        rng_seed=DEFAULT_SEED if args.seed is None else args.seed,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
