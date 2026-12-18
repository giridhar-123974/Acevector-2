"""Company policy text extraction, chunking, vector indexing, and grounded RAG Q&A."""

import io
import re
from typing import Any, Dict, List, Optional, Tuple

from docx import Document as DocxDocument
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.ai.provider import ai_client, cosine_similarity
from app.models.knowledge import DocumentEmbedding, Policy, PolicyVersion


def extract_text_from_bytes(filename: str, content: bytes) -> Tuple[str, str]:
    """Extract text from PDF, DOCX, Markdown, or plain text bytes."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n\n".join(pages).strip(), "pdf"

    if lower.endswith(".docx"):
        doc = DocxDocument(io.BytesIO(content))
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paragraphs).strip(), "docx"

    if lower.endswith(".md"):
        return content.decode("utf-8", errors="replace").strip(), "markdown"

    return content.decode("utf-8", errors="replace").strip(), "text"


def chunk_policy_text(text: str, max_chars: int = 700, overlap: int = 120) -> List[Tuple[str, str]]:
    """Split policy document text into section-aware overlapping chunks: [(section_title, chunk_text)]."""
    lines = [ln.rstrip() for ln in text.splitlines()]
    sections: List[Tuple[str, str]] = []
    current_title = "General"
    buffer: List[str] = []

    for line in lines:
        stripped = line.strip()
        is_heading = (
            stripped.startswith("#")
            or (len(stripped) <= 75 and stripped.endswith(":"))
            or bool(re.match(r"^\d+(\.\d+)*\s+[A-Z][A-Za-z0-9\s,&/-]{2,60}$", stripped))
        )
        if is_heading and stripped:
            if buffer:
                sections.append((current_title, "\n".join(buffer).strip()))
                buffer = []
            current_title = stripped.lstrip("#").rstrip(":").strip()
        else:
            if stripped or buffer:
                buffer.append(line)

    if buffer:
        sections.append((current_title, "\n".join(buffer).strip()))

    chunks: List[Tuple[str, str]] = []
    for section_title, sec_text in sections:
        if not sec_text:
            continue
        if len(sec_text) <= max_chars:
            chunks.append((section_title, sec_text))
            continue
        start = 0
        while start < len(sec_text):
            end = min(len(sec_text), start + max_chars)
            piece = sec_text[start:end].strip()
            if piece:
                chunks.append((section_title, piece))
            if end >= len(sec_text):
                break
            start = max(0, end - overlap)
    return chunks


def index_policy_version(db: Session, policy_version: PolicyVersion) -> int:
    """Generate and store chunk embeddings for a policy version."""
    db.query(DocumentEmbedding).filter(
        DocumentEmbedding.policy_version_id == policy_version.id
    ).delete()

    chunks = chunk_policy_text(policy_version.extracted_text)
    model_name = ai_client.embedding_model if hasattr(ai_client, "embedding_model") else "deterministic-384"
    if ai_client.is_live_llm_configured:
        model_name = f"{ai_client.provider}-embedding"
    else:
        model_name = "deterministic-hash-384"

    for idx, (section_title, chunk_text) in enumerate(chunks):
        searchable_text = f"{section_title}\n{chunk_text}"
        vector = ai_client.embed_text(searchable_text)
        emb = DocumentEmbedding(
            policy_version_id=policy_version.id,
            chunk_index=idx,
            section_title=section_title[:200],
            chunk_text=chunk_text,
            token_count=len(chunk_text.split()),
            embedding_model=model_name,
            embedding=vector,
        )
        db.add(emb)

    db.flush()
    return len(chunks)


def _lexical_overlap_score(question: str, chunk_text: str, title: str, section: str) -> float:
    stop_words = {
        "how", "many", "what", "is", "the", "a", "an", "i", "do", "can", "get",
        "take", "are", "for", "of", "in", "on", "to", "my", "our", "company", "policy",
    }
    q_tokens = {t for t in re.findall(r"[a-z0-9]+", question.lower()) if t not in stop_words and len(t) > 1}
    if not q_tokens:
        return 0.0
    doc_tokens = set(re.findall(r"[a-z0-9]+", f"{title} {section} {chunk_text}".lower()))
    overlap = q_tokens & doc_tokens
    return len(overlap) / len(q_tokens)


def search_approved_policies(db: Session, query: str, top_k: int = 4) -> List[Dict[str, Any]]:
    """Vector + lexical hybrid search strictly over Approved, Published, Active policies."""
    query_vec = ai_client.embed_text(query)

    rows = (
        db.query(DocumentEmbedding, PolicyVersion, Policy)
        .join(PolicyVersion, DocumentEmbedding.policy_version_id == PolicyVersion.id)
        .join(Policy, PolicyVersion.policy_id == Policy.id)
        .filter(
            Policy.is_active.is_(True),
            PolicyVersion.approval_status == "Approved",
            PolicyVersion.is_published.is_(True),
        )
        .all()
    )

    scored: List[Dict[str, Any]] = []
    for emb, version, policy in rows:
        vec_score = cosine_similarity(query_vec, emb.embedding or [])
        lex_score = _lexical_overlap_score(
            query,
            emb.chunk_text,
            policy.title,
            emb.section_title or "",
        )
        combined = round((0.55 * max(0.0, vec_score)) + (0.45 * lex_score), 4)
        if combined >= 0.16 or lex_score >= 0.25:
            scored.append({
                "policy_id": policy.id,
                "policy_code": policy.code,
                "policy_title": policy.title,
                "category": policy.category,
                "version_number": version.version_number,
                "section_title": emb.section_title or "General",
                "excerpt": emb.chunk_text,
                "score": combined,
            })

    scored.sort(key=lambda item: item["score"], reverse=True)
    return scored[:top_k]


def answer_policy_question(db: Session, question: str) -> Dict[str, Any]:
    """Answer an employee policy question strictly from approved, published documents."""
    citations = search_approved_policies(db, question, top_k=4)
    if not citations:
        return {
            "answered": False,
            "answer": (
                "I could not find an approved, published company policy covering your question. "
                "Please contact HR or submit a Smart Request so the HR team can assist you."
            ),
            "citations": [],
            "suggest_create_request": True,
            "suggested_action": None,
        }

    top = citations[0]
    context_block = "\n\n".join(
        f"[Source: {c['policy_title']} v{c['version_number']} | Section: {c['section_title']}]\n{c['excerpt']}"
        for c in citations
    )

    llm_answer = None
    if ai_client.is_live_llm_configured:
        system_prompt = (
            "You are PeopleFlow's Policy Assistant. Answer ONLY using the provided approved policy excerpts. "
            "Do NOT invent numbers, rules, or entitlements not present in the context. "
            "Cite the source policy title and section clearly. If insufficient, state that clearly."
        )
        user_prompt = f"Question: {question}\n\nApproved Policy Context:\n{context_block}"
        llm_answer = ai_client.complete_text(system_prompt, user_prompt)

    if llm_answer:
        answer_text = llm_answer.strip()
    else:
        # Grounded extractive synthesis directly from top matching approved policy sections
        bullets = []
        for c in citations[:2]:
            clean_excerpt = " ".join(c["excerpt"].split())
            bullets.append(f"From {c['policy_title']} (v{c['version_number']} — {c['section_title']}): {clean_excerpt}")
        answer_text = "\n\n".join(bullets)

    suggested_action = None
    q_lower = question.lower()
    if any(k in q_lower for k in ["leave", "vacation", "pto", "sick", "casual", "holiday"]):
        suggested_action = {
            "label": "Apply for Leave",
            "route": "/leave",
            "request_template": "I would like to apply for leave.",
        }
    elif any(k in q_lower for k in ["reimburse", "expense", "claim"]):
        suggested_action = {
            "label": "Submit Reimbursement Request",
            "route": "/requests/new",
            "request_template": "I want to submit an expense reimbursement request.",
        }
    elif any(k in q_lower for k in ["wfh", "work from home", "remote"]):
        suggested_action = {
            "label": "Submit WFH Request",
            "route": "/requests/new",
            "request_template": "I would like to request work from home.",
        }

    return {
        "answered": True,
        "answer": answer_text,
        "citations": citations,
        "suggest_create_request": False,
        "suggested_action": suggested_action,
    }
