const state = {
  documents: [],
  extractions: {},
  selectedId: null,
};

const FIELD_LABELS = {
  numero: "N° de document",
  date: "Date",
  montant_total: "Montant total",
  devise: "Devise",
  email: "Email",
};

async function api(path, options) {
  const response = await fetch(path, options);
  if (!response.ok) {
    throw new Error(`Erreur API ${response.status}`);
  }
  return response.json();
}

async function loadData() {
  const [documents, extractions, stats] = await Promise.all([
    api("/api/documents"),
    api("/api/extractions"),
    api("/api/stats"),
  ]);
  state.documents = documents;
  state.extractions = Object.fromEntries(extractions.map((e) => [e.document_id, e]));
  renderStats(stats);
  renderList();
  if (state.selectedId) {
    renderDetail(state.selectedId);
  }
}

function renderStats(stats) {
  const extractions = stats.extractions || {};
  const cards = [
    { label: "Documents", value: stats.documents },
    { label: "En attente", value: extractions.pending || 0 },
    { label: "Validés", value: extractions.validated || 0 },
    { label: "Rejetés", value: extractions.rejected || 0 },
  ];
  document.getElementById("stats").innerHTML = cards
    .map((c) => `<div class="card stat"><span class="stat-value">${c.value}</span><span class="stat-label">${c.label}</span></div>`)
    .join("");
}

function statusBadge(extraction) {
  if (!extraction) return "";
  const labels = { pending: "En attente", validated: "Validé", rejected: "Rejeté" };
  return `<span class="badge status-${extraction.status}">${labels[extraction.status] || extraction.status}</span>`;
}

function renderList() {
  const list = document.getElementById("document-list");
  if (state.documents.length === 0) {
    list.innerHTML = '<li class="hint">Aucun document. Importez un .eml, .pdf ou .txt.</li>';
    return;
  }
  list.innerHTML = state.documents
    .map((doc) => {
      const extraction = state.extractions[doc.id];
      const active = doc.id === state.selectedId ? " class=\"active\"" : "";
      return `<li${active} data-id="${doc.id}">
        <div class="doc-title">${doc.kind === "email" ? "✉" : "📄"} ${doc.filename}</div>
        <div class="doc-meta">
          <span class="badge">${doc.classification || "non_classé"}</span>
          ${statusBadge(extraction)}
        </div>
      </li>`;
    })
    .join("");
  list.querySelectorAll("li[data-id]").forEach((li) => {
    li.addEventListener("click", () => {
      state.selectedId = li.dataset.id;
      renderList();
      renderDetail(state.selectedId);
    });
  });
}

function fieldInput(name, value) {
  const label = FIELD_LABELS[name] || name;
  return `<label class="field"><span>${label}</span>
    <input data-field="${name}" value="${value.replace(/"/g, "&quot;")}"></label>`;
}

function renderDetail(docId) {
  const card = document.getElementById("detail-card");
  const doc = state.documents.find((d) => d.id === docId);
  if (!doc) {
    card.innerHTML = "<h2>Détail</h2><p class=\"hint\">Document introuvable.</p>";
    return;
  }
  const extraction = state.extractions[doc.id];
  const fields = extraction ? extraction.fields : {};
  const allFields = [...new Set([...Object.keys(FIELD_LABELS), ...Object.keys(fields)])];

  const meta = [];
  if (doc.subject) meta.push(`<p><strong>Objet :</strong> ${doc.subject}</p>`);
  if (doc.sender) meta.push(`<p><strong>De :</strong> ${doc.sender}</p>`);
  if (doc.received_at) meta.push(`<p><strong>Reçu :</strong> ${doc.received_at}</p>`);
  if (doc.attachments && doc.attachments.length) {
    meta.push(`<p><strong>Pièces jointes :</strong> ${doc.attachments.map((a) => a.filename).join(", ")}</p>`);
  }

  card.innerHTML = `
    <h2>${doc.filename} ${statusBadge(extraction)}</h2>
    <p><span class="badge">${doc.kind}</span> <span class="badge">${doc.classification || "non_classé"}</span>
    ${(doc.matched_keywords || []).map((k) => `<span class="keyword">${k}</span>`).join(" ")}</p>
    ${meta.join("")}
    <h3>Champs extraits</h3>
    <div class="fields">${allFields.map((f) => fieldInput(f, fields[f] || "")).join("")}</div>
    <div class="actions">
      <button id="reextract-button">Relancer l'extraction</button>
      <button id="validate-button" class="primary">Valider</button>
      <button id="reject-button" class="danger">Rejeter</button>
    </div>
    <details><summary>Texte extrait</summary><pre>${doc.text.slice(0, 4000)}</pre></details>
  `;

  document.getElementById("reextract-button").addEventListener("click", () => runExtraction(doc.id));
  document.getElementById("validate-button").addEventListener("click", () => decide(doc.id, "validated"));
  document.getElementById("reject-button").addEventListener("click", () => decide(doc.id, "rejected"));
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
  const input = document.getElementById("file-input");
  if (!input.files.length) return;
  const body = new FormData();
  body.append("file", input.files[0]);
  await api("/api/documents", { method: "POST", body });
  input.value = "";
  await loadData();
}

document.getElementById("upload-button").addEventListener("click", upload);
loadData().catch((err) => {
  document.getElementById("detail-card").innerHTML = `<p class="error">${err.message}</p>`;
});
