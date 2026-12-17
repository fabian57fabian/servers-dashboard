import sys
from pathlib import Path

# The app expects to be imported from the app/ directory
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
