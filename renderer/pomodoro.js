// PomodoroTimer — state machine with drift-corrected countdown

class PomodoroTimer {
  constructor(settings) {
    this.settings = settings;
    this.state = 'idle'; // idle | running | paused | finished
    this.currentPhase = 'work'; // work | break | longBreak
    this.sessionCount = 0;
    this._remainingSeconds = 0;
    this._intervalId = null;
    this._startedAt = 0;
    this._expectedEnd = 0;
    this.onPhaseEnd = null; // callback(phase)
    this.onTick = null;     // callback(remaining, phase)
  }

  setSettings(settings) {
    this.settings = settings;
    if (this.state === 'idle') {
      this._remainingSeconds = this.settings.workDuration * 60;
    }
  }

  get phaseDuration() {
    if (this.currentPhase === 'work') return this.settings.workDuration * 60;
    if (this.currentPhase === 'longBreak') return this.settings.longBreakDuration * 60;
    return this.settings.breakDuration * 60;
  }

  get timeRemaining() {
    return this._remainingSeconds;
  }

  start() {
    if (this.state === 'running') return;
    if (this.state === 'idle' || this.state === 'finished') {
      this._remainingSeconds = this.phaseDuration;
    }
    this._startedAt = Date.now();
    this._expectedEnd = this._startedAt + this._remainingSeconds * 1000;
    this.state = 'running';
    this._intervalId = setInterval(() => this._tick(), 1000);
  }

  pause() {
    if (this.state !== 'running') return;
    clearInterval(this._intervalId);
    this._intervalId = null;
    this.state = 'paused';
  }

  resume() {
    if (this.state !== 'paused') return;
    this._startedAt = Date.now();
    this._expectedEnd = this._startedAt + this._remainingSeconds * 1000;
    this.state = 'running';
    this._intervalId = setInterval(() => this._tick(), 1000);
  }

  reset() {
    clearInterval(this._intervalId);
    this._intervalId = null;
    this.state = 'idle';
    this.currentPhase = 'work';
    this._remainingSeconds = this.settings.workDuration * 60;
    this.sessionCount = 0;
    if (this.onTick) this.onTick(this._remainingSeconds, this.currentPhase);
  }

  _tick() {
    const now = Date.now();
    this._remainingSeconds = Math.max(0, Math.round((this._expectedEnd - now) / 1000));
    if (this.onTick) this.onTick(this._remainingSeconds, this.currentPhase);

    if (this._remainingSeconds <= 0) {
      this._onPhaseEnd();
    }
  }

  _onPhaseEnd() {
    clearInterval(this._intervalId);
    this._intervalId = null;
    this.state = 'finished';

    const endedPhase = this.currentPhase;

    if (this.currentPhase === 'work') {
      this.sessionCount++;
      const isLongBreak = this.sessionCount % this.settings.longBreakInterval === 0;
      this.currentPhase = isLongBreak ? 'longBreak' : 'break';
    } else {
      this.currentPhase = 'work';
    }

    if (this.onPhaseEnd) this.onPhaseEnd(endedPhase, this.currentPhase);

    // Auto-start next phase or go idle
    if ((endedPhase === 'work' && this.settings.autoStartBreaks) ||
        (endedPhase !== 'work' && this.settings.autoStartWork)) {
      this._remainingSeconds = this.phaseDuration;
      this.start();
    } else {
      this._remainingSeconds = this.phaseDuration;
      this.state = 'idle';
    }
  }
}
