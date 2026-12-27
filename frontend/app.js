const state = {
  documents: [],
  extractions: {},
  stats: {},
  types: [],
  selectedDocId: null,
  selectedTypeId: null,
};

let editor = null;
let suggestions = [];
let sampleSelection = new Set();

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Erreur API ${response.status} : ${detail}`);
  }
  return response.json();
}

function typeName(typeId) {
  const found = state.types.find((t) => t.id === typeId);
  return found ? found.name : typeId || "non_classé";
}

async function loadData() {
  const [documents, extractions, stats, types] = await Promise.all([
    api("/api/documents"),
    api("/api/extractions"),
    api("/api/stats"),
    api("/api/document-types"),
  ]);
  state.documents = documents;
  state.extractions = Object.fromEntries(extractions.map((e) => [e.document_id, e]));
  state.stats = stats;
  state.types = types;
  renderStats();
  renderList();
  if (state.selectedDocId) renderDetail(state.selectedDocId);
  renderTypesList();
  if (state.selectedTypeId) {
    const current = state.types.find((t) => t.id === state.selectedTypeId);
    if (current && (!editor || editor.id !== current.id || !editor.dirty)) {
      editor = JSON.parse(JSON.stringify(current));
    }
  }
  if (!$("tab-types").hidden) renderEditor();
  if (!$("tab-inbox").hidden) renderInbox();
}

function $(id) {
  return document.getElementById(id);
}

function switchTab(name) {
  document.querySelectorAll(".tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.tab === name);
  });
  ["validation", "types", "inbox"].forEach((tab) => {
    $(`tab-${tab}`).hidden = tab !== name;
  });
  if (name === "types") renderEditor();
  if (name === "inbox") renderInbox();
}

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => switchTab(tab.dataset.tab));
});

function renderStats() {
  const extractions = state.stats.extractions || {};
  const cards = [
    { label: "Documents", value: state.stats.documents || 0 },
    { label: "En attente", value: extractions.pending || 0 },
    { label: "Validés", value: extractions.validated || 0 },
    { label: "Rejetés", value: extractions.rejected || 0 },
  ];
  $("stats").innerHTML = cards
    .map((c) => `<div class="card stat"><span class="stat-value">${c.value}</span><span class="stat-label">${c.label}</span></div>`)
    .join("");
}

function statusBadge(extraction) {
  if (!extraction) return "";
  const labels = { pending: "En attente", validated: "Validé", rejected: "Rejeté" };
  return `<span class="badge status-${extraction.status}">${labels[extraction.status] || extraction.status}</span>`;
}

function renderList() {
  const list = $("document-list");
  if (state.documents.length === 0) {
    list.innerHTML = '<li class="hint">Aucun document. Importez un fichier ou déposez-le dans l\'inbox.</li>';
    return;
  }
  list.innerHTML = state.documents
    .map((doc) => {
      const extraction = state.extractions[doc.id];
      const active = doc.id === state.selectedDocId ? " class=\"active\"" : "";
      return `<li${active} data-id="${doc.id}">
        <div class="doc-title">${doc.kind === "email" ? "✉" : "📄"} ${escapeHtml(doc.filename)}</div>
        <div class="doc-meta">
          <span class="badge">${escapeHtml(typeName(doc.classification))}</span>
          ${statusBadge(extraction)}
        </div>
      </li>`;
    })
    .join("");
  list.querySelectorAll("li[data-id]").forEach((li) => {
    li.addEventListener("click", () => {
      state.selectedDocId = li.dataset.id;
      renderList();
      renderDetail(state.selectedDocId);
    });
  });
}

function renderDetail(docId) {
  const card = $("detail-card");
  const doc = state.documents.find((d) => d.id === docId);
  if (!doc) {
    card.innerHTML = "<h2>Détail</h2><p class=\"hint\">Document introuvable.</p>";
    return;
  }
  const extraction = state.extractions[doc.id];
  const fields = extraction ? extraction.fields : {};
  const docType = state.types.find((t) => t.id === doc.classification);
  const configured = docType ? docType.fields : [];
  const keys = [...new Set([...configured.map((f) => f.key), ...Object.keys(fields)])];
  const labels = Object.fromEntries(configured.map((f) => [f.key, f.label]));

  const meta = [];
  if (doc.subject) meta.push(`<p><strong>Objet :</strong> ${escapeHtml(doc.subject)}</p>`);
  if (doc.sender) meta.push(`<p><strong>De :</strong> ${escapeHtml(doc.sender)}</p>`);
  if (doc.received_at) meta.push(`<p><strong>Reçu :</strong> ${escapeHtml(doc.received_at)}</p>`);
  if (doc.attachments && doc.attachments.length) {
    meta.push(`<p><strong>Pièces jointes :</strong> ${doc.attachments.map((a) => escapeHtml(a.filename)).join(", ")}</p>`);
  }

  card.innerHTML = `
    <h2>${escapeHtml(doc.filename)} ${statusBadge(extraction)}</h2>
    <p><span class="badge">${doc.kind}</span> <span class="badge">${escapeHtml(typeName(doc.classification))}</span>
    ${(doc.matched_keywords || []).map((k) => `<span class="keyword">${escapeHtml(k)}</span>`).join(" ")}</p>
    ${meta.join("")}
    <h3>Champs extraits${docType ? ` — type ${escapeHtml(docType.name)}` : ""}</h3>
    ${keys.length ? `<div class="fields">${keys.map((key) => `
      <label class="field"><span>${escapeHtml(labels[key] || key)}</span>
      <input data-field="${escapeHtml(key)}" value="${escapeHtml(fields[key] || "")}"></label>`).join("")}</div>`
      : '<p class="hint">Aucun champ configuré pour ce type. Configurez le type de document dans l\'onglet « Types de documents ».</p>'}
    <div class="actions">
      <button id="reextract-button">Relancer l'extraction</button>
      <button id="validate-button" class="primary">Valider</button>
      <button id="reject-button" class="danger">Rejeter</button>
    </div>
    <details><summary>Texte extrait</summary><pre>${escapeHtml(doc.text.slice(0, 4000))}</pre></details>
  `;

  $("reextract-button").addEventListener("click", () => runExtraction(doc.id));
  $("validate-button").addEventListener("click", () => decide(doc.id, "validated"));
  $("reject-button").addEventListener("click", () => decide(doc.id, "rejected"));
}

function currentFields() {
  const fields = {};
  document.querySelectorAll("#detail-card input[data-field]").forEach((input) => {
    fields[input.dataset.field] = input.value;
  });
  return fields;
}

async function runExtraction(docId) {
  await api(`/api/documents/${docId}/extract`, { method: "POST" });
  await loadData();
}

async function decide(docId, decision) {
  await api(`/api/extractions/${docId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ fields: currentFields(), decision }),
  });
  await loadData();
}

async function upload() {
  const input = $("file-input");
  if (!input.files.length) return;
  const body = new FormData();
  body.append("file", input.files[0]);
  await api("/api/documents", { method: "POST", body });
  input.value = "";
  await loadData();
}

$("upload-button").addEventListener("click", upload);

function renderTypesList() {
  const list = $("types-list");
  if (!state.types.length) {
    list.innerHTML = '<li class="hint">Aucun type configuré.</li>';
    return;
  }
  list.innerHTML = state.types
    .map((t) => {
      const active = t.id === state.selectedTypeId ? " class=\"active\"" : "";
      return `<li${active} data-id="${t.id}">
        <div class="doc-title">${escapeHtml(t.name)}</div>
        <div class="doc-meta"><span class="badge">${t.fields.length} champ(s)</span><span class="badge">${t.keywords.length} mot(s)-clé</span></div>
      </li>`;
    })
    .join("");
  list.querySelectorAll("li[data-id]").forEach((li) => {
    li.addEventListener("click", () => selectType(li.dataset.id));
  });
}

function selectType(typeId) {
  state.selectedTypeId = typeId;
  const found = state.types.find((t) => t.id === typeId);
  editor = found ? JSON.parse(JSON.stringify(found)) : null;
  editor.dirty = false;
  suggestions = [];
  sampleSelection = new Set();
  renderTypesList();
  renderEditor();
}

$("new-type-button").addEventListener("click", () => {
  state.selectedTypeId = null;
  editor = { id: null, name: "", description: "", keywords: [], fields: [] };
  editor.dirty = false;
  suggestions = [];
  sampleSelection = new Set();
  renderTypesList();
  renderEditor();
});

function renderEditor() {
  const card = $("type-editor");
  if (!editor) {
    card.innerHTML = "<h2>Configuration</h2><p class=\"hint\">Sélectionnez un type dans la liste ou créez-en un nouveau.</p>";
    return;
  }
  const keywordsValue = (editor.keywords || []).join(", ");
  card.innerHTML = `
    <h2>${editor.id ? `Type : ${escapeHtml(editor.name)}` : "Nouveau type de document"}</h2>
    <div class="form-grid">
      <label class="field"><span>Nom</span><input id="edit-name" value="${escapeHtml(editor.name)}"></label>
      <label class="field"><span>Description</span><input id="edit-description" value="${escapeHtml(editor.description)}"></label>
      <label class="field"><span>Mots-clés de classification (séparés par des virgules)</span><input id="edit-keywords" value="${escapeHtml(keywordsValue)}"></label>
    </div>

    <h3>1. Documents sources (pour la suggestion et les tests)</h3>
    <p class="hint">Cochez des documents représentatifs de ce type. Si aucune case n'est cochée, tous les documents sont utilisés.</p>
    <div class="sample-list">
      ${state.documents.length ? state.documents.map((doc) => `
        <label class="sample"><input type="checkbox" data-sample="${doc.id}" ${sampleSelection.has(doc.id) ? "checked" : ""}>
        ${escapeHtml(doc.filename)} <span class="hint">(${escapeHtml(typeName(doc.classification))})</span></label>`).join("")
        : '<p class="hint">Aucun document importé pour le moment.</p>'}
    </div>
    <button id="suggest-button">Suggérer les champs automatiquement</button>

    <h3>2. Champs suggérés — à accepter ou refuser</h3>
    <div id="suggestions">${renderSuggestions()}</div>

    <h3>3. Champs retenus pour l'extraction</h3>
    <div id="editor-fields">${renderEditorFields()}</div>
    <div class="form-grid">
      <label class="field"><span>Clé (ex. montant_total)</span><input id="new-field-key"></label>
      <label class="field"><span>Label</span><input id="new-field-label"></label>
      <label class="field"><span>Pattern regex (optionnel)</span><input id="new-field-pattern"></label>
    </div>
    <button id="add-field-button">Ajouter ce champ</button>

    <h3>4. Test sur un document</h3>
    <div class="upload-row">
      <select id="test-doc-select">
        ${state.documents.map((doc) => `<option value="${doc.id}">${escapeHtml(doc.filename)}</option>`).join("")}
      </select>
      <button id="test-extraction-button">Tester l'extraction</button>
    </div>
    <div id="test-result"></div>

    <div class="actions">
      <button id="save-type-button" class="primary">Enregistrer le type</button>
      ${editor.id ? '<button id="delete-type-button" class="danger">Supprimer</button>' : ""}
    </div>
    <div id="editor-message"></div>
  `;

  $("edit-name").addEventListener("input", (e) => { editor.name = e.target.value; editor.dirty = true; });
  $("edit-description").addEventListener("input", (e) => { editor.description = e.target.value; editor.dirty = true; });
  $("edit-keywords").addEventListener("input", (e) => {
    editor.keywords = e.target.value.split(",").map((k) => k.trim()).filter(Boolean);
    editor.dirty = true;
  });
  card.querySelectorAll("input[data-sample]").forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) sampleSelection.add(checkbox.dataset.sample);
      else sampleSelection.delete(checkbox.dataset.sample);
    });
  });
  $("suggest-button").addEventListener("click", suggestFields);
  $("add-field-button").addEventListener("click", addManualField);
  $("test-extraction-button").addEventListener("click", testExtraction);
  $("save-type-button").addEventListener("click", saveType);
  if (editor.id) $("delete-type-button").addEventListener("click", deleteType);
  bindFieldRows();
  bindSuggestionButtons();
}

function renderSuggestions() {
  if (!suggestions.length) return '<p class="hint">Aucune suggestion. Lancez la suggestion automatique ou ajoutez des champs manuellement.</p>';
  return suggestions.map((s, i) => `
    <div class="suggestion">
      <div>
        <strong>${escapeHtml(s.label)}</strong> <code>${escapeHtml(s.key)}</code>
        <div class="hint">Trouvé dans ${s.occurrences}/${s.total_samples} document(s) — exemples : ${s.examples.map(escapeHtml).join(", ")}</div>
        <code class="pattern">${escapeHtml(s.pattern)}</code>
      </div>
      <div class="actions">
        <button class="primary" data-accept="${i}">Accepter</button>
        <button class="danger" data-refuse="${i}">Refuser</button>
      </div>
    </div>`).join("");
}

function bindSuggestionButtons() {
  document.querySelectorAll("[data-accept]").forEach((button) => {
    button.addEventListener("click", () => {
      const suggestion = suggestions[Number(button.dataset.accept)];
      editor.fields.push({ key: suggestion.key, label: suggestion.label, pattern: suggestion.pattern });
      suggestions.splice(Number(button.dataset.accept), 1);
      editor.dirty = true;
      renderEditor();
    });
  });
  document.querySelectorAll("[data-refuse]").forEach((button) => {
    button.addEventListener("click", () => {
      suggestions.splice(Number(button.dataset.refuse), 1);
      renderEditor();
    });
  });
}

function renderEditorFields() {
  if (!editor.fields.length) return '<p class="hint">Aucun champ retenu.</p>';
  return editor.fields.map((field, i) => `
    <div class="field-row">
      <input data-index="${i}" data-prop="label" value="${escapeHtml(field.label)}" placeholder="Label">
      <input data-index="${i}" data-prop="key" value="${escapeHtml(field.key)}" placeholder="Clé">
      <input data-index="${i}" data-prop="pattern" value="${escapeHtml(field.pattern || "")}" placeholder="Pattern regex (optionnel)">
      <button data-delete-field="${i}" class="danger">×</button>
    </div>`).join("");
}

function bindFieldRows() {
  document.querySelectorAll("#editor-fields input[data-index]").forEach((input) => {
    input.addEventListener("input", () => {
      editor.fields[Number(input.dataset.index)][input.dataset.prop] = input.value;
      editor.dirty = true;
    });
  });
  document.querySelectorAll("[data-delete-field]").forEach((button) => {
    button.addEventListener("click", () => {
      editor.fields.splice(Number(button.dataset.deleteField), 1);
      editor.dirty = true;
      renderEditor();
    });
  });
}

async function suggestFields() {
  const message = $("editor-message");
  try {
    const result = await api("/api/document-types/suggest-fields", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ document_ids: [...sampleSelection] }),
    });
    suggestions = result.suggestions;
    renderEditor();
  } catch (err) {
    $("editor-message").innerHTML = `<p class="error">${escapeHtml(err.message)}</p>`;
  }
}

function addManualField() {
  const key = $("new-field-key").value.trim();
  const label = $("new-field-label").value.trim() || key;
  const pattern = $("new-field-pattern").value.trim();
  if (!key) return;
  editor.fields.push({ key, label, pattern: pattern || null });
  editor.dirty = true;
  renderEditor();
}

async function testExtraction() {
  const docId = $("test-doc-select").value;
  if (!docId) return;
  const result = await api("/api/document-types/test-extraction", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ document_id: docId, fields: editor.fields }),
  });
  const entries = Object.entries(result.fields);
  $("test-result").innerHTML = entries.length
    ? `<table class="result-table">${entries.map(([k, v]) => `<tr><th>${escapeHtml(k)}</th><td>${escapeHtml(v)}</td></tr>`).join("")}</table>`
    : '<p class="hint">Aucun champ extrait avec cette configuration.</p>';
}

async function saveType() {
  if (!editor.name.trim()) {
    $("editor-message").innerHTML = '<p class="error">Le nom est obligatoire.</p>';
    return;
  }
  const payload = {
    id: editor.id,
    name: editor.name,
    description: editor.description,
    keywords: editor.keywords,
    fields: editor.fields,
  };
  const saved = await api(editor.id ? `/api/document-types/${editor.id}` : "/api/document-types", {
    method: editor.id ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  state.selectedTypeId = saved.id;
  await loadData();
  selectType(saved.id);
  $("editor-message").innerHTML = '<p class="hint">Type enregistré.</p>';
}

async function deleteType() {
  await api(`/api/document-types/${editor.id}`, { method: "DELETE" });
  state.selectedTypeId = null;
  editor = null;
  await loadData();
  renderEditor();
}

async function renderInbox() {
  const status = await api("/api/inbox/status");
  $("inbox-dir").textContent = status.inbox_dir;
  $("inbox-files").innerHTML = status.files.length
    ? `Fichiers présents (${status.files.length}) : ${status.files.map(escapeHtml).join(", ")}`
    : "Aucun fichier présent pour le moment.";
}

$("inbox-process-button").addEventListener("click", async () => {
  const result = await api("/api/inbox/process", { method: "POST" });
  $("inbox-result").innerHTML = `<p class="hint">${result.created} document(s) créé(s).${result.created ? "" : " Aucun nouveau fichier."}</p>`;
  await loadData();
});

loadData().catch((err) => {
  $("detail-card").innerHTML = `<p class="error">${escapeHtml(err.message)}</p>`;
});
