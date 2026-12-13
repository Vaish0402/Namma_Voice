"""Accuracy benchmark for the complaint understanding step.

    python benchmarks/run_benchmark.py            # Basic mode (rules only, offline, deterministic)
    python benchmarks/run_benchmark.py --ai       # AI mode: needs GEMINI_API_KEY, calls Gemini
    python benchmarks/run_benchmark.py --markdown docs/BENCHMARK.md

Each utterance gets one of: a supported category, "ambiguous" (water pipe vs drain, asks the user),
"unsupported" (a real problem the app does not handle: told so), or "noise" (asked to repeat).
It mirrors what /api/analyze does with the extraction result. Landmark extraction is scored
separately on the utterances that name one.

The utterances are written by the team, not collected from real users, so the numbers show
behaviour on realistic test sentences and not field accuracy.
"""
import argparse
import asyncio
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from nammavoice.extractor import extract_complaint_fields, looks_unsupported  # noqa: E402

DATASET = Path(__file__).resolve().parent / "dataset.json"
LOCALES = {"en": "en-IN", "kn": "kn-IN", "hi": "hi-IN", "mixed": "en-IN"}


def classify(extracted: dict, text: str) -> str:
    """The outcome the server would produce for this extraction result."""
    category = extracted.get("category")
    if category in (None, "unknown"):
        if extracted.get("landmark"):
            return "unclear"  # heard a place but no problem: the app asks what the problem is
        return "unsupported" if looks_unsupported(text) else "noise"
    if extracted.get("ambiguous"):
        return "ambiguous"
    return category


def load() -> list[dict]:
    return json.loads(DATASET.read_text(encoding="utf-8"))


def run(items: list[dict], use_ai: bool) -> list[dict]:
    if use_ai:
        from nammavoice.llm import extract_best, llm_enabled

        if not llm_enabled():
            raise SystemExit("AI mode needs GEMINI_API_KEY (see .env.example).")

        async def go() -> list[dict]:
            return [await extract_best(i["text"], lang=LOCALES[i["lang"]]) for i in items]

        extracted = asyncio.run(go())
    else:
        extracted = [extract_complaint_fields(i["text"], lang=LOCALES[i["lang"]]) for i in items]

    results = []
    for item, ex in zip(items, extracted):
        got = classify(ex, item["text"])
        want_lm = item.get("landmark")
        got_lm = (ex.get("landmark") or "").lower()
        results.append(
            {
                **item,
                "got": got,
                "ok": got == item["expect"],
                "landmark_ok": None if not want_lm else want_lm.lower() in got_lm,
                "landmark_got": ex.get("landmark"),
                "source": ex.get("source", "rules"),
            }
        )
    return results


def pct(num: int, den: int) -> str:
    return f"{100 * num / den:.0f}%" if den else "n/a"


def summarise(results: list[dict]) -> dict:
    by_lang: dict[str, list[dict]] = defaultdict(list)
    by_kind: dict[str, list[dict]] = defaultdict(list)
    for r in results:
        by_lang[r["lang"]].append(r)
        kind = r["expect"] if r["expect"] in ("ambiguous", "unsupported", "noise") else "category"
        by_kind[kind].append(r)
    lm = [r for r in results if r["landmark_ok"] is not None]
    easy = [r for r in results if not r.get("hard")]
    hard = [r for r in results if r.get("hard")]
    return {
        "easy": (sum(r["ok"] for r in easy), len(easy)),
        "hard": (sum(r["ok"] for r in hard), len(hard)),
        "total": len(results),
        "correct": sum(r["ok"] for r in results),
        "by_lang": {k: (sum(r["ok"] for r in v), len(v)) for k, v in sorted(by_lang.items())},
        "by_kind": {k: (sum(r["ok"] for r in v), len(v)) for k, v in sorted(by_kind.items())},
        "landmark": (sum(bool(r["landmark_ok"]) for r in lm), len(lm)),
        "misses": [r for r in results if not r["ok"]],
        "landmark_misses": [r for r in lm if not r["landmark_ok"]],
    }


def report(results: list[dict], mode: str) -> str:
    s = summarise(results)
    out = [
        f"# Understanding benchmark ({mode})",
        "",
        f"**Overall: {s['correct']}/{s['total']} correct ({pct(s['correct'], s['total'])}).**",
        "",
        "Test sentences are written by the team (not real user data), so this measures behaviour on",
        "realistic sentences, not field accuracy. Re-run: `python benchmarks/run_benchmark.py`.",
        "",
        "| Group | Correct | Total | Accuracy |",
        "|---|---|---|---|",
    ]
    labels = {"category": "Supported problem (5 categories)", "ambiguous": "Water pipe vs drain (asks user)",
              "unsupported": "Unsupported problem (told so)", "noise": "Noise (asked to repeat)"}
    for kind, (ok, n) in s["by_kind"].items():
        out.append(f"| {labels[kind]} | {ok} | {n} | {pct(ok, n)} |")
    for lang, (ok, n) in s["by_lang"].items():
        out.append(f"| Language: {lang} | {ok} | {n} | {pct(ok, n)} |")
    ok, n = s["easy"]
    out.append(f"| Everyday phrasing (uses common words) | {ok} | {n} | {pct(ok, n)} |")
    ok, n = s["hard"]
    out.append(f"| Harder phrasing (synonyms, overlap, indirect) | {ok} | {n} | {pct(ok, n)} |")
    ok, n = s["landmark"]
    out.append(f"| Landmark extracted (where one was said) | {ok} | {n} | {pct(ok, n)} |")
    out += ["", "## Misses", ""]
    if not s["misses"] and not s["landmark_misses"]:
        out.append("None.")
    for r in s["misses"]:
        out.append(f"- [{r['lang']}] \"{r['text']}\": expected `{r['expect']}`, got `{r['got']}`")
    for r in s["landmark_misses"]:
        out.append(
            f"- [{r['lang']}] \"{r['text']}\": landmark expected \"{r['landmark']}\", "
            f"got {r['landmark_got']!r}"
        )
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ai", action="store_true", help="use Gemini (needs GEMINI_API_KEY)")
    parser.add_argument("--markdown", help="also write the report to this file")
    args = parser.parse_args()
    results = run(load(), args.ai)
    text = report(results, "AI mode" if args.ai else "Basic mode, rules only")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    if args.markdown:
        Path(args.markdown).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
