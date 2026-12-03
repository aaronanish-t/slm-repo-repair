from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIBRARY = ROOT / "benchmark" / "minilib"
TASKS_FILE = ROOT / "benchmark" / "tasks.jsonl"
RESULTS_DIR = ROOT / "results"
