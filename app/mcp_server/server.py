"""
MCP server (stdio). The caller's team comes from the SKA_API_KEY
environment variable set in the MCP client config, never from tool
arguments or the question. The key is re-checked on every call.

Run: python -m app.mcp_server.server
"""
import os

from mcp.server.mcpserver import MCPServer

from app.audit import log_call
from app.auth.api_key import lookup_api_key
from app.database import SessionLocal, create_tables
from app.retrieval.secure_retriever import (
    NOT_FOUND_MESSAGE,
    secure_get_section,
    secure_list_sources,
    secure_search
)

mcp = MCPServer("secure-knowledge-assistant")

UNAUTHORIZED_MESSAGE = "Invalid or missing API key."


def _run_tool(tool: str, query: str, action):
    """Authenticate, run the action as the key's team, and audit the call."""
    with SessionLocal() as db:
        api_key = lookup_api_key(os.getenv("SKA_API_KEY"), db)

        if api_key is None:
            return {"error": UNAUTHORIZED_MESSAGE}

        team = api_key.department

        try:
            result, outcome = action(api_key)
        except Exception:
            log_call(db, team, tool, query, "error")
            return {"error": "Unable to process the request."}

        log_call(db, team, tool, query, outcome)
        return result


@mcp.tool()
def search_knowledge(query: str, top_k: int = 5) -> dict:
    """Search company documents you are allowed to see. Returns passages
    with document, section, version and date for citation."""

    def action(api_key):
        results = secure_search(query=query, user=api_key, top_k=top_k)

        if not results:
            return {"message": NOT_FOUND_MESSAGE, "results": []}, "no_results"

        return {"results": [
            {
                "content": item["content"],
                "source": item["metadata"]["source"],
                "section": item["metadata"].get("section"),
                "version": item["metadata"].get("version"),
                "date": item["metadata"].get("date")
            }
            for item in results
        ]}, "found"

    return _run_tool("search_knowledge", query, action)


@mcp.tool()
def get_document_section(source: str, section: str) -> dict:
    """Get the full text of one section of a document."""

    def action(api_key):
        found = secure_get_section(source, section, api_key)

        if found is None:
            return {"message": NOT_FOUND_MESSAGE}, "not_found"

        meta = found["metadata"]
        return {
            "content": found["content"],
            "source": meta["source"],
            "section": meta.get("section"),
            "version": meta.get("version"),
            "date": meta.get("date")
        }, "found"

    return _run_tool("get_document_section", f"{source} / {section}", action)


@mcp.tool()
def list_sources() -> dict:
    """List the documents (with sections, version, date) you can access."""

    def action(api_key):
        return {"sources": secure_list_sources(api_key)}, "listed"

    return _run_tool("list_sources", "", action)


if __name__ == "__main__":
    create_tables()
    mcp.run()
