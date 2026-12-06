import argparse
import asyncio
import json
import logging
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

from collectors.transport import fetch_feed

from core.config import SOURCES, Settings
from core.orchestrator import collect
from database.repository import Repository
from exporters.reports import render


def repository():
    load_dotenv()
    url = os.getenv("PROPERTY_DATABASE_URL", "sqlite:///data/property.db")
    return Repository(url)


def main():
    parser = argparse.ArgumentParser(description="Collect and evaluate authorized property records")
    parser.add_argument("--config", default="config.yaml")
    commands = parser.add_subparsers(dest="command", required=True)
    collect_args = commands.add_parser("collect")
    collect_args.add_argument("--city")
    collect_args.add_argument("--locality")
    collect_args.add_argument("--phase", dest="phases", action="append")
    collect_args.add_argument("--transaction", choices=["sale", "rent"])
    collect_args.add_argument("--bhk", type=int, action="append")
    collect_args.add_argument("--property-type", dest="property_types", action="append")
    collect_args.add_argument("--source", dest="sources", action="append", choices=SOURCES)
    collect_args.add_argument("--limit", type=int)
    collect_args.add_argument("--import", dest="imports", metavar="SOURCE=FILE", action="append", default=[])
    collect_args.add_argument("--authorized-feed", action="append", default=[], metavar="SOURCE=HTTPS_URL",
                              help="Use only a feed explicitly authorized by its provider")
    collect_args.add_argument("--request-timeout", type=float, default=15)
    collect_args.add_argument("--retries", type=int, default=2)
    collect_args.add_argument("--rate-delay", type=float, default=2)
    collect_args.add_argument("--fixture", action="store_true", help="Label all input as synthetic test data")
    for command in ("evaluate", "export"):
        sub = commands.add_parser(command)
        run_choice = sub.add_mutually_exclusive_group()
        run_choice.add_argument("--run")
        run_choice.add_argument("--latest", action="store_true")
        if command == "export":
            sub.add_argument("--format", choices=["excel", "csv", "json"], required=True)
            sub.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        repo = repository()
        if args.command == "collect":
            config = Settings.load(args.config, **{
                field: getattr(args, field) for field in (
                    "city", "locality", "phases", "transaction", "bhk", "property_types", "sources", "limit"
                )
            })
            inputs = {}
            for pair in args.imports:
                name, sep, path = pair.partition("=")
                if not sep or name not in config.sources or not path or name in inputs:
                    parser.error(f"Expected one SOURCE=FILE per selected source: {pair}")
                inputs[name] = path
            if args.request_timeout <= 0 or args.retries < 0 or args.rate_delay < 1:
                parser.error("Use a positive timeout, non-negative retries, and a rate delay of at least one second")
            if args.fixture and args.authorized_feed:
                parser.error("Synthetic fixture mode accepts local files only")
            for pair in args.authorized_feed:
                name, sep, url = pair.partition("=")
                if not sep or name not in config.sources or not url or name in inputs:
                    parser.error("Expected one selected SOURCE=HTTPS_URL per authorized feed")
                try:
                    inputs[name] = asyncio.run(fetch_feed(url, timeout=args.request_timeout,
                                                         retries=args.retries, delay=args.rate_delay))
                except (ValueError, httpx.HTTPError) as exc:
                    inputs[name] = exc
            if args.fixture and not inputs:
                parser.error("--fixture requires an import")
            logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
            print(collect(repo, config, inputs, mode="fixture" if args.fixture else "authorized_import"))
            return
        bundle = repo.read(args.run)
        if args.command == "evaluate":
            print(json.dumps({"run": bundle["run"], **bundle["report"]}, indent=2, ensure_ascii=False))
            return
        extension = {"excel": "xlsx", "csv": "zip", "json": "json"}[args.format]
        target = args.output or Path("data/reports") / f'{bundle["run"]["id"]}.{extension}'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(render(bundle, args.format))
        print(target)
    except (ValueError, LookupError, OSError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
