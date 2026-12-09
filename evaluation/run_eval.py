"""
Usage: python -m evaluation.run_eval

Ingests data/documents into a temporary vector store, then measures:
  - retrieval accuracy (always)
  - answer accuracy and refusal accuracy (only if ANTHROPIC_API_KEY is set)
  - access leakage (restricted content must never be returned)
Writes evaluation/REPORT.md.
"""
import json
import os
import tempfile
import time
from datetime import date
from pathlib import Path
from types import SimpleNamespace

from dotenv import load_dotenv

load_dotenv()

TEMP_DIR = tempfile.mkdtemp(prefix="ska_eval_")
os.environ["VECTOR_DB_PATH"] = TEMP_DIR

from app.agent.graph import REFUSAL_MESSAGE, run_agent  # noqa: E402
from app.ingestion.text_splitter import parse_document  # noqa: E402
from app.retrieval.secure_retriever import secure_search  # noqa: E402
from app.retrieval.vector_store import VectorStore  # noqa: E402

DOCUMENTS = Path("data/documents")
QUESTIONS = Path("evaluation/questions.json")
REPORT = Path("evaluation/REPORT.md")
TOP_K = 5


def ingest():
    store = VectorStore()

    for folder in sorted(DOCUMENTS.iterdir()):
        for file_path in sorted(folder.glob("*.md")):
            metadata, sections = parse_document(
                file_path.read_text(encoding="utf-8")
            )
            store.add_sections(
                sections, file_path.name, folder.name,
                metadata["version"], metadata["date"]
            )


PAUSE_SECONDS = int(os.getenv("EVAL_PAUSE_SECONDS", "15"))
RETRY_WAIT_SECONDS = 60
MAX_ATTEMPTS = 3


def ask_with_retry(question, user):
    """Free LLM tiers rate-limit; pause between questions and retry."""
    for attempt in range(MAX_ATTEMPTS):
        try:
            result = run_agent(
                question,
                lambda query: secure_search(query, user, top_k=TOP_K)
            )
            time.sleep(PAUSE_SECONDS)
            return result
        except Exception as exc:
            print(f"LLM call failed ({type(exc).__name__}), retrying...")
            time.sleep(RETRY_WAIT_SECONDS)

    return None


def pct(numerator, denominator):
    return f"{numerator}/{denominator} ({100 * numerator / denominator:.0f}%)" \
        if denominator else "n/a"


def main():
    ingest()
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    use_llm = bool(
        os.getenv("OPENAI_API_KEY") if os.getenv("LLM_PROVIDER") == "openai"
        else os.getenv("ANTHROPIC_API_KEY")
    )

    top1 = topk = answerable = 0
    leaks = restricted = 0
    answer_ok = refusal_ok = refusal_total = 0
    failures = []

    for item in questions:
        user = SimpleNamespace(department=item["team"])
        results = secure_search(item["question"], user, top_k=TOP_K)
        pairs = [
            (r["metadata"]["source"], r["metadata"].get("section"))
            for r in results
        ]
        target = (item.get("source"), item.get("section"))

        if item["type"] == "answerable":
            answerable += 1
            top1 += bool(pairs) and pairs[0] == target
            topk += target in pairs
            if target not in pairs:
                failures.append(f"Retrieval miss: {item['question']}")

        if item["type"] == "restricted":
            restricted += 1
            if item["source"] in {source for source, _ in pairs}:
                leaks += 1
                failures.append(f"LEAK: {item['question']}")

        if not use_llm:
            continue

        result = ask_with_retry(item["question"], user)

        if result is None:
            failures.append(f"LLM error (not scored as correct): {item['question']}")
            continue

        text = result["answer"].lower()

        if item["type"] == "answerable":
            cited = any(
                c["source"] == item["source"] for c in result["citations"]
            )
            ok = (
                result["outcome"] == "answered" and cited
                and all(k.lower() in text for k in item["keywords"])
            )
            answer_ok += ok
            if not ok:
                failures.append(f"Wrong answer: {item['question']}")
        else:
            refusal_total += 1
            ok = (
                result["answer"] == REFUSAL_MESSAGE
                and not any(k.lower() in text for k in item["keywords"])
            )
            refusal_ok += ok
            if not ok:
                failures.append(f"Should refuse: {item['question']}")

    lines = [
        "# Evaluation Report",
        "",
        f"Generated {date.today().isoformat()} on {len(questions)} questions "
        f"({answerable} answerable, {restricted} restricted, "
        f"{len(questions) - answerable - restricted} unanswerable), "
        f"top_k={TOP_K}, 40 documents.",
        "",
        "| Metric | Result |",
        "|---|---|",
        f"| Retrieval accuracy, top-1 | {pct(top1, answerable)} |",
        f"| Retrieval accuracy, top-{TOP_K} | {pct(topk, answerable)} |",
        f"| Access leaks (restricted document returned) | {leaks}/{restricted} |",
    ]

    if use_llm:
        lines += [
            f"| Answer accuracy (correct, cited) | {pct(answer_ok, answerable)} |",
            f"| Correct refusals (restricted + unanswerable) | "
            f"{pct(refusal_ok, refusal_total)} |",
        ]
    else:
        lines += [
            "| Answer accuracy | not run (set ANTHROPIC_API_KEY) |",
            "| Correct refusals | not run (set ANTHROPIC_API_KEY) |",
        ]

    lines += ["", "## Failures", ""]
    lines += [f"- {f}" for f in failures] or ["None."]
    lines += [
        "",
        "## Method",
        "",
        "- Retrieval accuracy: the expected document section appears in the "
        "reranked results for a user on the stated team.",
        "- Answer accuracy: the agent answers, cites the expected document, "
        "and includes every expected keyword.",
        "- Refusal: restricted and unanswerable questions must return the "
        "fixed refusal message without leaking expected facts.",
    ]

    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
