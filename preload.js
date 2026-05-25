const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
  loadEvents: () => ipcRenderer.invoke('events:load'),
  saveEvents: (events) => ipcRenderer.invoke('events:save', events),
  loadSettings: () => ipcRenderer.invoke('settings:load'),
  saveSettings: (settings) => ipcRenderer.invoke('settings:save', settings),
  showNotification: (title, body) => ipcRenderer.invoke('notify:show', title, body),
});
