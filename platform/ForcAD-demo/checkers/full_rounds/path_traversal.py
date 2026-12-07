#!/usr/bin/env python3
"""ForcAD entry point for the Meko Boutique path traversal challenge."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent.parent / '_shared'))
from forcad_rpc import main

if __name__ == '__main__':
    raise SystemExit(main(HERE.stem, root=HERE.parent / 'rpc'))
