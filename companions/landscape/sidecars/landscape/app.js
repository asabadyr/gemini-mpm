(() => {
  'use strict';

  const POLL_ACTIVE_MS = 1200;
  const POLL_IDLE_MS = 3500;
  const FRESHNESS_TICK_MS = 1000;
  const LIVE_STATUSES = new Set(['ACTIVE', 'WAITING_CHILDREN', 'STALLED', 'ERROR']);
  const STATUS_LABELS = {
    ACTIVE: 'Active', WAITING_CHILDREN: 'Waiting', STALLED: 'Stalled',
    ERROR: 'Error', DONE: 'Done', IDLE: 'Idle', KILLED: 'Killed',
  };

  const state = {
    scope: 'all', window: '6h', hideIdle: false,
    currentConvId: resolveCurrentConvId(),
    collapsedIds: new Set(), initializedRootIds: new Set(), expandedFinishedIds: new Set(),
    pollTimer: null, pollIntervalMs: POLL_IDLE_MS, freshnessTimer: null,
    activeController: null, reqSeq: 0, lastUpdatedAtMs: 0, liveLabelText: 'Live',
    lastTabTitle: null, noticeText: '', noticeTimer: null,
  };
  let lastCountsLine = '';
  let lastPayload = null;

  const dom = {
    liveIndicator: document.getElementById('live-indicator'),
    liveLabel: document.getElementById('live-label'),
    countActive: document.getElementById('count-active'),
    countWaiting: document.getElementById('count-waiting'),
    countStalled: document.getElementById('count-stalled'),
    countError: document.getElementById('count-error'),
    countFlows: document.getElementById('count-flows'),
    scopeAll: document.getElementById('scope-all'),
    scopeCurrent: document.getElementById('scope-current'),
    filterWindow: document.getElementById('filter-window'),
    filterActive: document.getElementById('filter-active'),
    btnRefresh: document.getElementById('btn-refresh'),
    statusLine: document.getElementById('status-line'),
    landscape: document.getElementById('landscape'),
  };

  const summaryEtaEl = el('span', 'badge eta-pill eta-summary');
  summaryEtaEl.id = 'summary-eta';
  summaryEtaEl.hidden = true;
  if (dom.liveIndicator?.parentNode?.insertBefore) {
    dom.liveIndicator.parentNode.insertBefore(summaryEtaEl, dom.liveIndicator);
  }

  function resolveCurrentConvId() {
    if (typeof window.sidecar?.conversationId === 'string' && window.sidecar.conversationId) {
      return window.sidecar.conversationId;
    }
    return new URLSearchParams(window.location.search).get('conversationId') || '';
  }

  function safeFetch(url, options) {
    return typeof window.sidecar?.fetch === 'function' ? window.sidecar.fetch(url, options) : fetch(url, options);
  }

  function parseRgbColor(raw) {
    if (typeof raw !== 'string') return null;
    const s = raw.trim().toLowerCase();
    const hex = /^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/.exec(s);
    if (hex) {
      const h = hex[1].length === 3 ? hex[1].split('').map((c) => c + c).join('') : hex[1];
      return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
    }
    const rgb = /^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,\s/]+([\d.]+))?\s*\)$/.exec(s);
    if (!rgb || (rgb[4] !== undefined && Number(rgb[4]) === 0)) return null;
    return [Number(rgb[1]), Number(rgb[2]), Number(rgb[3])];
  }

  function relativeLuminance([r, g, b]) {
    const ch = (v) => {
      const c = Math.max(0, Math.min(255, v)) / 255;
      return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b);
  }

  function syncThemeAttr(explicitBg) {
    const rootStyle = getComputedStyle(document.documentElement);
    const rgb = parseRgbColor(explicitBg) || parseRgbColor(rootStyle.getPropertyValue('--background'));
    const isDark = rgb
      ? relativeLuminance(rgb) < 0.35
      : Boolean(window.matchMedia?.('(prefers-color-scheme: dark)').matches);
    document.documentElement.dataset.theme = isDark ? 'dark' : 'light';
  }

  function formatAge(epochMs, nowMs) {
    if (!epochMs || epochMs <= 0) return '—';
    const diffSec = Math.max(0, Math.floor((nowMs - epochMs) / 1000));
    if (diffSec < 10) return 'just now';
    if (diffSec < 60) return `${diffSec}s ago`;
    const mins = Math.floor(diffSec / 60);
    if (mins < 60) return `${mins}m ago`;
    const hours = Math.floor(mins / 60);
    return hours < 48 ? `${hours}h ago` : `${Math.floor(hours / 24)}d ago`;
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function computePollInterval(summary) {
    return (summary?.active || 0) > 0 || (summary?.waiting || 0) > 0 ? POLL_ACTIVE_MS : POLL_IDLE_MS;
  }

  function formatUpdatedAgo(updatedAtMs, nowMs) {
    if (!updatedAtMs || updatedAtMs <= 0) return '';
    const sec = Math.max(0, Math.floor((nowMs - updatedAtMs) / 1000));
    if (sec < 60) return `updated ${sec}s ago`;
    const mins = Math.floor(sec / 60);
    return mins < 60 ? `updated ${mins}m ago` : `updated ${Math.floor(mins / 60)}h ago`;
  }

  function setLiveState(kind, label) {
    dom.liveIndicator.className = `live is-${kind}`;
    dom.liveLabel.textContent = label;
    state.liveLabelText = label;
    renderStatusLine();
  }

  function renderStatusLine() {
    if (state.noticeText) {
      dom.statusLine.textContent = state.noticeText;
      return;
    }
    const parts = [];
    if (state.lastUpdatedAtMs > 0) {
      parts.push(state.liveLabelText || 'Live');
      parts.push(formatUpdatedAgo(state.lastUpdatedAtMs, Date.now()));
    }
    if (lastCountsLine) parts.push(lastCountsLine);
    dom.statusLine.textContent = parts.join(' · ');
  }

  function setNotice(text) {
    state.noticeText = text;
    if (state.noticeTimer) clearTimeout(state.noticeTimer);
    renderStatusLine();
    if (text) {
      state.noticeTimer = setTimeout(() => { state.noticeText = ''; renderStatusLine(); }, 2600);
    }
  }

  function updateTabTitle(summary) {
    const activeCount = (summary.active || 0) + (summary.waiting || 0);
    const nextTitle = activeCount > 0 ? `Landscape (${activeCount})` : null;
    if (nextTitle === state.lastTabTitle) return;
    state.lastTabTitle = nextTitle;
    if (typeof window.sidecar?.ui?.setTabTitle === 'function') window.sidecar.ui.setTabTitle(nextTitle);
  }

  function initRootExpansion(flow) {
    if (state.initializedRootIds.has(flow.convId)) return;
    state.initializedRootIds.add(flow.convId);
    if (!flow.containsCurrent && !flow.hasAttention && !flow.hasSelfCheck) {
      state.collapsedIds.add(flow.convId);
    }
  }

  function handleOpenNode(convId) {
    if (typeof window.sidecar?.ui?.toggleConversation === 'function') {
      window.sidecar.ui.toggleConversation(convId);
      setNotice(`Opened ${convId.slice(0, 8)}`);
      return;
    }
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      navigator.clipboard.writeText(convId).then(
        () => setNotice(`Copied ID ${convId.slice(0, 8)}`),
        () => setNotice(`ID: ${convId.slice(0, 8)}`),
      );
      return;
    }
    setNotice(`ID: ${convId.slice(0, 8)}`);
  }

  function buildMetaLine(node, nowMs) {
    const meta = el('div', 'node-meta');
    meta.appendChild(el('span', 'meta-mono', node.convId.slice(0, 8)));
    if (node.model) meta.appendChild(el('span', '', node.model));
    meta.appendChild(el('span', '', `${node.stepCount} steps`));
    if (node.activeChildCount > 0) meta.appendChild(el('span', '', `${node.activeChildCount} active sub`));
    if (node.bgTaskCount > 0) meta.appendChild(el('span', '', `${node.bgTaskCount} bg`));
    if (node.errorCount > 0) meta.appendChild(el('span', '', `${node.errorCount} err`));
    if (node.lastToolName) meta.appendChild(el('span', 'meta-mono', node.lastToolName));
    meta.appendChild(el('span', '', formatAge(node.lastStepAt, nowMs)));
    return meta;
  }

  function buildDisclosure(node, hasChildren, isCollapsed) {
    if (!hasChildren) return el('span', 'disclosure-spacer');
    const toggle = el('button', 'disclosure-btn', isCollapsed ? '▸' : '▾');
    toggle.type = 'button';
    toggle.setAttribute('aria-expanded', String(!isCollapsed));
    toggle.setAttribute('aria-label', `${isCollapsed ? 'Expand' : 'Collapse'} ${node.label} (${node.children.length} children)`);
    toggle.addEventListener('click', (ev) => {
      ev.stopPropagation();
      if (state.collapsedIds.has(node.convId)) state.collapsedIds.delete(node.convId);
      else state.collapsedIds.add(node.convId);
      renderData(lastPayload);
    });
    return toggle;
  }

  function formatEtaTooltip(eta) {
    const parts = [];
    if (Number.isFinite(eta.elapsedMin)) parts.push(`${eta.elapsedMin}m elapsed`);
    if (eta.basis) parts.push(eta.basis);
    if (eta.confidence) parts.push(`${eta.confidence} conf`);
    if (eta.cal && Number.isFinite(eta.cal.samples) && eta.cal.samples > 0) {
      const mult = Number.isFinite(eta.cal.mult) ? eta.cal.mult.toFixed(2) : '1.00';
      const misses = Number.isFinite(eta.cal.misses) ? eta.cal.misses : 0;
      parts.push(`cal ×${mult} (n=${eta.cal.samples}, ${misses} ${misses === 1 ? 'miss' : 'misses'})`);
    }
    return parts.join(' · ');
  }

  function buildEtaPill(eta, extraClass) {
    const cls = ['badge', 'eta-pill'];
    if (eta.state === 'stalled') cls.push('eta-stalled');
    if (extraClass) cls.push(extraClass);
    const pill = el('span', cls.join(' '), eta.label);
    const tip = formatEtaTooltip(eta);
    if (tip) pill.title = tip;
    return pill;
  }

  function renderSummaryEta(eta) {
    if (!eta || !eta.label) {
      summaryEtaEl.hidden = true;
      summaryEtaEl.textContent = '';
      summaryEtaEl.title = '';
      return;
    }
    summaryEtaEl.hidden = false;
    summaryEtaEl.className = eta.state === 'stalled' ? 'badge eta-pill eta-stalled eta-summary' : 'badge eta-pill eta-summary';
    summaryEtaEl.textContent = eta.label;
    summaryEtaEl.title = formatEtaTooltip(eta);
  }

  function buildNodeTop(node, statusLabel) {
    const top = el('div', 'node-top');
    const dot = el('span', `status-dot status-${node.status}`);
    dot.setAttribute('aria-hidden', 'true');
    top.appendChild(dot);
    top.appendChild(el('span', 'node-label', node.label));
    if (node.isCurrent) top.appendChild(el('span', 'badge badge-current', 'Current'));
    if (node.engine && node.engine !== 'main') top.appendChild(el('span', 'badge badge-engine', node.engine));
    top.appendChild(el('span', `badge badge-status-${node.status}`, statusLabel));
    if (node.eta && node.eta.label) top.appendChild(buildEtaPill(node.eta));
    if (node.truncated) top.appendChild(el('span', 'badge badge-truncated', 'truncated'));
    if (node.selfCheckOpen) {
      top.appendChild(el('span', 'badge badge-selfcheck', node.selfCheckCycle ? `Self-check ${node.selfCheckCycle}` : 'Self-check'));
    }
    return top;
  }

  function buildNodeMainButton(node, nowMs, statusLabel) {
    const mainBtn = el('button', 'node-main');
    mainBtn.type = 'button';
    mainBtn.setAttribute('aria-label', `${node.label}, ${statusLabel}, ${node.engine}, ${node.stepCount} steps`);
    mainBtn.title = `${node.convId} · ${node.engine} · ${statusLabel} · ${node.stepCount} steps`;
    mainBtn.addEventListener('click', () => handleOpenNode(node.convId));
    mainBtn.appendChild(buildNodeTop(node, statusLabel));
    mainBtn.appendChild(buildMetaLine(node, nowMs));
    return mainBtn;
  }

  function isLiveOrAttention(node, depth = 0) {
    if (!node) return false;
    if (LIVE_STATUSES.has(node.status) || node.selfCheckOpen === true || node.isCurrent === true || node.containsCurrent === true) return true;
    if (depth >= 32 || !Array.isArray(node.children)) return false;
    return node.children.some((child) => isLiveOrAttention(child, depth + 1));
  }

  function formatFinishedLabel(children, isExpanded) {
    let done = 0, idle = 0, killed = 0;
    for (const c of children) {
      if (c.status === 'DONE') done += 1;
      else if (c.status === 'IDLE') idle += 1;
      else if (c.status === 'KILLED') killed += 1;
    }
    const parts = [];
    if (done > 0) parts.push(`${done} done`);
    if (idle > 0) parts.push(`${idle} idle`);
    if (killed > 0) parts.push(`${killed} killed`);
    return `${isExpanded ? '▾' : '▸'} ${children.length} finished${parts.length ? ` (${parts.join(', ')})` : ''}`;
  }

  function buildFinishedToggle(parentId, terminal, isExpanded) {
    const btn = el('button', 'finished-toggle', formatFinishedLabel(terminal, isExpanded));
    btn.type = 'button';
    btn.setAttribute('aria-expanded', String(isExpanded));
    btn.addEventListener('click', (ev) => {
      ev?.stopPropagation?.();
      if (state.expandedFinishedIds.has(parentId)) state.expandedFinishedIds.delete(parentId);
      else state.expandedFinishedIds.add(parentId);
      renderData(lastPayload);
    });
    return btn;
  }

  function buildNodeChildren(node, nowMs, depth) {
    const childBox = el('div', 'children');
    const live = [], terminal = [];
    for (const child of node.children) (isLiveOrAttention(child, depth + 1) ? live : terminal).push(child);
    for (const child of live) childBox.appendChild(buildNodeElement(child, nowMs, depth + 1));
    if (terminal.length > 0) {
      const expanded = state.expandedFinishedIds.has(node.convId);
      const group = el('div', 'finished-group');
      group.appendChild(buildFinishedToggle(node.convId, terminal, expanded));
      if (expanded) for (const child of terminal) group.appendChild(buildNodeElement(child, nowMs, depth + 1));
      childBox.appendChild(group);
    }
    return childBox;
  }

  function buildNodeElement(node, nowMs, depth) {
    const wrapper = el('div', 'node-wrap');
    const row = el('div', `node-row status-${node.status}`);
    if (node.isCurrent) row.classList.add('is-current-node');
    const hasChildren = Array.isArray(node.children) && node.children.length > 0;
    const isCollapsed = hasChildren && state.collapsedIds.has(node.convId);
    const statusLabel = STATUS_LABELS[node.status] || node.status;
    row.appendChild(buildDisclosure(node, hasChildren, isCollapsed));
    row.appendChild(buildNodeMainButton(node, nowMs, statusLabel));
    wrapper.appendChild(row);
    if (hasChildren && !isCollapsed && depth < 32) wrapper.appendChild(buildNodeChildren(node, nowMs, depth));
    return wrapper;
  }

  function renderData(payload) {
    if (!payload) return;
    lastPayload = payload;
    const summary = payload.summary || {};
    dom.countActive.textContent = String(summary.active || 0);
    dom.countWaiting.textContent = String(summary.waiting || 0);
    dom.countStalled.textContent = String(summary.stalled || 0);
    dom.countError.textContent = String(summary.error || 0);
    dom.countFlows.textContent = String(summary.flows || 0);
    renderSummaryEta(summary.eta);
    updateTabTitle(summary);

    const frag = document.createDocumentFragment();
    const flows = Array.isArray(payload.flows) ? payload.flows : [];
    const nowMs = payload.generatedAt || Date.now();
    if (flows.length === 0) {
      const msg = state.scope === 'current' ? 'No matching flow found for the current conversation.' : 'No agent flows match the current filters.';
      frag.appendChild(el('div', 'empty-state', msg));
    } else {
      for (const flow of flows) {
        initRootExpansion(flow);
        const card = el('article', 'flow-card');
        if (flow.containsCurrent) card.classList.add('is-current-flow');
        if (flow.status === 'ERROR') card.classList.add('is-error-flow');
        card.appendChild(buildNodeElement(flow, nowMs, 0));
        frag.appendChild(card);
      }
    }
    dom.landscape.replaceChildren(frag);
    state.pollIntervalMs = computePollInterval(summary);
    lastCountsLine = `${summary.totalNodes || 0} agents across ${summary.flows || 0} flows`;
    renderStatusLine();
  }

  function buildApiUrl() {
    const params = new URLSearchParams({ scope: state.scope, window: state.window, hideIdle: state.hideIdle ? '1' : '0' });
    if (state.currentConvId) params.set('conversationId', state.currentConvId);
    return `/api/landscape?${params.toString()}`;
  }

  function clearPollTimer() {
    if (state.pollTimer) {
      clearTimeout(state.pollTimer);
      state.pollTimer = null;
    }
  }

  function stopFreshnessTimer() {
    if (state.freshnessTimer !== null && typeof clearInterval === 'function') {
      clearInterval(state.freshnessTimer);
    }
    state.freshnessTimer = null;
  }

  function startFreshnessTimer() {
    if (document.hidden || state.freshnessTimer !== null || typeof setInterval !== 'function') return;
    state.freshnessTimer = setInterval(renderStatusLine, FRESHNESS_TICK_MS);
  }

  function scheduleNextPoll() {
    clearPollTimer();
    if (document.hidden) {
      stopFreshnessTimer();
      setLiveState('paused', 'Paused');
      return;
    }
    state.pollTimer = setTimeout(() => {
      state.pollTimer = null;
      refresh();
    }, state.pollIntervalMs);
  }

  async function refresh() {
    const seq = ++state.reqSeq;
    if (state.activeController) state.activeController.abort();
    const controller = new AbortController();
    state.activeController = controller;
    try {
      const res = await safeFetch(buildApiUrl(), { method: 'GET', cache: 'no-store', signal: controller.signal });
      if (seq !== state.reqSeq || controller.signal.aborted) return;
      if (!res.ok) { setLiveState('error', `HTTP ${res.status}`); return; }
      const data = await res.json();
      if (seq !== state.reqSeq || controller.signal.aborted) return;
      state.lastUpdatedAtMs = Date.now();
      renderData(data);
      setLiveState('live', 'Live');
    } catch (err) {
      if (err && err.name === 'AbortError') return;
      if (seq === state.reqSeq) setLiveState('error', 'Disconnected');
    } finally {
      if (state.activeController === controller) state.activeController = null;
      if (seq === state.reqSeq && !controller.signal.aborted) scheduleNextPoll();
    }
  }

  function triggerImmediateRefresh() {
    clearPollTimer();
    refresh();
  }

  function setScope(nextScope) {
    state.scope = nextScope;
    const isAll = nextScope === 'all';
    dom.scopeAll.classList.toggle('active', isAll);
    dom.scopeAll.setAttribute('aria-pressed', String(isAll));
    dom.scopeCurrent.classList.toggle('active', !isAll);
    dom.scopeCurrent.setAttribute('aria-pressed', String(!isAll));
    triggerImmediateRefresh();
  }

  dom.scopeAll.addEventListener('click', () => setScope('all'));
  dom.scopeCurrent.addEventListener('click', () => setScope('current'));
  dom.filterWindow.addEventListener('change', () => { state.window = dom.filterWindow.value; triggerImmediateRefresh(); });
  dom.filterActive.addEventListener('change', () => { state.hideIdle = dom.filterActive.checked; triggerImmediateRefresh(); });
  dom.btnRefresh.addEventListener('click', () => triggerImmediateRefresh());

  window.addEventListener('message', (ev) => {
    if (ev.data?.type === 'theme-change') {
      if (window.parent && window.parent !== window && ev.source !== window.parent) return;
      const bg = ev.data?.payload?.cssVariables?.['--background'];
      setTimeout(() => syncThemeAttr(bg), 0);
    }
  });
  window.matchMedia?.('(prefers-color-scheme: dark)').addEventListener?.('change', () => syncThemeAttr());
  window.addEventListener('focus', () => {
    if (!document.hidden) { startFreshnessTimer(); triggerImmediateRefresh(); }
  });
  window.addEventListener('pageshow', (ev) => {
    if (ev?.persisted && !document.hidden) { startFreshnessTimer(); triggerImmediateRefresh(); }
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      clearPollTimer();
      stopFreshnessTimer();
      if (state.activeController) state.activeController.abort();
      setLiveState('paused', 'Paused');
    } else {
      startFreshnessTimer();
      triggerImmediateRefresh();
    }
  });

  syncThemeAttr();
  startFreshnessTimer();
  triggerImmediateRefresh();
})();
