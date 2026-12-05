const state = { mode: 'ask' };
const $ = (selector) => document.querySelector(selector);
const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (char) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[char]));

async function api(url, options) {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || 'Request failed');
  return data;
}
function renderResults(results) {
  $('#result-count').textContent = results.length ? `${results.length} found` : '';
  $('#results').innerHTML = results.length ? results.map((item) => `<article class="result-card"><div class="result-top"><span>${escapeHtml(item.filename)}</span><span class="result-lines">Lines ${item.start_line}–${item.end_line}</span></div><p class="excerpt">${escapeHtml(item.text)}</p></article>`).join('') : '<div class="empty">No matching local sources were found.</div>';
}
async function loadSources() {
  const data = await api('/api/documents');
  $('#source-count').textContent = data.documents.length;
  $('#sources').innerHTML = data.documents.length ? data.documents.map((doc) => `<div class="source"><div class="source-name">${escapeHtml(doc.original_filename)}</div><div class="source-meta">${doc.chunk_count} ${doc.chunk_count === 1 ? 'chunk' : 'chunks'} · ${(doc.byte_size / 1024).toFixed(1)} KB</div><button data-delete="${doc.id}">Remove source</button></div>`).join('') : '<p class="muted">No sources indexed yet.</p>';
  document.querySelectorAll('[data-delete]').forEach((button) => button.addEventListener('click', async () => { if (confirm('Remove this source?')) { await api(`/api/documents/${button.dataset.delete}`, { method: 'DELETE' }); await loadSources(); } }));
}
async function runQuery(event) {
  event.preventDefault();
  const query = $('#query').value.trim();
  if (!query) return;
  $('#results').innerHTML = '<div class="empty">Searching local sources…</div>';
  $('#answer-panel').classList.add('hidden');
  try {
    if (state.mode === 'search') { const data = await api(`/api/search?q=${encodeURIComponent(query)}`); $('#results-title').textContent = 'Search results'; renderResults(data.results); return; }
    const data = await api('/api/ask', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ question: query }) });
    $('#results-title').textContent = 'Source excerpts';
    $('#answer-panel').innerHTML = `<div class="answer-label">${escapeHtml(data.answer.mode === 'ollama' ? 'Local model answer' : 'Source-grounded answer')}</div><p class="answer-text">${escapeHtml(data.answer.text)}</p>`;
    $('#answer-panel').classList.remove('hidden'); renderResults(data.results);
  } catch (error) { $('#results').innerHTML = `<div class="empty">${escapeHtml(error.message)}</div>`; }
}

document.querySelectorAll('.mode').forEach((button) => button.addEventListener('click', () => { state.mode = button.dataset.mode; document.querySelectorAll('.mode').forEach((item) => item.classList.toggle('active', item === button)); $('#query').placeholder = state.mode === 'ask' ? 'e.g. How does indexing work?' : 'Search terms'; }));
$('#query-form').addEventListener('submit', runQuery);
$('#file-input').addEventListener('change', async (event) => { const status = $('#upload-status'); const form = new FormData(); [...event.target.files].forEach((file) => form.append('files', file)); status.textContent = 'Indexing selected files…'; status.className = 'feedback'; try { const data = await api('/api/documents', { method: 'POST', body: form }); status.textContent = `${data.uploaded.length} source(s) indexed${data.errors.length ? `; ${data.errors.length} skipped` : ''}.`; if (data.errors.length) status.classList.add('error'); await loadSources(); } catch (error) { status.textContent = error.message; status.classList.add('error'); } event.target.value = ''; });
(async function init() { try { const health = await api('/api/health'); $('#health').textContent = health.ollama.reachable ? `Local service · Ollama ${health.ollama.model}` : 'Local service · offline answers ready'; await loadSources(); } catch (error) { $('#health').textContent = 'Service unavailable'; } })();
