from html import escape

import streamlit as st

from local_auth import authenticate_user, register_user
from utils.cache import clear_cache, get_cached_response
try:
    from database.mongodb import log_interaction
except Exception:
    def log_interaction(*args, **kwargs):
        pass

from core.orchestrator import detect_intent, route_agents
from core.query_service import execute_query
from utils.multimodal import get_file_context
from agents import career_agent, government_agent, education_agent, health_agent
from core.config import AGENT_METADATA

# ─────────────────────────────────────────────
# Page Config
# ─────────────────────────────────────────────

st.set_page_config(
    page_title="NEXORA",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Read styles.css safely if it exists
try:
    with open("styles.css") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)
except FileNotFoundError:
    pass

AGENT_MAP = {
    "career": career_agent,
    "government": government_agent,
    "education": education_agent,
    "health": health_agent,
}

# ─────────────────────────────────────────────
# Local Authentication
# ─────────────────────────────────────────────
if "user_id" not in st.session_state:
    st.session_state.user_id = None

if not st.session_state.user_id:
    st.title("Sign in to NEXORA")
    auth_mode = st.radio("Account", ["Log in", "Register"], horizontal=True)
    with st.form("authentication_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button(auth_mode)

    if submitted:
        if auth_mode == "Register":
            try:
                register_user(username, password)
            except ValueError as error:
                st.error(str(error))
            else:
                st.success("Account created. Log in with your new account.")
        else:
            authenticated_user = authenticate_user(username, password)
            if authenticated_user is None:
                st.error("Invalid username or password.")
            else:
                st.session_state.user_id = authenticated_user
                st.rerun()
    st.stop()

# ─────────────────────────────────────────────
# Session State Init
# ─────────────────────────────────────────────
if "history" not in st.session_state:
    st.session_state.history = []
if "last_result" not in st.session_state:
    st.session_state.last_result = None


# ─────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🧠 NEXORA")
    st.markdown("<p style='color:#8890a8;font-size:0.82rem;'>Multi-Agent AI Assistant</p>", unsafe_allow_html=True)
    st.caption(f"Signed in as {st.session_state.user_id}")
    if st.button("Log out"):
        clear_cache()
        st.session_state.history = []
        st.session_state.last_result = None
        st.session_state.user_id = None
        st.rerun()
    st.divider()

    st.markdown("**📎 Upload Document**")
    uploaded_file = st.file_uploader(
        "PDF, TXT, or Image",
        type=["pdf", "txt", "png", "jpg", "jpeg"],
        label_visibility="collapsed"
    )
    if uploaded_file:
        st.success(f"✅ {uploaded_file.name}")

    st.divider()

    st.markdown("**📜 Query History**")
    if not st.session_state.history:
        st.markdown("<p style='color:#555;font-size:0.8rem;'>No queries yet.</p>", unsafe_allow_html=True)
    else:
        for i, h in enumerate(reversed(st.session_state.history[-6:])):
            truncated = h["query"][:45] + "..." if len(h["query"]) > 45 else h["query"]
            agents_used = " ".join([AGENT_METADATA[a]["icon"] for a in h["agents"]])
            st.markdown(
                f"<div class='history-item'>{agents_used} {escape(truncated, quote=True)}</div>",
                unsafe_allow_html=True
            )

    st.divider()
    if st.button("🗑️ Clear History"):
        st.session_state.history = []
        st.session_state.last_result = None
        st.rerun()


# ─────────────────────────────────────────────
# Main Area
# ─────────────────────────────────────────────
st.markdown("""
<div class='nexora-header'>
    <div class='nexora-eyebrow'>YOUR SPECIALIST AI TEAM</div>
    <div class='nexora-title'>NEXORA</div>
    <div class='nexora-tagline'>One question. The right specialists. A clearer answer.</div>
</div>
""", unsafe_allow_html=True)

active_agent_keys = set((st.session_state.last_result or {}).get("routed", []))
agent_cards = []
for key, meta in AGENT_METADATA.items():
    is_active = key in active_agent_keys
    status = "Answered your latest question" if is_active else "Ready when relevant"
    active_class = " is-active" if is_active else ""
    agent_cards.append(
        f"""
        <article class="agent-showcase-card{active_class}">
            <div class="agent-showcase-top">
                <span class="agent-showcase-icon">{escape(meta['icon'])}</span>
                <span class="agent-showcase-status">{status}</span>
            </div>
            <h3>{escape(meta['name'])}</h3>
            <p>{escape(meta['description'])}</p>
        </article>
        """
    )

st.markdown(
    f"""
    <section class="agent-showcase">
        <div class="agent-showcase-heading">
            <div>
                <h2>Meet your AI team</h2>
                <p>Relevant specialists are selected automatically and work in parallel.</p>
            </div>
            <span class="team-count">04 SPECIALISTS</span>
        </div>
        <div class="agent-showcase-grid">{''.join(agent_cards)}</div>
        <div class="agent-flow">
            <span>Question</span><b>→</b><span>Agent routing</span><b>→</b>
            <span>Specialist insights</span><b>→</b><span>One answer</span>
        </div>
    </section>
    """,
    unsafe_allow_html=True,
)

# Query Input
col1, col2 = st.columns([5, 1])
with col1:
    user_query = st.text_area(
        "Ask NEXORA anything...",
        placeholder="e.g. I'm a fresher from a tier-3 college. How do I get an internship and are there any government skill programs?",
        height=100,
        label_visibility="collapsed",
    )
with col2:
    st.markdown("<br>", unsafe_allow_html=True)
    submit = st.button("⚡ Ask")


# ─────────────────────────────────────────────
# Processing
# ─────────────────────────────────────────────
if submit and user_query.strip():
    with st.spinner(""):
        file_context = get_file_context(uploaded_file) if uploaded_file else ""

        # Check if this query is already cached
        cached_response = get_cached_response(user_query, file_context)

        if cached_response is not None:
            st.info("⚡ Loaded from Cache")
            st.session_state.last_result = cached_response
            st.rerun() 

        else:
            st.session_state.last_result = None
            intent_scores = detect_intent(user_query)
            routed_agent_keys = route_agents(intent_scores)
            if not routed_agent_keys:
                routed_agent_keys = ["career"]

            try:
                result = execute_query(
                    user_query,
                    file_context,
                    intent_scores,
                    routed_agent_keys,
                    AGENT_MAP,
                )
            except Exception:
                st.error(
                    "NEXORA couldn't complete your request because a processing "
                    "service failed. Please try again."
                )
            else:
                routed_agent_keys = result["routed"]

                # Log interaction to MongoDB
                response_data = {
                    "summary": result["final_response"],
                    "agents": [
                        agent.model_dump(mode="json")
                        for agent in result["synthesized"].responses
                    ]
                }
                try:
                    log_interaction(
                        user_id=st.session_state.user_id,
                        query=user_query,
                        response=response_data,
                    )
                except Exception:
                    pass

                st.session_state.history.append({
                    "query": user_query,
                    "agents": routed_agent_keys,
                    "response": result["final_response"],
                })
                st.session_state.last_result = {
                    key: value
                    for key, value in result.items()
                    if key != "synthesized"
                }

# ─────────────────────────────────────────────
# Display Results
# ─────────────────────────────────────────────
if st.session_state.last_result:
    result = st.session_state.last_result
    final_text = result.get("final_response", "")
    elapsed_time = result.get("elapsed", 0.0)
    used_agents = [
        AGENT_METADATA[key]["name"]
        for key in result.get("routed", [])
        if key in AGENT_METADATA
    ]
    agent_label = " · ".join(escape(name) for name in used_agents) or "NEXORA"

    st.markdown("### ✨ Your answer")
    st.markdown(
        f"<p class='answer-meta'>Handled by {agent_label} · {elapsed_time}s</p>",
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.markdown(final_text)

    with st.expander("🔍 See Agent Breakdown"):
        for res in result.get("agent_results", []):
            st.markdown(f"""
            <div class="agent-card">
                <div class="agent-card-header">🧬 {escape(str(res.get('agent', 'Unknown Agent')).upper(), quote=True)} AGENT (Confidence: {int(res.get('confidence', 0)*100)}%)</div>
                <strong>Recommendation:</strong> {escape(str(res.get('recommendation', '')), quote=True)}<br>
                <strong>Reasoning:</strong> {escape(str(res.get('reason', '')), quote=True)}<br>
                <span style='color:#ff6b6b;'><strong>Risk Assessment:</strong> {escape(str(res.get('risk', 'None')), quote=True)}</span>
            </div>
            """, unsafe_allow_html=True)
