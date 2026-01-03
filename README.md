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

# 🛡️ Coverage & Claims Copilot

Auditable AI that answers "Am I covered?" using only policy clauses — refuses to hallucinate.

## Features

- 🔐 **User Authentication** - bcrypt password hashing
- 💾 **Data Persistence** - Policies survive refresh
- 🔒 **User Isolation** - Each user sees only their data
- 📋 **Audit Trail** - All queries logged
- 🤖 **Qwen2.5-72B** via HF Inference API

## Quick Start

1. **Create account** or login
2. **Get HF API token** (free): https://huggingface.co/settings/tokens
3. **Upload policy PDF** 
4. **Ask questions** - get cited answers

## Architecture

```
User Auth → Policy Upload → Persist PDF + Chunks
                               ↓
Query → Retrieve → HF API → Validate → Log → Response
```

## Storage

```
data/
├── app.db                     # SQLite: users, policies, logs
├── policies/{user_id}/*.pdf   # Isolated per user
├── chunks/{user_id}/*.json    # Clause JSON
└── vectorstore/               # ChromaDB
```

## Security

- ✅ bcrypt password hashing
- ✅ User-isolated file storage
- ✅ PII warning on upload
- ✅ Query audit logging
- ✅ Hard refusal policy
