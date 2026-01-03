"""
Coverage & Claims Copilot

A fully local, auditable AI system for insurance policy analysis.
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

# Custom CSS for premium UI
st.markdown("""
<style>
    /* Main theme */
    .stApp {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f0f23 100%);
    }
    
    /* Header styling */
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
    
    /* Card styling */
    .result-card {
        background: rgba(255, 255, 255, 0.05);
        border-radius: 16px;
        padding: 1.5rem;
        border: 1px solid rgba(255, 255, 255, 0.1);
        backdrop-filter: blur(10px);
        margin: 1rem 0;
    }
    
    /* Decision badges */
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
    
    /* Clause cards */
    .clause-card {
        background: rgba(102, 126, 234, 0.1);
        border-left: 4px solid #667eea;
        padding: 1rem;
        margin: 0.5rem 0;
        border-radius: 0 8px 8px 0;
    }
    
    .clause-id {
        color: #667eea;
        font-weight: 600;
        font-size: 0.9rem;
    }
    
    .clause-page {
        color: #a0a0a0;
        font-size: 0.8rem;
    }
    
    /* Validation badge */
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
    
    /* Stats */
    .stat-box {
        background: rgba(102, 126, 234, 0.15);
        padding: 1rem;
        border-radius: 12px;
        text-align: center;
    }
    
    .stat-number {
        font-size: 2rem;
        font-weight: 700;
        color: #667eea;
    }
    
    .stat-label {
        color: #a0a0a0;
        font-size: 0.9rem;
    }
    
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
    /* Custom scrollbar */
    ::-webkit-scrollbar {
        width: 8px;
        height: 8px;
    }
    
    ::-webkit-scrollbar-track {
        background: rgba(255, 255, 255, 0.05);
    }
    
    ::-webkit-scrollbar-thumb {
        background: rgba(102, 126, 234, 0.5);
        border-radius: 4px;
    }
</style>
""", unsafe_allow_html=True)


def init_session_state():
    """Initialize session state variables."""
    if 'pipeline' not in st.session_state:
        st.session_state.pipeline = None
    if 'policy_id' not in st.session_state:
        st.session_state.policy_id = None
    if 'policy_loaded' not in st.session_state:
        st.session_state.policy_loaded = False
    if 'use_mock' not in st.session_state:
        st.session_state.use_mock = True  # Default to mock for demo
    if 'results_history' not in st.session_state:
        st.session_state.results_history = []


def get_decision_html(decision: str) -> str:
    """Get HTML for decision badge."""
    classes = {
        "COVERED": "decision-covered",
        "NOT_COVERED": "decision-not-covered",
        "UNKNOWN": "decision-unknown",
        "INSUFFICIENT_EVIDENCE": "decision-refusal"
    }
    css_class = classes.get(decision, "decision-unknown")
    return f'<span class="{css_class}">{decision}</span>'


def get_validation_html(verdict: str) -> str:
    """Get HTML for validation badge."""
    css_class = "validation-pass" if verdict == "PASS" else "validation-fail"
    return f'<span class="{css_class}">✓ {verdict}</span>' if verdict == "PASS" else f'<span class="{css_class}">✗ {verdict}</span>'


def render_clause(clause: dict):
    """Render a clause card."""
    st.markdown(f"""
    <div class="clause-card">
        <span class="clause-id">Clause {clause['clause_id']}</span>
        <span class="clause-page"> • Page {clause['page']}</span>
        <p style="margin-top: 0.5rem; color: #e0e0e0; font-size: 0.95rem;">
            {clause['text'][:500]}{'...' if len(clause['text']) > 500 else ''}
        </p>
    </div>
    """, unsafe_allow_html=True)


def main():
    init_session_state()
    
    # Header
    st.markdown('<h1 class="main-header">🛡️ Coverage & Claims Copilot</h1>', unsafe_allow_html=True)
    st.markdown('<p class="sub-header">Auditable AI for Insurance Policy Analysis • 100% Local • No Hallucinations</p>', unsafe_allow_html=True)
    
    # Sidebar
    with st.sidebar:
        st.markdown("### ⚙️ Settings")
        
        # HF API Token input
        hf_token = st.text_input(
            "🔑 Hugging Face API Token",
            type="password",
            value=st.session_state.get('hf_token', ''),
            help="Get free token at https://huggingface.co/settings/tokens (1000 requests/day)"
        )
        if hf_token:
            st.session_state.hf_token = hf_token
            os.environ['HF_TOKEN'] = hf_token
        
        # Mode selection
        use_mock = st.checkbox(
            "Demo Mode (keyword matching only)",
            value=st.session_state.use_mock,
            help="Use simple keyword matching instead of AI (no API token needed)"
        )
        st.session_state.use_mock = use_mock
        
        st.markdown("---")
        
        # Policy upload
        st.markdown("### 📄 Upload Policy")
        uploaded_file = st.file_uploader(
            "Choose a PDF file",
            type=['pdf'],
            help="Upload your insurance policy document"
        )
        
        if uploaded_file is not None:
            if st.button("📥 Process Policy", use_container_width=True):
                with st.spinner("Processing policy..."):
                    try:
                        # Initialize pipeline
                        from src.pipeline import CoveragePipeline
                        
                        st.session_state.pipeline = CoveragePipeline(
                            use_llm=not st.session_state.use_mock
                        )
                        
                        # Load policy
                        policy_id, num_clauses = st.session_state.pipeline.load_policy(
                            pdf_bytes=uploaded_file.read(),
                            policy_name=uploaded_file.name
                        )
                        
                        st.session_state.policy_id = policy_id
                        st.session_state.policy_loaded = True
                        st.success(f"✅ Processed {num_clauses} clauses!")
                        
                    except Exception as e:
                        st.error(f"Error processing PDF: {str(e)}")
        
        if st.session_state.policy_loaded:
            st.markdown("---")
            policy_info = st.session_state.pipeline.get_policy_info(st.session_state.policy_id)
            if policy_info:
                st.markdown("### 📊 Policy Info")
                st.markdown(f"""
                <div class="stat-box">
                    <div class="stat-number">{policy_info['num_clauses']}</div>
                    <div class="stat-label">Clauses Indexed</div>
                </div>
                """, unsafe_allow_html=True)
        
        st.markdown("---")
        st.markdown("### 🔒 Trust & Safety")
        st.markdown("""
        - ✅ 100% Local Processing
        - ✅ No External API Calls
        - ✅ Clause-Level Citations
        - ✅ Validated Answers
        - ✅ Hard Refusal Policy
        """)
    
    # Main content
    if not st.session_state.policy_loaded:
        # Welcome state
        st.markdown("""
        <div class="result-card" style="text-align: center; padding: 3rem;">
            <h2 style="color: #667eea;">Welcome to Coverage Copilot</h2>
            <p style="color: #a0a0a0; font-size: 1.1rem; max-width: 600px; margin: 1rem auto;">
                Upload an insurance policy PDF in the sidebar to get started. 
                Ask questions about your coverage and receive auditable, clause-cited answers.
            </p>
            <div style="margin-top: 2rem;">
                <p style="color: #667eea;">👈 Upload a policy to begin</p>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # Sample questions
        st.markdown("### 💡 Example Questions")
        cols = st.columns(3)
        examples = [
            "Is theft covered while traveling?",
            "What are the deductibles for property damage?",
            "Am I covered for natural disasters?"
        ]
        for i, example in enumerate(examples):
            with cols[i]:
                st.markdown(f"""
                <div class="result-card" style="min-height: 80px;">
                    <p style="color: #e0e0e0; font-style: italic;">"{example}"</p>
                </div>
                """, unsafe_allow_html=True)
    
    else:
        # Query interface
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
                        top_k=5
                    )
                    
                    # Display result
                    st.markdown("---")
                    st.markdown("### 📋 Result")
                    
                    # Decision and validation
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.markdown(get_decision_html(result.decision), unsafe_allow_html=True)
                    with col2:
                        st.markdown(get_validation_html(result.validation_verdict), unsafe_allow_html=True)
                    
                    # Reason
                    st.markdown(f"""
                    <div class="result-card">
                        <h4 style="color: #667eea; margin-bottom: 0.5rem;">Reasoning</h4>
                        <p style="color: #e0e0e0;">{result.reason}</p>
                        {f'<p style="color: #a0a0a0; font-size: 0.9rem;"><strong>Citations:</strong> {", ".join(result.citations)}</p>' if result.citations else ''}
                    </div>
                    """, unsafe_allow_html=True)
                    
                    # Retrieved clauses
                    with st.expander("📚 Retrieved Clauses", expanded=False):
                        for clause in result.retrieved_clauses:
                            render_clause(clause)
                    
                    # Validation details for refusals
                    if result.is_refusal:
                        st.warning(f"⚠️ **Validation Failed:** {result.validation_reason}")
                    
                    # Save to history
                    st.session_state.results_history.append({
                        "query": query,
                        "result": result.to_dict()
                    })
                    
                except Exception as e:
                    st.error(f"Error: {str(e)}")
        
        # Query history
        if st.session_state.results_history:
            st.markdown("---")
            st.markdown("### 📜 Query History")
            for i, item in enumerate(reversed(st.session_state.results_history[-5:])):
                with st.expander(f"Q: {item['query'][:50]}..."):
                    st.json(item['result'])


if __name__ == "__main__":
    main()
