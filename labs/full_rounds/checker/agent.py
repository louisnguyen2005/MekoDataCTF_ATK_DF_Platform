#!/usr/bin/env python3
"""Chạy trên VM checker: nhận một yêu cầu JSON qua stdin SSH, in kết quả JSON ra stdout."""
import argparse
import importlib.util
import json
from pathlib import Path
import sys

from forcad import DEFAULT_CONFIG, execute
from meko_checker import CHECK_FAILED

PWNREV_TASKS = {'veighty_machinery', 'treasury', 'string_cheese'}


def challenge_checker(request, config_path):
    """Dispatch Pwn/Rev requests to the separately configured TCP checker."""
    module_path = Path('/opt/pwnrev-checker/checker.py')
    spec = importlib.util.spec_from_file_location('pwnrev_checker', module_path)
    if spec is None or spec.loader is None:
        raise ImportError('Pwn/Rev checker module unavailable')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = json.loads(Path(config_path).read_text(encoding='utf-8'))
    return module.run(request, config)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=DEFAULT_CONFIG)
    parser.add_argument("--pwnrev-config", default="/etc/pwnrev-checker/config.json")
    args = parser.parse_args()
    try:
        request = json.loads(sys.stdin.read(16384))
        if request.get('task') in PWNREV_TASKS:
            result = challenge_checker(request, args.pwnrev_config)
        else:
            result = execute(json.loads(Path(args.config).read_text(encoding="utf-8")), request)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        result = {"status": CHECK_FAILED, "public": "Agent failed", "private": type(exc).__name__}
    print(json.dumps(result))


if __name__ == "__main__":
    main()
