"""python -I run_stage.py STAGE : runs one stage of RLT-AMB-001A."""
import importlib
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
if __name__ == "__main__":
    importlib.import_module(f"rltamb.{sys.argv[1]}").main()
