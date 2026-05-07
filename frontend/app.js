const API = '';

// ── STATE ──────────────────────────────────────────────────────────────────
let documents = [];
let activeIndex = null;

const SCHEMA_FIELDS = {
  manifeste: "numero_manifeste, nom_navire, numero_voyage, port_chargement, port_dechargement, numero_connaissement, poids_brut, nombre_colis, nature_colis, designation_commerciale, nif_destinataire",
  connaissement: "numero_connaissement, chargeur, destinataire, nom_navire, port_chargement, port_dechargement, description_marchandises, poids_brut, numero_domiciliation",
  bad: "raison_sociale_destinataire, numero_connaissement, numero_manifeste, nom_navire, poids_brut, date_validite",
  dum: "bureau_douane, regime_douanier, nif_importateur, code_tarifaire, valeur_caf, origine, numero_domiciliation, numero_connaissement, poids_brut, numero_conteneur",
  packing_list: "chargeur, destinataire, numero_conteneur, numero_facture, poids_net, poids_brut, dimensions, nombre_colis, contenu_detaille",
  quittance: "numero_escale, nom_navire, numero_connaissement, numero_conteneur, frais_acconage, frais_magasinage, tva, montant_total",
  ectn: "numero_besc, nom_navire, chargeur, destinataire, numero_conteneur, port_chargement, port_dechargement, valeur_fret, incoterm, poids_brut",
};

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

// ── RESIZER ────────────────────────────────────────────────────────────────
function initResizer() {
  const resizer = document.getElementById('resizer');
  const leftPanel = document.querySelector('.left-panel');
  let isResizing = false;

  resizer.addEventListener('mousedown', (e) => {
    isResizing = true;
    resizer.classList.add('active');
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
  });

  document.addEventListener('mousemove', (e) => {
    if (!isResizing) return;
    const newWidth = e.clientX;
    if (newWidth > 200 && newWidth < 800) {
      leftPanel.style.width = `${newWidth}px`;
    }
  });

  document.addEventListener('mouseup', () => {
    isResizing = false;
    resizer.classList.remove('active');
    document.body.style.cursor = '';
    document.body.style.userSelect = '';
  });
}

// Initialize on load
document.addEventListener('DOMContentLoaded', initResizer);

// ── DROP ZONE ──────────────────────────────────────────────────────────────
// dropZone.addEventListener('click', () => fileInput.click()); // REMOVED: redundant with overlay input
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
  const objectURL = URL.createObjectURL(file);
  const doc = { 
    id: Date.now() + Math.random(), 
    file, 
    filename: file.name, 
    status: 'loading', 
    type: null, 
    data: null,
    url: objectURL 
  };
  documents.push(doc);
  renderDocList();
  updateSteps();

  const formData = new FormData();
  formData.append('file', file);

  try {
    const response = await fetch(`${API}/extract`, { method: 'POST', body: formData });
    if (!response.ok) throw new Error(await response.text());

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop();

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        const msg = JSON.parse(line.slice(6));

        if (msg.type === 'metadata') {
          doc.type = msg.doc_type;
          doc.raw = msg.raw_text;
          // Pre-populate data with nulls to show the fields early
          const fields = SCHEMA_FIELDS[doc.type] || SCHEMA_FIELDS['connaissement'];
          doc.data = fields.split(', ').reduce((acc, f) => ({ ...acc, [f]: null }), {});
          doc.status = 'processing'; // Change status to show fields but keep loading indicator
          renderDocList();
          if (activeIndex === documents.indexOf(doc)) selectDoc(activeIndex);
        } else if (msg.type === 'final') {
          doc.status = 'ok';
          doc.data = msg.data;
          doc.confidence = msg.data._confidence || {};
          delete doc.data._confidence; // cleanup
          renderDocList();
          updateValidateBtn();
          updateSteps();
          if (activeIndex === documents.indexOf(doc)) selectDoc(activeIndex);
        } else if (msg.type === 'error') {
          console.error('Server side extraction error:', msg.message);
          throw new Error(msg.message);
        }
      }
    }
  } catch (e) {
    doc.status = 'error';
    doc.errorMsg = 'Échec de l\'extraction';
    console.error(e);
    renderDocList();
  }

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
  if (i === null || !documents[i]) {
    showEmpty();
    return;
  }
  activeIndex = i;
  renderDocList();
  const doc = documents[i];
  rightTitle.textContent = doc.filename;

  const isLoading = doc.status === 'loading' || doc.status === 'processing';

  if (doc.status === 'loading') {
    // Only show full-screen loader for the very first stage (Parsing/OCR)
    rightActions.innerHTML = '';
    rightContent.innerHTML = `
      <div class="loading-box">
        <div class="spinner"></div>
        <div class="loading-text">OCR & Analyse du type...</div>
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

  // Split View Container
  rightContent.innerHTML = `
    <div class="split-container">
      <!-- Document Viewer -->
      <div class="viewer-pane" id="viewer-container">
        ${isLoading ? `
          <div class="absolute inset-0 z-20 bg-dark/40 backdrop-blur-[2px] flex flex-col items-center justify-center gap-4">
            <div class="spinner w-8 h-8"></div>
            <div class="text-[11px] font-mono text-accent animate-pulse">EXTRACTION EN COURS...</div>
          </div>
        ` : ''}
        <div class="absolute top-2 right-2 z-10 bg-dark/80 px-2 py-1 rounded text-[10px] text-muted font-mono">
          APERÇU DOCUMENT
        </div>
        ${doc.file.type === 'application/pdf' 
          ? `<iframe src="${doc.url}" class="w-full h-full border-none"></iframe>`
          : `<div class="w-full h-full flex items-center justify-center p-4">
               <img src="${doc.url}" class="max-w-full max-h-full object-contain shadow-2xl">
             </div>`
        }
      </div>

      <!-- Inner Resizer -->
      <div class="inner-resizer" id="inner-resizer"></div>

      <!-- Data Panel -->
      <div class="data-pane custom-scrollbar">
        <div class="bg-surface/50 backdrop-blur-md border border-border rounded-xl overflow-hidden shadow-2xl">
          <div class="px-5 py-4 border-bottom border-border bg-dark/30 flex items-center justify-between">
            <span class="text-[11px] font-mono text-accent tracking-widest uppercase font-semibold">Champs extraits</span>
            <span class="text-[10px] font-mono text-muted bg-dark/50 px-2 py-0.5 rounded-full border border-border/50">${extracted} / ${total}</span>
          </div>
          <div class="p-2 flex flex-col gap-1">
            ${fields.map(([k, v]) => {
              const isNull = v === null;
              const conf = doc.confidence ? doc.confidence[k] : 1.0;
              let confColor = 'bg-green-500 shadow-[0_0_8px_rgba(16,185,129,0.4)]';
              if (conf < 0.4) confColor = 'bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.4)]';
              else if (conf < 0.8) confColor = 'bg-amber-500 shadow-[0_0_8px_rgba(245,158,11,0.4)]';

              return `
                <div class="group flex flex-col p-3 rounded-lg hover:bg-accent/5 transition-all duration-200 border border-transparent hover:border-accent/10">
                  <div class="flex items-center justify-between mb-1.5">
                    <span class="text-[10px] font-mono text-muted/80 uppercase tracking-wider">${k.replace(/_/g, ' ')}</span>
                    <div class="flex items-center gap-2">
                      <span class="text-[9px] font-mono text-muted/50">${Math.round(conf * 100)}%</span>
                      <div class="w-1.5 h-1.5 rounded-full ${isNull ? 'bg-muted/30' : confColor}"></div>
                    </div>
                  </div>
                  <textarea 
                    rows="1"
                    oninput="this.style.height = ''; this.style.height = this.scrollHeight + 'px'"
                    onchange="updateFieldValue(${i}, '${k}', this.value)"
                    placeholder="Non extrait"
                    class="bg-transparent border-none text-[13px] text-text/90 focus:ring-0 p-0 w-full resize-none min-h-[20px] leading-relaxed placeholder:italic placeholder:opacity-20 ${isNull ? 'italic opacity-40' : ''}"
                  >${v || ''}</textarea>
                </div>`;
            }).join('')}
          </div>
        </div>
      </div>
    </div>
  `;

  // Auto-resize textareas after rendering
  setTimeout(() => {
    rightContent.querySelectorAll('textarea').forEach(ta => {
      ta.style.height = '';
      ta.style.height = ta.scrollHeight + 'px';
    });
    initInnerResizer();
  }, 0);
}

function initInnerResizer() {
  const resizer = document.getElementById('inner-resizer');
  if (!resizer) return;
  
  const container = resizer.parentElement;
  const viewerPane = container.querySelector('.viewer-pane');
  const dataPane = container.querySelector('.data-pane');
  let isResizing = false;

  resizer.addEventListener('mousedown', (e) => {
    isResizing = true;
    resizer.classList.add('active');
    document.body.style.cursor = 'col-resize';
  });

  document.addEventListener('mousemove', (e) => {
    if (!isResizing) return;
    const containerRect = container.getBoundingClientRect();
    const relativeX = e.clientX - containerRect.left;
    const percentage = (relativeX / containerRect.width) * 100;
    
    if (percentage > 20 && percentage < 80) {
      viewerPane.style.flex = `0 0 ${percentage}%`;
    }
  });

  document.addEventListener('mouseup', () => {
    isResizing = false;
    resizer.classList.remove('active');
    document.body.style.cursor = '';
  });
}

function updateFieldValue(docIdx, key, val) {
  documents[docIdx].data[key] = val;
  showToast('Champ mis à jour', 'info');
  // Optional: renderDocList() if summary depends on this field
  renderDocList();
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
  if (documents[i].url) URL.revokeObjectURL(documents[i].url);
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
  documents.forEach(d => { if (d.url) URL.revokeObjectURL(d.url); });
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

// ── EXPORT ─────────────────────────────────────────────────────────────────
function highlightField(key, value) {
  const doc = documents[activeIndex];
  if (!doc || !doc.boxes || doc.boxes.length === 0) return;

  const overlay = document.getElementById('overlay-container');
  const img = document.getElementById('doc-image');
  if (!overlay || !img) return;

  overlay.innerHTML = ''; // clear previous

  // Find boxes that contain parts of the value
  // We use fuzzy matching: check if any box text is contained in the value
  const words = value.toLowerCase().split(/\s+/).filter(w => w.length > 2);
  const targetBoxes = doc.boxes.filter(b => {
    const boxText = b.text.toLowerCase();
    return words.some(w => boxText.includes(w)) || boxText.includes(value.toLowerCase());
  });

  if (targetBoxes.length === 0) {
    showToast(`Source non trouvée pour "${key}"`, 'info');
    return;
  }

  // Calculate scaling
  const rect = img.getBoundingClientRect();
  const wrapper = document.getElementById('image-wrapper').getBoundingClientRect();
  
  // Image might be centered, so we need offset
  const offsetX = rect.left - wrapper.left;
  const offsetY = rect.top - wrapper.top;
  const scaleX = rect.width / 1000; // GLM uses 0-1000 scale
  const scaleY = rect.height / 1000;

  targetBoxes.forEach(b => {
    const [x1, y1, x2, y2] = b.box;
    const boxEl = document.createElement('div');
    boxEl.style.position = 'absolute';
    boxEl.style.left = `${offsetX + x1 * scaleX}px`;
    boxEl.style.top = `${offsetY + y1 * scaleY}px`;
    boxEl.style.width = `${(x2 - x1) * scaleX}px`;
    boxEl.style.height = `${(y2 - y1) * scaleY}px`;
    boxEl.style.border = '2px solid var(--accent)';
    boxEl.style.background = 'rgba(59, 130, 246, 0.2)';
    boxEl.style.boxShadow = '0 0 15px var(--accent)';
    boxEl.style.borderRadius = '2px';
    boxEl.style.zIndex = '20';
    boxEl.style.transition = 'all 0.3s';
    
    overlay.appendChild(boxEl);
    
    // Auto-remove after 3 seconds
    setTimeout(() => {
      boxEl.style.opacity = '0';
      setTimeout(() => boxEl.remove(), 300);
    }, 3000);
  });
}

function exportData() {
  const readyDocs = documents.filter(d => d.status === 'ok' && d.data);
  if (readyDocs.length === 0) {
    showToast('Aucun document à exporter', 'error');
    return;
  }

  // Get all unique keys from all documents
  const allKeys = new Set();
  readyDocs.forEach(d => Object.keys(d.data).forEach(k => allKeys.add(k)));
  const headers = ['filename', 'document_type', ...Array.from(allKeys)];

  // Create CSV content
  const csvRows = [];
  csvRows.push(headers.join(','));

  readyDocs.forEach(doc => {
    const values = headers.map(header => {
      let val = '';
      if (header === 'filename') val = doc.filename;
      else if (header === 'document_type') val = doc.type;
      else val = doc.data[header] || '';
      
      // Escape commas and quotes for CSV
      const escaped = ('' + val).replace(/"/g, '""');
      return `"${escaped}"`;
    });
    csvRows.push(values.join(','));
  });

  const csvContent = csvRows.join('\n');
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  
  const timestamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
  const fileName = `DARSEN_INTEL_EXPORT_${timestamp}.csv`;

  const link = document.createElement('a');
  link.setAttribute('href', url);
  link.setAttribute('download', fileName);
  link.style.visibility = 'hidden';
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  
  showToast('Export CSV réussi ✓');
}

// ── INIT ──────────────────────────────────────────────────────────────────
showEmpty();
