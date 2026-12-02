"""A bounded research workflow that composes existing, auditable tools."""
from app.services.rag import compare, research_gaps, summarize


def build_report(document_ids: list[str]) -> dict:
    if not document_ids or len(document_ids) > 5:
        raise ValueError("Choose between one and five papers for a research report.")
    summaries = [summarize(doc_id) for doc_id in document_ids]
    comparison = compare(document_ids) if len(document_ids) > 1 else None
    gaps = research_gaps(document_ids)
    return {
        "workflow": ["summarize_selected_papers", "compare_selected_papers" if comparison else "single_paper_review", "identify_research_gaps"],
        "summaries": summaries,
        "comparison": comparison,
        "research_gaps": gaps,
    }
