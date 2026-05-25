// Thin wrapper over the Electron IPC bridge exposed by preload.js

const storage = {
  async loadEvents() {
    return window.electronAPI.loadEvents();
  },

  async saveEvents(events) {
    return window.electronAPI.saveEvents(events);
  },

  async loadSettings() {
    return window.electronAPI.loadSettings();
  },

  async saveSettings(settings) {
    return window.electronAPI.saveSettings(settings);
  },
};
