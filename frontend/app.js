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
let keywordSuggestions = [];
let sampleSelection = new Set();
let suggestWithKeywords = false;

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(`Erreur API ${response.status} : ${detail}`);
  }
  return response.json();
}

function $(id) {
  return document.getElementById(id);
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

function confidenceBadge(level) {
  const labels = { high: "élevée", medium: "moyenne", low: "à vérifier" };
  if (!labels[level]) return "";
  return `<span class="confidence confidence-${level}">${labels[level]}</span>`;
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

function highlightText(text, value) {
  const content = text.slice(0, 8000);
  if (!value) return escapeHtml(content);
  const parts = content.split(new RegExp(`(${escapeRegExp(value)})`, "gi"));
  return parts
    .map((part) =>
      part.toLowerCase() === value.toLowerCase()
        ? `<mark>${escapeHtml(part)}</mark>`
        : escapeHtml(part)
    )
    .join("");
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
  const confidence = extraction ? extraction.confidence || {} : {};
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
    <div class="validation-grid">
      <div class="fields-panel">
        <h3>Champs extraits${docType ? ` — ${escapeHtml(docType.name)}` : ""}</h3>
        <p class="hint">Sélectionnez un champ pour le surligner dans le document.</p>
        ${keys.length ? keys.map((key) => `
          <label class="field"><span>${escapeHtml(labels[key] || key)} ${confidenceBadge(confidence[key])}</span>
          <input data-field="${escapeHtml(key)}" value="${escapeHtml(fields[key] || "")}"></label>`).join("")
          : '<p class="hint">Aucun champ configuré pour ce type. Configurez le type dans l\'onglet « Types de documents ».</p>'}
        <button id="fill-selection-button" disabled>Remplir le champ actif avec la sélection</button>
        <p class="hint">Sélectionnez du texte dans le document, puis cliquez pour remplir le champ actif.</p>
        <div class="actions">
          <button id="reextract-button">Relancer l'extraction</button>
          <button id="validate-button" class="primary">Valider</button>
          <button id="reject-button" class="danger">Rejeter</button>
        </div>
      </div>
      <div class="doc-panel">
        <h3>Document</h3>
        <pre id="doc-preview"></pre>
      </div>
    </div>
    <h3>Journal des actions</h3>
    <div id="actions-log"><p class="hint">Chargement…</p></div>
  `;

  $("reextract-button").addEventListener("click", () => runExtraction(doc.id));
  $("validate-button").addEventListener("click", () => decide(doc.id, "validated"));
  $("reject-button").addEventListener("click", () => decide(doc.id, "rejected"));
  let activeFieldKey = null;
  const preview = $("doc-preview");
  preview.innerHTML = highlightText(doc.text, "");
  const fillButton = $("fill-selection-button");
  card.querySelectorAll("input[data-field]").forEach((input) => {
    const update = () => {
      preview.innerHTML = highlightText(doc.text, input.value);
    };
    input.addEventListener("focus", () => {
      activeFieldKey = input.dataset.field;
      update();
    });
    input.addEventListener("input", update);
  });
  const updateFillButton = () => {
    const selection = window.getSelection();
    const hasSelection =
      selection &&
      selection.toString().trim().length > 0 &&
      preview.contains(selection.anchorNode);
    fillButton.disabled = !hasSelection || !activeFieldKey;
  };
  preview.addEventListener("mouseup", updateFillButton);
  preview.addEventListener("keyup", updateFillButton);
  fillButton.addEventListener("click", () => {
    const selection = window.getSelection().toString().trim();
    const input = card.querySelector(`input[data-field="${activeFieldKey}"]`);
    if (!input || !selection) return;
    input.value = selection;
    input.dispatchEvent(new Event("input"));
  });
  loadActionsLog(doc.id);
}

async function loadActionsLog(docId) {
  try {
    const entries = await api(`/api/actions?document_id=${docId}`);
    if (state.selectedDocId !== docId) return;
    const container = $("actions-log");
    if (!container) return;
    if (!entries.length) {
      container.innerHTML = '<p class="hint">Aucune action exécutée. Configurez des actions dans l\'onglet « Types de documents ».</p>';
      return;
    }
    container.innerHTML = entries
      .map((entry) => `
        <div class="suggestion">
          <div>
            <strong>${entry.action_type === "export_folder" ? "Export dossier" : escapeHtml(entry.action_type)}</strong>
            <div class="hint">${escapeHtml(entry.detail)} — ${escapeHtml(entry.executed_at)}</div>
          </div>
          <span class="badge status-${entry.status === "success" ? "validated" : "rejected"}">${entry.status === "success" ? "succès" : "erreur"}</span>
        </div>`)
      .join("");
  } catch (err) {
    const container = $("actions-log");
    if (container) container.innerHTML = `<p class="error">${escapeHtml(err.message)}</p>`;
  }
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

function resetEditorDraft(type) {
  state.selectedTypeId = type ? type.id : null;
  editor = type ? JSON.parse(JSON.stringify(type)) : { id: null, name: "", prompt: "", keywords: [], fields: [] };
  editor.actions = editor.actions || [];
  editor.dirty = false;
  suggestions = [];
  keywordSuggestions = [];
  sampleSelection = new Set();
  suggestWithKeywords = false;
  renderTypesList();
  renderEditor();
}

function selectType(typeId) {
  resetEditorDraft(state.types.find((t) => t.id === typeId));
}

$("new-type-button").addEventListener("click", () => resetEditorDraft(null));

function renderEditor() {
  const card = $("type-editor");
  if (!editor) {
    card.innerHTML = "<h2>Configuration</h2><p class=\"hint\">Sélectionnez un type dans la liste ou créez-en un nouveau.</p>";
    return;
  }
  card.innerHTML = `
    <h2>${editor.id ? `Type : ${escapeHtml(editor.name)}` : "Nouveau use case"}</h2>

    <h3>1. Décrire le use case</h3>
    <div class="form-grid">
      <label class="field"><span>Nom</span><input id="edit-name" value="${escapeHtml(editor.name)}"></label>
      <label class="field"><span>Mots-clés de classification (séparés par des virgules)</span><input id="edit-keywords" value="${escapeHtml((editor.keywords || []).join(", "))}"></label>
    </div>
    <label class="field field-full"><span>Prompt — décrivez le use case</span>
      <textarea id="edit-prompt" rows="3" placeholder="Ex. Factures fournisseurs : extraire le numéro de facture, la date, le montant total TTC et l'email de contact.">${escapeHtml(editor.prompt)}</textarea>
    </label>

    <h3>2. Charger des documents types</h3>
    <p class="hint">Cochez un ou plusieurs documents représentatifs de ce use case. Si aucune case n'est cochée, tous les documents sont utilisés.</p>
    <div class="sample-list">
      ${state.documents.length ? state.documents.map((doc) => `
        <label class="sample"><input type="checkbox" data-sample="${doc.id}" ${sampleSelection.has(doc.id) ? "checked" : ""}>
        ${escapeHtml(doc.filename)} <span class="hint">(${escapeHtml(typeName(doc.classification))})</span></label>`).join("")
        : '<p class="hint">Aucun document importé pour le moment.</p>'}
    </div>
    <div class="upload-row">
      <button id="suggest-button">Suggérer les champs et la classification</button>
      <label class="sample"><input type="checkbox" id="suggest-keywords" ${suggestWithKeywords ? "checked" : ""}> incluant les mots-clés</label>
    </div>

    <h3>3. Suggestions — à accepter ou refuser</h3>
    <h4>Champs à extraire</h4>
    <div id="suggestions">${renderSuggestions()}</div>
    <h4>Mots-clés de classification</h4>
    <div id="keyword-suggestions">${renderKeywordSuggestions()}</div>

    <h3>4. Champs retenus pour l'extraction</h3>
    <div id="editor-fields">${renderEditorFields()}</div>
    <div class="form-grid">
      <label class="field"><span>Clé (ex. montant_total)</span><input id="new-field-key"></label>
      <label class="field"><span>Label</span><input id="new-field-label"></label>
      <label class="field field-full"><span>Pattern regex (optionnel)</span><input id="new-field-pattern"></label>
    </div>
    <button id="add-field-button">Ajouter ce champ</button>

    <h3>5. Actions après validation</h3>
    <p class="hint">Ces actions sont exécutées quand un document de ce use case est validé (export dans data/exports/&lt;type&gt;/).</p>
    <div id="editor-actions">${renderEditorActions()}</div>
    <button id="add-action-button">Ajouter une action d'export</button>

    <h3>6. Test sur un document</h3>
    <div class="upload-row">
      <select id="test-doc-select">
        ${state.documents.map((doc) => `<option value="${doc.id}">${escapeHtml(doc.filename)}</option>`).join("")}
      </select>
      <button id="test-extraction-button">Tester l'extraction</button>
    </div>
    <div id="test-result"></div>

    <div class="actions">
      <button id="save-type-button" class="primary">Enregistrer le use case</button>
      ${editor.id ? '<button id="delete-type-button" class="danger">Supprimer</button>' : ""}
    </div>
    <div id="editor-message"></div>
  `;

  $("edit-name").addEventListener("input", (e) => { editor.name = e.target.value; editor.dirty = true; });
  $("edit-prompt").addEventListener("input", (e) => { editor.prompt = e.target.value; editor.dirty = true; });
  $("edit-keywords").addEventListener("input", (e) => {
    editor.keywords = e.target.value.split(",").map((k) => k.trim()).filter(Boolean);
    editor.dirty = true;
  });
  $("suggest-keywords").addEventListener("change", (e) => { suggestWithKeywords = e.target.checked; });
  card.querySelectorAll("input[data-sample]").forEach((checkbox) => {
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) sampleSelection.add(checkbox.dataset.sample);
      else sampleSelection.delete(checkbox.dataset.sample);
    });
  });
  $("suggest-button").addEventListener("click", suggestFields);
  $("add-field-button").addEventListener("click", addManualField);
  $("add-action-button").addEventListener("click", addAction);
  $("test-extraction-button").addEventListener("click", testExtraction);
  $("save-type-button").addEventListener("click", saveType);
  if (editor.id) $("delete-type-button").addEventListener("click", deleteType);
  bindFieldRows();
  bindActionRows();
  bindSuggestionButtons();
  bindKeywordButtons();
}

function renderEditorActions() {
  if (!editor.actions.length) return '<p class="hint">Aucune action configurée.</p>';
  return editor.actions.map((action, i) => `
    <div class="field-row">
      <span class="badge">Export dossier</span>
      <select data-action-index="${i}" data-prop="format">
        <option value="json" ${action.format === "json" ? "selected" : ""}>JSON</option>
        <option value="csv" ${action.format === "csv" ? "selected" : ""}>CSV</option>
      </select>
      <span class="hint">data/exports/${escapeHtml(editor.id || "&lt;nouveau&gt;")}/</span>
      <button data-delete-action="${i}" class="danger">×</button>
    </div>`).join("");
}

function bindActionRows() {
  document.querySelectorAll("#editor-actions select[data-action-index]").forEach((select) => {
    select.addEventListener("change", () => {
      editor.actions[Number(select.dataset.actionIndex)][select.dataset.prop] = select.value;
      editor.dirty = true;
    });
  });
  document.querySelectorAll("[data-delete-action]").forEach((button) => {
    button.addEventListener("click", () => {
      editor.actions.splice(Number(button.dataset.deleteAction), 1);
      editor.dirty = true;
      renderEditor();
    });
  });
}

function addAction() {
  editor.actions.push({ type: "export_folder", format: "json" });
  editor.dirty = true;
  renderEditor();
}

function renderSuggestions() {
  if (!suggestions.length) return '<p class="hint">Aucune suggestion de champ. Lancez la suggestion automatique ou ajoutez des champs manuellement.</p>';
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

function renderKeywordSuggestions() {
  if (!keywordSuggestions.length) {
    return suggestWithKeywords
      ? '<p class="hint">Aucun mot-clé suggéré.</p>'
      : '<p class="hint">Cochez « incluant les mots-clés » avant de lancer la suggestion pour obtenir des propositions de classification.</p>';
  }
  return keywordSuggestions.map((k, i) => `
    <div class="suggestion">
      <div><strong>${escapeHtml(k.keyword)}</strong> <span class="hint">${k.occurrences}/${k.total_samples} document(s)</span></div>
      <div class="actions">
        <button class="primary" data-accept-kw="${i}">Accepter</button>
        <button class="danger" data-refuse-kw="${i}">Refuser</button>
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

function bindKeywordButtons() {
  document.querySelectorAll("[data-accept-kw]").forEach((button) => {
    button.addEventListener("click", () => {
      const suggestion = keywordSuggestions[Number(button.dataset.acceptKw)];
      if (!editor.keywords.includes(suggestion.keyword)) {
        editor.keywords.push(suggestion.keyword);
      }
      keywordSuggestions.splice(Number(button.dataset.acceptKw), 1);
      editor.dirty = true;
      renderEditor();
    });
  });
  document.querySelectorAll("[data-refuse-kw]").forEach((button) => {
    button.addEventListener("click", () => {
      keywordSuggestions.splice(Number(button.dataset.refuseKw), 1);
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
  try {
    const result = await api("/api/document-types/suggest-fields", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        document_ids: [...sampleSelection],
        with_classification: suggestWithKeywords,
      }),
    });
    suggestions = result.suggestions;
    keywordSuggestions = result.keyword_suggestions || [];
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
    prompt: editor.prompt,
    keywords: editor.keywords,
    fields: editor.fields,
    actions: editor.actions,
  };
  const saved = await api(editor.id ? `/api/document-types/${editor.id}` : "/api/document-types", {
    method: editor.id ? "PUT" : "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  await loadData();
  selectType(saved.id);
  $("editor-message").innerHTML = '<p class="hint">Use case enregistré.</p>';
}

async function deleteType() {
  await api(`/api/document-types/${editor.id}`, { method: "DELETE" });
  editor = null;
  state.selectedTypeId = null;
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
