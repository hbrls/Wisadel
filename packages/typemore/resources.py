import sys
from pathlib import Path


RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def resource_path(*parts: str) -> Path:
    return RESOURCE_ROOT.joinpath(*parts)
