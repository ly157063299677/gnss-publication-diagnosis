"""Regenerate the simulation, sensitivity analyses, manuscript tables and examples."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
SIMULATION = ROOT / "simulation"
SENSITIVITY = [
    ("check_candidate_fields.py", "candidate_fields"),
    ("check_phase.py", "phase_checks"),
    ("check_onset.py", "onset_strata"),
    ("check_mask_draws.py", "mask_draws"),
    ("check_link_integrity.py", "link_integrity"),
]
EXAMPLES = [
    ("reproduce.py", "output.json"),
    ("compare_publications.py", "publication_output.json"),
    ("replay_figure4.py", "figure4_output.json"),
]


def read_data(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix == ".json":
            return json.load(stream)
        return list(csv.reader(stream))


def verify_directory(reference, generated):
    expected = sorted(p.name for p in reference.iterdir() if p.suffix in (".csv", ".json"))
    actual = sorted(p.name for p in generated.iterdir() if p.suffix in (".csv", ".json"))
    if expected != actual:
        raise ValueError(f"Output filenames differ in {generated}")
    for name in expected:
        if read_data(reference / name) != read_data(generated / name):
            raise ValueError(f"Regenerated data differ in {generated / name}")
    return len(expected)


def run(script, *args):
    subprocess.run([sys.executable, "-B", str(SIMULATION / script), *map(str, args)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "rerun", help="Directory for regenerated outputs")
    output = parser.parse_args().out.resolve()
    if not __debug__:
        parser.error("Run without -O or -OO so consistency checks remain active.")
    for protected in (SIMULATION, ROOT / "worked_example"):
        if output == ROOT or output == protected or protected in output.parents:
            parser.error("Use a separate output directory, such as rerun/.")
    primary = output / "results"
    output.mkdir(exist_ok=True, parents=True)
    run("run_study.py", "--out", primary)
    run("verify_outputs.py", "--out", primary)
    verified = verify_directory(SIMULATION / "results", primary)
    for script, name in SENSITIVITY:
        run(script, "--results", primary, "--out", output / name)
        verified += verify_directory(SIMULATION / name, output / name)

    revision = output / "revision"
    revision.mkdir(exist_ok=True)
    run("revision/sensitivity.py", "--original", primary,
        "--out", revision / "sensitivity.csv")
    run("revision/compare_localization.py", "--results", primary,
        "--out", revision / "localization_comparison.csv")
    run("revision/paired_checks.py", "--results", primary, "--out", revision)
    run("revision/export_tables.py", "--analysis", revision,
        "--baseline", output, "--out", revision)
    additional = verify_directory(SIMULATION / "revision" / "results", revision)

    fixtures = ROOT / "worked_example"
    examples_out = output / "worked_example"
    examples_out.mkdir(exist_ok=True)
    for script, recorded in EXAMPLES:
        result = subprocess.run([sys.executable, "-B", str(fixtures / script)], cwd=fixtures,
                                stdout=subprocess.PIPE, check=True)
        data = json.loads(result.stdout)
        if data != read_data(fixtures / recorded):
            raise ValueError(f"Worked example differs from {recorded}")
        (examples_out / recorded).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(f"Verified {verified} baseline files, {additional} revision files "
          f"and {len(EXAMPLES)} worked examples.")


if __name__ == "__main__":
    main()
