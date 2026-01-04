"""
Coverage & Claims Copilot

A fully auditable AI system for insurance policy analysis.
With user authentication and data persistence.
"""

import streamlit as st
import json
import os
from pathlib import Path

# Page configuration
st.set_page_config(
    page_title="Coverage & Claims Copilot",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f0f23 100%);
    }
    
    .main-header {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 2.5rem;
        font-weight: 800;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    
    .sub-header {
        color: #a0a0a0;
        text-align: center;
        font-size: 1.1rem;
        margin-bottom: 2rem;
    }
    
    .result-card {
        background: rgba(255, 255, 255, 0.05);
        border-radius: 16px;
        padding: 1.5rem;
        border: 1px solid rgba(255, 255, 255, 0.1);
        backdrop-filter: blur(10px);
        margin: 1rem 0;
    }
    
    .decision-covered {
        background: linear-gradient(135deg, #00b894, #00cec9);
        color: white;
        padding: 0.5rem 1.5rem;
        border-radius: 30px;
        font-weight: 700;
        font-size: 1.2rem;
        display: inline-block;
    }
    
    .decision-not-covered {
        background: linear-gradient(135deg, #e74c3c, #c0392b);
        color: white;
        padding: 0.5rem 1.5rem;
        border-radius: 30px;
        font-weight: 700;
        font-size: 1.2rem;
        display: inline-block;
    }
    
    .decision-unknown {
        background: linear-gradient(135deg, #f39c12, #e67e22);
        color: white;
        padding: 0.5rem 1.5rem;
        border-radius: 30px;
        font-weight: 700;
        font-size: 1.2rem;
        display: inline-block;
    }
    
    .decision-refusal {
        background: linear-gradient(135deg, #636e72, #2d3436);
        color: white;
        padding: 0.5rem 1.5rem;
        border-radius: 30px;
        font-weight: 700;
        font-size: 1.2rem;
        display: inline-block;
    }
    
    .clause-card {
        background: rgba(102, 126, 234, 0.1);
        border-left: 4px solid #667eea;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 0 8px 8px 0;
    }
    
    .clause-id { color: #667eea; font-weight: 600; font-size: 0.9rem; }
    .clause-page { color: #a0a0a0; font-size: 0.8rem; }
    
    .validation-pass {
        background: #00b894;
        color: white;
        padding: 0.25rem 0.75rem;
        border-radius: 15px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    
    .validation-fail {
        background: #e74c3c;
        color: white;
        padding: 0.25rem 0.75rem;
        border-radius: 15px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    
    .stat-box {
        background: rgba(102, 126, 234, 0.15);
        padding: 1rem;
        border-radius: 12px;
        text-align: center;
    }
    
    .stat-number { font-size: 2rem; font-weight: 700; color: #667eea; }
    .stat-label { color: #a0a0a0; font-size: 0.9rem; }
    
    .pii-warning {
        background: rgba(231, 76, 60, 0.2);
        border: 1px solid #e74c3c;
        border-radius: 8px;
        padding: 1rem;
        margin: 1rem 0;
        color: #e74c3c;
    }
    
    .user-badge {
        background: rgba(102, 126, 234, 0.3);
        padding: 0.5rem 1rem;
        border-radius: 20px;
        color: white;
        font-size: 0.9rem;
    }
    
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
</style>
""", unsafe_allow_html=True)


def init_session_state():
    """Initialize session state."""
    defaults = {
        'user_id': None,
        'username': None,
        'pipeline': None,
        'policy_id': None,
        'hf_token': '',
        'use_mock': True,
        'results_history': []
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def show_login_page():
    """Show login/signup page."""
    st.markdown('<h1 class="main-header">🛡️ Coverage & Claims Copilot</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Secure Login Required</p>', unsafe_allow_html=True)
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.info("ℹ️ **Note:** Login is per browser tab. Your account and data persist across sessions.")
        
        st.markdown('<div class="result-card">', unsafe_allow_html=True)
        
        tab1, tab2 = st.tabs(["🔐 Login", "📝 Sign Up"])
        
        with tab1:
            with st.form("login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                submit = st.form_submit_button("Login", use_container_width=True)
                
                if submit:
                    if username and password:
                        from src.auth import authenticate, get_user
                        user_id = authenticate(username, password)
                        if user_id:
                            st.session_state.user_id = user_id
                            st.session_state.username = username
                            st.rerun()
                        else:
                            st.error("Invalid username or password")
                    else:
                        st.warning("Please enter username and password")
        
        with tab2:
            with st.form("signup_form"):
                new_username = st.text_input("Choose a username")
                new_password = st.text_input("Choose a password", type="password")
                confirm_password = st.text_input("Confirm password", type="password")
                signup = st.form_submit_button("Create Account", use_container_width=True)
                
                if signup:
                    if new_password != confirm_password:
                        st.error("Passwords do not match")
                    elif new_username and new_password:
                        from src.auth import create_user
                        success, message = create_user(new_username, new_password)
                        if success:
                            st.success(message + " Please login.")
                        else:
                            st.error(message)
                    else:
                        st.warning("Please fill in all fields")
        
        st.markdown('</div>', unsafe_allow_html=True)


def get_decision_html(decision: str) -> str:
    classes = {
        "COVERED": "decision-covered",
        "NOT_COVERED": "decision-not-covered",
        "UNKNOWN": "decision-unknown",
        "INSUFFICIENT_EVIDENCE": "decision-refusal"
    }
    css_class = classes.get(decision, "decision-unknown")
    return f'<span class="{css_class}">{decision}</span>'


def get_validation_html(verdict: str) -> str:
    css_class = "validation-pass" if verdict == "PASS" else "validation-fail"
    icon = "✓" if verdict == "PASS" else "✗"
    return f'<span class="{css_class}">{icon} {verdict}</span>'


def render_clause(clause: dict):
    st.markdown(f"""
    <div class="clause-card">
        <span class="clause-id">Clause {clause['clause_id']}</span>
        <span class="clause-page"> • Page {clause['page']}</span>
        <p style="margin-top: 0.5rem; color: #e0e0e0; font-size: 0.95rem;">
            {clause['text'][:500]}{'...' if len(clause['text']) > 500 else ''}
        </p>
    </div>
    """, unsafe_allow_html=True)


def show_main_app():
    """Show main application (for logged in users)."""
    # Header
    st.markdown('<h1 class="main-header">🛡️ Coverage & Claims Copilot</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Auditable AI for Insurance Policy Analysis</p>', unsafe_allow_html=True)
    
    # Sidebar
    with st.sidebar:
        # User info
        st.markdown(f"""
        <div class="user-badge">👤 {st.session_state.username}</div>
        """, unsafe_allow_html=True)
        
        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.user_id = None
            st.session_state.username = None
            st.session_state.pipeline = None
            st.session_state.policy_id = None
            st.rerun()
        
        st.markdown("---")
        st.markdown("### ⚙️ Settings")
        
        # HF API Token
        hf_token = st.text_input(
            "🔑 Hugging Face API Token",
            type="password",
            value=st.session_state.get('hf_token', ''),
            help="Get free token at huggingface.co/settings/tokens"
        )
        if hf_token:
            st.session_state.hf_token = hf_token
            os.environ['HF_TOKEN'] = hf_token
        
        # Mode selection
        use_mock = st.checkbox(
            "Demo Mode (no API needed)",
            value=st.session_state.use_mock,
            help="Use keyword matching instead of AI"
        )
        st.session_state.use_mock = use_mock
        
        st.markdown("---")
        st.markdown("### 📄 Your Policies")
        
        # Show user's existing policies
        from src.pipeline import CoveragePipeline
        
        if st.session_state.pipeline is None:
            st.session_state.pipeline = CoveragePipeline(
                use_llm=not st.session_state.use_mock,
                user_id=st.session_state.user_id
            )
        
        user_policies = st.session_state.pipeline.get_user_policies(st.session_state.user_id)
        
        if user_policies:
            for policy in user_policies:
                col1, col2 = st.columns([3, 1])
                with col1:
                    if st.button(f"📋 {policy['filename'][:20]}...", key=f"load_{policy['id']}", use_container_width=True):
                        st.session_state.pipeline.load_existing_policy(policy['id'], st.session_state.user_id)
                        st.session_state.policy_id = policy['id']
                        st.rerun()
                with col2:
                    if st.button("🗑️", key=f"del_{policy['id']}"):
                        st.session_state.pipeline.delete_policy(policy['id'], st.session_state.user_id)
                        if st.session_state.policy_id == policy['id']:
                            st.session_state.policy_id = None
                        st.rerun()
        else:
            st.caption("No policies uploaded yet")
        
        st.markdown("---")
        st.markdown("### 📤 Upload New Policy")
        
        # PII Warning
        st.markdown("""
        <div class="pii-warning">
            ⚠️ <strong>Privacy Warning</strong><br>
            Do not upload documents containing Aadhaar, PAN, or bank account numbers.
        </div>
        """, unsafe_allow_html=True)
        
        uploaded_file = st.file_uploader("Choose a PDF", type=['pdf'])
        
        if uploaded_file is not None:
            if st.button("📥 Process Policy", use_container_width=True):
                with st.spinner("Processing policy..."):
                    try:
                        # Re-initialize pipeline with correct LLM setting
                        st.session_state.pipeline = CoveragePipeline(
                            use_llm=not st.session_state.use_mock,
                            user_id=st.session_state.user_id
                        )
                        
                        policy_id, num_clauses = st.session_state.pipeline.load_policy(
                            pdf_bytes=uploaded_file.read(),
                            policy_name=uploaded_file.name,
                            user_id=st.session_state.user_id
                        )
                        
                        st.session_state.policy_id = policy_id
                        st.success(f"✅ Processed {num_clauses} clauses!")
                        st.rerun()
                        
                    except Exception as e:
                        st.error(f"Error: {str(e)}")
        
        st.markdown("---")
        st.markdown("### 🔒 Trust & Safety")
        st.markdown("""
        - ✅ User-Isolated Storage
        - ✅ Audit Trail Logging
        - ✅ Hard Refusal Policy
        - ✅ Password Hashing (bcrypt)
        """)
    
    # Main content
    if not st.session_state.policy_id:
        st.markdown("""
        <div class="result-card" style="text-align: center; padding: 3rem;">
            <h2 style="color: #667eea;">Select or Upload a Policy</h2>
            <p style="color: #a0a0a0;">
                Use the sidebar to upload a new policy or select an existing one.
            </p>
        </div>
        """, unsafe_allow_html=True)
    else:
        # Query interface
        policy_info = st.session_state.pipeline.get_policy_info(st.session_state.policy_id)
        if policy_info:
            st.markdown(f"**Active Policy:** {policy_info['name']} ({policy_info['num_clauses']} clauses)")
        
        st.markdown("### 🔍 Ask About Your Coverage")
        
        col1, col2 = st.columns([4, 1])
        with col1:
            query = st.text_input(
                "Your question",
                placeholder="e.g., Is water damage from flooding covered?",
                label_visibility="collapsed"
            )
        with col2:
            search_clicked = st.button("🔍 Search", use_container_width=True)
        
        if search_clicked and query:
            with st.spinner("Analyzing policy..."):
                try:
                    result = st.session_state.pipeline.query(
                        question=query,
                        policy_id=st.session_state.policy_id,
                        user_id=st.session_state.user_id,
                        top_k=5
                    )
                    
                    st.markdown("---")
                    st.markdown("### 📋 Result")
                    
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.markdown(get_decision_html(result.decision), unsafe_allow_html=True)
                    with col2:
                        st.markdown(get_validation_html(result.validation_verdict), unsafe_allow_html=True)
                    
                    st.markdown(f"""
                    <div class="result-card">
                        <h4 style="color: #667eea;">Reasoning</h4>
                        <p style="color: #e0e0e0;">{result.reason}</p>
                        {f'<p style="color: #a0a0a0;"><strong>Citations:</strong> {", ".join(result.citations)}</p>' if result.citations else ''}
                    </div>
                    """, unsafe_allow_html=True)
                    
                    with st.expander("📚 Retrieved Clauses"):
                        for clause in result.retrieved_clauses:
                            render_clause(clause)
                    
                    if result.is_refusal:
                        st.warning(f"⚠️ **Validation Failed:** {result.validation_reason}")
                    
                except Exception as e:
                    st.error(f"Error: {str(e)}")
        
        # Query history
        st.markdown("---")
        st.markdown("### 📜 Query History")
        history = st.session_state.pipeline.get_query_history(st.session_state.user_id, limit=10)
        if history:
            for item in history:
                with st.expander(f"{item['timestamp'][:16]} - {item['question'][:40]}..."):
                    st.write(f"**Decision:** {item['decision']}")
                    st.write(f"**Reason:** {item['reason']}")
                    st.write(f"**Policy:** {item.get('policy_name', item['policy_id'])}")
        else:
            st.caption("No queries yet")


def main():
    init_session_state()
    
    if st.session_state.user_id is None:
        show_login_page()
    else:
        show_main_app()


if __name__ == "__main__":
    main()
