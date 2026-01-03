---
title: Coverage & Claims Copilot
emoji: 🛡️
colorFrom: indigo
colorTo: purple
sdk: streamlit
sdk_version: 1.28.0
app_file: app.py
pinned: true
license: mit
---

# Coverage & Claims Copilot

A fully auditable AI system that answers "Am I covered?" using only policy clauses — and refuses to hallucinate.

## 🚀 Quick Start

1. **Get a free Hugging Face API token** (1000 requests/day, no credit card):
   - Go to https://huggingface.co/settings/tokens
   - Create a new token with "Read" access
   - Copy the token

2. **Upload your insurance policy PDF**

3. **Paste your HF token** in the sidebar

4. **Ask coverage questions** and get clause-cited answers!

## Features

- 🤖 **Powered by Qwen2.5-72B** via HF Inference API (free tier)
- 📄 **PDF Policy Ingestion**: Clause-level extraction
- 🔍 **Semantic Search**: Find relevant clauses using embeddings
- ✅ **Validated Answers**: Rule-based verification
- 🚫 **Hard Refusal**: Refuses when evidence is insufficient
- 🔒 **Auditable**: Every answer cites specific clauses

## Architecture

```
Policy PDF → Clause Chunking → Embeddings → Vector Store
                                                ↓
User Query → Retrieval → HF API (Qwen 72B) → Validator → Response
                                                  ↓
                                            FAIL → Hard Refusal
```

## Tech Stack

- **LLM**: Qwen2.5-72B-Instruct (via HF Inference API)
- **Embeddings**: sentence-transformers (all-MiniLM-L6-v2)
- **Vector Store**: ChromaDB
- **PDF Processing**: PyMuPDF
- **UI**: Streamlit
