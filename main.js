const { app, BrowserWindow, ipcMain, Notification } = require('electron');
const path = require('path');
const fs = require('fs');

let mainWindow;

function getDataDir() {
  const dataDir = path.join(app.getPath('userData'), 'schedule-pomodoro');
  if (!fs.existsSync(dataDir)) {
    fs.mkdirSync(dataDir, { recursive: true });
  }
  return dataDir;
}

function getBackupDir() {
  const backupDir = path.join(getDataDir(), 'backup');
  if (!fs.existsSync(backupDir)) {
    fs.mkdirSync(backupDir, { recursive: true });
  }
  return backupDir;
}

function atomicWrite(filePath, data) {
  const tmp = filePath + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(data, null, 2), 'utf-8');

  // Rotate backup if current file exists
  if (fs.existsSync(filePath)) {
    const backupDir = getBackupDir();
    const baseName = path.basename(filePath, '.json');
    const backupName = `${baseName}_${new Date().toISOString().replace(/[:.]/g, '-')}.json`;
    fs.copyFileSync(filePath, path.join(backupDir, backupName));

    // Keep only last 3 backups
    const backups = fs.readdirSync(backupDir)
      .filter(f => f.startsWith(baseName + '_'))
      .sort()
      .reverse();
    for (let i = 3; i < backups.length; i++) {
      fs.unlinkSync(path.join(backupDir, backups[i]));
    }
  }

  fs.renameSync(tmp, filePath);
}

function loadJSON(filePath) {
  if (!fs.existsSync(filePath)) return null;
  const raw = fs.readFileSync(filePath, 'utf-8');
  return JSON.parse(raw);
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1000,
    height: 680,
    minWidth: 800,
    minHeight: 560,
    title: 'Schedule Manager',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.loadFile(path.join(__dirname, 'renderer', 'index.html'));
}

// IPC Handlers
ipcMain.handle('events:load', () => {
  const filePath = path.join(getDataDir(), 'events.json');
  return loadJSON(filePath) || [];
});

ipcMain.handle('events:save', (_event, events) => {
  const filePath = path.join(getDataDir(), 'events.json');
  atomicWrite(filePath, events);
  return { ok: true };
});

ipcMain.handle('settings:load', () => {
  const filePath = path.join(getDataDir(), 'settings.json');
  return loadJSON(filePath) || {
    workDuration: 25,
    breakDuration: 5,
    longBreakDuration: 15,
    longBreakInterval: 4,
    autoStartBreaks: false,
    autoStartWork: false,
    theme: 'light',
  };
});

ipcMain.handle('settings:save', (_event, settings) => {
  const filePath = path.join(getDataDir(), 'settings.json');
  atomicWrite(filePath, settings);
  return { ok: true };
});

ipcMain.handle('notify:show', (_event, title, body) => {
  if (Notification.isSupported()) {
    const notification = new Notification({ title, body });
    notification.on('click', () => {
      if (mainWindow) {
        mainWindow.show();
        mainWindow.focus();
      }
    });
    notification.show();
  }
});

// App lifecycle
app.whenReady().then(() => {
  createWindow();

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

const gotTheLock = app.requestSingleInstanceLock();
if (!gotTheLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
}
