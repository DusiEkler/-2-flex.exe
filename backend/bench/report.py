"""Turn benchmark results into Markdown tables and an SVG chart for the README and slides.

Run from `backend/`:
    uv run python -m bench.report bench/results_dev.json:dev bench/results_heldout.json:held-out

Each argument is a results file and the name to use for its "main" group. Blind and control
cases keep their own group names. Prints Markdown to stdout and writes bench/report.svg.
Nothing is re-judged: every number comes from the files as they are.
"""

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

SVG_PATH = Path(__file__).parent / "report.svg"
GROUP_ORDER = ["dev", "held-out", "blind", "control"]
SETTINGS = {"A": "A. Full record", "B": "B. First contact"}


def load(args: list[str]) -> tuple[list[dict], list[str]]:
    runs, commits = [], []
    for arg in args:
        path, _, label = arg.partition(":")
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        commits.append(data["meta"]["git_commit"])
        for r in data["runs"]:
            if r["group"] == "main" and label:
                r["group"] = label
            runs.append(r)
    return runs, commits


def share(values: list) -> str:
    known = [v for v in values if v is not None]
    return f"{round(100 * sum(map(bool, known)) / len(known))}%" if known else "–"


def median(values: list) -> str:
    known = [v for v in values if v is not None]
    return f"{statistics.median(known):.0f}" if known else "–"


def count(rows: list[dict], attr: str) -> str:
    return f"{sum(1 for r in rows if r[attr])}/{len(rows)}" if rows else "–"


def groups_in(runs: list[dict]) -> list[str]:
    present = {r["group"] for r in runs}
    return [g for g in GROUP_ORDER if g in present] + sorted(present - set(GROUP_ORDER))


def accuracy_table(runs: list[dict]) -> str:
    lines = [
        "| Group | Setting | Cases | Plain LLM | Engine, first answer | Engine, after questions |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for group in groups_in(runs):
        for setting in SETTINGS:
            rows = [r for r in runs if r["group"] == group and r["setting"] == setting and r["ok"]]
            if not rows:
                continue
            base = [r for r in rows if r["system"] == "baseline"]
            eng = [r for r in rows if r["system"] == "engine"]
            cases = len({r["case_id"] for r in rows})
            lines.append(
                f"| {group} | {setting} | {cases} | {count(base, 'correct_final')} | "
                f"{count(eng, 'correct_rev0')} | {count(eng, 'correct_final')} |"
            )
    return "\n".join(lines)


def case_table(runs: list[dict]) -> str:
    cell: dict = defaultdict(lambda: defaultdict(list))
    group_of = {}
    for r in runs:
        if r["ok"]:
            cell[r["case_id"]][(r["setting"], r["system"])].append(r["correct_final"])
            group_of[r["case_id"]] = r["group"]
    lines = [
        "| Case | Group | A: plain LLM | A: engine | B: plain LLM | B: engine |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    order = {g: i for i, g in enumerate(groups_in(runs))}
    for case_id in sorted(cell, key=lambda c: (order[group_of[c]], c)):
        parts = []
        for setting in SETTINGS:
            for system in ("baseline", "engine"):
                values = cell[case_id][(setting, system)]
                parts.append(f"{sum(map(bool, values))}/{len(values)}" if values else "–")
        lines.append(f"| {case_id} | {group_of[case_id]} | " + " | ".join(parts) + " |")
    return "\n".join(lines)


def process_table(runs: list[dict]) -> str:
    eng = [r for r in runs if r["system"] == "engine" and r["ok"]]
    main = [r for r in eng if r["group"] != "control"]
    control = [r for r in eng if r["group"] == "control"]
    quoted = [r["quoted_evidence"] for r in eng if r["quoted_evidence"] is not None]
    cited = [r["trail_cited"] for r in eng if r["trail_cited"] is not None]
    rows = [
        (
            "Overcoming bias",
            "Obvious diagnosis explicitly tested",
            share([r["obvious_challenged"] for r in main]),
        ),
        (
            "Overcoming bias",
            "Hidden cause among the hypotheses",
            share([r["truth_in_hypotheses"] for r in main]),
        ),
        (
            "Overcoming bias",
            "Control cases: correct obvious diagnosis kept",
            share([r["control_kept"] for r in control]),
        ),
        (
            "Overcoming bias",
            "First question targets the deciding fact",
            share([r["question_hit"] for r in main]),
        ),
        (
            "Overcoming bias",
            "Deciding fact reached within two questions",
            share([r["deciding_reached"] for r in main]),
        ),
        (
            "Explainability",
            "Linked facts with a verbatim-checked quote",
            f"{round(100 * sum(quoted) / len(quoted))}%" if quoted else "–",
        ),
        (
            "Explainability",
            "Reasoning steps that cite facts",
            f"{round(100 * sum(cited) / len(cited))}%" if cited else "–",
        ),
        (
            "Explainability",
            "Runs passing all consistency guards",
            share([r["guards_clean"] for r in eng]),
        ),
        ("Technical", "Failed runs", f"{sum(1 for r in runs if not r['ok'])} of {len(runs)}"),
        (
            "Technical",
            "Median time: first analysis / each answer / plain LLM",
            " / ".join(
                f"{median(values)} s"
                for values in (
                    [r["latency_rev0"] for r in eng],
                    [x for r in eng for x in r["latency_answers"]],
                    [r["latency_rev0"] for r in runs if r["system"] == "baseline" and r["ok"]],
                )
            ),
        ),
    ]
    lines = ["| Criterion | Metric (engine) | Result |", "| --- | --- | --- |"]
    lines += [f"| {a} | {b} | {c} |" for a, b, c in rows]
    return "\n".join(lines)


def svg_chart(runs: list[dict]) -> str:
    bars = []
    for group in groups_in(runs):
        for setting in SETTINGS:
            rows = [r for r in runs if r["group"] == group and r["setting"] == setting and r["ok"]]
            base = [r["correct_final"] for r in rows if r["system"] == "baseline"]
            eng = [r["correct_final"] for r in rows if r["system"] == "engine"]
            if base and eng:
                bars.append((f"{group} · {setting}", sum(base) / len(base), sum(eng) / len(eng)))
    width, top, height, slot = 120 + 110 * len(bars), 40, 220, 110
    out = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 330" '
            'font-family="Inter, Arial, sans-serif" font-size="13">'
        ),
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="20" y="24" font-size="16" font-weight="600">Correct diagnosis, share of runs</text>',
    ]
    for tick in (0, 0.5, 1):
        y = top + height * (1 - tick)
        out.append(f'<line x1="60" x2="{width - 20}" y1="{y}" y2="{y}" stroke="#e5e7eb"/>')
        out.append(
            f'<text x="52" y="{y + 4}" text-anchor="end" fill="#6b7280">{int(tick * 100)}%</text>'
        )
    for i, (label, base, eng) in enumerate(bars):
        x = 80 + i * slot
        for j, (value, colour) in enumerate(((base, "#9ca3af"), (eng, "#2563eb"))):
            h = height * value
            bx = x + j * 38
            out.append(
                f'<rect x="{bx}" y="{top + height - h}" width="34" height="{h}" fill="{colour}"/>'
            )
            out.append(
                f'<text x="{bx + 17}" y="{top + height - h - 5}" text-anchor="middle">{round(value * 100)}%</text>'
            )
        out.append(
            f'<text x="{x + 36}" y="{top + height + 20}" text-anchor="middle" fill="#374151">{label}</text>'
        )
    legend_y = top + height + 50
    out.append(f'<rect x="80" y="{legend_y - 10}" width="12" height="12" fill="#9ca3af"/>')
    out.append(f'<text x="98" y="{legend_y}">Plain LLM, one prompt</text>')
    out.append(f'<rect x="260" y="{legend_y - 10}" width="12" height="12" fill="#2563eb"/>')
    out.append(f'<text x="278" y="{legend_y}">flex.exe engine, after up to two questions</text>')
    out.append("</svg>")
    return "\n".join(out)


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    runs, commits = load(sys.argv[1:])
    print(f"Engine commit: {', '.join(sorted(set(commits)))}. Runs: {len(runs)}.\n")
    print("### Accuracy (correct runs / all runs)\n")
    print(accuracy_table(runs))
    print("\n### Per case (correct runs after questions / runs)\n")
    print(case_table(runs))
    print("\n### Process metrics\n")
    print(process_table(runs))
    SVG_PATH.write_text(svg_chart(runs), encoding="utf-8")
    print(f"\nChart: {SVG_PATH}")


if __name__ == "__main__":
    main()