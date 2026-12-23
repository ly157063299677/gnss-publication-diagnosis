"""Protect the archived data when running an individual analysis."""
from pathlib import Path


def check_output(path, *inputs):
    if not __debug__:
        raise RuntimeError("Run without -O or -OO so all consistency checks are active.")
    root = Path(__file__).resolve().parents[2]
    destination = path.resolve()
    for folder in (root / "simulation", root / "worked_example", *inputs):
        if folder is None:
            continue
        source = folder.resolve()
        if source == destination or source in destination.parents:
            raise ValueError(f"Choose an output outside {source}.")
    if destination == root:
        raise ValueError("Choose a separate output directory, such as rerun/revision.")
    return destination
