const STORAGE_KEY = 'battlefield-mobile-client-config-v2';
const HISTORY_KEY = 'battlefield-mobile-client-history-v1';
const MAX_HISTORY = 6;

const PRESETS = [
  {
    id: 'full_sensor_drone_bleed',
    title: 'Full sensors',
    description: 'Drone threat, severe bleeding, silent-mode likely.',
    message: 'He is bleeding really bad what do I do',
    helper_id: 'soldier_001',
    casualty_id: 'casualty_001',
    raw_sensors: {
      casualty_wearable: {
        hr: 120, spo2: 94, sys_bp: 88, dia_bp: 56, rr: 28,
        orientation: 'prone', responsiveness: 'semi_conscious'
      },
      helper_wearable: { hr: 145, voice_stress: 0.8, response_latency_ms: 4500, gsr: 0.74 },
      audio: { frequencies: [7500, 8200], pattern: 'continuous_high', amplitude_db: 65 },
      visual: {
        wound_visible: true, wound_type: 'penetrating', wound_location: 'upper left thigh',
        bleeding_severity: 'severe', available_materials: ['clothing', 'belt'], helper_hands_occupied: true
      }
    }
  },
  {
    id: 'degraded_missing_sensors',
    title: 'Degraded sensors',
    description: 'Missing casualty wearable and visual feed.',
    message: 'I hear a drone and he is not responding clearly. What should I do first?',
    helper_id: 'soldier_001',
    casualty_id: 'casualty_001',
    raw_sensors: {
      helper_wearable: { hr: 132, voice_stress: 0.86, response_latency_ms: 5200, gsr: 0.81 },
      audio: { frequencies: [8200], pattern: 'continuous_high', amplitude_db: 62 }
    }
  },
  {
    id: 'verified_reference_naloxone',
    title: 'Naloxone card',
    description: 'Triggers the verified reference layer.',
    message: 'I found narcan in the bag. Give me the overdose steps.',
    helper_id: 'soldier_001',
    casualty_id: 'casualty_001',
    raw_sensors: {
      helper_wearable: { hr: 128, voice_stress: 0.82, response_latency_ms: 3800 },
      audio: { frequencies: [8200], pattern: 'continuous_high', amplitude_db: 62 }
    }
  }
];

let deferredInstallPrompt = null;
let activePresetId = null;

const el = {};

document.addEventListener('DOMContentLoaded', () => {
  bindElements();
  bindEvents();
  loadConfig();
  renderPresetButtons();
  renderHistory();
  updateNetworkState();
  syncModeChips();
  registerServiceWorker();
});

function bindElements() {
  [
    'primaryUrl', 'fallbackUrl', 'apiToken', 'requestMode', 'timeoutSeconds',
    'message', 'helperId', 'casualtyId', 'readingLevel', 'rawSensors',
    'networkChip', 'endpointChip', 'transportChip', 'demoChip', 'statusOutput', 'statusTag',
    'responseOutput', 'responseTag', 'historyList', 'historyTag', 'presetGrid', 'installBtn'
  ].forEach((id) => { el[id] = document.getElementById(id); });
  el.saveConfigBtn = document.getElementById('saveConfigBtn');
  el.checkStatusBtn = document.getElementById('checkStatusBtn');
  el.queryForm = document.getElementById('queryForm');
  el.clearBtn = document.getElementById('clearBtn');
  el.sendBtn = document.getElementById('sendBtn');
}

function bindEvents() {
  el.saveConfigBtn.addEventListener('click', () => {
    saveConfig();
    toast('Config saved on this device.');
  });
  el.checkStatusBtn.addEventListener('click', handleStatusCheck);
  el.queryForm.addEventListener('submit', handleQuerySubmit);
  el.clearBtn.addEventListener('click', clearQueryForm);
  window.addEventListener('online', updateNetworkState);
  window.addEventListener('offline', updateNetworkState);
  el.requestMode.addEventListener('change', () => {
    saveConfig();
    syncModeChips();
  });
  ['message', 'helperId', 'casualtyId', 'rawSensors'].forEach((id) => {
    el[id].addEventListener('input', () => {
      activePresetId = null;
    });
  });
  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault();
    deferredInstallPrompt = event;
    el.installBtn.classList.remove('hidden');
  });
  el.installBtn.addEventListener('click', async () => {
    if (!deferredInstallPrompt) return;
    deferredInstallPrompt.prompt();
    await deferredInstallPrompt.userChoice;
    deferredInstallPrompt = null;
    el.installBtn.classList.add('hidden');
  });
}

function defaultConfig() {
  return {
    primaryUrl: '',
    fallbackUrl: '',
    apiToken: '',
    requestMode: 'auto_demo',
    timeoutSeconds: 10,
  };
}

function loadConfig() {
  const raw = localStorage.getItem(STORAGE_KEY);
  let config = defaultConfig();
  if (raw) {
    try {
      config = { ...config, ...JSON.parse(raw) };
    } catch (error) {
      console.warn('Failed to parse saved config', error);
    }
  }
  config.requestMode = normalizeRequestMode(config.requestMode);
  el.primaryUrl.value = config.primaryUrl || '';
  el.fallbackUrl.value = config.fallbackUrl || '';
  el.apiToken.value = config.apiToken || '';
  el.requestMode.value = config.requestMode;
  el.timeoutSeconds.value = String(config.timeoutSeconds || 10);
  syncEndpointChip();
}

function normalizeRequestMode(mode) {
  if (mode === 'auto_with_offline_demo') return 'auto_demo';
  if (mode === 'offline') return 'offline_demo';
  const allowed = new Set(['primary', 'auto', 'offline_demo', 'auto_demo']);
  return allowed.has(mode) ? mode : 'auto_demo';
}

function currentConfig() {
  return {
    primaryUrl: normalizeBaseUrl(el.primaryUrl.value),
    fallbackUrl: normalizeBaseUrl(el.fallbackUrl.value),
    apiToken: el.apiToken.value.trim(),
    requestMode: normalizeRequestMode(el.requestMode.value),
    timeoutSeconds: Math.max(2, Number(el.timeoutSeconds.value || 10)),
  };
}

function saveConfig() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(currentConfig()));
  syncEndpointChip();
  syncModeChips();
}

function syncEndpointChip() {
  const { primaryUrl, fallbackUrl, requestMode } = currentConfig();
  if (requestMode === 'offline_demo') {
    el.endpointChip.textContent = 'Offline demo only';
    return;
  }
  if (!primaryUrl) {
    el.endpointChip.textContent = requestMode === 'auto_demo' ? 'No endpoint saved · demo fallback available' : 'No endpoint saved';
    return;
  }
  el.endpointChip.textContent = (requestMode === 'auto' || requestMode === 'auto_demo') && fallbackUrl
    ? `Primary: ${trimHost(primaryUrl)} · Fallback: ${trimHost(fallbackUrl)}`
    : `Endpoint: ${trimHost(primaryUrl)}`;
}

function syncModeChips() {
  const { requestMode } = currentConfig();
  const offlineReady = getOfflineDemoScenarios().length > 0;
  const modeLabels = {
    primary: 'Primary only',
    auto: 'Remote auto',
    offline_demo: 'Offline demo',
    auto_demo: 'Remote auto + demo'
  };
  el.transportChip.textContent = modeLabels[requestMode] || 'Remote API';
  el.demoChip.textContent = offlineReady ? 'Offline demo ready' : 'Offline demo unavailable';
  el.demoChip.className = `status-chip ${offlineReady ? 'online' : 'offline'}`;
}

function updateNetworkState() {
  const online = navigator.onLine;
  el.networkChip.textContent = online ? 'Network online' : 'Network offline';
  el.networkChip.className = `status-chip ${online ? 'online' : 'offline'}`;
}

function renderPresetButtons() {
  el.presetGrid.innerHTML = '';
  PRESETS.forEach((preset) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.innerHTML = `<strong>${escapeHtml(preset.title)}</strong><span>${escapeHtml(preset.description)}</span>`;
    button.addEventListener('click', () => applyPreset(preset));
    el.presetGrid.appendChild(button);
  });
}

function applyPreset(preset) {
  activePresetId = preset.id;
  el.message.value = preset.message;
  el.helperId.value = preset.helper_id || '';
  el.casualtyId.value = preset.casualty_id || '';
  el.rawSensors.value = JSON.stringify(preset.raw_sensors || {}, null, 2);
  toast(`Loaded preset: ${preset.title}`);
}

function clearQueryForm() {
  activePresetId = null;
  el.message.value = '';
  el.helperId.value = '';
  el.casualtyId.value = '';
  el.rawSensors.value = '';
}

async function handleStatusCheck() {
  saveConfig();
  setStatusPanel('Checking…', 'Loading connection status…', 'ok');
  try {
    const result = await requestWithFallback('/api/v1/battlefield/status', { method: 'GET' });
    const source = result.endpointLabel === 'offline-demo' ? 'Offline demo status' : `Connected via ${result.endpointLabel}`;
    setStatusPanel(source, JSON.stringify(result.payload, null, 2), 'ok');
  } catch (error) {
    setStatusPanel('Connection failed', error.message, 'error');
  }
}

function setStatusPanel(tagText, bodyText, tagKind = 'ok') {
  el.statusTag.textContent = tagText;
  el.statusTag.className = `mini-tag ${tagKind}`;
  el.statusOutput.textContent = bodyText;
  el.statusOutput.classList.remove('empty');
}

async function handleQuerySubmit(event) {
  event.preventDefault();
  saveConfig();

  let rawSensors = {};
  if (el.rawSensors.value.trim()) {
    try {
      rawSensors = JSON.parse(el.rawSensors.value);
    } catch (error) {
      renderResponseError(`Invalid raw sensors JSON: ${error.message}`);
      return;
    }
  }

  const payload = {
    message: el.message.value.trim(),
    helper_id: el.helperId.value.trim() || undefined,
    casualty_id: el.casualtyId.value.trim() || undefined,
    reading_level: el.readingLevel.value,
    raw_sensors: rawSensors,
  };

  if (!payload.message) {
    renderResponseError('Message is required.');
    return;
  }

  el.sendBtn.disabled = true;
  el.responseTag.textContent = 'Sending…';
  el.responseTag.className = 'mini-tag';
  el.responseOutput.innerHTML = '<div class="empty-state">Waiting for API response…</div>';

  try {
    const result = await requestWithFallback('/api/v1/battlefield/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    renderResponse(result.payload, result.endpointLabel);
    pushHistory(payload, result.payload, result.endpointLabel);
  } catch (error) {
    renderResponseError(error.message);
  } finally {
    el.sendBtn.disabled = false;
  }
}

async function requestWithFallback(path, options) {
  const config = currentConfig();
  const endpoints = buildEndpointPlan(config);

  let lastError = null;
  for (const endpoint of endpoints) {
    try {
      const payload = await fetchJson(`${endpoint.baseUrl}${path}`, options, config);
      el.transportChip.textContent = `Remote API · ${trimHost(endpoint.baseUrl)}`;
      return { payload, endpointLabel: endpoint.label };
    } catch (error) {
      lastError = new Error(`${endpoint.label} failed: ${error.message}`);
    }
  }

  if (allowsOfflineDemo(config.requestMode)) {
    const payload = buildOfflineDemoPayload(path, options, lastError);
    el.transportChip.textContent = 'Offline demo';
    return { payload, endpointLabel: 'offline-demo' };
  }

  if (!endpoints.length) {
    throw new Error('Primary API URL is required unless offline demo mode is enabled.');
  }
  throw lastError || new Error('Request failed.');
}

function buildEndpointPlan(config) {
  const endpoints = [];
  if (config.requestMode === 'offline_demo') return endpoints;
  if (config.primaryUrl) endpoints.push({ label: 'primary', baseUrl: config.primaryUrl });
  if ((config.requestMode === 'auto' || config.requestMode === 'auto_demo') && config.fallbackUrl) {
    endpoints.push({ label: 'fallback', baseUrl: config.fallbackUrl });
  }
  return endpoints;
}

function allowsOfflineDemo(requestMode) {
  return requestMode === 'offline_demo' || requestMode === 'auto_demo';
}

function buildOfflineDemoPayload(path, options, lastError) {
  if (path.includes('/status')) {
    return buildOfflineDemoStatus(lastError);
  }
  if (path.includes('/query')) {
    const payload = options?.body ? JSON.parse(options.body) : {};
    return buildOfflineDemoQueryResponse(payload, lastError);
  }
  throw new Error('Offline demo does not support this endpoint.');
}

function buildOfflineDemoStatus(lastError) {
  const data = getOfflineDemoData();
  return {
    ...(data.status || {}),
    transport: 'offline_demo',
    available_scenarios: getOfflineDemoScenarios().map(({ id, title, description }) => ({ id, title, description })),
    degraded_mode: true,
    last_remote_error: lastError ? lastError.message : null,
    checked_at: new Date().toISOString(),
  };
}

function buildOfflineDemoQueryResponse(requestPayload, lastError) {
  const scenario = selectOfflineDemoScenario(requestPayload);
  const response = cloneData(scenario.response || {});
  response.offline_demo = true;
  response.offline_demo_scenario = scenario.id;
  response.demo_title = scenario.title;
  const caveats = Array.isArray(response.caveats) ? response.caveats.slice() : [];
  caveats.unshift(`Offline demo scenario: ${scenario.title}.`);
  if (lastError) {
    caveats.push(`Remote path unavailable: ${lastError.message}.`);
  }
  response.caveats = caveats;
  return response;
}

function selectOfflineDemoScenario(requestPayload) {
  const scenarios = getOfflineDemoScenarios();
  if (!scenarios.length) {
    throw new Error('Offline demo data is missing.');
  }
  if (activePresetId) {
    const presetScenario = scenarios.find((scenario) => scenario.id === activePresetId);
    if (presetScenario) return presetScenario;
  }

  const normalized = normalizeFreeText(requestPayload.message || '');
  const rawSensors = requestPayload.raw_sensors || {};

  if (!rawSensors.casualty_wearable && !rawSensors.visual && (normalized.includes('drone') || normalized.includes('not responding'))) {
    return scenarios.find((scenario) => scenario.id === 'degraded_missing_sensors') || scenarios[0];
  }

  let best = null;
  for (const scenario of scenarios) {
    const keywords = Array.isArray(scenario.keywords) ? scenario.keywords : [];
    const score = keywords.reduce((count, keyword) => count + (normalized.includes(normalizeFreeText(keyword)) ? 1 : 0), 0);
    if (!best || score > best.score) {
      best = { scenario, score };
    }
  }

  if (best && best.score > 0) return best.scenario;
  return scenarios.find((scenario) => scenario.id === 'degraded_missing_sensors') || scenarios[0];
}

function getOfflineDemoData() {
  return window.BATTLEFIELD_OFFLINE_DEMO || { scenarios: [], status: {} };
}

function getOfflineDemoScenarios() {
  const data = getOfflineDemoData();
  return Array.isArray(data.scenarios) ? data.scenarios : [];
}

function cloneData(value) {
  return JSON.parse(JSON.stringify(value));
}

function normalizeFreeText(value) {
  return String(value || '')
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

async function fetchJson(url, options, config) {
  const headers = new Headers(options?.headers || {});
  headers.set('Accept', 'application/json');
  if (config.apiToken) {
    headers.set('Authorization', `Bearer ${config.apiToken}`);
  }

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), config.timeoutSeconds * 1000);
  try {
    const response = await fetch(url, { ...options, headers, signal: controller.signal });
    const text = await response.text();
    let payload = {};
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch (error) {
        throw new Error(`Non-JSON response from ${url}`);
      }
    }
    if (!response.ok) {
      throw new Error(payload.error || `${response.status} ${response.statusText}`);
    }
    return payload;
  } catch (error) {
    if (error.name === 'AbortError') {
      throw new Error(`Timed out after ${config.timeoutSeconds}s`);
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
  }
}

function renderResponse(data, endpointLabel) {
  const isReference = !!data.reference_card;
  const confidence = normalizeConfidence(data.sensor_confidence);
  const endpointText = endpointLabel === 'offline-demo' ? 'offline demo' : endpointLabel;
  const badges = [
    badge(isReference ? 'Verified reference' : 'Battlefield response', isReference ? 'success' : ''),
    badge(`Output: ${(data.output_mode || 'unknown').toUpperCase()}`, data.output_mode === 'silent' ? 'warning' : ''),
    badge(`Transport: ${endpointText}`, endpointLabel === 'offline-demo' ? 'warning' : ''),
  ];
  if (data.offline_demo) badges.push(badge('Canned offline result', 'warning'));
  if (data.uncertainty_state) badges.push(badge(`State: ${String(data.uncertainty_state).replace(/_/g, ' ')}`, 'warning'));
  if (data.drone_active) badges.push(badge('Drone active', 'danger'));
  if (data.critical_alert) badges.push(badge('Critical alert', 'danger'));
  if (Array.isArray(data.missing_inputs) && data.missing_inputs.length) badges.push(badge(`Missing: ${data.missing_inputs.length}`, 'warning'));
  if (Array.isArray(data.stale_inputs) && data.stale_inputs.length) badges.push(badge(`Stale: ${data.stale_inputs.length}`, 'warning'));

  const sections = [];
  sections.push(`
    <div class="response-body">${escapeHtml(data.response || '')}</div>
  `);

  sections.push(`
    <div class="metric-grid">
      ${metricCard('Sensor confidence', `${Math.round(confidence * 100)}%`, `
        <div class="progress-track"><div class="progress-fill" style="width:${Math.round(confidence * 100)}%"></div></div>
      `)}
      ${metricCard('Mode / CLAM', `${escapeHtml((data.output_mode || 'unknown').toUpperCase())} / ${escapeHtml((data.clam_complexity || 'unknown').toUpperCase())}`)}
      ${metricCard('Uncertainty state', escapeHtml(String(data.uncertainty_state || 'unknown').replace(/_/g, ' ')))}
      ${metricCard('Known inputs', String((data.known_inputs || []).length))}
      ${metricCard('Inferred inputs', String((data.inferred_inputs || []).length))}
    </div>
  `);

  const chipGroups = [];
  if (Array.isArray(data.known_inputs) && data.known_inputs.length) chipGroups.push(chipBlock('Known', data.known_inputs, 'success'));
  if (Array.isArray(data.inferred_inputs) && data.inferred_inputs.length) chipGroups.push(chipBlock('Inferred', data.inferred_inputs, 'warning'));
  if (Array.isArray(data.missing_inputs) && data.missing_inputs.length) chipGroups.push(chipBlock('Missing', data.missing_inputs, 'danger'));
  if (Array.isArray(data.stale_inputs) && data.stale_inputs.length) chipGroups.push(chipBlock('Stale', data.stale_inputs, 'danger'));
  if (chipGroups.length) sections.push(chipGroups.join(''));

  if (isReference) {
    sections.push(renderReferenceCard(data.reference_card));
  }

  if (Array.isArray(data.caveats) && data.caveats.length) {
    sections.push(listCard('Caveats', data.caveats, false));
  }
  if (Array.isArray(data.citations) && data.citations.length) {
    sections.push(renderCitations(data.citations));
  }

  el.responseTag.textContent = isReference ? 'Verified reference' : 'Response received';
  el.responseTag.className = `mini-tag ${isReference ? 'ok' : ''}`;
  el.responseOutput.innerHTML = `
    <article class="response-card">
      <div class="response-header">
        <div>
          <div class="response-title">${escapeHtml(isReference ? (data.reference_card?.title || 'Verified reference') : 'Battlefield response')}</div>
          <div class="badge-row">${badges.join('')}</div>
        </div>
      </div>
      ${sections.join('')}
    </article>
  `;
}

function renderReferenceCard(card) {
  const summary = card?.summary ? `<p class="help-text">${escapeHtml(card.summary)}</p>` : '';
  const steps = Array.isArray(card?.steps) ? card.steps : [];
  const cautions = Array.isArray(card?.cautions) ? card.cautions : [];
  return `
    <div class="list-card">
      <h3>${escapeHtml(card?.title || 'Verified reference card')}</h3>
      ${summary}
      ${steps.length ? `<ol>${steps.map((step) => `<li>${escapeHtml(step)}</li>`).join('')}</ol>` : ''}
      ${cautions.length ? `<div style="height:10px"></div><ul>${cautions.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>` : ''}
    </div>
  `;
}

function renderCitations(citations) {
  const items = citations.map((citation) => {
    const label = citation.source || 'Source';
    const quote = citation.quote || citation.relevance || '';
    const link = citation.url
      ? `<div><a href="${escapeAttribute(citation.url)}" target="_blank" rel="noreferrer">${escapeHtml(citation.url)}</a></div>`
      : '';
    return `<li><strong>${escapeHtml(label)}</strong><div>${escapeHtml(quote)}</div>${link}</li>`;
  }).join('');
  return `<div class="list-card"><h3>Source notes</h3><ul>${items}</ul></div>`;
}

function metricCard(label, value, extra = '') {
  return `
    <div class="metric">
      <div class="metric-label">${escapeHtml(label)}</div>
      <div class="metric-value">${escapeHtml(value)}</div>
      ${extra}
    </div>
  `;
}

function chipBlock(title, items, kind) {
  return `
    <div class="list-card">
      <h3>${escapeHtml(title)}</h3>
      <div class="chip-row">${items.map((item) => badge(item, kind)).join('')}</div>
    </div>
  `;
}

function listCard(title, items, ordered = false) {
  const tag = ordered ? 'ol' : 'ul';
  return `
    <div class="list-card">
      <h3>${escapeHtml(title)}</h3>
      <${tag}>${items.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</${tag}>
    </div>
  `;
}

function renderResponseError(message) {
  el.responseTag.textContent = 'Request failed';
  el.responseTag.className = 'mini-tag error';
  el.responseOutput.innerHTML = `<div class="list-card"><h3>Request failed</h3><div class="history-text">${escapeHtml(message)}</div></div>`;
}

function normalizeBaseUrl(value) {
  return (value || '').trim().replace(/\/$/, '');
}

function normalizeConfidence(value) {
  const numeric = Number(value);
  if (Number.isFinite(numeric)) {
    return Math.max(0, Math.min(1, numeric));
  }
  return 0;
}

function trimHost(url) {
  return url.replace(/^https?:\/\//, '').replace(/\/$/, '');
}

function badge(text, kind) {
  return `<span class="badge ${kind || ''}">${escapeHtml(text)}</span>`;
}

function pushHistory(requestPayload, responsePayload, endpointLabel) {
  const entry = {
    at: new Date().toISOString(),
    endpointLabel,
    requestMessage: requestPayload.message,
    responseText: responsePayload.response || '',
    outputMode: responsePayload.output_mode || 'unknown',
    verifiedReference: !!responsePayload.reference_card,
    droneActive: !!responsePayload.drone_active,
    offlineDemo: !!responsePayload.offline_demo,
  };
  const history = readHistory();
  history.unshift(entry);
  localStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(0, MAX_HISTORY)));
  renderHistory();
}

function readHistory() {
  const raw = localStorage.getItem(HISTORY_KEY);
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch (error) {
    return [];
  }
}

function renderHistory() {
  const history = readHistory();
  el.historyTag.textContent = `${history.length} items`;
  if (!history.length) {
    el.historyList.innerHTML = '<div class="history-item"><div class="history-text">No history on this device yet.</div></div>';
    return;
  }
  el.historyList.innerHTML = history.map((entry) => `
    <article class="history-item">
      <div class="history-meta">
        ${badge(formatShortDate(entry.at), '')}
        ${badge(entry.verifiedReference ? 'Verified reference' : 'Response', entry.verifiedReference ? 'success' : '')}
        ${badge(`Mode: ${(entry.outputMode || 'unknown').toUpperCase()}`, entry.outputMode === 'silent' ? 'warning' : '')}
        ${entry.droneActive ? badge('Drone active', 'danger') : ''}
        ${entry.offlineDemo ? badge('Offline demo', 'warning') : ''}
        ${badge(`Via: ${entry.endpointLabel}`, '')}
      </div>
      <div><strong>Query:</strong> ${escapeHtml(entry.requestMessage || '')}</div>
      <div class="history-text">${escapeHtml(entry.responseText || '')}</div>
    </article>
  `).join('');
}

function formatShortDate(isoString) {
  try {
    return new Date(isoString).toLocaleString();
  } catch (error) {
    return isoString;
  }
}

function toast(message) {
  el.statusTag.textContent = message;
  el.statusTag.className = 'mini-tag ok';
}

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function escapeAttribute(value) {
  return escapeHtml(value).replace(/`/g, '&#96;');
}

async function registerServiceWorker() {
  if (!('serviceWorker' in navigator)) return;
  try {
    await navigator.serviceWorker.register('./sw.js');
  } catch (error) {
    console.warn('Service worker registration failed', error);
  }
}
