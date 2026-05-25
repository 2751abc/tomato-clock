// App — main orchestrator, bootstraps all modules and wires them together

class App {
  constructor() {
    this.calendar = null;
    this.pomodoro = null;
    this.eventManager = new EventManager();
    this.settings = null;
  }

  async init() {
    // Load persisted data
    const [events, settings] = await Promise.all([
      storage.loadEvents(),
      storage.loadSettings(),
    ]);
    this.eventManager.setEvents(events);
    this.settings = settings;

    // Init calendar
    this.calendar = new CalendarGrid(document.getElementById('calendar-container'));
    this.calendar.setEventCounts(this.eventManager.getEventCountsByDate());
    this.calendar.onDateSelected = (dateStr) => this._onDateSelected(dateStr);
    this.calendar.render();

    // Init pomodoro
    this.pomodoro = new PomodoroTimer(this.settings);
    this.pomodoro.onTick = (remaining, phase) => this._renderPomodoro();
    this.pomodoro.onPhaseEnd = (endedPhase, nextPhase) => this._onPomodoroPhaseEnd(endedPhase, nextPhase);
    this._renderPomodoro();

    // Apply theme
    this._applyTheme(this.settings.theme);

    // Render initial state
    this._onDateSelected(this.calendar.getSelectedDate());

    // Wire global events
    this._wireUI();
  }

  _onDateSelected(dateStr) {
    document.getElementById('selected-date-heading').textContent = formatDateReadable(dateStr);
    this._renderEventList(dateStr);
    this._hideEditor();
  }

  _renderEventList(dateStr) {
    const listEl = document.getElementById('event-list');
    const emptyEl = document.getElementById('empty-state');
    const events = this.eventManager.getByDate(dateStr);

    if (events.length === 0) {
      listEl.innerHTML = '';
      emptyEl.classList.remove('hidden');
    } else {
      emptyEl.classList.add('hidden');
      listEl.innerHTML = events.map(e => `
        <div class="event-card" data-id="${e.id}">
          <div class="event-time-badge">${formatTime(e.time)}</div>
          <div class="event-info">
            <div class="event-title">${escapeHtml(e.title)}</div>
            ${e.description ? `<div class="event-desc">${escapeHtml(e.description)}</div>` : ''}
          </div>
          <button class="btn-icon btn-delete" data-id="${e.id}" title="Delete event">&times;</button>
        </div>
      `).join('');

      // Click on event card -> edit
      listEl.querySelectorAll('.event-card').forEach(card => {
        card.addEventListener('click', (e) => {
          if (e.target.closest('.btn-delete')) return;
          const id = card.dataset.id;
          this._editEvent(id);
        });
      });

      // Delete button
      listEl.querySelectorAll('.btn-delete').forEach(btn => {
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          const id = btn.dataset.id;
          this._deleteEvent(id);
        });
      });
    }
  }

  _editEvent(id) {
    const event = this.eventManager.getById(id);
    if (!event) return;

    document.getElementById('editor-title').textContent = 'Edit Event';
    document.getElementById('event-id').value = event.id;
    document.getElementById('event-title').value = event.title;
    document.getElementById('event-date').value = event.date;
    document.getElementById('event-time').value = event.time || '';
    document.getElementById('event-desc').value = event.description || '';
    document.getElementById('event-editor').classList.remove('hidden');
  }

  async _deleteEvent(id) {
    const event = this.eventManager.getById(id);
    if (!event) return;
    if (!confirm(`Delete "${event.title}"?`)) return;

    await this.eventManager.delete(id);
    this._refreshCalendar();
    this._renderEventList(this.calendar.getSelectedDate());
  }

  _hideEditor() {
    document.getElementById('event-editor').classList.add('hidden');
    document.getElementById('event-id').value = '';
    document.getElementById('event-form').reset();
  }

  async _saveEvent(formData) {
    const id = formData.id;
    const data = {
      title: formData.title,
      date: formData.date,
      time: formData.time || null,
      description: formData.description || '',
    };

    if (id) {
      await this.eventManager.update(id, data);
    } else {
      await this.eventManager.add(data);
    }

    this._refreshCalendar();
    this._renderEventList(this.calendar.getSelectedDate());
    this._hideEditor();
  }

  _refreshCalendar() {
    this.calendar.setEventCounts(this.eventManager.getEventCountsByDate());
    this.calendar.render();
  }

  // === Pomodoro ===

  _renderPomodoro() {
    const container = document.getElementById('pomodoro-container');
    const p = this.pomodoro;
    const remaining = p.timeRemaining;
    const min = Math.floor(remaining / 60);
    const sec = remaining % 60;
    const display = `${String(min).padStart(2, '0')}:${String(sec).padStart(2, '0')}`;

    const phaseLabel = p.currentPhase === 'work' ? 'WORK' :
      p.currentPhase === 'longBreak' ? 'LONG BREAK' : 'BREAK';
    const phaseClass = p.currentPhase === 'work' ? 'phase-work' : 'phase-break';

    const isRunning = p.state === 'running';
    const isPaused = p.state === 'paused';
    const isIdle = p.state === 'idle' || p.state === 'finished';

    container.innerHTML = `
      <div class="pomodoro-panel">
        <h3 class="pomodoro-title">Pomodoro</h3>
        <div class="timer-display ${phaseClass}">
          <div class="timer-time">${display}</div>
          <div class="timer-phase">${phaseLabel}</div>
        </div>
        <div class="timer-controls">
          ${isRunning ? '<button id="btn-pause" class="btn btn-primary">Pause</button>' : ''}
          ${isPaused ? '<button id="btn-resume" class="btn btn-primary">Resume</button>' : ''}
          ${isIdle ? '<button id="btn-start" class="btn btn-primary">Start</button>' : ''}
          <button id="btn-reset" class="btn btn-secondary" ${isIdle && p.sessionCount === 0 ? 'disabled' : ''}>Reset</button>
        </div>
        <div class="session-info">Sessions: ${p.sessionCount}</div>
      </div>
    `;

    // Wire pomodoro buttons
    const btnStart = document.getElementById('btn-start');
    const btnPause = document.getElementById('btn-pause');
    const btnResume = document.getElementById('btn-resume');
    const btnReset = document.getElementById('btn-reset');

    if (btnStart) btnStart.addEventListener('click', () => { p.start(); this._renderPomodoro(); });
    if (btnPause) btnPause.addEventListener('click', () => { p.pause(); this._renderPomodoro(); });
    if (btnResume) btnResume.addEventListener('click', () => { p.resume(); this._renderPomodoro(); });
    if (btnReset) btnReset.addEventListener('click', () => { p.reset(); this._renderPomodoro(); });
  }

  async _onPomodoroPhaseEnd(endedPhase, nextPhase) {
    const endedLabel = endedPhase === 'work' ? 'Work session complete!' :
      endedPhase === 'longBreak' ? 'Long break over!' : 'Break over!';
    const nextLabel = nextPhase === 'work' ? 'Time to work!' :
      nextPhase === 'longBreak' ? 'Time for a long break.' : 'Time for a break!';

    await notifications.show('Pomodoro', `${endedLabel} ${nextLabel}`);
    this._renderPomodoro();
  }

  // === Theme ===

  _applyTheme(theme) {
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
      document.getElementById('btn-theme-light').classList.add('btn-secondary');
      document.getElementById('btn-theme-light').classList.remove('btn-primary');
      document.getElementById('btn-theme-dark').classList.add('btn-primary');
      document.getElementById('btn-theme-dark').classList.remove('btn-secondary');
    } else {
      document.documentElement.classList.remove('dark');
      document.getElementById('btn-theme-light').classList.add('btn-primary');
      document.getElementById('btn-theme-light').classList.remove('btn-secondary');
      document.getElementById('btn-theme-dark').classList.add('btn-secondary');
      document.getElementById('btn-theme-dark').classList.remove('btn-primary');
    }
  }

  async _toggleTheme(theme) {
    this.settings.theme = theme;
    await storage.saveSettings(this.settings);
    this._applyTheme(theme);
  }

  // === Settings ===

  _openSettings() {
    document.getElementById('setting-work').value = this.settings.workDuration;
    document.getElementById('setting-break').value = this.settings.breakDuration;
    document.getElementById('setting-long-break').value = this.settings.longBreakDuration;
    document.getElementById('setting-interval').value = this.settings.longBreakInterval;
    this._applyTheme(this.settings.theme);
    document.getElementById('settings-modal').classList.remove('hidden');
  }

  async _saveSettings() {
    this.settings.workDuration = parseInt(document.getElementById('setting-work').value) || 25;
    this.settings.breakDuration = parseInt(document.getElementById('setting-break').value) || 5;
    this.settings.longBreakDuration = parseInt(document.getElementById('setting-long-break').value) || 15;
    this.settings.longBreakInterval = parseInt(document.getElementById('setting-interval').value) || 4;

    await storage.saveSettings(this.settings);
    this.pomodoro.setSettings(this.settings);
    if (this.pomodoro.state === 'idle') {
      this._renderPomodoro();
    }
    document.getElementById('settings-modal').classList.add('hidden');
  }

  // === Wire all UI events ===

  _wireUI() {
    // Settings button
    document.getElementById('btn-settings').addEventListener('click', () => this._openSettings());

    // New event button
    document.getElementById('btn-new-event').addEventListener('click', () => {
      document.getElementById('editor-title').textContent = 'New Event';
      document.getElementById('event-id').value = '';
      document.getElementById('event-form').reset();
      document.getElementById('event-date').value = this.calendar.getSelectedDate();
      document.getElementById('event-editor').classList.remove('hidden');
    });

    // Event form submit
    document.getElementById('event-form').addEventListener('submit', (e) => {
      e.preventDefault();
      const formData = {
        id: document.getElementById('event-id').value,
        title: document.getElementById('event-title').value.trim(),
        date: document.getElementById('event-date').value,
        time: document.getElementById('event-time').value,
        description: document.getElementById('event-desc').value.trim(),
      };
      if (!formData.title || !formData.date) return;
      this._saveEvent(formData);
    });

    // Cancel button
    document.getElementById('btn-cancel').addEventListener('click', () => {
      this._hideEditor();
    });

    // Settings modal
    document.getElementById('btn-close-settings').addEventListener('click', () => {
      document.getElementById('settings-modal').classList.add('hidden');
    });
    document.getElementById('settings-modal').addEventListener('click', (e) => {
      if (e.target.id === 'settings-modal') {
        document.getElementById('settings-modal').classList.add('hidden');
      }
    });

    // Theme buttons
    document.getElementById('btn-theme-light').addEventListener('click', () => this._toggleTheme('light'));
    document.getElementById('btn-theme-dark').addEventListener('click', () => this._toggleTheme('dark'));

    // Save settings on change
    document.querySelectorAll('#settings-modal input').forEach(input => {
      input.addEventListener('change', () => this._saveSettings());
    });
  }
}

// === HTML escape helper ===

function escapeHtml(str) {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

// === Boot ===
const app = new App();
app.init().catch(console.error);
