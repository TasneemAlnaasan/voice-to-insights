"""
Action layer: branch on the classified intent and *do* something with it.

- task    -> save to a SQLite database (+ optional Notion push)
- content -> format the caption for display
- summary -> return the structured summary
"""

import os
from datetime import datetime, timezone

import httpx

import db
from rag.answer import answer_question

_NOTION_VERSION = "2022-06-28"

def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def _push_to_notion(task: dict) -> dict:
    """Best-effort push of a task to a Notion database. Returns a status dict."""
    api_key = os.getenv("NOTION_API_KEY")
    db_id = os.getenv("NOTION_DATABASE_ID")
    if not api_key or not db_id:
        return {"pushed": False, "reason": "Notion not configured (optional)."}

    props = {
        "Name": {"title": [{"text": {"content": task["title"]}}]},
    }

    if task.get("owner"):
        props["Owner"] = {"rich_text": [{"text": {"content": task["owner"]}}]}
    if task.get("due_date"):
        props["Due"] = {"rich_text": [{"text": {"content": task["due_date"]}}]}
    if task.get("priority"):
        props["Priority"] = {"select": {"name": task["priority"]}}

    payload = {"parent": {"database_id": db_id}, "properties": props}

    try:
        resp = httpx.post(
            "https://api.notion.com/v1/pages",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Notion-Version": _NOTION_VERSION,
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=15.0,
        )
        if resp.status_code >= 400:
            return {"pushed": False, "reason": f"Notion {resp.status_code}: {resp.text[:300]}"}
        return {"pushed": True, "page_id": resp.json().get("id")}
    except Exception as exc:
        return {"pushed": False, "reason": f"Notion request failed: {exc}"}

def dispatch(intent: str, data: dict, session_id: str) -> dict:
    """Take the action for a given intent and return a display-ready result."""
    if intent == "task":
        task = {
            "title": data.get("title", "(untitled task)"),
            "owner": data.get("owner"),
            "due_date": data.get("due_date"),
            "priority": data.get("priority", "medium"),
            "created_at": _now_iso(),
        }
        # القاعدة بتعطي الـ id بعد الحفظ
        # The database assigns the id after saving
        task["id"] = db.add_task(task, session_id)
        notion = _push_to_notion(task)
        return {"type": "task_added", "task": task, "notion": notion}

    if intent == "content":
        return {
            "type": "caption_generated",
            "platform": data.get("platform"),
            "caption": data.get("caption", ""),
            "tone": data.get("tone"),
        }

    if intent == "summary":
        return {
            "type": "summary_shown",
            "summary_text": data.get("summary_text", ""),
            "key_points": data.get("key_points", []),
        }

    if intent == "question":
        # الجواب من المستند (بحث + موديل)
        # The answer comes from the documents (retrieval + model)
        result = answer_question(data.get("question", ""))
        return {"type": "answer_generated", **result}

    return {"type": "noop", "reason": f"Unknown intent: {intent}"}