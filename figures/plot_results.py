"""Draw manuscript Figures 3 and 4 as vector PDFs from the simulation results."""

import argparse
import csv
import json
import os
from pathlib import Path
import tempfile

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas


INK = "#1D3347"
WHITE = "#FFFFFF"
PUB = ("reference_pub_for_truth_source", "target_pub_for_truth_source")
BUS = ("reference_bus_at_truth_source", "captured_bus")


def font_family():
    """Prefer a complete Times New Roman family, otherwise use the base PDF Times fonts."""
    folders = [
        Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts",
        Path("/Library/Fonts"), Path("/System/Library/Fonts/Supplemental"),
        Path.home() / "Library/Fonts",
        Path("/usr/share/fonts/truetype/msttcorefonts"),
    ]
    file_sets = [
        ("times.ttf", "timesbd.ttf", "timesi.ttf"),
        ("Times New Roman.ttf", "Times New Roman Bold.ttf", "Times New Roman Italic.ttf"),
        ("Times_New_Roman.ttf", "Times_New_Roman_Bold.ttf", "Times_New_Roman_Italic.ttf"),
    ]
    for folder in folders:
        for names in file_sets:
            paths = [folder / name for name in names]
            if all(path.is_file() for path in paths):
                family = {"regular": "TNR-Regular", "bold": "TNR-Bold", "italic": "TNR-Italic"}
                for alias, path in zip(family.values(), paths):
                    pdfmetrics.registerFont(TTFont(alias, str(path)))
                return family
    return {"regular": "Times-Roman", "bold": "Times-Bold", "italic": "Times-Italic"}


class Figure:
    """Page coordinates are in points from the top left."""

    def __init__(self, path, height, title, fonts):
        self.width = 414
        self.height = height
        self.fonts = fonts
        self.canvas = Canvas(str(path), pagesize=(self.width, height), initialFontName=fonts["regular"])
        self.canvas.setTitle(title)

    def text(self, x, y, value, size=9, font="regular", color=INK, align="left"):
        face = self.fonts[font]
        width = pdfmetrics.stringWidth(value, face, size)
        if align == "right":
            x -= width
        elif align == "center":
            x -= width / 2
        if x < 0 or x + width > self.width:
            raise ValueError(f"Label falls outside the page: {value}")
        self.canvas.setFont(face, size)
        self.canvas.setFillColor(HexColor(color))
        self.canvas.drawString(x, self.height - y, value)

    def line(self, x, y, end_x, end_y, color, width=0.5):
        self.canvas.setStrokeColor(HexColor(color))
        self.canvas.setLineWidth(width)
        self.canvas.line(x, self.height - y, end_x, self.height - end_y)

    def fill(self, x, y, width, height, color):
        self.canvas.setFillColor(HexColor(color))
        self.canvas.rect(x, self.height - y - height, width, height, fill=1, stroke=0)

    def finish(self):
        self.canvas.showPage()
        self.canvas.save()


DECISIONS = {
    "discrepant": ("#914017", WHITE),
    "consistent": ("#09767D", WHITE),
    "inconclusive": ("#E6EBEF", INK),
}


def bar_segment(figure, x, y, width, height, decision):
    figure.fill(x, y, width, height, DECISIONS[decision][0])
    if decision == "discrepant":
        figure.fill(x, y, 1.25, height, "#48250F")
    elif decision == "inconclusive":
        canvas = figure.canvas
        canvas.saveState()
        clip = canvas.beginPath()
        clip.rect(x, figure.height - y - height, width, height)
        canvas.clipPath(clip, fill=0, stroke=0)
        for offset in range(-int(height), int(width) + 6, 5):
            figure.line(x + offset, y + height, x + offset + height, y, "#ADB9C1", 0.52)
        canvas.restoreState()


def draw_window_decisions(results, output, fonts):
    metrics = json.loads((results / "metrics.json").read_text(encoding="utf-8"))
    figure = Figure(output / "Figure_3.pdf", 236,
                    "Scenario-level diagnostic results at the simulated output boundary", fonts)
    muted, rule_color = "#465B6A", "#CCD6DB"
    figure.text(8, 14, "Method decision", 9.5, "bold")
    for x, decision in zip((93, 182, 268), DECISIONS):
        bar_segment(figure, x, 6, 16, 9, decision)
        figure.text(x + 20, 14, decision.capitalize(), 9.35)
    figure.line(8, 22, 406, 22, rule_color)
    methods = (
        ("M0  ·  either view", "full", "M0"),
        ("M1–M3  ·  full trace", "full", "M1"),
        ("M1–M3  ·  degraded trace", "loss", "M1"),
    )
    panels = (
        ("discrepant", "(a)  Verified discrepant output", 38),
        ("consistent", "(b)  Verified consistent output", 128),
    )
    for status, title, top in panels:
        full = metrics["full"]["boundary"]
        total = full["M0"][status]["n"]
        if total <= 0 or full["M0"][status] != metrics["loss"]["boundary"]["M0"][status]:
            raise ValueError(f"M0 counts do not support the shared bar for {status} windows.")
        figure.text(8, top, title, 11.5, "bold")
        figure.text(405, top, f"{total} scenarios", 9.75, "italic", muted, "right")
        for row, (label, view, method) in enumerate(methods):
            boundary = metrics[view]["boundary"]
            counts = boundary[method][status]
            if counts["n"] != total or sum(counts[d] for d in DECISIONS) != total:
                raise ValueError(f"Unexpected cohort size for {view}, {method}, {status}.")
            if method == "M1" and not counts == boundary["M2"][status] == boundary["M3"][status]:
                raise ValueError(f"The M1–M3 verdicts differ for {view}, {status}.")
            y = top + 9 + 20 * row
            figure.text(8, y + 10.9, label, 9.4)
            x = 134
            for decision, (background, text_color) in DECISIONS.items():
                count = counts[decision]
                if count == 0:
                    continue
                width = 271 * count / total
                bar_segment(figure, x, y, width, 15, decision)
                if x > 134:
                    figure.line(x, y, x, y + 15, WHITE, 1)
                share = "100%" if count == total else f"{100 * count / total:.1f}%"
                value = f"{count} ({share})"
                center = x + width / 2
                if decision == "inconclusive":
                    label_width = pdfmetrics.stringWidth(value, fonts["bold"], 9)
                    figure.fill(center - label_width / 2 - 2, y + 2.2, label_width + 4, 10.6, background)
                figure.text(center, y + 10.8, value, 9, "bold", text_color, "center")
                x += width
        if status == "discrepant":
            figure.line(8, top + 77, 405, top + 77, rule_color)
    figure.text(8, 215, "Each bar spans one verified cohort; labels give the count and share of that cohort.", 9.3)
    figure.text(8, 229, "M2 and M3 retain the publication-linked output decision of M1.", 9.3, "italic", muted)
    figure.finish()


def different(row, columns):
    reference, target = columns
    return row[reference] != row[target]


def select_trace(results):
    grouped = {}
    with (results / "events.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["evidence"] == "full":
                key = tuple(int(row[col]) for col in ("history", "transmission", "epoch", "truth_source"))
                grouped.setdefault(key, {})[row["change"]] = row
    for key, variants in sorted(grouped.items()):
        state, encoder, combined = (variants[name] for name in ("S3", "S4", "S5"))
        if (different(state, PUB) and different(state, BUS) and state["replay_decision"] == "matches_target"
                and not different(encoder, PUB) and different(encoder, BUS) and encoder["replay_decision"] == "persists"
                and different(combined, PUB) and not different(combined, BUS) and combined["replay_decision"] == "no_mismatch"):
            history, _, _, source = key
            with (results / "input_histories.csv").open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    if (int(row["history"]), int(row["epoch"])) == (history, source):
                        return key, variants, row["margin"]
            raise ValueError(f"Missing input history {history} at source epoch {source}.")
    raise ValueError("No matched transmission satisfies the three mutation and replay conditions.")


TEAL, RUST, MUTED, LIGHT = "#087276", "#9F461E", "#475C6E", "#CBD5DA"


def marker(figure, x, y, label, kind):
    canvas, height = figure.canvas, figure.height
    color = {"reference": TEAL, "target": RUST, "agree": INK}[kind]
    canvas.setLineWidth(0.9)
    canvas.setStrokeColor(HexColor(color))
    canvas.setFillColor(HexColor(color if kind == "reference" else WHITE))
    if kind == "target":
        diamond = canvas.beginPath()
        diamond.moveTo(x, height - y - 7.5)
        diamond.lineTo(x + 7.5, height - y)
        diamond.lineTo(x, height - y + 7.5)
        diamond.lineTo(x - 7.5, height - y)
        diamond.close()
        canvas.drawPath(diamond, fill=1, stroke=1)
    else:
        canvas.circle(x, height - y, 6.3, fill=1, stroke=1)
    figure.text(x, y + 3.1, label, 9, "bold", WHITE if kind == "reference" else color, "center")


def stage_values(figure, x, y, row, columns):
    reference, target = columns
    if different(row, columns):
        marker(figure, x, y - 7, row[reference], "reference")
        marker(figure, x, y + 7, row[target], "target")
    else:
        marker(figure, x, y, row[reference], "agree")


def connect(figure, x, left, end_x, right):
    if left[0] == left[1] and right[0] == right[1]:
        figure.line(x, left[0], end_x, right[0], INK, 1.25)
        return
    canvas = figure.canvas
    for y, end_y, color, dash in zip(left, right, (TEAL, RUST), ([], [3, 2])):
        canvas.setLineWidth(1.05)
        canvas.setStrokeColor(HexColor(color))
        canvas.setDash(dash)
        path = canvas.beginPath()
        path.moveTo(x, figure.height - y)
        path.curveTo(x + 0.45 * (end_x - x), figure.height - y,
                     x + 0.55 * (end_x - x), figure.height - end_y, end_x, figure.height - end_y)
        canvas.drawPath(path)
    canvas.setDash([])


def draw_matched_trace(results, output, fonts):
    (history, send, epoch, source), variants, margin = select_trace(results)
    figure = Figure(output / "Figure_4.pdf", 245, "Matched transmission and local replay in a simulated history", fonts)
    figure.text(8, 14, f"Matched trace H{history:03d}", 12, "bold")
    figure.text(405, 14, f"Epoch {epoch}   /   publication p{source}   /   transmission {send}", 9.3, "italic", MUTED, "right")
    figure.line(8, 22, 406, 22, LIGHT, 0.75)
    for x, layer, label in ((81, "L2", "Input margin"), (158, "L3", "Published bit"), (246, "L4", "Bus field")):
        figure.text(x, 37, layer, 10.4, "bold", align="center")
        figure.text(x, 49, label, 8.7, color=MUTED, align="center")
    figure.text(297, 37, "Reference replay", 10.2, "bold")
    figure.text(297, 49, "on target input", 8.7, color=MUTED)
    outcomes = {"matches_target": ("Matches target field", TEAL),
                "persists": ("Mismatch persists", RUST), "no_mismatch": ("Bus field agrees", INK)}
    for index, (condition, label) in enumerate((("S3", "State"), ("S4", "Encoder"), ("S5", "Combined"))):
        row, y = variants[condition], 75 + 46 * index
        figure.line(8, y + 23, 406, y + 23, LIGHT, 0.4)
        figure.text(8, y - 2, condition, 10.25, "bold")
        figure.text(8, y + 10, label, 9.3)
        publication_y = (y - 7, y + 7) if different(row, PUB) else (y, y)
        field_y = (y - 7, y + 7) if different(row, BUS) else (y, y)
        connect(figure, 91, (y, y), 158, publication_y)
        connect(figure, 158, publication_y, 246, field_y)
        canvas = figure.canvas
        canvas.setStrokeColor(HexColor(MUTED))
        canvas.setLineWidth(0.75)
        canvas.setFillColor(HexColor("#F3F6F7"))
        canvas.roundRect(71, figure.height - y - 6.2, 20, 12.4, 2.2, fill=1, stroke=1)
        figure.text(81, y + 3, margin.replace("-", "−"), 9, "bold", align="center")
        stage_values(figure, 158, y, row, PUB)
        stage_values(figure, 246, y, row, BUS)
        outcome, color = outcomes[row["replay_decision"]]
        replay = row["local_replay_output"]
        figure.text(297, y - 1, f"Replay = {replay}" if replay else "Not triggered", 10, "bold", color)
        figure.text(297, y + 11, outcome)
    for x, kind, label in ((12, "agree", "Both agree"), (83, "reference", "Reference"), (152, "target", "Target")):
        marker(figure, x, 205, "", kind)
        figure.text(x + 10, 208, label)
    figure.text(405, 208, f"Restored phase: {variants['S3']['reference_phase']}", 9, "italic", MUTED, "right")
    nominal = variants["S1"]
    figure.text(8, 226, f"Nominal S1: both sides publish {nominal[PUB[0]]} and encode {nominal[BUS[0]]}. Lines link processing stages, not elapsed time.")
    figure.text(8, 239, "All values are simulation outputs. The bus field is a model bit, not an ARINC 429 word.", 9, "italic", MUTED)
    figure.finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path,
                        default=Path(__file__).resolve().parents[1] / "simulation" / "results",
                        help="Directory containing metrics.json, events.csv and input_histories.csv.")
    parser.add_argument("--output", type=Path,
                        help="Directory for both PDFs. By default a new temporary directory is used.")
    args = parser.parse_args()
    output = args.output if args.output is not None else Path(tempfile.mkdtemp(prefix="gnss-figures-"))
    output.mkdir(parents=True, exist_ok=True)
    fonts = font_family()
    draw_window_decisions(args.results, output, fonts)
    draw_matched_trace(args.results, output, fonts)
    print(output.resolve() / "Figure_3.pdf")
    print(output.resolve() / "Figure_4.pdf")


if __name__ == "__main__":
    main()
