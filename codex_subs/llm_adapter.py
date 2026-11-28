#!/usr/bin/env python3
"""Example protocol-v1 adapter for Simon Willison's llm command."""
import argparse
import json
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--llm", default="llm", help="Path to the llm executable")
    args = parser.parse_args()
    request = json.load(sys.stdin)
    if request.get("version") != 1:
        parser.exit(2, "Unsupported subtitle adapter protocol version.\n")
    command = [args.llm, "prompt", "--no-log", "--no-stream",
               "--schema", json.dumps(request["schema"])]
    if request["model"]:
        command.extend(["--model", request["model"]])
    for path in request["images"]:
        command.extend(["--attachment", path])
    # Stay in the parent's process group. VLC cancellation also stops llm.
    return subprocess.run(command, input=request["prompt"], encoding="utf-8").returncode


if __name__ == "__main__":
    sys.exit(main())
