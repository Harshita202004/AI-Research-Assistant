import os
import hashlib
import uuid

import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv(override=False)
API = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
if not API.startswith(("http://", "https://")):
    API = f"http://{API}"
st.set_page_config(page_title="AI Research Assistant", page_icon="✳", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
:root{--ink:#edf1ff;--muted:#9aa7c4;--line:#27334c;--surface:#111a2b;--surface2:#172239;--navy:#080d18;--purple:#8f70ff;--blue:#58b7ff}
html,body,[class*="css"]{font-family:'DM Sans',sans-serif;color:var(--ink)}
.stApp{background:radial-gradient(ellipse at 75% -12%,#29204a 0,transparent 34%),radial-gradient(ellipse at 6% 20%,#102748 0,transparent 32%),var(--navy)}
.block-container{max-width:1240px;padding-top:2rem;padding-bottom:5rem}
h1,h2,h3{font-family:'Manrope',sans-serif;letter-spacing:-.045em;color:#f2f4ff}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#0d1424,#0b1220);border-right:1px solid #202b42}
[data-testid="stSidebar"] .block-container{padding-top:1.35rem}
[data-testid="stSidebar"] label,[data-testid="stSidebar"] p{color:#abb6d0}
.brand{font:800 18px 'Manrope';letter-spacing:-.04em;margin:4px 0 25px;color:#e9edff}.brand span{background:linear-gradient(90deg,#a28aff,#61c2ff);background-clip:text;color:transparent}
.eyebrow{font-size:11px;font-weight:700;letter-spacing:.16em;text-transform:uppercase;color:#a995ff;margin-bottom:13px}
.hero{position:relative;overflow:hidden;background:linear-gradient(112deg,#171d36 0%,#182c4a 56%,#292044 100%);border:1px solid #39456a;border-radius:24px;padding:42px;margin:8px 0 25px;box-shadow:0 22px 70px #0005}
.hero:after{content:'';position:absolute;width:290px;height:290px;border-radius:50%;right:-80px;top:-125px;background:radial-gradient(circle,#8270ff66,transparent 68%);pointer-events:none;animation:glow 7s ease-in-out infinite alternate}
@keyframes glow{to{transform:translate(-18px,20px);opacity:.6}}
.hero h1{font-size:clamp(34px,5vw,55px);line-height:1.06;margin:0 0 14px}.hero p{color:#b7c5e2;font-size:16px;max-width:620px;margin:0;line-height:1.65}
.card{background:linear-gradient(145deg,#141e31,#101827);border:1px solid var(--line);border-radius:18px;padding:21px 23px;box-shadow:0 12px 32px #0003}
.small-muted{color:var(--muted);font-size:13px}.section-title{font:700 20px 'Manrope';letter-spacing:-.03em;margin:28px 0 12px;color:#eaf0ff}
.chip{display:inline-block;background:#181f38;border:1px solid #343357;border-radius:999px;padding:6px 11px;color:#c9c0ff;font-size:12px;margin:2px 4px 2px 0}
[data-testid="stChatMessage"]{background:linear-gradient(145deg,#141d2e,#101827);border:1px solid var(--line);border-radius:17px;padding:17px 19px}
div.stButton>button,div[data-testid="stFormSubmitButton"]>button{background:#19243a;color:#eaf0ff;border-radius:11px;min-height:43px;font-weight:600;border:1px solid #34425f;transition:all .18s ease}
div.stButton>button:hover{border-color:#8c79ff;color:white;transform:translateY(-1px);box-shadow:0 7px 18px #725dff22}
div.stButton>button[kind="primary"],div[data-testid="stFormSubmitButton"]>button[kind="primary"]{background:linear-gradient(105deg,#7857ec,#397eea);color:white;border:0}
[data-testid="stFileUploader"]{background:#111a2b;border:1px dashed #5e6b96;border-radius:17px;padding:14px}
[data-testid="stFileUploader"] *{color:#dbe3fa!important}
[data-testid="stMetric"]{background:linear-gradient(150deg,#151f33,#101827);padding:18px;border:1px solid #273550;border-radius:16px}
[data-testid="stMetricLabel"]{color:#9eacc9}[data-testid="stMetricValue"]{color:#edf1ff}
[data-testid="stExpander"]{background:#111a2b;border:1px solid #27334c;border-radius:12px}
[data-testid="stMarkdownContainer"] p,[data-testid="stMarkdownContainer"] li{color:#e2e8f7}
input,textarea,[data-baseweb="select"]>div{background:#111a2b!important;color:#eef2ff!important;border-color:#34415c!important}
hr{border-color:#27334c}
@media(max-width:700px){.block-container{padding:1.1rem .9rem 4rem}.hero{padding:27px 22px;border-radius:18px}.hero h1{font-size:35px}.card{padding:16px}.stButton button{min-height:47px}[data-testid="stMetric"]{padding:13px}}
</style>""", unsafe_allow_html=True)


def api(method, path, **kwargs):
    try:
        response = requests.request(method, f"{API}{path}", timeout=180, **kwargs)
        response.raise_for_status()
        return response.json()
    except requests.ConnectionError as exc:
        raise RuntimeError(f"Can't reach the API at {API}. Start FastAPI and try again.") from exc
    except requests.Timeout as exc:
        raise RuntimeError("The request timed out. Large papers can take longer to process; retry in a moment.") from exc
    except requests.HTTPError as exc:
        try:
            message = response.json().get("detail", response.text)
        except Exception:
            message = response.text
        raise RuntimeError(str(message)) from exc


def get_documents():
    return api("GET", "/documents")["documents"]


def source_cards(sources):
    if not sources:
        return
    st.markdown("**Sources**")
    for idx, source in enumerate(sources, 1):
        title = f"[{idx}] {source.get('filename','Document')} · page {source.get('page','?')}"
        doc_id = source.get("document_id")
        if doc_id:
            st.markdown(f"[{title}]({API}/documents/{doc_id}/file#page={source.get('page',1)})")
        with st.expander(title):
            st.caption(source.get("text", ""))


def render_history(session):
    for message in session.get("messages", []):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message["role"] == "assistant":
                source_cards(message.get("sources", []))


def documents_panel(documents):
    if not documents:
        st.info("Upload a research paper to get started.")
        return
    for doc in documents:
        left, right = st.columns([5, 1])
        with left:
            state = {"ready": "Indexed", "processing": "Processing", "error": "Needs attention"}.get(doc["status"], doc["status"])
            st.markdown(f"**{doc['filename']}**  \n<span class='small-muted'>{state} · {doc.get('page_count',0)} pages · {doc.get('file_size_bytes',0):,} bytes</span>", unsafe_allow_html=True)
            if doc.get("error"):
                st.caption(doc["error"])
        with right:
            if st.button("Delete", key=f"del_{doc['id']}"):
                try:
                    api("DELETE", f"/documents/{doc['id']}")
                    st.success("Document removed.")
                    st.rerun()
                except RuntimeError as exc:
                    st.error(str(exc))


if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "active_session" not in st.session_state:
    st.session_state.active_session = None
if "workspace_page" not in st.session_state:
    st.session_state.workspace_page = "Dashboard"
if st.session_state.get("_navigate_to_library", False):
    st.session_state.workspace_page = "Paper Library"
    st.session_state._navigate_to_library = False

with st.sidebar:
    st.markdown("<div class='brand'>✳ <span>Research</span> Desk</div>", unsafe_allow_html=True)
    if st.button("＋  New chat", use_container_width=True, type="primary"):
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.active_session = None
        st.rerun()
    page = st.radio("Workspace", ["Dashboard", "Upload Papers", "Paper Library", "AI Summary", "Ask AI", "Compare Papers", "Research Gaps", "Chat History"], key="workspace_page", label_visibility="collapsed")
    st.markdown("<div class='section-title' style='font-size:14px;margin-top:20px'>Your library</div>", unsafe_allow_html=True)
    try:
        sidebar_docs = get_documents()
        st.caption(f"{sum(d['status']=='ready' for d in sidebar_docs)} indexed papers")
    except RuntimeError:
        sidebar_docs = []
        st.caption("API unavailable")
    st.markdown("<div class='small-muted'>Answers are grounded in your uploaded sources.</div>", unsafe_allow_html=True)

try:
    docs = get_documents()
except RuntimeError as exc:
    docs = []
    st.error(str(exc))
ready_docs = [d for d in docs if d["status"] == "ready"]

def upload_panel():
    st.markdown("<div class='section-title'>Add research papers</div>", unsafe_allow_html=True)
    st.caption("Select one or more PDFs · each file is validated, uploaded, and indexed automatically.")
    try:
        usage = api("GET", "/usage/embeddings")
        st.caption(f"Gemini embedding request budget: {usage['requests_last_24h']}/{usage['rpd_limit']} requests in the last 24 hours · paced at up to {usage['rpm_limit']} RPM.")
    except RuntimeError as exc:
        st.warning(f"Embedding usage is unavailable: {exc}")
    uploads = st.file_uploader("Drop PDFs here or browse files", type=["pdf"], accept_multiple_files=True, label_visibility="collapsed")
    if not uploads:
        st.info("Choose PDF files to begin. Indexing starts as soon as Streamlit receives the selected bytes.")
        return

    payloads = []
    valid = True
    signature_hash = hashlib.sha256()
    for uploaded in uploads:
        data = uploaded.getvalue()
        size_reported = getattr(uploaded, "size", len(data))
        st.markdown(f"**{uploaded.name}** · Streamlit received **{len(data):,} bytes**")
        signature_hash.update(uploaded.name.encode("utf-8", errors="replace"))
        signature_hash.update(len(data).to_bytes(8, "big"))
        signature_hash.update(hashlib.sha256(data).digest())
        if len(data) == 0:
            st.error(f"{uploaded.name}: Streamlit received 0 bytes. Check the local PDF file and select it again.")
            valid = False
        elif size_reported != len(data):
            st.error(f"{uploaded.name}: Streamlit reports {size_reported:,} bytes but read {len(data):,} bytes. Re-select the file and retry.")
            valid = False
        elif not data.startswith(b"%PDF-"):
            st.error(f"{uploaded.name}: the selected file does not have a valid PDF signature.")
            valid = False
        else:
            payloads.append((uploaded.name, data))
    if not valid:
        return

    signature = signature_hash.hexdigest()
    previous = st.session_state.get("last_upload_signature") == signature
    previous_result = st.session_state.get("last_upload_result") if previous else None
    if previous_result:
        show_upload_results(previous_result)
    has_errors = previous_result and any(item.get("status") in {"error", "rejected"} for item in previous_result.get("results", []))
    if previous and not has_errors:
        st.info("These exact files have already been sent. Clear the selection to choose other papers.")
        return
    should_upload = not previous
    if previous and has_errors:
        should_upload = st.button("Retry indexing", type="primary")
    if should_upload:
        try:
            with st.status("Sending selected PDFs to FastAPI…", expanded=True) as progress:
                progress.write("Streamlit byte checks passed. PDFs are sent to FastAPI one at a time; each PDF's text chunks are embedded in batches.")
                prior_by_name = {item.get("filename"): item for item in (previous_result or {}).get("results", [])}
                results = []
                file_progress = st.progress(0, text="Waiting for FastAPI")
                for index, (name, data) in enumerate(payloads, start=1):
                    prior_item = prior_by_name.get(name)
                    if prior_item and prior_item.get("status") in {"ready", "duplicate"}:
                        results.append(prior_item)
                        progress.write(f"{name}: already completed successfully in this upload session.")
                        file_progress.progress(index / len(payloads), text=f"{index}/{len(payloads)} files complete")
                        continue
                    progress.write(f"{name}: sending {len(data):,} bytes to {API} for extraction and indexing…")
                    try:
                        response = api("POST", "/upload", files=[("files", (name, data, "application/pdf"))])
                        item = (response.get("results") or [{}])[0]
                        if not item:
                            item = {"filename": name, "status": "error", "received_bytes": 0, "error": "FastAPI returned no upload result."}
                    except RuntimeError as exc:
                        item = {"filename": name, "status": "error", "received_bytes": 0, "error": str(exc)}
                    results.append(item)
                    received = item.get("received_bytes", 0)
                    if item.get("status") == "ready":
                        progress.write(f"{name}: backend received {received:,} bytes, extracted {item.get('page_count', 0)} pages, stored {item.get('chunk_count', 0)} chunks ({item.get('embedded_chunks', 0)} new, {item.get('reused_chunks', 0)} reused), and confirmed ready status.")
                    elif item.get("status") == "duplicate":
                        progress.write(f"{name}: backend received {received:,} bytes; the exact paper is already indexed.")
                    else:
                        progress.write(f"{name}: {item.get('error', 'indexing failed')}.")
                    file_progress.progress(index / len(payloads), text=f"{index}/{len(payloads)} files complete")
                result = {"results": results}
                st.session_state.last_upload_signature = signature
                st.session_state.last_upload_result = result
                successful = any(item.get("status") in {"ready", "duplicate"} for item in result.get("results", []))
                all_successful = all(item.get("status") in {"ready", "duplicate"} for item in result.get("results", []))
                progress.update(label="PDF indexing completed" if all_successful else "Some PDFs need attention", state="complete" if all_successful else "error")
            show_upload_results(result)
            if successful:
                st.session_state._navigate_to_library = True
                st.session_state._show_upload_results = True
                st.rerun()
        except RuntimeError as exc:
            st.error(str(exc))


def show_upload_results(result):
    for item in result.get("results", []):
        status = item.get("status")
        if status == "ready":
            st.success(f"{item['filename']} indexed · {item.get('received_bytes',0):,} bytes · {item.get('page_count',0)} pages · {item.get('chunk_count',0)} chunks")
        elif status == "duplicate":
            st.info(f"{item['filename']} is already indexed.")
        else:
            st.error(f"{item['filename']}: {item.get('error', status or 'Upload failed')}")


def ask_library():
    if not ready_docs:
        st.info("Upload and index a paper before asking questions.")
        return
    if st.session_state.active_session:
        try:
            sessions = api("GET", "/history")["sessions"]
            session = next((s for s in sessions if s["id"] == st.session_state.active_session), None)
            if session:
                render_history(session)
        except RuntimeError as exc:
            st.error(str(exc))
    else:
        st.markdown("<div class='card'><b>Grounded answers, with page-level evidence</b><p class='small-muted'>Ask about methods, datasets, results, or limitations across your indexed papers.</p></div>", unsafe_allow_html=True)
    question = st.chat_input("Ask a question about your papers…")
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            try:
                with st.spinner("Searching your papers…"):
                    answer = api("POST", "/ask", json={"question": question, "session_id": st.session_state.session_id})
                st.markdown(answer["answer"])
                source_cards(answer.get("sources", []))
                st.session_state.active_session = answer["session_id"]
            except RuntimeError as exc:
                st.error(str(exc))


if page == "Dashboard":
    st.markdown("<div class='hero'><div class='eyebrow'>Research, with receipts</div><h1>Your AI Research Assistant</h1><p>Explore papers, trace every insight to its source, and move from reading to research-ready understanding.</p></div>", unsafe_allow_html=True)
    try:
        sessions = api("GET", "/history")["sessions"]
    except RuntimeError:
        sessions = []
    m1, m2, m3 = st.columns(3)
    m1.metric("Papers in library", len(docs))
    m2.metric("Ready to explore", len(ready_docs))
    m3.metric("Research conversations", len(sessions))
    st.markdown("<div class='section-title'>Workspace</div>", unsafe_allow_html=True)
    a, b, c = st.columns(3, gap="medium")
    with a:
        st.markdown("<div class='card'><div class='eyebrow'>01 · Synthesize</div><b>Structured summaries</b><p class='small-muted'>Objectives, methods, findings, limitations, and future work.</p></div>", unsafe_allow_html=True)
    with b:
        st.markdown("<div class='card'><div class='eyebrow'>02 · Compare</div><b>Cross-paper analysis</b><p class='small-muted'>Compare study design, datasets, results, and tradeoffs.</p></div>", unsafe_allow_html=True)
    with c:
        st.markdown("<div class='card'><div class='eyebrow'>03 · Discover</div><b>Research opportunities</b><p class='small-muted'>Separate paper evidence from AI-generated directions.</p></div>", unsafe_allow_html=True)
    st.markdown("<div class='section-title'>Recent papers</div>", unsafe_allow_html=True)
    documents_panel(docs[:5])

elif page == "Upload Papers":
    st.title("Upload papers")
    st.caption("Add one or more papers. Text is indexed page by page so citations remain traceable.")
    upload_panel()

elif page == "Paper Library":
    st.title("Paper library")
    st.caption("Your searchable collection, with processing status and page counts.")
    if st.session_state.pop("_show_upload_results", False):
        show_upload_results(st.session_state.get("last_upload_result", {}))
    documents_panel(docs)

elif page == "AI Summary":
    st.title("AI paper summary")
    st.caption("Generate a structured overview grounded in passages from the selected paper.")
    chosen = st.selectbox("Choose a paper", ready_docs, format_func=lambda d: d["filename"], index=None, placeholder="Select a document") if ready_docs else None
    if chosen and st.button("Generate structured summary", type="primary"):
        try:
            with st.spinner("Retrieving evidence and drafting the summary…"):
                result = api("POST", "/summarize", json={"document_id": chosen["id"]})
            st.markdown(result["summary"])
            source_cards(result.get("sources", []))
        except RuntimeError as exc:
            st.error(str(exc))
    elif not ready_docs:
        st.info("Upload and index a PDF first.")

elif page == "Ask AI":
    st.title("Ask AI")
    st.caption("Answers are generated from retrieved paper passages and include page-level sources.")
    ask_library()

elif page in ("Compare Papers", "Research Gaps"):
    is_compare = page == "Compare Papers"
    st.title("Compare research papers" if is_compare else "Research gaps")
    st.caption("Select indexed studies. Evidence is retrieved from each selected paper and cited by page.")
    selected = st.multiselect("Papers", ready_docs, format_func=lambda d: d["filename"], max_selections=10)
    min_count = 2 if is_compare else 1
    label = "Compare selected papers" if is_compare else "Analyze research gaps"
    if st.button(label, type="primary", disabled=len(selected) < min_count):
        try:
            endpoint = "/compare" if is_compare else "/research-gaps"
            with st.spinner("Analyzing evidence across selected papers…"):
                result = api("POST", endpoint, json={"document_ids": [d["id"] for d in selected]})
            st.markdown(result.get("comparison", result.get("analysis")))
            source_cards(result.get("sources", []))
        except RuntimeError as exc:
            st.error(str(exc))

elif page == "Chat History":
    st.title("Chat history")
    try:
        sessions = api("GET", "/history")["sessions"]
        if not sessions:
            st.info("Your research conversations will appear here.")
        for session in sessions:
            col, delete_col = st.columns([5, 1])
            with col:
                if st.button(session["title"], key=f"open_{session['id']}", use_container_width=True):
                    st.session_state.active_session = session["id"]
                    st.session_state.session_id = session["id"]
                    st.session_state.history_session = session
            with delete_col:
                if st.button("Delete", key=f"history_del_{session['id']}"):
                    api("DELETE", f"/history/{session['id']}")
                    st.rerun()
        if st.session_state.get("history_session"):
            st.divider()
            render_history(st.session_state.history_session)
    except RuntimeError as exc:
        st.error(str(exc))
