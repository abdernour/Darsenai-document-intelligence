const API = '';

// ── STATE ──────────────────────────────────────────────────────────────────
let documents = [];
let activeIndex = null;

// ── DOM REFS ───────────────────────────────────────────────────────────────
const dropZone    = document.getElementById('dropZone');
const fileInput   = document.getElementById('fileInput');
const docList     = document.getElementById('docList');
const docCount    = document.getElementById('docCount');
const rightContent= document.getElementById('rightContent');
const rightTitle  = document.getElementById('rightTitle');
const rightActions= document.getElementById('rightActions');
const btnValidate = document.getElementById('btnValidate');
const step1       = document.getElementById('step1');
const step2       = document.getElementById('step2');
const step3       = document.getElementById('step3');

// ── TYPE COLORS ────────────────────────────────────────────────────────────
const TYPE_COLORS = {
  manifeste:     { bg: 'rgba(59,130,246,0.12)', border: 'rgba(59,130,246,0.3)', text: '#60A5FA' },
  connaissement: { bg: 'rgba(139,92,246,0.12)', border: 'rgba(139,92,246,0.3)', text: '#A78BFA' },
  bad:           { bg: 'rgba(236,72,153,0.12)', border: 'rgba(236,72,153,0.3)', text: '#F472B6' },
  dum:           { bg: 'rgba(245,158,11,0.12)', border: 'rgba(245,158,11,0.3)', text: '#FCD34D' },
  packing_list:  { bg: 'rgba(16,185,129,0.12)', border: 'rgba(16,185,129,0.3)', text: '#34D399' },
  quittance:     { bg: 'rgba(6,182,212,0.12)',  border: 'rgba(6,182,212,0.3)',  text: '#22D3EE' },
  ectn:          { bg: 'rgba(249,115,22,0.12)', border: 'rgba(249,115,22,0.3)', text: '#FB923C' },
};

function typeColor(type) {
  return TYPE_COLORS[type] || { bg: 'rgba(27,111,216,0.12)', border: 'rgba(27,111,216,0.3)', text: '#60A5FA' };
}

// ── STEPS ──────────────────────────────────────────────────────────────────
function updateSteps() {
  const done  = documents.filter(d => d.status === 'ok').length;
  const total = documents.length;

  step1.className = 'step' + (total > 0 ? ' done' : ' active');
  step2.className = 'step' + (done > 0 && done < total ? ' active' : done >= total && done > 0 ? ' done' : '');
  step3.className = 'step' + (done >= 2 ? ' active' : '');
}

// ── DROP ZONE ──────────────────────────────────────────────────────────────
dropZone.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('dragover'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('dragover'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('dragover');
  handleFiles([...e.dataTransfer.files]);
});
fileInput.addEventListener('change', () => { handleFiles([...fileInput.files]); fileInput.value = ''; });

function handleFiles(files) {
  const allowed = ['application/pdf', 'image/png', 'image/jpeg', 'image/tiff', 'image/bmp', 'image/webp'];
  files.forEach(f => {
    if (!allowed.includes(f.type) && !f.name.match(/\.(pdf|png|jpg|jpeg|tiff|tif|bmp|webp)$/i)) {
      showToast(`Format non supporté : ${f.name}`, 'error');
      return;
    }
    if (f.size > 50 * 1024 * 1024) {
      showToast(`Fichier trop volumineux : ${f.name}`, 'error');
      return;
    }
    uploadFile(f);
  });
}

// ── UPLOAD ─────────────────────────────────────────────────────────────────
async function uploadFile(file) {
  const doc = { id: Date.now() + Math.random(), file, filename: file.name, status: 'loading', type: null, data: null };
  documents.push(doc);
  renderDocList();
  updateSteps();

  const formData = new FormData();
  formData.append('file', file);

  try {
    const res = await fetch(`${API}/extract`, { method: 'POST', body: formData });
    if (!res.ok) throw new Error(await res.text());
    const result = await res.json();
    doc.status = 'ok';
    doc.type   = result.document_type;
    doc.data   = result.extracted_data;
    doc.raw    = result.raw_text;
  } catch (e) {
    doc.status = 'error';
    doc.errorMsg = 'Échec de l\'extraction';
  }

  renderDocList();
  updateValidateBtn();
  updateSteps();

  // auto select if none selected
  const idx = documents.indexOf(doc);
  if (activeIndex === null || activeIndex === idx) selectDoc(idx);
}

// ── RENDER LIST ────────────────────────────────────────────────────────────
function renderDocList() {
  docList.innerHTML = '';
  docCount.textContent = `${documents.length} / 7`;

  documents.forEach((doc, i) => {
    const c = doc.type ? typeColor(doc.type) : { bg:'transparent', border:'var(--border)', text:'var(--muted)' };
    const summary = getSummary(doc);

    const el = document.createElement('div');
    el.className = `doc-item${activeIndex === i ? ' active' : ''}`;
    el.onclick = () => selectDoc(i);
    el.innerHTML = `
      <div class="doc-item-top">
        <span class="doc-type-badge" style="background:${c.bg};border-color:${c.border};color:${c.text}">
          ${doc.type || (doc.status === 'loading' ? '···' : 'erreur')}
        </span>
        <span class="doc-status ${doc.status}"></span>
      </div>
      <div class="doc-filename">${doc.filename}</div>
      ${doc.status === 'ok' && summary ? `<div class="doc-summary">${summary}</div>` : ''}
      ${doc.status === 'error' ? `<div class="doc-error-inline">↳ ${doc.errorMsg || 'Erreur'}</div>` : ''}
    `;
    docList.appendChild(el);
  });
}

function getSummary(doc) {
  if (!doc.data) return '';
  const parts = [];
  if (doc.data.nom_navire)    parts.push(doc.data.nom_navire);
  if (doc.data.numero_conteneur) parts.push(doc.data.numero_conteneur);
  if (doc.data.poids_brut)    parts.push(`${doc.data.poids_brut} kg`);
  return parts.join(' · ');
}

// ── SELECT DOC ─────────────────────────────────────────────────────────────
function selectDoc(i) {
  activeIndex = i;
  renderDocList();
  const doc = documents[i];
  rightTitle.textContent = doc.filename;

  if (doc.status === 'loading') {
    rightActions.innerHTML = '';
    rightContent.innerHTML = `
      <div class="loading-box">
        <div class="spinner"></div>
        <div class="loading-text">Extraction en cours...</div>
      </div>`;
    return;
  }

  if (doc.status === 'error') {
    rightActions.innerHTML = '';
    rightContent.innerHTML = `
      <div class="loading-box">
        <div class="loading-text" style="color:var(--red)">Échec — format non supporté ou fichier corrompu</div>
      </div>`;
    return;
  }

  rightActions.innerHTML = `
    <button class="btn-sm" onclick="copyJSON(${i})">Copier JSON</button>
    <button class="btn-sm" onclick="removeDoc(${i})" style="color:var(--red);border-color:var(--border)">Supprimer</button>
  `;

  const c = typeColor(doc.type);
  const fields = Object.entries(doc.data);
  const extracted = fields.filter(([,v]) => v !== null).length;
  const total     = fields.length;

  const keyInfo = [];
  if (doc.data.nom_navire)           keyInfo.push(['Navire',    doc.data.nom_navire]);
  if (doc.data.numero_conteneur)     keyInfo.push(['Conteneur', doc.data.numero_conteneur]);
  if (doc.data.port_dechargement)    keyInfo.push(['Port dest.', doc.data.port_dechargement]);
  if (doc.data.poids_brut)           keyInfo.push(['Poids brut', `${doc.data.poids_brut} kg`]);
  if (doc.data.nif_destinataire || doc.data.nif_importateur)
    keyInfo.push(['NIF', doc.data.nif_destinataire || doc.data.nif_importateur]);
  if (doc.data.numero_connaissement) keyInfo.push(['N° BL', doc.data.numero_connaissement]);

  const summaryHtml = keyInfo.length ? `
    <div class="result-header fade-in" style="border-color:${c.border}">
      ${keyInfo.slice(0,6).map(([k,v]) => `
        <div class="result-kv">
          <span class="result-kv-label">${k}</span>
          <span class="result-kv-value">${v}</span>
        </div>`).join('')}
    </div>` : '';

  const fieldsHtml = fields.map(([k, v]) => {
    const isNull = v === null;
    const confidenceDot = isNull
      ? `<span class="confidence-dot" style="background:var(--border)" title="Non extrait"></span>`
      : `<span class="confidence-dot" style="background:var(--green)" title="Extrait"></span>`;
    return `
      <div class="field-row">
        <span class="field-key">${k}</span>
        <span class="field-val ${isNull ? 'null-val' : ''}">${isNull ? 'null' : v}</span>
        <span class="field-confidence">${confidenceDot}</span>
      </div>`;
  }).join('');

  rightContent.innerHTML = `
    ${summaryHtml}
    <div class="fields-card fade-in">
      <div class="fields-card-header">
        <span class="fields-card-title">Champs extraits</span>
        <span style="font-family:var(--mono);font-size:0.62rem;color:var(--muted)">
          ${extracted} / ${total} champs
        </span>
      </div>
      <div class="fields-list">${fieldsHtml}</div>
    </div>`;
}

// ── VALIDATE ───────────────────────────────────────────────────────────────
function updateValidateBtn() {
  const ready = documents.filter(d => d.status === 'ok').length;
  btnValidate.disabled = ready < 2;
}

btnValidate.addEventListener('click', async () => {
  const ready = documents.filter(d => d.status === 'ok' && d.data);
  if (ready.length < 2) return;

  btnValidate.disabled = true;
  btnValidate.querySelector('.btn-inner').textContent = 'Validation...';

  try {
    const res = await fetch(`${API}/validate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ documents: ready.map(d => d.data) })
    });
    const result = await res.json();
    showValidation(result, ready.length);
  } catch(e) {
    showToast('Erreur lors de la validation', 'error');
  }

  btnValidate.disabled = false;
  btnValidate.querySelector('.btn-inner').textContent = '⬡ \u00a0Valider la cohérence';
});

function showValidation(result, count) {
  activeIndex = null;
  renderDocList();
  rightTitle.textContent = 'Rapport de validation';
  rightActions.innerHTML = '';

  const isValid = result.valid;
  const errHtml = result.errors.map(e => `
    <div class="error-row">
      <span class="error-arrow">▸</span>
      <span>${e}</span>
    </div>`).join('');

  const badgesHtml = documents.filter(d=>d.status==='ok').map(d => {
    const c = typeColor(d.type);
    return `<span class="doc-type-badge" style="background:${c.bg};border-color:${c.border};color:${c.text}">${d.type}</span>`;
  }).join('');

  rightContent.innerHTML = `
    <div class="validation-card ${isValid ? 'valid' : 'invalid'} fade-in">
      <div class="validation-top">
        <div class="v-icon">${isValid ? '✓' : '✗'}</div>
        <div>
          <div class="v-title">${isValid ? 'Documents cohérents' : 'Incohérences détectées'}</div>
          <div class="v-sub">${count} documents analysés — ${result.errors.length} erreur(s)</div>
        </div>
      </div>
      ${!isValid ? `<div class="v-body">${errHtml}</div>` : ''}
    </div>
    <div class="docs-analyzed fade-in">${badgesHtml}</div>`;
}

// ── UTILS ──────────────────────────────────────────────────────────────────
function copyJSON(i) {
  const doc = documents[i];
  if (!doc?.data) return;
  navigator.clipboard.writeText(JSON.stringify(doc.data, null, 2));
  showToast('JSON copié ✓');
}

function removeDoc(i) {
  documents.splice(i, 1);
  if (activeIndex >= documents.length) activeIndex = null;
  renderDocList();
  updateValidateBtn();
  updateSteps();
  if (documents.length === 0) showEmpty();
  else if (activeIndex !== null) selectDoc(activeIndex);
  else showEmpty();
}

function resetAll() {
  documents = [];
  activeIndex = null;
  renderDocList();
  updateValidateBtn();
  updateSteps();
  showEmpty();
}

function showEmpty() {
  rightTitle.textContent = 'Résultat d\'extraction';
  rightActions.innerHTML = '';
  rightContent.innerHTML = `
    <div class="empty-state">
      <svg class="empty-icon" width="72" height="72" viewBox="0 0 72 72" fill="none">
        <rect x="8" y="4" width="40" height="56" rx="2" stroke="#4A6080" stroke-width="1.5"/>
        <path d="M48 4l16 16" stroke="#4A6080" stroke-width="1.5"/>
        <rect x="48" y="4" width="16" height="16" stroke="#4A6080" stroke-width="1.5"/>
        <path d="M18 24h24M18 32h24M18 40h16" stroke="#1E2D45" stroke-width="1.5" stroke-linecap="round"/>
      </svg>
      <div class="empty-title">Soumettez un document portuaire<br>pour démarrer l'extraction</div>
      <div class="empty-steps">
        <div class="empty-step"><div class="empty-step-num">1</div>Glissez un PDF ou une image</div>
        <div class="empty-step"><div class="empty-step-num">2</div>L'IA détecte et extrait les champs</div>
        <div class="empty-step"><div class="empty-step-num">3</div>Validez la cohérence entre documents</div>
      </div>
    </div>`;
}

function showToast(msg, type = 'info') {
  const t = document.createElement('div');
  t.style.cssText = `
    position:fixed;bottom:1.5rem;right:1.5rem;z-index:999;
    background:var(--card);border:1px solid ${type==='error'?'var(--red)':'var(--accent)'};
    color:${type==='error'?'var(--red)':'var(--text)'};
    font-family:var(--mono);font-size:0.72rem;padding:0.6rem 1rem;
    border-radius:3px;box-shadow:0 4px 20px rgba(0,0,0,0.4);
    animation:fadeUp 0.2s ease;
  `;
  t.textContent = msg;
  document.body.appendChild(t);
  setTimeout(() => t.remove(), 2500);
}

// init
showEmpty();
