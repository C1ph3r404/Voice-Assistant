# Voice Assistant Backend Development Workflow & Agent Instructions

This repository contains the backend server for a voice assistant running on Android, featuring both a text chat interface and a real-time duplex live conversation modeled after a phone call.

## Core Rules & Workflow

### 1. Mandatory Workflow Lifecycle
Every feature, change, and bug fix must follow this systematic cycle:
1. **Plan & Requirement Analysis**: Verify constraints, mobile network realities (low-latency, interruptions, reconnects), and LLM behavior (Ollama model formatting, `<think>` token filtering).
2. **Issue Logging in `docs/issues/`**:
   - Any bug, runtime issue, edge case, or failing test encountered during development MUST be recorded as an issue in `docs/issues/`.
   - Each issue file follows the format: `docs/issues/ISSUE-<id>-<slug>.md`.
   - Must contain: **Status** (`Fixed` / `Not Fixed`), **Commit Hash**, **Date**, **Severity**, **Description**, **Root Cause**, and **Resolution**.
   - Update `docs/issues/README.md` index.
3. **Implementation**:
   - Clean, modular Python code (FastAPI, WebSockets, asyncio, Pydantic).
   - Stream processing with real-time `<think>` tag suppression for voice/TTS readiness.
   - Live call interruption handling (user speech cancels in-flight LLM generation).
4. **Verification & Testing**:
   - Validate endpoints with automated tests (unit + integration).
   - Test against the running Ollama instance (`huggingface.co/empero-ai/Qwen3.8-2B-Distill-GGUF:Q4_K_M`).
5. **Git Commit Discipline**:
   - All code must be committed with detailed commit notes (Summary, Background/Motivation, Detailed Changes, Issue Reference).
   - Once committed, record the commit hash in the corresponding `docs/issues/` entry.

### 2. Live Conversation ("Phone Call") Specifications
- **Duplex Communication**: Low-latency WebSocket protocol.
- **Interruption Support**: If Android detects user speech while assistant is streaming response, the client sends an interrupt event or new transcript; backend immediately cancels the active generation task and resets turn state.
- **Sentence Chunking for TTS**: In addition to streaming raw tokens, parse tokens into complete natural sentences so Android TTS can speak sentence-by-sentence with minimal first-audio latency.
- **Thinking Tag Suppression**: Qwen distilled reasoning produces `<think>...</think>`. This must never be streamed to the user's speech synthesizer. It must be filtered or piped to a separate debug/thought stream.
- **Spoken-Style System Prompting**: For live calls, prompt the LLM to speak concisely, naturally, conversationally, and without markdown or code formatting.
