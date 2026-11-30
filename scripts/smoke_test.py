"""Run the live demo against a disposable API database. This uploads two files and creates a task."""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path
import sys

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend" / "tests")]
from test_loader import _simple_pdf  # noqa: E402


def verify(base_url: str, mode: str) -> None:
    with httpx.Client(base_url=base_url, timeout=180) as client:
        def upload(name: str, content: bytes, mime: str) -> dict:
            response = client.post("/upload", files={"file": (name, content, mime)})
            response.raise_for_status()
            return response.json()

        def ask(message: str) -> dict:
            response = client.post("/chat", json={"message": message})
            response.raise_for_status()
            return response.json()

        health_response = client.get("/health")
        health_response.raise_for_status()
        health = health_response.json()
        assert health["llm_mode"] == mode, health
        assert health["embeddings"] == "fastembed" and health["mcp_transport"] == "stdio", health
        print("Health:", health, flush=True)

        sample = ROOT / "samples" / "hr_policy.txt"
        txt = upload(sample.name, sample.read_bytes(), "text/plain")
        assert txt["chunk_count"] >= 2, txt
        answer = ask("What is our company's annual leave policy?")
        assert answer["route"] == "rag" and "22 working days" in answer["answer"], answer
        assert "[hr_policy.txt, page 1]" in answer["answer"], answer
        assert any(source["filename"] == sample.name and source["page"] == 1 for source in answer["sources"]), answer
        print("TXT ingestion and citation:", txt["chunk_count"], "chunks", flush=True)

        pdf_name = "research_leave.pdf"
        pdf_bytes = _simple_pdf(
            "Research leave policy. Staff receive nine research leave days every calendar year. "
            "Research leave must be approved by the Research Director. Unused research leave expires annually."
        )
        pdf = upload(pdf_name, pdf_bytes, "application/pdf")
        assert pdf["chunk_count"] >= 1, pdf
        answer = ask("How many research leave days do staff receive every calendar year?")
        assert answer["route"] == "rag" and ("nine" in answer["answer"].lower() or "9" in answer["answer"]), answer
        assert "[research_leave.pdf, page 1]" in answer["answer"], answer
        assert any(source["filename"] == pdf_name and source["page"] == 1 for source in answer["sources"]), answer
        print("PDF ingestion and citation:", pdf["chunk_count"], "chunks", flush=True)

        miss = ask("What is the sabbatical policy for astronauts?")
        assert miss["answer"] == "I couldn't find this in your documents." and not miss["sources"], miss
        print("Out-of-scope query:", miss["answer"], flush=True)

        task = ask("Create a task to review the annual leave policy tomorrow.")
        assert task["route"] == "tool", task
        assert [call["name"] for call in task["tool_calls"]] == ["get_current_datetime", "create_task"], task
        clock, task_call = task["tool_calls"]
        expected = (date.fromisoformat(clock["result"]["date"]) + timedelta(days=1)).isoformat()
        assert clock["result"]["timezone"] == "Asia/Kolkata", clock
        assert task_call["args"]["title"] == "Review the annual leave policy", task_call
        assert task_call["args"]["due_date"] == expected, task_call
        assert task_call["result"]["status"] == "created", task_call
        actual = client.get("/tasks").json()["tasks"]
        assert any(row["id"] == task_call["result"]["id"] and row["due_date"] == expected for row in actual), actual
        print("Clock before task creation. Saved task:", task_call["result"], flush=True)

        current = ask("What is the current date and time?")
        assert current["route"] == "tool" and current["tool_calls"][0]["name"] == "get_current_datetime", current
        assert current["tool_calls"][0]["result"]["iso"] in current["answer"], current
        print("Standalone clock:", current["tool_calls"][0]["result"], flush=True)

        if mode == "heuristic":
            invalid = ask("Create a task to verify failure due 2026-02-31.")
            assert invalid["route"] == "tool", invalid
            assert "valid date" in invalid["tool_calls"][0]["result"]["error"], invalid
            assert client.get("/tasks").json()["tasks"] == actual
            print("Invalid date returned an MCP error and did not create a task.", flush=True)

        unsupported = client.post("/upload", files={"file": ("wrong.csv", b"data", "text/csv")})
        assert unsupported.status_code == 400, unsupported.text
        print("Unsupported upload returned HTTP 400.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--mode", choices=("heuristic", "openrouter"), required=True)
    options = parser.parse_args()
    verify(options.url, options.mode)
