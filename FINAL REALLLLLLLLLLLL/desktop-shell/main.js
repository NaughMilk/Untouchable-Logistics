const path = require('path');
const { app, BrowserWindow, dialog } = require('electron');
const log = require('electron-log');
const { startBackend, stopBackend, waitForBackend } = require('./start-backend');

let backendProcess = null;
let mainWindow = null;

process.on('uncaughtException', (err) => {
  log.error('Uncaught exception:', err);
});

process.on('unhandledRejection', (reason) => {
  log.error('Unhandled rejection:', reason);
});

const isWindows = process.platform === 'win32';

async function createWindow() {
  try {
    backendProcess = await startBackend({
      logger: log,
      appPath: app.getAppPath(),
      resourcesPath: process.resourcesPath
    });
    await waitForBackend({ logger: log });
  } catch (err) {
    log.error('Failed to start backend', err);
    dialog.showErrorBox('Backend Error', `Không thể khởi động dịch vụ Flask:\n${err.message}`);
    app.quit();
    return;
  }

  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    backgroundColor: '#121212',
    show: false,
    webPreferences: {
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js')
    }
  });

  mainWindow.on('ready-to-show', () => {
    mainWindow.show();
  });

  const startUrl = process.env.DESKTOP_APP_URL || 'http://127.0.0.1:5000';
  mainWindow.loadURL(startUrl);

  mainWindow.webContents.on('did-fail-load', (_event, _errorCode, errorDescription) => {
    log.error('Failed to load content:', errorDescription);
    dialog.showErrorBox('Load Error', `Không thể tải giao diện từ Flask backend.\nChi tiết: ${errorDescription}`);
  });

  mainWindow.on('closed', () => {
    mainWindow = null;
  });
}

async function shutdown() {
  if (mainWindow) {
    mainWindow.close();
    mainWindow = null;
  }
  await stopBackend({ processRef: backendProcess, logger: log });
}

app.on('ready', createWindow);

app.on('before-quit', async (event) => {
  event.preventDefault();
  try {
    await shutdown();
  } catch (err) {
    log.error('Error during shutdown:', err);
  } finally {
    app.exit();
  }
});

app.on('window-all-closed', () => {
  if (!isWindows) {
    app.quit();
  }
});

app.on('activate', () => {
  if (mainWindow === null) {
    createWindow();
  }
});


