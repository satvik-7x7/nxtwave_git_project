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

A fully local, auditable AI system that answers "Am I covered?" using only policy clauses — and refuses to hallucinate.

## Features

- 📄 **PDF Policy Ingestion**: Upload insurance policies and extract clause-level segments
- 🔍 **Semantic Search**: Find relevant clauses using local embeddings
- 🤖 **Local LLM**: No external API calls - runs entirely on the Space
- ✅ **Validated Answers**: Every response is verified against source clauses
- 🚫 **Hard Refusal**: Refuses to answer when evidence is insufficient

## How to Use

1. Upload your insurance policy PDF
2. Ask a coverage question (e.g., "Is theft covered while traveling?")
3. Receive a clause-cited, validated answer

## Architecture

```
Policy PDF → Clause Chunking → Embeddings → Vector Store
                                                ↓
User Query → Retrieval → Generator → Validator → Response
                                          ↓
                                    FAIL → Hard Refusal
```
