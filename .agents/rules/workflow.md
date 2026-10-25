---
trigger: always_on
---

# Development & Bug Database Workflow Rules

## 1. Issue Tracking in `docs/issues/`
Whenever an error, bug, integration failure, or notable edge case is encountered:
1. Immediately create or update an issue markdown file under `docs/issues/` (e.g. `docs/issues/ISSUE-001-<short-title>.md`).
2. Populate the issue metadata:
   - **ID**: Sequential number (e.g., `ISSUE-001`)
   - **Title**: Clear summary of the defect
   - **Status**: `Fixed` or `Not Fixed`
   - **Commit Hash**: The git commit hash resolving the issue (or `Pending` until committed)
   - **Date**: ISO timestamp or date
   - **Component**: Subsystem affected (e.g., `ollama_service`, `ws_call`, `stream_parser`)
   - **Description**: What went wrong and how it manifested
   - **Root Cause**: Why the issue occurred
   - **Resolution & Fix**: How the fix works
   - **Prevention**: What measures prevent recurrence
3. Update `docs/issues/README.md` database index with the new issue entry.

## 2. Commit Message Standards
Every commit must provide a detailed message structured as follows:
```text
<type>(<scope>): <concise summary (imperative mood)>

## Why
Detailed explanation of why this change is necessary and the problem it solves.

## What
- List of specific technical changes made
- Architectural decisions and rationale

## Issues & Verification
- Fixes: ISSUE-XXX (or N/A)
- Tests ran and verified
```

## 3. Real-Time Voice/Call Architecture Constraints
- Phone call mode must be resilient to network jitter and user interruptions.
- Real-time token streaming must handle partial `<think>` markers across token boundaries without leaking internal thoughts to audio streams.
- The server must allow bidirectional cancellation when interrupted.
