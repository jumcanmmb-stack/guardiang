const ALARM_NAME = 'guardian-browser-heartbeat';
const HEARTBEAT_MINUTES = 0.5;

let pollRunning = false;
let lastPollStarted = 0;

chrome.runtime.onStartup.addListener(() => {
  void ensureHeartbeat();
});

chrome.runtime.onInstalled.addListener(() => {
  void ensureHeartbeat();
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM_NAME) void syncCurrentTab();
});

chrome.tabs.onActivated.addListener(() => void syncCurrentTab());
chrome.tabs.onUpdated.addListener((_tabId, changeInfo) => {
  if (changeInfo.status === 'complete' || changeInfo.url) {
    void syncCurrentTab();
  }
});

chrome.windows.onFocusChanged.addListener(() => void syncCurrentTab());

chrome.runtime.onMessage.addListener((message, _sender, sendResponse) => {
  if (message?.type === 'guardian-connect') {
    void ensureHeartbeat(true).then(() => sendResponse({ ready: true }));
    return true;
  } else if (message?.type === 'guardian-disconnect') {
    void disconnect().then(() => sendResponse({ disconnected: true }));
    return true;
  }
  return false;
});

async function ensureHeartbeat(runNow = false) {
  const { connected } = await chrome.storage.local.get('connected');
  if (!connected) return;
  await chrome.alarms.create(ALARM_NAME, { periodInMinutes: HEARTBEAT_MINUTES });
  if (runNow) await syncCurrentTab();
}

async function disconnect() {
  const config = await chrome.storage.local.get(['connected', 'baseUrl', 'token']);
  if (config.connected && config.baseUrl && config.token) {
    try {
      const response = await fetch(`${config.baseUrl}/api/status`, {
        headers: { Authorization: `Bearer ${config.token}` },
        cache: 'no-store',
        targetAddressSpace: 'loopback'
      });
      const status = response.ok ? await response.json() : null;
      if (status?.state === 'active') {
        await postHost(config, null);
      }
    } catch (_error) {
      // The browser extension does not persist request details or URLs.
    }
  }
  await chrome.alarms.clear(ALARM_NAME);
  await chrome.storage.local.set({ connected: false });
  await chrome.action.setBadgeText({ text: '' });
}

async function syncCurrentTab() {
  const now = Date.now();
  if (pollRunning || now - lastPollStarted < 1000) return;
  pollRunning = true;
  lastPollStarted = now;

  try {
    const config = await chrome.storage.local.get(['connected', 'baseUrl', 'token']);
    if (!config.connected || !config.baseUrl || !config.token) return;

    const response = await fetch(`${config.baseUrl}/api/status`, {
      headers: { Authorization: `Bearer ${config.token}` },
      cache: 'no-store',
      targetAddressSpace: 'loopback'
    });
    if (!response.ok) throw new Error('Guardian is unavailable');
    const status = await response.json();
    await chrome.storage.local.set({ lastState: status.state });
    if (status.state !== 'active') {
      await chrome.action.setBadgeText({ text: 'OFF' });
      return;
    }

    // Tab URL access is delayed until Guardian has confirmed active monitoring.
    const [tab] = await chrome.tabs.query({ active: true, lastFocusedWindow: true });
    const host = hostFromTabUrl(tab?.url);
    await postHost(config, host);
    await chrome.action.setBadgeText({ text: 'ON' });
  } catch (_error) {
    await chrome.storage.local.set({ lastState: 'unavailable' });
    await chrome.action.setBadgeText({ text: '?' });
  } finally {
    pollRunning = false;
  }
}

function hostFromTabUrl(rawUrl) {
  if (typeof rawUrl !== 'string') return null;
  try {
    const url = new URL(rawUrl);
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;
    return url.hostname.toLowerCase().replace(/\.$/, '') || null;
  } catch (_error) {
    return null;
  }
}

async function postHost(config, host) {
  const response = await fetch(`${config.baseUrl}/api/browser/activity`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${config.token}`,
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ host }),
    cache: 'no-store',
    targetAddressSpace: 'loopback'
  });
  if (!response.ok) throw new Error('Guardian did not accept the activity sample');
}
