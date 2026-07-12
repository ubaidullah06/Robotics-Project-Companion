import streamlit as st
from chatbot import ChatSession
from pid_lab import run_pid_lab, generate_pid_code
from engine.pid_engine import SYSTEM_PRESETS, TAU_HINTS
from engine.preset_descriptions import DESCRIPTIONS

st.set_page_config(page_title="Robotics Project Companion", page_icon="🤖", layout="centered")
st.markdown("""
<style>
    .stApp {
        background:
            repeating-linear-gradient(0deg, rgba(0,184,169,0.04) 0px, rgba(0,184,169,0.04) 1px, transparent 1px, transparent 40px),
            repeating-linear-gradient(90deg, rgba(0,184,169,0.04) 0px, rgba(0,184,169,0.04) 1px, transparent 1px, transparent 40px),
            #0E1420;
    }
    h1 { color: #00B8A9 !important; letter-spacing: 1px; border-bottom: 2px solid #00B8A9; padding-bottom: 10px; }
    p, span, label, .stMarkdown { color: #E8EDF4 !important; }
    [data-testid="stSidebar"] { background-color: #141C2B; border-right: 1px solid #1F2B3D; }
    [data-testid="stSidebar"] * { color: #E8EDF4 !important; }
    [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 { color: #00B8A9 !important; }
    .stChatMessage { border: 1px solid #1F2B3D; border-radius: 8px; background-color: #141C2B; }
    .stButton button { background-color: transparent; color: #00B8A9; border: 1px solid #00B8A9; border-radius: 5px; }
    .stButton button:hover { background-color: #00B8A9; color: #0E1420; }
    .mode-badge {
        display: inline-block; padding: 4px 12px; border-radius: 12px;
        border: 1px solid #00B8A9; color: #00B8A9; font-size: 0.8rem; margin-bottom: 12px;
    }
    .preset-hint { font-size: 0.82rem; color: #8FA3B8 !important; margin-top: -8px; margin-bottom: 12px; }
    .stSelectbox div, .stSelectbox span {
        background-color: #1B2434 !important;
        color: #E8EDF4 !important;
    }
    .stSelectbox svg { fill: #00B8A9 !important; }
    ul[data-testid="stSelectboxVirtualDropdown"] {
        background-color: #1B2434 !important;
    }
    ul[data-testid="stSelectboxVirtualDropdown"] li,
    ul[data-testid="stSelectboxVirtualDropdown"] li div {
        background-color: #1B2434 !important;
        color: #E8EDF4 !important;
    }
</style>
""", unsafe_allow_html=True)

st.title("🤖 Robotics Project Companion")
st.caption("Calculation-backed PID tuning — not LLM guessing.")

if "session" not in st.session_state:
    st.session_state.mode = "beginner"
    st.session_state.session = ChatSession(mode=st.session_state.mode)
    st.session_state.display_history = []

with st.sidebar:
    st.header("Settings")
    new_mode = st.radio("Explanation style", ["beginner", "professional"])
    if new_mode != st.session_state.mode:
        st.session_state.mode = new_mode
        st.session_state.session.mode = new_mode

    st.header("PID Tuning Lab")
    category = st.selectbox(
        "System type — not sure? Read the hint below each choice.",
        options=list(SYSTEM_PRESETS.keys()),
        format_func=lambda k: SYSTEM_PRESETS[k]["name"],
    )
    st.markdown(f'<p class="preset-hint">{DESCRIPTIONS[category]}</p>', unsafe_allow_html=True)

    tau = st.number_input(
        "Characteristic response time (seconds) — optional",
        min_value=0.05, max_value=60.0, value=1.0, step=0.1,
        help=TAU_HINTS[category],
    )
    st.markdown(f'<p class="preset-hint">{TAU_HINTS[category]} Leave at 1.0 if unsure.</p>', unsafe_allow_html=True)

    run_pid = st.button("Run PID Tuning")

st.markdown(f'<span class="mode-badge">Mode: {st.session_state.mode.upper()}</span>', unsafe_allow_html=True)

for msg in st.session_state.display_history:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

if run_pid:
    user_msg = f"Give me PID gains for the {SYSTEM_PRESETS[category]['name']} system (characteristic time {tau}s)."
    with st.chat_message("user"):
        st.markdown(user_msg)
    result = run_pid_lab(category, tau=tau)
    reply = st.session_state.session.send(user_msg, pid_category=category, tau=tau)
    with st.chat_message("assistant"):
        st.markdown(reply)
        with st.expander("📋 Ready-to-use PID code (Arduino/C++)"):
            st.code(generate_pid_code(result["gains"]), language="cpp")
    st.session_state.display_history.append({"role": "user", "content": user_msg})
    st.session_state.display_history.append({"role": "assistant", "content": reply})

user_input = st.chat_input("Ask about PID tuning, project setup, or debugging...")
if user_input:
    with st.chat_message("user"):
        st.markdown(user_input)
    reply = st.session_state.session.send(user_input)
    with st.chat_message("assistant"):
        st.markdown(reply)
    st.session_state.display_history.append({"role": "user", "content": user_input})
    st.session_state.display_history.append({"role": "assistant", "content": reply})
