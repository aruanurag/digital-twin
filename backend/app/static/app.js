const state = {
  twins: [],
  activeTwin: null,
  sources: [],
  mode: 'grounded',
  lastQuestion: '',
  chatHistory: [],
  selectedTwinIds: []
};

function $(id) {
  return document.getElementById(id);
}

async function api(path, options) {
  const res = await fetch(path, {
    headers: options?.body instanceof FormData ? {} : { 'Content-Type': 'application/json' },
    ...options
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ error: 'request failed' }));
    throw new Error(err.error || 'request failed');
  }
  return res.json();
}

function setActiveTwin(id) {
  state.activeTwin = id;
  localStorage.setItem('activeTwin', id || '');
  renderTwins();
  loadSources().catch(console.error);
  const badge = $('active-twin');
  if (badge) {
    const t = state.twins.find((x) => x.id === id);
    badge.textContent = t ? t.name : '';
  }
}

function isChatPage() {
  return Boolean(document.querySelector('[data-page=\"chat\"]'));
}

function toggleSelectedTwin(id, checked) {
  const set = new Set(state.selectedTwinIds);
  if (checked) set.add(id);
  else set.delete(id);
  state.selectedTwinIds = Array.from(set);
  if (!state.activeTwin && state.selectedTwinIds[0]) {
    setActiveTwin(state.selectedTwinIds[0]);
  }
  updateSelectedTwinsLabel();
}

async function loadTwins() {
  const data = await api('/api/twins');
  state.twins = data;
  const saved = localStorage.getItem('activeTwin');
  const fallback = data[0]?.id || null;
  const pick = data.find((t) => t.id === saved)?.id || fallback;
  if (pick !== state.activeTwin) setActiveTwin(pick);
  renderTwins();
}

function renderTwins() {
  const list = $('twins-list');
  if (!list) return;
  list.innerHTML = '';
  if (isChatPage()) {
    state.twins.forEach((t) => {
      const row = document.createElement('label');
      row.className = 'twin-row';
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.checked = state.selectedTwinIds.includes(t.id);
      checkbox.addEventListener('change', (e) => {
        toggleSelectedTwin(t.id, e.target.checked);
        if (e.target.checked) setActiveTwin(t.id);
      });
      const meta = document.createElement('div');
      meta.className = 'twin-meta';
      const type = t.twin_type || 'person';
      const desc = t.description ? t.description : '';
      meta.innerHTML = `
        <div class="twin-name">${t.name}</div>
        <div class="badge">${type}</div>
        <div class="twin-desc">${desc}</div>
      `;
      row.appendChild(checkbox);
      row.appendChild(meta);
      list.appendChild(row);
    });
    updateSelectedTwinsLabel();
  } else {
    state.twins.forEach((t) => {
      const btn = document.createElement('button');
      const type = t.twin_type || 'person';
      btn.innerHTML = `<span>${t.name}</span><span class="badge">${type}</span>`;
      if (t.id === state.activeTwin) btn.classList.add('active');
      btn.addEventListener('click', () => setActiveTwin(t.id));
      list.appendChild(btn);
    });
  }
  const del = $('delete-twin');
  if (del) del.disabled = !state.activeTwin;
}

function updateSelectedTwinsLabel() {
  const el = $('selected-twins');
  if (!el) return;
  const names = state.selectedTwinIds
    .map((id) => state.twins.find((t) => t.id === id))
    .filter(Boolean)
    .map((t) => t.name);
  if (!names.length) {
    el.textContent = 'No twins selected.';
  } else {
    el.textContent = `Selected: ${names.join(', ')}`;
  }
}

async function createTwin() {
  const name = $('twin-name')?.value.trim();
  const desc = $('twin-desc')?.value.trim();
  const type = $('twin-type')?.value || 'person';
  if (!name) return;
  const twin = await api('/api/twins', {
    method: 'POST',
    body: JSON.stringify({ name, description: desc || undefined, twinType: type })
  });
  $('twin-type').value = 'person';
  $('twin-name').value = '';
  $('twin-desc').value = '';
  state.twins.unshift(twin);
  setActiveTwin(twin.id);
}

async function deleteTwin() {
  if (!state.activeTwin) return;
  const ok = window.confirm('Delete this twin and all related data?');
  if (!ok) return;
  await api(`/api/twins/${state.activeTwin}`, { method: 'DELETE' });
  state.twins = state.twins.filter((t) => t.id !== state.activeTwin);
  setActiveTwin(state.twins[0]?.id || null);
}

function updateSourceInputs() {
  const type = $('source-type')?.value;
  const urlWrap = $('source-url-wrap');
  const docWrap = $('source-doc-wrap');
  const transcriptWrap = $('source-transcript-wrap');
  if (!urlWrap || !docWrap || !transcriptWrap) return;
  urlWrap.classList.toggle('hidden', type !== 'url');
  docWrap.classList.toggle('hidden', type !== 'doc');
  transcriptWrap.classList.toggle('hidden', type !== 'transcript');
}

async function ingestSource() {
  if (!state.activeTwin) return;
  const errorBox = $('ingest-error');
  if (errorBox) {
    errorBox.classList.add('hidden');
    errorBox.textContent = '';
  }
  const type = $('source-type')?.value;
  const title = $('source-title')?.value.trim();
  if (type === 'doc') {
    const file = $('source-file')?.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append('twinId', state.activeTwin);
    form.append('type', type);
    if (title) form.append('title', title);
    form.append('file', file);
    try {
      await api('/api/sources/upload', { method: 'POST', body: form });
    } catch (err) {
      if (errorBox) {
        errorBox.textContent = err.message || 'Ingestion failed.';
        errorBox.classList.remove('hidden');
      }
      return;
    }
    $('source-file').value = '';
  } else if (type === 'url') {
    const url = $('source-url')?.value.trim();
    const text = $('source-text')?.value.trim();
    if (!url && !text) return;
    try {
      await api('/api/sources', {
        method: 'POST',
        body: JSON.stringify({ twinId: state.activeTwin, type, title: title || undefined, url: url || undefined, text: text || '' })
      });
    } catch (err) {
      if (errorBox) {
        errorBox.textContent = err.message || 'Ingestion failed.';
        errorBox.classList.remove('hidden');
      }
      return;
    }
    $('source-url').value = '';
    $('source-text').value = '';
  } else {
    const text = $('source-transcript')?.value.trim();
    if (!text) return;
    try {
      await api('/api/sources', {
        method: 'POST',
        body: JSON.stringify({ twinId: state.activeTwin, type, title: title || undefined, text })
      });
    } catch (err) {
      if (errorBox) {
        errorBox.textContent = err.message || 'Ingestion failed.';
        errorBox.classList.remove('hidden');
      }
      return;
    }
    $('source-transcript').value = '';
  }
  $('source-title').value = '';
  await loadSources();
}

async function loadSources() {
  const list = $('sources-list');
  if (!list) return;
  if (!state.activeTwin) {
    list.innerHTML = '<div class="muted">No sources yet.</div>';
    return;
  }
  const data = await api(`/api/sources?twinId=${state.activeTwin}`);
  state.sources = data;
  list.innerHTML = '';
  if (!data.length) {
    list.innerHTML = '<div class="muted">No sources yet.</div>';
    return;
  }
  data.forEach((s) => {
    const item = document.createElement('div');
    item.className = 'source-item';
    item.innerHTML = `
      <div class="source-title">${s.title || '(untitled)'}</div>
      <div class="source-meta">${s.type}${s.url ? ' • ' + s.url : ''}</div>
    `;
    list.appendChild(item);
  });
}

function setMode(mode) {
  state.mode = mode;
  $('mode-grounded')?.classList.toggle('active', mode === 'grounded');
  $('mode-assisted')?.classList.toggle('active', mode === 'assisted');
}

function renderMarkdown(text) {
  if (window.markdownit) {
    const md = window.markdownit({
      linkify: true,
      breaks: true
    });
    if (window.markdownitMark) {
      md.use(window.markdownitMark);
    }
    const raw = md.render(text || '');
    if (window.DOMPurify) {
      return window.DOMPurify.sanitize(raw);
    }
    return raw;
  }
  return (text || '').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function appendMessage(role, text) {
  const thread = $('chat-thread');
  if (!thread) return;
  const div = document.createElement('div');
  div.className = `msg ${role}`;
  div.innerHTML = `<div class="msg-content">${renderMarkdown(text)}</div>`;
  thread.appendChild(div);
  thread.scrollTop = thread.scrollHeight;
  state.chatHistory.push({ role, text });
  if (state.chatHistory.length > 12) {
    state.chatHistory = state.chatHistory.slice(-12);
  }
}

function appendMultiResponse(name, text) {
  const thread = $('chat-thread');
  if (!thread) return;
  const div = document.createElement('div');
  div.className = 'msg twin';
  div.innerHTML = `<div class="msg-header">${name}</div><div class="msg-content">${renderMarkdown(text)}</div>`;
  thread.appendChild(div);
  thread.scrollTop = thread.scrollHeight;
  state.chatHistory.push({ role: 'twin', text });
  if (state.chatHistory.length > 12) {
    state.chatHistory = state.chatHistory.slice(-12);
  }
}

async function sendChat() {
  const input = $('chat-input');
  const sendBtn = $('send-chat');
  if (!input) return;
  const targetIds = state.selectedTwinIds.length ? state.selectedTwinIds : (state.activeTwin ? [state.activeTwin] : []);
  if (!targetIds.length) return;
  const message = input.value.trim();
  if (!message) return;
  input.value = '';
  state.lastQuestion = message;
  appendMessage('user', message);
  const thinking = document.createElement('div');
  thinking.className = 'msg twin thinking';
  thinking.textContent = 'Thinking...';
  $('chat-thread')?.appendChild(thinking);
  if (sendBtn) sendBtn.disabled = true;
  try {
    const res = await api(targetIds.length > 1 ? '/api/chat_multi' : '/api/chat', {
      method: 'POST',
      body: JSON.stringify({
        twinId: targetIds[0],
        twinIds: targetIds,
        message,
        topK: 8,
        mode: state.mode === 'assisted' ? 'creative' : 'grounded',
        history: state.chatHistory.slice(-10),
        maxTokens: 4096
      })
    });
    thinking.remove();
    if (sendBtn) sendBtn.disabled = false;
    if (res.responses && Array.isArray(res.responses)) {
      res.responses.forEach((r) => appendMultiResponse(r.name || 'Twin', r.response || ''));
    } else {
      appendMessage('twin', res.response);
    }
    await loadContext(message);
  } catch (err) {
    thinking.remove();
    if (sendBtn) sendBtn.disabled = false;
    appendMessage('twin', err.message || 'Request failed.');
  }
}

async function loadContext(queryOverride) {
  const query = (queryOverride || $('chat-input')?.value || state.lastQuestion || '').trim();
  if (!query || !state.activeTwin) return;
  const res = await api(`/api/debug/context?twinId=${state.activeTwin}&q=${encodeURIComponent(query)}&topK=8`);
  const panel = $('context-preview');
  if (!panel) return;
  panel.innerHTML = '';
  if (!res.results || !res.results.length) {
    panel.innerHTML = '<div class="muted">No context loaded. Use “Show Context”.</div>';
    return;
  }
  res.results.forEach((r) => {
    const item = document.createElement('div');
    item.className = 'context-item';
    item.innerHTML = `
      <div class="context-score">score: ${r.score.toFixed(4)}</div>
      <div class="context-text">${r.text}</div>
    `;
    panel.appendChild(item);
  });
}

function bindStudio() {
  $('create-twin')?.addEventListener('click', createTwin);
  $('delete-twin')?.addEventListener('click', deleteTwin);
  $('source-type')?.addEventListener('change', updateSourceInputs);
  $('ingest-source')?.addEventListener('click', ingestSource);
  updateSourceInputs();
}

function bindChat() {
  $('mode-grounded')?.addEventListener('click', () => setMode('grounded'));
  $('mode-assisted')?.addEventListener('click', () => setMode('assisted'));
  $('send-chat')?.addEventListener('click', sendChat);
  $('show-context')?.addEventListener('click', () => loadContext());
}

async function init() {
  await loadTwins();
  bindStudio();
  bindChat();
  setMode('grounded');
}

window.addEventListener('DOMContentLoaded', () => {
  init().catch((e) => console.error(e));
});
