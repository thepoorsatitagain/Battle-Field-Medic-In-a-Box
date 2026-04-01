"""Battlefield-aware local web UI and HTTP API surface."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from ..api_security import load_remote_api_config, extract_api_token, cors_headers_for_origin
from ..battlefield.demo_scenarios import list_scenario_summaries, load_scenarios
from ..remote_client import RemoteAPIClient, choose_backend, load_remote_client_config, sanitize_backend_mode

try:
    from flask import Flask, render_template_string, request, jsonify
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False

logger = logging.getLogger("expert-in-a-box.ui")


def _json_response(payload, status_code=200):
    response = jsonify(payload)
    response.status_code = status_code
    return response


def _apply_profile(expert_app, reading_level: str):
    if reading_level:
        expert_app.profile.load({
            "reading_level": reading_level,
            "format_preference": "conversational"
        })


def _call_battlefield_query(expert_app, data):
    message = data.get('message', '')
    session_id = data.get('session_id')
    reading_level = data.get('reading_level', 'general')
    raw_sensors = data.get('raw_sensors') or {}
    helper_id = data.get('helper_id')
    casualty_id = data.get('casualty_id')

    _apply_profile(expert_app, reading_level)

    if helper_id:
        expert_app.identify_helper(helper_id)
    if casualty_id:
        expert_app.identify_casualty(casualty_id)

    return expert_app.battlefield_query(
        message=message,
        raw_sensors=raw_sensors,
        session_id=session_id,
    )


def _call_standard_query(expert_app, data):
    message = data.get('message', '')
    session_id = data.get('session_id')
    reading_level = data.get('reading_level', 'general')
    _apply_profile(expert_app, reading_level)
    return expert_app.query(message, session_id=session_id)


def _make_remote_api_response(payload):
    wrapped = {
        "api_version": "v1",
        "transport": "remote_http",
        **payload,
    }
    return jsonify(wrapped)


def _proxy_result(payload, requested_backend: str, resolved_backend: str, transport: str, fallback_note: Optional[str] = None):
    result = dict(payload or {})
    result["requested_backend"] = requested_backend
    result["resolved_backend"] = resolved_backend
    result["transport"] = transport
    if fallback_note:
        caveats = list(result.get("caveats", []))
        if fallback_note not in caveats:
            caveats.append(fallback_note)
        result["caveats"] = caveats
        result["backend_fallback_note"] = fallback_note
    return result


def _remote_summary(remote_status_payload):
    payload = dict(remote_status_payload or {})
    if payload.get("api_version"):
        payload.pop("api_version", None)
    return payload


HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Battlefield Expert V2 Console</title>
  <style>
    :root {
      --bg: #0b1020;
      --panel: #121936;
      --panel-2: #19213f;
      --border: #2b365d;
      --text: #ecf1ff;
      --muted: #98a6cf;
      --accent: #6ea8ff;
      --success: #27c281;
      --warning: #f3b43b;
      --danger: #ff5d6c;
      --chip: #243055;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: linear-gradient(180deg, #0a0f1b 0%, #0d1326 100%);
      color: var(--text);
      font-family: Inter, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      min-height: 100vh;
    }
    .shell {
      max-width: 1180px;
      margin: 0 auto;
      padding: 16px;
      display: grid;
      grid-template-columns: 360px minmax(0, 1fr);
      gap: 16px;
    }
    .panel {
      background: rgba(18, 25, 54, 0.96);
      border: 1px solid var(--border);
      border-radius: 18px;
      box-shadow: 0 12px 40px rgba(0,0,0,0.28);
    }
    .sidebar {
      padding: 16px;
      position: sticky;
      top: 16px;
      height: fit-content;
    }
    .content {
      min-height: calc(100vh - 32px);
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .header {
      padding: 18px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }
    .title-block h1 {
      margin: 0;
      font-size: 1.1rem;
      letter-spacing: 0.02em;
    }
    .title-block p {
      margin: 4px 0 0;
      font-size: 0.86rem;
      color: var(--muted);
    }
    .badge-row, .chip-row, .status-grid {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .badge, .chip {
      border-radius: 999px;
      padding: 6px 10px;
      font-size: 0.72rem;
      font-weight: 700;
      letter-spacing: 0.03em;
      text-transform: uppercase;
      display: inline-flex;
      align-items: center;
      gap: 6px;
    }
    .badge { background: var(--chip); color: var(--text); }
    .badge.mode-emergency { background: rgba(255,93,108,0.18); color: #ffd0d5; }
    .badge.mode-hybrid { background: rgba(243,180,59,0.18); color: #ffe3a5; }
    .badge.mode-education { background: rgba(110,168,255,0.18); color: #d6e6ff; }
    .badge.output-silent { background: rgba(255,93,108,0.18); color: #ffd0d5; }
    .badge.output-minimal { background: rgba(243,180,59,0.18); color: #ffe3a5; }
    .badge.output-verbal { background: rgba(39,194,129,0.18); color: #bdf4dd; }
    .badge.output-monitor { background: rgba(110,168,255,0.18); color: #d6e6ff; }
    .badge.reference { background: rgba(110,168,255,0.18); color: #d6e6ff; }
    .chip { background: var(--chip); color: var(--muted); text-transform: none; letter-spacing: 0; font-weight: 600; }
    .chip.known { color: #bdf4dd; }
    .chip.inferred { color: #ffe3a5; }
    .chip.missing, .chip.stale { color: #ffd0d5; }
    .section {
      margin-top: 16px;
    }
    .section h2 {
      margin: 0 0 10px;
      font-size: 0.84rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }
    .field { display: grid; gap: 6px; margin-bottom: 12px; }
    label { font-size: 0.82rem; color: var(--muted); }
    input, select, textarea, button {
      font: inherit;
    }
    input, select, textarea {
      width: 100%;
      background: var(--panel-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 13px;
    }
    textarea { min-height: 110px; resize: vertical; }
    .inline-two {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .toggle {
      display: flex;
      align-items: center;
      justify-content: space-between;
      background: var(--panel-2);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px 13px;
      margin-bottom: 12px;
    }
    .toggle span { font-size: 0.9rem; }
    .toggle input { width: auto; }
    .button-row {
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }
    button {
      border: none;
      border-radius: 12px;
      padding: 11px 14px;
      cursor: pointer;
      font-weight: 700;
    }
    .primary { background: var(--accent); color: #08101f; }
    .secondary { background: var(--panel-2); color: var(--text); border: 1px solid var(--border); }
    .chat {
      flex: 1;
      overflow: auto;
      padding: 0 16px 8px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .message {
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 14px;
      background: rgba(18, 25, 54, 0.94);
    }
    .message.user { background: rgba(25, 33, 63, 0.94); }
    .message-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 12px;
      margin-bottom: 10px;
    }
    .message-title {
      display: grid;
      gap: 6px;
    }
    .message-role {
      font-size: 0.82rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
    }
    .response-text {
      line-height: 1.58;
      white-space: pre-wrap;
    }
    .alert-banner {
      border-radius: 14px;
      padding: 12px 14px;
      font-weight: 700;
      margin-bottom: 12px;
      border: 1px solid rgba(255,255,255,0.08);
    }
    .alert-danger { background: rgba(255,93,108,0.14); color: #ffd0d5; }
    .alert-warning { background: rgba(243,180,59,0.14); color: #ffe3a5; }
    .confidence-card, .reference-card, .sources-card, .scenario-card {
      background: rgba(25, 33, 63, 0.76);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 12px 14px;
      margin-top: 12px;
    }
    .confidence-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 8px;
      font-size: 0.9rem;
      font-weight: 700;
    }
    .bar {
      width: 100%;
      height: 10px;
      background: #0d1326;
      border-radius: 999px;
      overflow: hidden;
      border: 1px solid var(--border);
      margin-bottom: 10px;
    }
    .bar-fill {
      height: 100%;
      background: linear-gradient(90deg, var(--danger), var(--warning), var(--success));
    }
    .meta-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-top: 10px;
    }
    .meta-card {
      background: rgba(9, 14, 28, 0.45);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 10px 12px;
    }
    .meta-card .label {
      font-size: 0.72rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
      margin-bottom: 4px;
    }
    .meta-card .value {
      font-size: 0.93rem;
      line-height: 1.4;
    }
    .bullet-list { margin: 10px 0 0; padding-left: 18px; }
    .bullet-list li { margin-bottom: 6px; line-height: 1.45; }
    .source-list { margin: 10px 0 0; padding-left: 18px; color: var(--muted); }
    .source-list a { color: #b7d2ff; }
    .composer {
      padding: 16px;
      display: grid;
      gap: 12px;
    }
    .footer-status {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      color: var(--muted);
      font-size: 0.82rem;
    }
    .loading {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      color: var(--muted);
    }
    .dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--accent);
      animation: pulse 1.2s infinite ease-in-out;
    }
    .dot:nth-child(2) { animation-delay: 0.15s; }
    .dot:nth-child(3) { animation-delay: 0.3s; }
    .status-panel { padding: 14px 16px; }
    .status-grid { gap: 10px; }
    .status-grid .meta-card { flex: 1 1 180px; }
    @keyframes pulse {
      0%, 80%, 100% { transform: scale(0.45); opacity: 0.55; }
      40% { transform: scale(1); opacity: 1; }
    }
    @media (max-width: 980px) {
      .shell { grid-template-columns: 1fr; }
      .sidebar { position: static; }
      .content { min-height: auto; }
    }
    @media (max-width: 700px) {
      .inline-two, .meta-grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="shell">
    <aside class="panel sidebar">
      <div class="title-block">
        <h1>Battlefield Expert V2</h1>
        <p>Battlefield console with local/remote switching, scenario loading, and uncertainty surfacing.</p>
      </div>

      <div class="section">
        <h2>Run Mode</h2>
        <div class="toggle">
          <span>Battlefield query path</span>
          <input type="checkbox" id="battlefield-mode" checked>
        </div>
        <div class="field">
          <label for="backend-mode">Connection target</label>
          <select id="backend-mode">
            <option value="auto" selected>Auto</option>
            <option value="local">Local only</option>
            <option value="remote">Remote only</option>
          </select>
        </div>
        <div class="field">
          <label for="reading-level">Reading level</label>
          <select id="reading-level">
            <option value="child">Child</option>
            <option value="teen">Teen</option>
            <option value="general" selected>General</option>
            <option value="technical">Technical</option>
            <option value="expert">Expert</option>
          </select>
        </div>
      </div>

      <div class="section">
        <h2>Demo Scenarios</h2>
        <div class="field">
          <label for="scenario-select">Scenario</label>
          <select id="scenario-select"></select>
        </div>
        <div class="button-row">
          <button class="secondary" id="load-scenario-button" type="button">Load scenario</button>
          <button class="secondary" id="clear-sensors-button" type="button">Clear sensors</button>
        </div>
        <div class="scenario-card" id="scenario-summary">No scenario loaded yet.</div>
      </div>

      <div class="section">
        <h2>Identities + Sensors</h2>
        <div class="inline-two">
          <div class="field">
            <label for="helper-id">Helper ID</label>
            <input id="helper-id" placeholder="soldier_001">
          </div>
          <div class="field">
            <label for="casualty-id">Casualty ID</label>
            <input id="casualty-id" placeholder="casualty_001">
          </div>
        </div>
        <div class="field">
          <label for="sensor-input">Raw sensor JSON</label>
          <textarea id="sensor-input" placeholder='{"audio": {"frequencies": [8200], "pattern": "continuous_high", "amplitude_db": 62}}'></textarea>
        </div>
      </div>
    </aside>

    <main class="content">
      <section class="panel">
        <div class="header">
          <div class="title-block">
            <h1>Battlefield Response Feed</h1>
            <p id="header-subtitle">Waiting for first query.</p>
          </div>
          <div class="badge-row" id="header-badges">
            <span class="badge mode-emergency" id="mode-badge">Emergency</span>
            <span class="badge output-verbal" id="output-badge">VERBAL</span>
          </div>
        </div>
        <div class="status-panel">
          <div class="status-grid">
            <div class="meta-card"><div class="label">LLM backend</div><div class="value" id="llm-status-text">Checking…</div></div>
            <div class="meta-card"><div class="label">Transport</div><div class="value" id="active-transport">local_runtime</div></div>
            <div class="meta-card"><div class="label">Resolved backend</div><div class="value" id="resolved-backend">local</div></div>
            <div class="meta-card"><div class="label">Remote target</div><div class="value" id="remote-target">Not configured</div></div>
          </div>
        </div>
      </section>

      <section class="panel chat" id="chat-area">
        <div class="message assistant">
          <div class="message-header">
            <div class="message-title">
              <div class="message-role">Assistant</div>
              <div class="badge-row">
                <span class="badge reference">Battlefield ready</span>
              </div>
            </div>
          </div>
          <div class="response-text">Use a named scenario or paste sensor JSON, then send a battlefield query. This UI will show threat alerts, output mode, confidence, and whether a deterministic verified-reference card was used.</div>
        </div>
      </section>

      <section class="panel composer">
        <div class="field">
          <label for="message-input">Message</label>
          <textarea id="message-input" placeholder="Describe the situation or ask for the next step."></textarea>
        </div>
        <div class="button-row">
          <button class="primary" id="send-button" type="button">Send</button>
        </div>
        <div class="footer-status" id="footer-status"></div>
      </section>
    </main>
  </div>

  <script>
    let sessionId = null;
    let scenarios = [];
    let currentScenarioId = null;
    let isLoading = false;

    const chatArea = document.getElementById('chat-area');
    const messageInput = document.getElementById('message-input');
    const sendButton = document.getElementById('send-button');
    const backendMode = document.getElementById('backend-mode');
    const readingLevel = document.getElementById('reading-level');
    const battlefieldMode = document.getElementById('battlefield-mode');
    const helperId = document.getElementById('helper-id');
    const casualtyId = document.getElementById('casualty-id');
    const sensorInput = document.getElementById('sensor-input');
    const scenarioSelect = document.getElementById('scenario-select');
    const scenarioSummary = document.getElementById('scenario-summary');
    const loadScenarioButton = document.getElementById('load-scenario-button');
    const clearSensorsButton = document.getElementById('clear-sensors-button');
    const modeBadge = document.getElementById('mode-badge');
    const outputBadge = document.getElementById('output-badge');
    const llmStatusText = document.getElementById('llm-status-text');
    const activeTransport = document.getElementById('active-transport');
    const resolvedBackend = document.getElementById('resolved-backend');
    const remoteTarget = document.getElementById('remote-target');
    const footerStatus = document.getElementById('footer-status');
    const headerSubtitle = document.getElementById('header-subtitle');

    function escapeHtml(value) {
      const div = document.createElement('div');
      div.textContent = value ?? '';
      return div.innerHTML;
    }

    function nl2br(value) {
      return escapeHtml(value || '').replace(/\n/g, '<br>');
    }

    function modeBadgeClass(mode) {
      return `badge mode-${(mode || 'education').toLowerCase()}`;
    }

    function outputBadgeClass(outputMode) {
      const normalized = (outputMode || 'verbal').toLowerCase();
      return `badge output-${normalized}`;
    }

    function renderChips(items, cssClass) {
      if (!items || !items.length) return '';
      return `<div class="chip-row">${items.map(item => `<span class="chip ${cssClass}">${escapeHtml(item)}</span>`).join('')}</div>`;
    }

    function renderCitations(citations) {
      if (!citations || !citations.length) return '';
      const items = citations.map(citation => {
        const source = escapeHtml(citation.source || 'Source');
        const note = citation.quote ? ` — ${escapeHtml(citation.quote)}` : '';
        const link = citation.url ? ` <a href="${escapeHtml(citation.url)}" target="_blank" rel="noreferrer">link</a>` : '';
        return `<li><strong>${source}</strong>${note}${link}</li>`;
      }).join('');
      return `<div class="sources-card"><div class="message-role">Sources</div><ol class="source-list">${items}</ol></div>`;
    }

    function renderReferenceCard(referenceCard) {
      if (!referenceCard) return '';
      const steps = Array.isArray(referenceCard.steps) ? referenceCard.steps : [];
      const cautions = Array.isArray(referenceCard.cautions) ? referenceCard.cautions : [];
      return `
        <div class="reference-card">
          <div class="message-role">Verified reference card</div>
          <div class="badge-row" style="margin-top:8px;">
            <span class="badge reference">${escapeHtml(referenceCard.title || referenceCard.id || 'Reference')}</span>
            <span class="badge">${escapeHtml(referenceCard.topic || 'topic')}</span>
          </div>
          <div class="response-text" style="margin-top:10px;">${escapeHtml(referenceCard.summary || '')}</div>
          ${steps.length ? `<ol class="bullet-list">${steps.map(step => `<li>${escapeHtml(step)}</li>`).join('')}</ol>` : ''}
          ${cautions.length ? `<div class="message-role" style="margin-top:10px;">Card cautions</div><ul class="bullet-list">${cautions.map(item => `<li>${escapeHtml(item)}</li>`).join('')}</ul>` : ''}
        </div>
      `;
    }

    function renderConfidenceBlock(data) {
      if (typeof data.sensor_confidence !== 'number' && !data.known_inputs && !data.missing_inputs) {
        return '';
      }
      const confidence = typeof data.sensor_confidence === 'number' ? Math.max(0, Math.min(1, data.sensor_confidence)) : 0;
      const percent = Math.round(confidence * 100);
      const uncertaintyState = String(data.uncertainty_state || 'unknown').replace(/_/g, ' ');
      return `
        <div class="confidence-card">
          <div class="confidence-top">
            <span>Sensor confidence</span>
            <span>${percent}% — ${escapeHtml(uncertaintyState)}</span>
          </div>
          <div class="bar"><div class="bar-fill" style="width:${percent}%;"></div></div>
          ${renderChips(data.known_inputs, 'known')}
          ${renderChips(data.inferred_inputs, 'inferred')}
          ${renderChips(data.missing_inputs, 'missing')}
          ${renderChips(data.stale_inputs, 'stale')}
        </div>
      `;
    }

    function renderAlerts(data) {
      const alerts = [];
      if (data.critical_alert) {
        alerts.push(`<div class="alert-banner alert-danger">Critical alert: ${escapeHtml(data.alert_message || 'Critical casualty state surfaced by sensors.')}</div>`);
      }
      if (data.drone_active) {
        alerts.push('<div class="alert-banner alert-warning">Drone-active environment detected. Silent/minimal output should be preferred.</div>');
      }
      return alerts.join('');
    }

    function renderMetaGrid(data) {
      const cards = [];
      if (data.module) cards.push(`<div class="meta-card"><div class="label">Module</div><div class="value">${escapeHtml(data.module)}</div></div>`);
      if (data.transport) cards.push(`<div class="meta-card"><div class="label">Transport</div><div class="value">${escapeHtml(data.transport)}</div></div>`);
      if (data.resolved_backend) cards.push(`<div class="meta-card"><div class="label">Backend</div><div class="value">${escapeHtml(data.resolved_backend)}</div></div>`);
      if (data.output_mode) cards.push(`<div class="meta-card"><div class="label">Output mode</div><div class="value">${escapeHtml(data.output_mode)}</div></div>`);
      if (data.clam_complexity) cards.push(`<div class="meta-card"><div class="label">CLAM complexity</div><div class="value">${escapeHtml(data.clam_complexity)}</div></div>`);
      return cards.length ? `<div class="meta-grid">${cards.join('')}</div>` : '';
    }

    function renderCaveats(data) {
      const caveats = Array.isArray(data.caveats) ? data.caveats : [];
      if (!caveats.length) return '';
      return `<div class="sources-card"><div class="message-role">Caveats</div><ul class="bullet-list">${caveats.map(item => `<li>${escapeHtml(item)}</li>`).join('')}</ul></div>`;
    }

    function addMessage(role, content, data = {}) {
      const wrapper = document.createElement('div');
      wrapper.className = `message ${role}`;

      const badges = [];
      if (data.reference_card) badges.push('<span class="badge reference">Verified reference</span>');
      if (data.output_mode) badges.push(`<span class="${outputBadgeClass(data.output_mode)}">${escapeHtml(data.output_mode)}</span>`);
      if (data.module) badges.push(`<span class="badge">${escapeHtml(data.module)}</span>`);
      if (data.transport) badges.push(`<span class="badge">${escapeHtml(data.transport)}</span>`);

      wrapper.innerHTML = `
        <div class="message-header">
          <div class="message-title">
            <div class="message-role">${role === 'user' ? 'Operator' : 'Assistant'}</div>
            <div class="badge-row">${badges.join('')}</div>
          </div>
        </div>
        ${renderAlerts(data)}
        <div class="response-text">${nl2br(content)}</div>
        ${renderReferenceCard(data.reference_card)}
        ${renderConfidenceBlock(data)}
        ${renderMetaGrid(data)}
        ${renderCaveats(data)}
        ${renderCitations(data.citations)}
      `;
      chatArea.appendChild(wrapper);
      chatArea.scrollTop = chatArea.scrollHeight;
    }

    function addLoading() {
      const wrapper = document.createElement('div');
      wrapper.className = 'message assistant';
      wrapper.id = 'loading-message';
      wrapper.innerHTML = `
        <div class="message-header"><div class="message-role">Assistant</div></div>
        <div class="loading"><span class="dot"></span><span class="dot"></span><span class="dot"></span><span>Processing battlefield query…</span></div>
      `;
      chatArea.appendChild(wrapper);
      chatArea.scrollTop = chatArea.scrollHeight;
    }

    function removeLoading() {
      const node = document.getElementById('loading-message');
      if (node) node.remove();
    }

    function updateStatus(status) {
      if (!status) return;
      const mode = status.mode || 'education';
      modeBadge.textContent = mode.toUpperCase();
      modeBadge.className = modeBadgeClass(mode);
      llmStatusText.textContent = status.llm_available ? `Connected (${escapeHtml(status.llm_backend || 'llm')})` : `Fallback mode (${escapeHtml(status.llm_backend || 'mock')})`;
      if (status.client) {
        backendMode.value = status.client.requested_backend || backendMode.value;
        activeTransport.textContent = status.client.transport || 'local_runtime';
        resolvedBackend.textContent = status.client.resolved_backend || 'local';
        remoteTarget.textContent = status.client.remote_base_url || 'Not configured';
      }
      if (status.battlefield) {
        const uncertainty = status.battlefield.uncertainty || {};
        const confidence = typeof uncertainty.overall_confidence === 'number' ? Math.round(uncertainty.overall_confidence * 100) : null;
        outputBadge.textContent = (status.battlefield.output_mode || 'verbal').toUpperCase();
        outputBadge.className = outputBadgeClass(status.battlefield.output_mode || 'verbal');
        const uncertaintyState = String(uncertainty.state || 'unknown').replace(/_/g, ' ');
        headerSubtitle.textContent = confidence === null
          ? 'Battlefield runtime ready. No sensor context yet.'
          : `Battlefield runtime ready. Last confidence ${confidence}% (${uncertaintyState}) with ${((uncertainty.missing_inputs || []).length)} missing input(s).`;
      }
      footerStatus.innerHTML = `
        <span>Remote configured: ${(status.client && status.client.remote_configured) ? 'yes' : 'no'}</span>
        <span>Allowed modes: ${(status.allowed_modes || []).join(', ')}</span>
      `;
    }

    async function fetchJson(url, options = undefined) {
      const response = await fetch(url, options);
      const data = await response.json();
      if (!response.ok) {
        const message = data.error || `Request failed (${response.status})`;
        throw new Error(message);
      }
      return data;
    }

    async function initScenarios() {
      try {
        scenarios = await fetchJson('/api/battlefield/scenarios');
      } catch (error) {
        scenarioSelect.innerHTML = '<option value="">Scenario list unavailable</option>';
        scenarioSummary.textContent = error.message;
        return;
      }
      if (!scenarios.length) {
        scenarioSelect.innerHTML = '<option value="">No scenarios found</option>';
        scenarioSummary.textContent = 'No named scenarios were found.';
        return;
      }
      scenarioSelect.innerHTML = scenarios.map(scenario => `<option value="${escapeHtml(scenario.id)}">${escapeHtml(scenario.title)}</option>`).join('');
      currentScenarioId = scenarios[0].id;
      renderScenarioSummary(scenarios[0]);
    }

    function renderScenarioSummary(scenario) {
      if (!scenario) {
        scenarioSummary.textContent = 'No scenario selected.';
        return;
      }
      currentScenarioId = scenario.id;
      const sensors = (scenario.sensor_sources || []).length ? scenario.sensor_sources.join(', ') : 'none';
      const missing = (scenario.missing_sensor_sources || []).length ? scenario.missing_sensor_sources.join(', ') : 'none';
      scenarioSummary.innerHTML = `
        <div class="message-role">${escapeHtml(scenario.title)}</div>
        <div class="response-text" style="margin-top:8px;">${escapeHtml(scenario.description || '')}</div>
        <ul class="bullet-list">
          <li><strong>Message:</strong> ${escapeHtml(scenario.message || '')}</li>
          <li><strong>Present sensors:</strong> ${escapeHtml(sensors)}</li>
          <li><strong>Missing sensors:</strong> ${escapeHtml(missing)}</li>
        </ul>
      `;
    }

    function applyScenario(scenario) {
      if (!scenario || !scenario.payload) return;
      battlefieldMode.checked = true;
      helperId.value = scenario.payload.helper_id || '';
      casualtyId.value = scenario.payload.casualty_id || '';
      messageInput.value = scenario.payload.message || '';
      sensorInput.value = JSON.stringify(scenario.payload.raw_sensors || {}, null, 2);
      renderScenarioSummary(scenario);
    }

    async function init() {
      const status = await fetchJson('/api/client/status').catch(() => null);
      updateStatus(status);
      await initScenarios();
    }

    async function sendMessage() {
      const message = messageInput.value.trim();
      if (!message || isLoading) return;
      isLoading = true;
      sendButton.disabled = true;
      addMessage('user', message, {
        module: battlefieldMode.checked ? 'battlefield' : 'standard',
        output_mode: battlefieldMode.checked ? 'pending' : null,
      });
      addLoading();
      try {
        const payload = {
          message,
          session_id: sessionId,
          reading_level: readingLevel.value,
          backend_mode: backendMode.value,
          battlefield: battlefieldMode.checked,
          helper_id: helperId.value.trim() || null,
          casualty_id: casualtyId.value.trim() || null,
        };
        if (battlefieldMode.checked && sensorInput.value.trim()) {
          payload.raw_sensors = JSON.parse(sensorInput.value);
        }
        const data = await fetchJson('/api/client/query', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload),
        });
        if (data.session_id) sessionId = data.session_id;
        removeLoading();
        addMessage('assistant', data.response || data.error || 'No response returned.', data);
        updateStatus(await fetchJson('/api/client/status?backend_mode=' + encodeURIComponent(backendMode.value)).catch(() => null));
        if (data.output_mode) {
          outputBadge.textContent = String(data.output_mode).toUpperCase();
          outputBadge.className = outputBadgeClass(data.output_mode);
        }
        headerSubtitle.textContent = data.reference_card
          ? `Verified reference path used: ${data.reference_card.title || data.reference_card.id}.`
          : 'Battlefield response generated with current sensor context.';
      } catch (error) {
        removeLoading();
        addMessage('assistant', error.message || 'Query failed.', {
          caveats: ['The query did not complete successfully.'],
          module: battlefieldMode.checked ? 'battlefield' : 'standard',
        });
      } finally {
        isLoading = false;
        sendButton.disabled = false;
        messageInput.focus();
      }
    }

    sendButton.addEventListener('click', sendMessage);
    messageInput.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
      }
    });
    scenarioSelect.addEventListener('change', () => {
      const scenario = scenarios.find(item => item.id === scenarioSelect.value);
      renderScenarioSummary(scenario);
    });
    loadScenarioButton.addEventListener('click', () => {
      const scenario = scenarios.find(item => item.id === scenarioSelect.value);
      applyScenario(scenario);
    });
    clearSensorsButton.addEventListener('click', () => {
      sensorInput.value = '';
      headerSubtitle.textContent = 'Sensor JSON cleared. You can now test degraded or manual inputs.';
    });

    init();
  </script>
</body>
</html>
'''


def create_app(expert_app):
    """Create Flask application."""
    if not FLASK_AVAILABLE:
        raise ImportError("Flask not installed. Run: pip install flask")

    app = Flask(__name__)
    app.config['SECRET_KEY'] = 'battlefield-expert-dev-key'
    remote_api = load_remote_api_config(Path(expert_app.config_dir))
    remote_client_config = load_remote_client_config(Path(expert_app.config_dir))
    remote_client = RemoteAPIClient(remote_client_config)

    def _local_status_payload():
        if hasattr(expert_app, 'get_battlefield_status'):
            return expert_app.get_battlefield_status()
        return expert_app.get_status()

    def _local_query_payload(data, battlefield: bool):
        if battlefield:
            if not hasattr(expert_app, 'battlefield_query'):
                return {"error": "Battlefield runtime not enabled for this app instance."}, 400
            return _call_battlefield_query(expert_app, data), 200
        return _call_standard_query(expert_app, data), 200

    def _client_status_payload(requested_backend: Optional[str] = None):
        payload = _local_status_payload()
        remote_health = remote_client.health() if remote_client_config.can_proxy_remote else None
        remote_ready = bool(remote_health and remote_health.ok)
        requested = sanitize_backend_mode(requested_backend, default=remote_client_config.resolved_default_backend)
        resolved = choose_backend(requested, remote_client_config, remote_ready)
        payload["client"] = {
            "requested_backend": requested,
            "resolved_backend": resolved,
            "transport": "remote_http" if resolved == "remote" else "local_runtime",
            "remote_configured": remote_client_config.can_proxy_remote,
            "remote_base_url": remote_client_config.normalized_base_url,
            "remote_health": {
                "ok": remote_ready,
                "status_code": remote_health.status_code,
                "error": remote_health.error,
            } if remote_health else {
                "ok": False,
                "status_code": None,
                "error": "Remote target not configured.",
            },
        }
        return payload

    def _client_query_proxy(data):
        requested = sanitize_backend_mode(data.get('backend_mode'), default=remote_client_config.resolved_default_backend)
        battlefield = bool(data.get('battlefield'))
        proxy_payload = {k: v for k, v in data.items() if k not in {'backend_mode', 'battlefield'}}

        if requested in {'auto', 'remote'} and remote_client_config.can_proxy_remote:
            remote_result = remote_client.query(proxy_payload, battlefield=battlefield)
            if remote_result.ok:
                return _proxy_result(
                    _remote_summary(remote_result.payload),
                    requested_backend=requested,
                    resolved_backend='remote',
                    transport='remote_http',
                ), 200
            if requested == 'remote':
                return _proxy_result(
                    {'error': remote_result.error or remote_result.payload.get('error', 'Remote query failed.')},
                    requested_backend=requested,
                    resolved_backend='remote',
                    transport='remote_http',
                ), remote_result.status_code

            local_payload, local_status = _local_query_payload(proxy_payload, battlefield=battlefield)
            return _proxy_result(
                local_payload,
                requested_backend=requested,
                resolved_backend='local',
                transport='local_runtime',
                fallback_note='Remote backend unavailable; used local runtime instead.',
            ), local_status

        local_payload, local_status = _local_query_payload(proxy_payload, battlefield=battlefield)
        return _proxy_result(
            local_payload,
            requested_backend=requested,
            resolved_backend='local',
            transport='local_runtime',
        ), local_status

    def require_remote_api_auth():
        if not remote_api.enabled:
            return _json_response({"error": "Remote API is disabled."}, 404)
        token = extract_api_token(request.headers)
        if not remote_api.is_authorized(token):
            return _json_response({"error": "Unauthorized"}, 401)
        return None

    @app.after_request
    def add_remote_api_headers(response):
        if request.path.startswith('/api/v1/'):
            for key, value in cors_headers_for_origin(request.headers.get('Origin'), remote_api.allowed_origins).items():
                response.headers[key] = value
        return response

    @app.route('/')
    def index():
        return render_template_string(HTML_TEMPLATE)

    @app.route('/api/status')
    def status():
        return jsonify(expert_app.get_status())

    @app.route('/api/client/status')
    def client_status():
        requested_backend = request.args.get('backend_mode')
        return jsonify(_client_status_payload(requested_backend=requested_backend))

    @app.route('/api/client/query', methods=['POST'])
    def client_query():
        data = request.get_json() or {}
        payload, status_code = _client_query_proxy(data)
        return jsonify(payload), status_code

    @app.route('/api/query', methods=['POST'])
    def query():
        data = request.get_json() or {}
        result = _call_standard_query(expert_app, data)
        return jsonify(result)

    @app.route('/api/mode', methods=['POST'])
    def switch_mode():
        data = request.get_json() or {}
        target_mode = data.get('mode')
        key = data.get('key')
        result = expert_app.switch_mode(target_mode, key)
        return jsonify(result)

    @app.route('/api/profile', methods=['POST'])
    def load_profile():
        data = request.get_json() or {}
        result = expert_app.profile.load(data)
        return jsonify({
            "success": result.valid,
            "error": result.error,
            "warnings": result.warnings
        })

    @app.route('/api/battlefield/status')
    def battlefield_status():
        if not hasattr(expert_app, 'get_battlefield_status'):
            return jsonify({"error": "Battlefield runtime not enabled for this app instance."}), 400
        return jsonify(expert_app.get_battlefield_status())

    @app.route('/api/battlefield/scenarios')
    def battlefield_scenarios():
        base_dir = Path(expert_app.base_dir)
        scenarios = list_scenario_summaries(base_dir)
        return jsonify(scenarios)

    @app.route('/api/battlefield/query', methods=['POST'])
    def battlefield_query():
        if not hasattr(expert_app, 'battlefield_query'):
            return jsonify({"error": "Battlefield runtime not enabled for this app instance."}), 400
        data = request.get_json() or {}
        result = _call_battlefield_query(expert_app, data)
        return jsonify(result)

    @app.route('/api/v1/health', methods=['GET', 'OPTIONS'])
    def remote_health():
        if request.method == 'OPTIONS':
            return ('', 204)
        if not remote_api.enabled:
            return _json_response({"error": "Remote API is disabled."}, 404)
        if not remote_api.allow_health_without_auth:
            auth_error = require_remote_api_auth()
            if auth_error is not None:
                return auth_error
        return _make_remote_api_response({
            "ok": True,
            "llm_backend": expert_app.get_status().get('llm_backend'),
            "offline_capable": True,
            "remote_api_enabled": True,
        })

    @app.route('/api/v1/status', methods=['GET', 'OPTIONS'])
    def remote_status():
        if request.method == 'OPTIONS':
            return ('', 204)
        auth_error = require_remote_api_auth()
        if auth_error is not None:
            return auth_error
        status = expert_app.get_battlefield_status() if hasattr(expert_app, 'get_battlefield_status') else expert_app.get_status()
        return _make_remote_api_response(status)

    @app.route('/api/v1/query', methods=['POST', 'OPTIONS'])
    def remote_query():
        if request.method == 'OPTIONS':
            return ('', 204)
        auth_error = require_remote_api_auth()
        if auth_error is not None:
            return auth_error
        data = request.get_json() or {}
        result = _call_standard_query(expert_app, data)
        return _make_remote_api_response(result)

    @app.route('/api/v1/battlefield/status', methods=['GET', 'OPTIONS'])
    def remote_battlefield_status():
        if request.method == 'OPTIONS':
            return ('', 204)
        auth_error = require_remote_api_auth()
        if auth_error is not None:
            return auth_error
        if not hasattr(expert_app, 'get_battlefield_status'):
            return _json_response({"error": "Battlefield runtime not enabled for this app instance."}, 400)
        return _make_remote_api_response(expert_app.get_battlefield_status())

    @app.route('/api/v1/battlefield/query', methods=['POST', 'OPTIONS'])
    def remote_battlefield_query():
        if request.method == 'OPTIONS':
            return ('', 204)
        auth_error = require_remote_api_auth()
        if auth_error is not None:
            return auth_error
        if not hasattr(expert_app, 'battlefield_query'):
            return _json_response({"error": "Battlefield runtime not enabled for this app instance."}, 400)
        data = request.get_json() or {}
        result = _call_battlefield_query(expert_app, data)
        return _make_remote_api_response(result)

    @app.route('/api/audit')
    def get_audit():
        event_types = request.args.get('types', '').split(',') if request.args.get('types') else None
        limit = int(request.args.get('limit', 100))
        events = expert_app.audit.query(event_types=event_types, limit=limit)
        return jsonify({"events": [e.to_dict() for e in events]})

    return app


def start_server(expert_app, host: str = "0.0.0.0", port: int = 8080):
    """Start the web server."""
    if not FLASK_AVAILABLE:
        logger.error("Flask not installed. Run: pip install flask")
        print("\n❌ Flask not installed.")
        print("Install with: pip install flask")
        return

    app = create_app(expert_app)
    remote_api = load_remote_api_config(Path(expert_app.config_dir))
    remote_client = load_remote_client_config(Path(expert_app.config_dir))
    print(f"\n🚀 Battlefield Expert V2 Web UI")
    print(f"   Open http://localhost:{port} in your browser")
    if remote_api.enabled:
        print(f"   Remote API health: http://localhost:{port}/api/v1/health")
        print("   Remote API auth: Bearer token or X-API-Key")
    if remote_client.can_proxy_remote:
        print(f"   Unified client target: {remote_client.normalized_base_url} ({remote_client.resolved_default_backend})")
    print(f"   Battlefield scenarios API: http://localhost:{port}/api/battlefield/scenarios")
    print(f"   Press Ctrl+C to stop\n")
    app.run(host=host, port=port, debug=False)
