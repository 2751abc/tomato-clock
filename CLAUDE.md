# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

- **Run the app**: `npm start` (starts Electron via `electron .`)
- **Install dependencies**: `npm install`

## Architecture

An Electron desktop app combining a Pomodoro timer with a calendar-based event manager. Follows a strict process separation model.

### Process model

- **Main process** (`main.js`): Creates the BrowserWindow with `contextIsolation: true`, `nodeIntegration: false`, `sandbox: true`. Handles all I/O via IPC handlers — events CRUD, settings, and native notifications. Data is persisted as JSON in `{userData}/schedule-pomodoro/` with atomic writes (write to `.tmp`, rename, with rotating backups of the previous file).
- **Preload** (`preload.js`): Only file with Node access in the renderer chain. Exposes `window.electronAPI` via `contextBridge.exposeInMainWorld` with five methods: `loadEvents`, `saveEvents`, `loadSettings`, `saveSettings`, `showNotification`.
- **Renderer** (`renderer/`): Plain HTML/CSS/JS loaded via `loadFile`. No bundler. Scripts must be loaded in dependency order (see `index.html` `<script>` tags):
  1. `date-utils.js` — pure date helpers operating on `YYYY-MM-DD` strings
  2. `storage.js` — thin wrapper over `window.electronAPI`
  3. `notifications.js` — in-app toast + delegates to main process for OS notifications
  4. `calendar.js` — `CalendarGrid` class, mini month calendar in the left panel
  5. `events.js` — `EventManager` class, CRUD with auto-persistence via `storage`
  6. `pomodoro.js` — `PomodoroTimer` class, state machine (`idle | running | paused | finished`) with drift-corrected countdown
  7. `app.js` — `App` orchestrator, wires modules together, handles all UI events and theme toggling

### Layout

Two-panel UI: left sidebar has the mini calendar (top) and Pomodoro timer (bottom); right side shows the selected date's event list and an inline editor form. Settings modal for Pomodoro durations, long break interval, and light/dark theme.

### Data flow

All data flows through `EventManager` and `App`. The renderer never touches `window.electronAPI` directly — only `storage.js` and `notifications.js` do. When events change, `App._refreshCalendar()` pushes updated event counts into `CalendarGrid` and re-renders the event list.

### `.npmrc`

Contains a custom npm mirror config. The `electron_mirror` line has a malformed value (URL repeated twice). If Electron download fails during `npm install`, fix that line to:
```
electron_mirror=https://npmmirror.com/mirrors/electron/
```
Or delete `.npmrc` to use the default npm registry and Electron download server.

### Security notes

- CSP in `index.html` restricts scripts to `'self'` and styles to `'self'` + `'unsafe-inline'`
- No `nodeIntegration` in the renderer; the only bridge is the narrow `electronAPI` in preload
- `.claude/settings.local.json` is gitignored (contains local tokens/config)
