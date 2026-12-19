const portField = document.getElementById('port');
const tokenField = document.getElementById('token');
const connectButton = document.getElementById('connectButton');
const disconnectButton = document.getElementById('disconnectButton');
const pairingForm = document.getElementById('pairingForm');
const statusTitle = document.getElementById('statusTitle');
const statusDescription = document.getElementById('statusDescription');
const statusDot = document.getElementById('statusDot');
const message = document.getElementById('message');

connectButton.addEventListener('click', connect);
disconnectButton.addEventListener('click', disconnect);
void loadConfig();

async function loadConfig() {
  const saved = await chrome.storage.local.get(['baseUrl', 'token', 'connected', 'lastState']);
  if (saved.baseUrl) {
    try {
      portField.value = new URL(saved.baseUrl).port || '57318';
    } catch (_error) {
      portField.value = '57318';
    }
  }
  tokenField.value = saved.token || '';
  if (saved.connected) {
    pairingForm.hidden = true;
    disconnectButton.hidden = false;
    if (saved.lastState === 'active') {
      setStatus('Monitoring active', 'The active website hostname is shared locally.', 'ready');
    } else if (saved.lastState === 'paused') {
      setStatus('Monitoring paused', 'No website activity is being recorded.', 'warning');
    } else if (saved.lastState === 'unavailable') {
      setStatus('Guardian is unavailable', 'Open Guardian and check the saved port and token.', 'warning');
    } else {
      setStatus('Paired with Guardian', 'Website tracking waits until monitoring is started.', 'ready');
    }
  }
}

async function connect() {
  message.textContent = '';
  const port = Number(portField.value);
  const token = tokenField.value.trim();
  if (!Number.isInteger(port) || port < 1 || port > 65535 || token.length < 32) {
    message.textContent = 'Enter the port and pairing token shown in Guardian Settings.';
    return;
  }

  connectButton.disabled = true;
  const granted = await chrome.permissions.request({
    permissions: ['tabs'],
    origins: ['http://127.0.0.1/*']
  });
  if (!granted) {
    connectButton.disabled = false;
    message.textContent = 'Guardian needs permission to read the active tab while monitoring is on.';
    return;
  }

  const baseUrl = `http://127.0.0.1:${port}`;
  try {
    const response = await fetch(`${baseUrl}/api/status`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: 'no-store',
      targetAddressSpace: 'loopback'
    });
    if (!response.ok) throw new Error('Pairing details were not accepted.');
    const status = await response.json();
    await chrome.storage.local.set({ baseUrl, token, connected: true, lastState: status.state });
    pairingForm.hidden = true;
    disconnectButton.hidden = false;
    chrome.runtime.sendMessage({ type: 'guardian-connect' });
    if (status.state === 'active') {
      setStatus('Monitoring active', 'The active website hostname is shared locally.', 'ready');
    } else {
      setStatus('Paired with Guardian', 'Website tracking waits until monitoring is started.', 'ready');
    }
  } catch (_error) {
    message.textContent = 'Could not connect. Check the details and allow local loopback access if your browser asks.';
  } finally {
    connectButton.disabled = false;
  }
}

async function disconnect() {
  await chrome.runtime.sendMessage({ type: 'guardian-disconnect' });
  pairingForm.hidden = false;
  disconnectButton.hidden = true;
  setStatus('Not connected', 'Pair with Guardian on this computer.', '');
  message.textContent = 'Disconnected. Website hostnames will no longer be shared.';
}

function setStatus(title, description, tone) {
  statusTitle.textContent = title;
  statusDescription.textContent = description;
  statusDot.className = `status-dot ${tone}`.trim();
}
