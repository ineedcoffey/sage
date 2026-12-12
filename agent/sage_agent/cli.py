"""Command line of the agent: python -m sage_agent heartbeat --core http://host:port"""

import argparse
import json
import sys

import httpx

from sage_agent import __version__
from sage_agent.core_client import send_heartbeat


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sage_agent", description="SAGE Agent (running skeleton)")
    parser.add_argument("--version", action="version", version=f"sage-agent {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    heartbeat = commands.add_parser("heartbeat", help="send one heartbeat to SAGE Core")
    heartbeat.add_argument("--core", required=True, help="address of SAGE Core, e.g. http://localhost:8080")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "heartbeat":
        try:
            answer = send_heartbeat(args.core)
        except httpx.HTTPError as error:
            print(f"heartbeat failed: {error}", file=sys.stderr)
            return 1
        print(json.dumps(answer))
        return 0
    return 2
