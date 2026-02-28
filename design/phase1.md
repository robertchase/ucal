# Phase 1: Google Calendar-backed Week View

## Problem

I use Google Calendar and want a self-hosted web frontend with my own UI/UX,
using Google Calendar API v3 as the source of truth for all event data.

## Approach

- **Backend**: FastAPI proxies Google Calendar API, handles OAuth2
- **Frontend**: Plain HTML/CSS/JS week view
- **Auth**: OAuth2 web flow, single-user, tokens stored locally
- **Package**: `ucal`

## Architecture

```
Browser (HTML/JS) → FastAPI → Google Calendar API v3
```

## Phase 1 Scope

1. OAuth2 login flow (Google consent → token storage)
2. List calendars and events via API proxy
3. CSS Grid week view with event positioning
4. Week navigation (prev/next)
5. All-day event bar
6. Calendar color coding

## Out of Scope (Phase 2+)

- Event creation/editing/deletion
- Drag-and-drop rescheduling
- Hey-style event screening
- Multi-user support

## Setup

1. Google Cloud Console: create project, enable Calendar API
2. Create OAuth 2.0 "Web application" credentials
3. Authorized redirect URI: `http://127.0.0.1:8000/auth/callback`
4. Download credentials → `credentials.json` in project root
5. `uv run -m ucal.cli serve`
