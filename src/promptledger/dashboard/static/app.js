const LAYOUT_KEY = "promptledger.dashboard.cardOrder.v1";

const state = {
  allPrompts: [],
  prompts: [],
  facets: {},
  stats: null,
  selectedPrompt: null,
  workspacePrompt: null,
  selectedVersion: null,
  selectedVersionDetail: null,
  versions: [],
  versionDetails: new Map(),
  compareInitialized: false,
  detailTab: "overview",
  draggedPromptId: null,
  selectedCards: new Set(),
  toastTimer: null,
};

const el = (id) => document.getElementById(id);

async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.error ? `${body.error} (HTTP ${response.status})` : `Request failed: ${response.status}`);
  }
  return response.json();
}

function formatDate(value) {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function badge(text) {
  const span = document.createElement("span");
  span.className = "badge";
  const lower = text.toLowerCase();
  if (lower.includes("stable")) span.classList.add("badge-stable");
  if (lower.includes("milestone")) span.classList.add("badge-milestone");
  if (lower.startsWith("label:")) span.classList.add("badge-label");
  span.textContent = text;
  return span;
}

function appendBadges(target, items) {
  target.innerHTML = "";
  items.filter(Boolean).forEach((item) => target.append(badge(item)));
}

function showToast(message) {
  const toast = el("toast");
  toast.textContent = message;
  toast.classList.remove("is-hidden");
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => toast.classList.add("is-hidden"), 1700);
}

function setOptions(select, values, label) {
  select.innerHTML = "";
  select.append(new Option(label, ""));
  values.forEach((value) => select.append(new Option(value, value)));
  refreshCustomSelect(select);
}

function enhanceSelect(select) {
  if (select.dataset.enhanced === "true") return;
  select.dataset.enhanced = "true";
  select.classList.add("native-select");
  const wrapper = document.createElement("div");
  wrapper.className = "custom-select";
  wrapper.innerHTML = `
    <button class="custom-select-trigger" type="button">
      <span></span>
      <i></i>
    </button>
    <div class="custom-select-menu"></div>
  `;
  select.parentNode.insertBefore(wrapper, select.nextSibling);
  wrapper.prepend(select);

  const trigger = wrapper.querySelector(".custom-select-trigger");
  const menu = wrapper.querySelector(".custom-select-menu");
  const label = wrapper.closest("label");
  trigger.setAttribute("aria-label", select.getAttribute("aria-label") || label?.childNodes[0]?.textContent.trim() || select.id);
  trigger.setAttribute("aria-expanded", "false");
  const sync = () => trigger.setAttribute("aria-expanded", String(wrapper.classList.contains("open")));
  new MutationObserver(sync).observe(wrapper, {attributes:true, attributeFilter:["class"]});
  wrapper.addEventListener("keydown", event => {
    if (event.key === "Escape" && wrapper.classList.contains("open")) {
      event.preventDefault(); event.stopPropagation(); wrapper.classList.remove("open"); trigger.focus();
    } else if (["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) {
      event.preventDefault(); wrapper.classList.add("open");
      const items = [...menu.querySelectorAll("button:not(:disabled)")];
      const current = items.indexOf(document.activeElement);
      const index = event.key === "Home" ? 0 : event.key === "End" ? items.length-1 : current < 0 ? (event.key === "ArrowDown" ? 0 : items.length-1) : (current + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
      items[index]?.focus();
    } else if (event.key === "Tab") { wrapper.classList.remove("open"); }
  });
  trigger.addEventListener("click", (event) => {
    event.preventDefault();
    document.querySelectorAll(".custom-select.open").forEach((item) => {
      if (item !== wrapper) item.classList.remove("open");
    });
    wrapper.classList.toggle("open");
  });
  refreshCustomSelect(select);
}

function refreshCustomSelect(select) {
  if (select.dataset.enhanced !== "true") return;
  const wrapper = select.closest(".custom-select");
  if (!wrapper) return;
  const triggerText = wrapper.querySelector(".custom-select-trigger span");
  const menu = wrapper.querySelector(".custom-select-menu");
  const selected = select.options[select.selectedIndex];
  triggerText.textContent = selected ? selected.textContent : "No options";
  wrapper.querySelector(".custom-select-trigger").disabled = select.disabled || !select.options.length;
  menu.innerHTML = "";
  [...select.options].forEach((option) => {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "custom-select-option";
    if (option.value === select.value) item.classList.add("selected");
    item.textContent = option.textContent;
    item.disabled = option.disabled;
    item.addEventListener("click", (event) => {
      event.preventDefault();
      select.value = option.value;
      wrapper.classList.remove("open");
      refreshCustomSelect(select);
      wrapper.querySelector(".custom-select-trigger").focus();
      select.dispatchEvent(new Event("change", { bubbles: true }));
    });
    menu.append(item);
  });
}

function loadLayoutOrder() {
  try {
    const saved = JSON.parse(localStorage.getItem(LAYOUT_KEY) || "{}");
    return saved && typeof saved === "object" ? saved : {};
  } catch {
    return {};
  }
}

function saveLayoutOrder() {
  const order = {};
  state.prompts.forEach((prompt, index) => {
    order[prompt.prompt_id] = index;
  });
  localStorage.setItem(LAYOUT_KEY, JSON.stringify(order));
}

function resetLayout() {
  localStorage.removeItem(LAYOUT_KEY);
  el("sort-mode").value = "updated";
  refreshCustomSelect(el("sort-mode"));
  state.prompts = [...state.prompts].sort((a, b) => b.updated_at.localeCompare(a.updated_at));
  renderBoard();
}

function renderStats(stats) {
  const target = el("stats");
  target.innerHTML = "";
  [
    ["Prompts", stats.prompt_ids],
    ["Versions", stats.versions],
    ["Collections", stats.collections],
    ["Marked", stats.marked_versions],
  ].forEach(([label, value]) => {
    const card = document.createElement("div");
    card.className = "stat-card";
    card.innerHTML = `<strong></strong><span></span>`;
    card.querySelector("strong").textContent = value;
    card.querySelector("span").textContent = label;
    target.append(card);
  });
  el("version-count").textContent = stats.versions;
}

function metadataItems(prompt) {
  return [
    prompt.env && `env: ${prompt.env}`,
    prompt.collection && `collection: ${prompt.collection}`,
    prompt.role && `role: ${prompt.role}`,
    ...prompt.tags.map((tag) => `tag: ${tag}`),
    ...prompt.labels.map((label) => `label: ${label}`),
    ...prompt.markers,
  ];
}

function sortPrompts(prompts) {
  const mode = el("sort-mode").value;
  const items = [...prompts];
  if (mode === "id") {
    return items.sort((a, b) => a.prompt_id.localeCompare(b.prompt_id));
  }
  if (mode === "collection") {
    return items.sort((a, b) => {
      const collectionCompare = (a.collection || "").localeCompare(b.collection || "");
      return collectionCompare || a.prompt_id.localeCompare(b.prompt_id);
    });
  }
  if (mode === "layout") {
    const order = loadLayoutOrder();
    return items.sort((a, b) => {
      const left = order[a.prompt_id] ?? Number.MAX_SAFE_INTEGER;
      const right = order[b.prompt_id] ?? Number.MAX_SAFE_INTEGER;
      return left - right || b.updated_at.localeCompare(a.updated_at);
    });
  }
  return items.sort((a, b) => b.updated_at.localeCompare(a.updated_at));
}

function renderBoard() {
  const board = el("workspace-board");
  board.innerHTML = "";
  state.prompts = sortPrompts(state.prompts);
  el("card-count").textContent = `${state.prompts.length} card${state.prompts.length === 1 ? "" : "s"}`;
  el("workspace-empty").classList.toggle("is-hidden", state.prompts.length > 0);
  el("compare-selected").classList.toggle("is-hidden", state.selectedCards.size !== 2);
  if (!state.prompts.length) return;

  state.prompts.forEach((prompt) => {
    const card = document.createElement("article");
    card.className = "workspace-card";
    card.draggable = true;
    card.tabIndex = 0;
    card.dataset.promptId = prompt.prompt_id;
    if (state.selectedPrompt === prompt.prompt_id) card.classList.add("active");
    if (state.selectedCards.has(prompt.prompt_id)) card.classList.add("selected");
    card.innerHTML = `
      <div class="card-top">
        <label class="card-select" title="Select for compare">
          <input type="checkbox">
          <span></span>
        </label>
        <div>
          <div class="card-kicker"></div>
          <h3></h3>
        </div>
        <div class="card-top-actions">
          <span class="version-pill"></span>
          <button class="card-menu-button" type="button" aria-label="Card actions">...</button>
          <div class="card-action-menu">
            <button type="button" data-action="open">Open</button>
            <button type="button" data-action="copy-prompt">Copy latest prompt</button>
            <button type="button" data-action="copy-command">Copy CLI command</button>
            <button type="button" data-action="stable"></button>
            <button type="button" data-action="milestone"></button>
          </div>
        </div>
      </div>
      <p class="card-preview"></p>
      <div class="card-meta"></div>
      <div class="card-footer">
        <span class="updated"></span>
        <button class="open-button" type="button">Open</button>
      </div>
    `;
    card.querySelector(".card-kicker").textContent = prompt.collection || "Uncollected";
    card.querySelector("h3").textContent = prompt.prompt_id;
    card.querySelector(".version-pill").textContent = `v${prompt.version}`;
    card.querySelector('[data-action="stable"]').textContent = prompt.markers.includes("stable") ? "Remove stable" : "Mark latest as stable";
    card.querySelector('[data-action="milestone"]').textContent = prompt.markers.includes("milestone") ? "Remove milestone" : "Mark latest as milestone";
    card.querySelector(".card-select input").checked = state.selectedCards.has(prompt.prompt_id);
    card.querySelector(".card-preview").textContent = prompt.content_preview || "No preview available.";
    card.querySelector(".updated").textContent = formatDate(prompt.updated_at);
    const meta = card.querySelector(".card-meta");
    const cardBadges = [prompt.evaluation_status, ...prompt.markers, prompt.env, prompt.role, ...prompt.tags].filter(Boolean);
    const visibleBadges = cardBadges.length > 4 ? cardBadges.slice(0, 3) : cardBadges;
    visibleBadges.forEach((item) => {const chip=badge(item);chip.title=item;meta.append(chip);});
    if (cardBadges.length > 4) {
      const more = badge(`+${cardBadges.length - 3} more`);
      more.title = cardBadges.slice(3).join(', ');
      meta.append(more);
    }
    card.querySelector('h3').title = prompt.prompt_id;
    card.querySelector('.card-kicker').title = prompt.collection || 'Uncollected';

    card.addEventListener("click", (event) => {
      if (event.shiftKey) {
        toggleCardSelection(prompt.prompt_id);
        return;
      }
      if (event.target.closest(".card-select, .card-menu-button, .card-action-menu")) return;
      openPrompt(prompt.prompt_id);
    });
    card.addEventListener("keydown", (event) => {
      if (event.key === "Enter") openPrompt(prompt.prompt_id);
    });
    card.querySelector(".card-select input").addEventListener("change", (event) => {
      event.stopPropagation();
      toggleCardSelection(prompt.prompt_id);
    });
    card.querySelector(".card-menu-button").addEventListener("click", (event) => {
      event.stopPropagation();
      document.querySelectorAll(".workspace-card.menu-open").forEach((item) => {
        if (item !== card) item.classList.remove("menu-open");
      });
      card.classList.toggle("menu-open");
    });
    card.querySelector(".card-action-menu").addEventListener("click", async (event) => {
      const action = event.target.dataset.action;
      if (!action) return;
      event.stopPropagation();
      card.classList.remove("menu-open");
      await handleCardAction(action, prompt);
    });
    card.addEventListener("dragstart", (event) => {
      state.draggedPromptId = prompt.prompt_id;
      card.classList.add("dragging");
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", prompt.prompt_id);
    });
    card.addEventListener("dragend", () => {
      state.draggedPromptId = null;
      card.classList.remove("dragging");
      document.querySelectorAll(".workspace-card.drop-target").forEach((item) => item.classList.remove("drop-target"));
    });
    card.addEventListener("dragover", (event) => {
      event.preventDefault();
      if (state.draggedPromptId && state.draggedPromptId !== prompt.prompt_id) {
        card.classList.add("drop-target");
      }
    });
    card.addEventListener("dragleave", () => card.classList.remove("drop-target"));
    card.addEventListener("drop", (event) => {
      event.preventDefault();
      card.classList.remove("drop-target");
      reorderCards(state.draggedPromptId, prompt.prompt_id);
    });
    board.append(card);
  });
}

function reorderCards(sourceId, targetId) {
  if (!sourceId || !targetId || sourceId === targetId) return;
  const sourceIndex = state.prompts.findIndex((prompt) => prompt.prompt_id === sourceId);
  const targetIndex = state.prompts.findIndex((prompt) => prompt.prompt_id === targetId);
  if (sourceIndex < 0 || targetIndex < 0) return;
  const [moved] = state.prompts.splice(sourceIndex, 1);
  state.prompts.splice(targetIndex, 0, moved);
  el("sort-mode").value = "layout";
  refreshCustomSelect(el("sort-mode"));
  saveLayoutOrder();
  renderBoard();
}

function toggleCardSelection(promptId) {
  if (state.selectedCards.has(promptId)) {
    state.selectedCards.delete(promptId);
  } else {
    if (state.selectedCards.size >= 2) {
      const first = state.selectedCards.values().next().value;
      state.selectedCards.delete(first);
    }
    state.selectedCards.add(promptId);
  }
  renderBoard();
}

async function loadLatestPrompt(prompt) {
  return getJson(`/api/prompts/${encodeURIComponent(prompt.prompt_id)}/versions/${prompt.version}`);
}

async function handleCardAction(action, prompt) {
  if (action === "open") {
    await openPrompt(prompt.prompt_id);
    return;
  }
  if (action === "copy-prompt") {
    const latest = await loadLatestPrompt(prompt);
    await copyText(latest.content || "", "Copied prompt");
    return;
  }
  if (action === "copy-command") {
    await copyText(`promptledger add --id ${prompt.prompt_id} --file <path> --quick`, "Copied command");
    return;
  }
  if (action === "stable" || action === "milestone") {
    const present = prompt.markers.includes(action);
    await toggleMarker(prompt.prompt_id, prompt.version, action, !present);
    showToast(present ? `Removed ${action}` : `Marked as ${action}`);
    await refreshDashboardData();
    return;
  }
}

async function toggleMarker(promptId, version, markerName, shouldSet) {
  const method = shouldSet ? "POST" : "DELETE";
  const response = await fetch(
    `/api/prompts/${encodeURIComponent(promptId)}/versions/${version}/markers/${markerName}`,
    { method, headers: {"X-PromptLedger-Token": await dashboardToken()} },
  );
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.error || `Marker update failed: ${response.status}`);
  }
  return response.json();
}

let detailGeneration = 0, versionGeneration = 0, compareGeneration = 0;
let detailReturnFocus = null;
function detailStatus(message = "") {
  el("detail-status").textContent = message;
  el("detail-status").hidden = !message;
}
function showDetailModal() {
  el("detail-modal").classList.remove("is-hidden");
  document.body.classList.add("detail-open");
  document.querySelector(".app-shell").inert = true;
  el("modal-close").focus();
}
function showDetailTab(tab) {
  state.detailTab = tab;
  ++compareGeneration;
  document.querySelectorAll("[data-detail-tab]").forEach(button => {
    button.setAttribute("aria-pressed", String(button.dataset.detailTab === tab));
  });
  document.querySelectorAll("[data-detail-view]").forEach(panel => {
    panel.classList.toggle("is-hidden", panel.dataset.detailView !== tab);
  });
  if (tab === "history") renderTimeline();
  if (tab === "evaluations") renderEvaluations(state.selectedVersionDetail?.evaluations || []);
  if (tab === "compare") {
    if (!state.compareInitialized) updateCompareOptions();
    renderCompare();
  }
}
function syncDetailVersionPicker() {
  const select = el("detail-version");
  select.replaceChildren(...state.versions.map(v => new Option(`v${v.version}${v.version === state.versions[0]?.version ? " · Latest" : ""}`, v.version)));
  select.value = String(state.selectedVersion);
  refreshCustomSelect(select);
  el("detail-version-count").textContent = state.versions.length;
  const compare = document.querySelector('[data-detail-tab="compare"]');
  compare.disabled = state.versions.length < 2;
  compare.title = compare.disabled ? "Save another version to compare changes" : "Compare two versions";
}
async function loadVersion(versionNumber, promptId = state.selectedPrompt) {
  const key = `${promptId}@${versionNumber}`;
  const cached = state.versionDetails.get(key);
  if (cached) return cached;
  const data = await getJson(`/api/prompts/${encodeURIComponent(promptId)}/versions/${versionNumber}`);
  if (state.selectedPrompt === promptId) state.versionDetails.set(key, data);
  return data;
}
async function openPrompt(promptId) {
  const generation = ++detailGeneration;
  ++versionGeneration; ++compareGeneration;
  detailReturnFocus = document.activeElement;
  try {
    const data = await getJson(`/api/prompts/${encodeURIComponent(promptId)}`);
    if (generation !== detailGeneration || !data.latest) return;
    state.selectedPrompt = promptId;
    state.workspacePrompt = promptId;
    state.versionDetails.clear();
    state.compareInitialized = false;
    state.versions = data.versions;
    state.selectedVersion = data.latest.version;
    state.versionDetails.set(`${promptId}@${data.latest.version}`, data.latest);
    document.querySelectorAll(".workspace-card").forEach(card => card.classList.toggle("active", card.dataset.promptId === promptId));
    el("detail-modal").classList.remove("compare-only");
    el("detail-modal").scrollTop = 0;
    detailStatus();
    document.querySelector(".detail-more").open = false;
    state.detailTab = "overview";
    renderSelectedVersion(data.latest);
    syncDetailVersionPicker();
    showDetailTab("overview");
    showDetailModal();
  } catch (error) {
    if (generation === detailGeneration) showToast(error.message);
  }
}
function closeModal() {
  ++detailGeneration; ++versionGeneration; ++compareGeneration;
  if (el("detail-modal").classList.contains("is-hidden")) return;
  el("detail-modal").classList.add("is-hidden");
  document.body.classList.remove("detail-open");
  document.querySelector(".app-shell").inert = false;
  if (detailReturnFocus?.isConnected && detailReturnFocus.getClientRects().length) detailReturnFocus.focus();
  else el("p1-new")?.focus();
}

function renderSelectedVersion(version) {
  state.selectedVersionDetail = version;
  el("modal-title").textContent = version.prompt_id;
  el("prompt-subtitle").textContent = version.reason || "No reason recorded";
  el("code-title").textContent = `${version.prompt_id}@v${version.version}`;
  el("prompt-content").textContent = version.content || "(empty prompt text)";
  el("modal-meta").innerHTML = "";
  [
    `version ${version.version}`,
    formatDate(version.created_at),
    version.content_hash && `hash ${version.content_hash.slice(0, 10)}`,
  ].filter(Boolean).forEach((item) => {
    const span = document.createElement("span");
    span.textContent = item;
    el("modal-meta").append(span);
  });
  appendBadges(el("modal-badges"), metadataItems(version));
  appendBadges(el("code-badges"), [
    version.env,
    version.collection,
    version.role,
    ...version.markers,
  ]);
  el("detail-eval-count").textContent = (version.evaluations || []).length;
  el("copy-prompt").textContent = "Copy prompt";
  if (state.detailTab === "evaluations") renderEvaluations(version.evaluations || []);
}

function renderEvaluations(runs) {
  const target = el("evaluation-history");
  target.innerHTML = "";
  el("evaluation-subtitle").textContent = runs.length
    ? `${runs.length} run${runs.length === 1 ? "" : "s"}, newest first`
    : "No evaluation data for this version";
  if (!runs.length) {
    const empty = document.createElement("p");
    empty.className = "evaluation-empty";
    empty.textContent = "No tests recorded yet. Use Run evaluation to test this version with Ollama, or import external results using the CLI.";
    target.append(empty);
    return;
  }
  runs.forEach((run) => {
    const item = document.createElement("article");
    item.className = "evaluation-run";
    const head = document.createElement("div");
    head.className = "evaluation-run-head";
    const title = document.createElement("strong");
    title.textContent = `${run.suite} · run ${run.id}`;
    const time = document.createElement("span");
    time.textContent = formatDate(run.created_at);
    head.append(title, time);
    item.append(head);
    appendBadges(item.appendChild(document.createElement("div")), [
      run.model && `model: ${run.model}`,
      run.dataset_hash && `dataset: ${run.dataset_hash}`,
    ]);
    const table = document.createElement("table");
    Object.keys(run.metrics).sort().forEach((name) => {
      const row = table.insertRow();
      row.insertCell().textContent = name;
      row.insertCell().textContent = String(run.metrics[name]);
    });
    item.append(table);
    if (run.metadata && Object.keys(run.metadata).length) {
      const metadata = document.createElement("pre");
      metadata.textContent = JSON.stringify(run.metadata, null, 2);
      item.append(metadata);
    }
    target.append(item);
  });
}

function renderTimeline() {
  const target = el("timeline");
  target.innerHTML = "";
  el("timeline-subtitle").textContent = `${state.versions.length} versions, newest first`;
  state.versions.forEach((version, index) => {
    const item = document.createElement("div");
    item.className = "timeline-item";
    if (version.version === state.selectedVersion) item.classList.add("active");
    item.innerHTML = `
      <button type="button" class="timeline-main">
        <strong></strong>
        <span class="timeline-date"></span>
      </button>
      <p></p>
      <div class="timeline-badges"></div>
      <div class="timeline-actions">
        <button type="button" data-marker="stable"></button>
        <button type="button" data-marker="milestone"></button>
      </div>
    `;
    item.querySelector("strong").textContent = `Version ${version.version}`;
    item.querySelector(".timeline-date").textContent = formatDate(version.created_at);
    item.querySelector("p").textContent = version.reason || (state.versions.length === 1 ? "First version" : "No reason recorded");
    const badges = item.querySelector(".timeline-badges");
    if (index === 0) badges.append(badge("latest"));
    [...version.markers, ...version.labels.map((label) => `label: ${label}`)]
      .slice(0, 4)
      .forEach((itemText) => badges.append(badge(itemText)));
    item.querySelector('[data-marker="stable"]').textContent = version.markers.includes("stable") ? "Remove stable" : "Mark stable";
    item.querySelector('[data-marker="milestone"]').textContent = version.markers.includes("milestone") ? "Remove milestone" : "Mark milestone";
    item.querySelector(".timeline-actions").addEventListener("click", async (event) => {
      const marker = event.target.dataset.marker;
      if (!marker) return;
      event.stopPropagation();
      const present = version.markers.includes(marker);
      await toggleMarker(version.prompt_id, version.version, marker, !present);
      showToast(present ? `Removed ${marker}` : `Marked as ${marker}`);
      await refreshDashboardData();
    });
    item.querySelector(".timeline-main").addEventListener("click", async () => {
      await selectVersion(version.version);
      if (state.selectedVersion === version.version && !el("detail-modal").classList.contains("is-hidden")) showDetailTab("overview");
    });
    target.append(item);
  });
}

async function selectVersion(versionNumber) {
  const generation = ++versionGeneration;
  const promptId = state.selectedPrompt;
  detailStatus(`Loading v${versionNumber}…`);
  try {
    const version = await loadVersion(versionNumber, promptId);
    if (generation !== versionGeneration || promptId !== state.selectedPrompt) return;
    state.selectedVersion = versionNumber;
    renderSelectedVersion(version);
    el("detail-version").value = String(versionNumber);
    refreshCustomSelect(el("detail-version"));
    if (state.detailTab === "history") renderTimeline();
    detailStatus();
  } catch(error) {
    if (generation === versionGeneration) {
      el("detail-version").value = String(state.selectedVersion);
      refreshCustomSelect(el("detail-version"));
      detailStatus(error.message);
    }
  }
}

function updateCompareOptions() {
  const left = el("compare-left");
  const right = el("compare-right");
  const previousLeft = left.value;
  const previousRight = right.value;
  left.innerHTML = "";
  right.innerHTML = "";
  state.versions.forEach((version) => {
    left.append(new Option(`${state.selectedPrompt}@v${version.version}`, version.version));
    right.append(new Option(`${state.selectedPrompt}@v${version.version}`, version.version));
  });
  if (!state.compareInitialized) {
    if (state.versions.length > 1) {
      left.value = state.versions[1].version;
      right.value = state.versions[0].version;
    } else if (state.versions.length === 1) {
      left.value = state.versions[0].version;
      right.value = state.versions[0].version;
    }
    state.compareInitialized = true;
  } else {
    left.value = previousLeft || state.selectedVersion;
    right.value = previousRight || state.selectedVersion;
  }
  refreshCustomSelect(left);
  refreshCustomSelect(right);
}

function renderDiffLine(target, item) {
  const row = document.createElement("div");
  row.className = `diff-line diff-${item.type}`;
  const number = document.createElement("span");
  number.className = "diff-number";
  number.textContent = item.number || "";
  const text = document.createElement("span");
  text.className = "diff-text";
  text.textContent = item.text || " ";
  row.append(number, text);
  target.append(row);
}

function renderStructuredCompare(left, right, diff, evaluation = null) {
  el("compare-left-label").textContent = `${left.prompt_id}@v${left.version}`;
  el("compare-right-label").textContent = `${right.prompt_id}@v${right.version}`;
  const leftTarget = el("compare-left-text");
  const rightTarget = el("compare-right-text");
  leftTarget.innerHTML = "";
  rightTarget.innerHTML = "";
  diff.opcodes.forEach((opcode) => {
    opcode.left.forEach((item) => renderDiffLine(leftTarget, item));
    opcode.right.forEach((item) => renderDiffLine(rightTarget, item));
  });
  renderEvaluationComparison(evaluation);
}

function renderEvaluationComparison(comparison) {
  const target = el("evaluation-comparison");
  target.innerHTML = "";
  if (!comparison) {
    target.textContent = "No compatible evaluation runs for these versions.";
    return;
  }
  const heading = document.createElement("strong");
  heading.textContent = `Evaluation deltas · ${comparison.suite} · ${comparison.model || "no model"}`;
  target.append(heading);
  const table = document.createElement("table");
  const header = table.insertRow();
  ["Metric", "Baseline", "Candidate", "Delta", "Delta %"].forEach((text) => {
    header.appendChild(document.createElement("th")).textContent = text;
  });
  comparison.metrics.forEach((metric) => {
    const row = table.insertRow();
    [metric.metric, metric.baseline, metric.candidate, metric.delta,
      metric.delta_percent == null ? "n/a" : `${metric.delta_percent.toFixed(2)}%`]
      .forEach((value) => { row.insertCell().textContent = String(value); });
  });
  target.append(table);
}

function directDisplayDiff(left, right) {
  const makeLines = (text, type) => (text || "").replace(/\r\n?/g, "\n").split("\n")
    .map((line, index) => ({ number: index + 1, text: line, type }));
  return { opcodes: [{ type: "replaced", left: makeLines(left.content, "replaced"), right: makeLines(right.content, "replaced") }] };
}

async function renderCompare() {
  if (!state.selectedPrompt || state.detailTab !== "compare") return;
  const generation = ++compareGeneration;
  const promptId = state.selectedPrompt;
  const leftValue = el("compare-left").value;
  const rightValue = el("compare-right").value;
  const status = el("compare-status");
  const grid = document.querySelector(".compare-grid");
  const result = el("evaluation-comparison");
  grid.hidden = result.hidden = true;
  status.hidden = false;
  if (!leftValue || !rightValue || leftValue === rightValue) {
    status.textContent = "Choose two different versions to see what changed.";
    return;
  }
  status.textContent = "Comparing versions…";
  try {
    const comparison = await getJson(`/api/prompts/${encodeURIComponent(promptId)}/compare?from=${encodeURIComponent(leftValue)}&to=${encodeURIComponent(rightValue)}`);
    if (generation !== compareGeneration || state.detailTab !== "compare" || promptId !== state.selectedPrompt) return;
    renderStructuredCompare({prompt_id:promptId,version:leftValue},{prompt_id:promptId,version:rightValue},comparison.diff,comparison.evaluation);
    status.hidden = true;
    grid.hidden = result.hidden = false;
  } catch(error) {
    if (generation === compareGeneration) status.textContent = error.message;
  }
}

async function openSelectedCompare() {
  if (state.selectedCards.size !== 2) return;
  const selected = [...state.selectedCards]
    .map((promptId) => state.prompts.find((prompt) => prompt.prompt_id === promptId) || state.allPrompts.find((prompt) => prompt.prompt_id === promptId))
    .filter(Boolean);
  if (selected.length !== 2) return;
  const generation = ++detailGeneration;
  ++versionGeneration; ++compareGeneration;
  detailReturnFocus = document.activeElement;
  const [left, right] = await Promise.all(selected.map((prompt) => loadLatestPrompt(prompt)));
  if (generation !== detailGeneration) return;
  state.selectedPrompt = null;
  state.selectedVersionDetail = right;
  el("detail-modal").classList.add("compare-only");
  state.detailTab = "compare";
  document.querySelectorAll("[data-detail-view]").forEach(panel => panel.classList.toggle("is-hidden", panel.dataset.detailView !== "compare"));
  detailStatus();
  el("compare-status").hidden = true;
  document.querySelector(".compare-grid").hidden = false;
  el("evaluation-comparison").hidden = false;
  el("modal-title").textContent = `${left.prompt_id} vs ${right.prompt_id}`;
  el("modal-meta").innerHTML = "";
  [`${left.prompt_id}@v${left.version}`, `${right.prompt_id}@v${right.version}`].forEach((item) => {
    const span = document.createElement("span");
    span.textContent = item;
    el("modal-meta").append(span);
  });
  appendBadges(el("modal-badges"), ["latest versions"]);
  el("compare-left").replaceChildren(new Option(`${left.prompt_id}@v${left.version}`));
  el("compare-right").replaceChildren(new Option(`${right.prompt_id}@v${right.version}`));
  refreshCustomSelect(el("compare-left"));
  refreshCustomSelect(el("compare-right"));
  renderStructuredCompare(left, right, directDisplayDiff(left, right));
  showDetailModal();
}

async function applyFilters() {
  const params = new URLSearchParams();
  [
    ["contains", el("search").value],
    ["collection", el("collection-filter").value],
    ["role", el("role-filter").value],
    ["env", el("env-filter").value],
    ["marker", el("marker-filter").value],
  ].forEach(([name, value]) => {
    if (value) params.set(name, value);
  });
  const data = await getJson(`/api/search?${params.toString()}`);
  const latest = new Map();
  data.results.forEach((result) => {
    const existing = latest.get(result.prompt_id);
    if (!existing || result.version > existing.version) latest.set(result.prompt_id, result);
  });
  state.prompts = [...latest.values()];
  const visibleIds = new Set(state.prompts.map((prompt) => prompt.prompt_id));
  [...state.selectedCards].forEach((promptId) => {
    if (!visibleIds.has(promptId)) state.selectedCards.delete(promptId);
  });
  el("workspace-empty").querySelector("h2").textContent = "No prompts found for this query";
  el("workspace-empty").querySelector("p").textContent = "Try a broader search or clear one of the filters.";
  renderBoard();
}

async function refreshDashboardData() {
  const [prompts, stats] = await Promise.all([getJson("/api/prompts"), getJson("/api/stats")]);
  state.allPrompts = prompts.prompts;
  state.facets = prompts.facets;
  state.stats = stats;
  renderStats(stats);
  await applyFilters();
  if (state.selectedPrompt && !el("detail-modal").classList.contains("is-hidden")) {
    const generation = detailGeneration;
    const promptId = state.selectedPrompt;
    const data = await getJson(`/api/prompts/${encodeURIComponent(promptId)}/versions`);
    if (generation !== detailGeneration || promptId !== state.selectedPrompt) return;
    state.versions = data.versions;
    state.versionDetails.clear();
    state.compareInitialized = false;
    syncDetailVersionPicker();
    if (state.selectedVersion) {
      await selectVersion(state.selectedVersion);
      if (generation === detailGeneration && state.detailTab === "compare") showDetailTab("compare");
    }
  }
}

async function copyText(text, message = "Copied") {
  if (!navigator.clipboard) {
    showToast("Clipboard unavailable");
    return;
  }
  await navigator.clipboard.writeText(text);
  showToast(message);
}

async function init() {
  const [prompts, stats] = await Promise.all([getJson("/api/prompts"), getJson("/api/stats")]);
  state.allPrompts = prompts.prompts;
  state.prompts = prompts.prompts;
  state.facets = prompts.facets;
  state.stats = stats;
  ["collection-filter", "role-filter", "env-filter", "marker-filter", "sort-mode", "detail-version", "compare-left", "compare-right"].forEach((id) => {
    enhanceSelect(el(id));
  });
  setOptions(el("collection-filter"), state.facets.collections || [], "All collections");
  setOptions(el("role-filter"), state.facets.roles || [], "All roles");
  setOptions(el("env-filter"), state.facets.envs || [], "All envs");
  setOptions(el("marker-filter"), state.facets.markers || [], "All markers");
  renderStats(stats);
  renderBoard();
}

["search", "collection-filter", "role-filter", "env-filter", "marker-filter"].forEach((id) => {
  el(id).addEventListener("input", applyFilters);
  el(id).addEventListener("change", applyFilters);
});
el("sort-mode").addEventListener("change", renderBoard);
el("reset-layout-side").addEventListener("click", resetLayout);
el("compare-selected").addEventListener("click", () => openSelectedCompare().catch(error => showToast(error.message)));
el("modal-close").addEventListener("click", closeModal);
el("detail-modal").addEventListener("click", (event) => {
  if (event.target === el("detail-modal")) closeModal();
});
document.querySelectorAll("[data-detail-tab]").forEach(button => button.addEventListener("click", () => showDetailTab(button.dataset.detailTab)));
el("detail-version").addEventListener("change", () => selectVersion(Number(el("detail-version").value)));
el("compare-left").addEventListener("change", renderCompare);
el("compare-right").addEventListener("change", renderCompare);
el("copy-prompt").addEventListener("click", () => {
  if (state.selectedVersionDetail) copyText(state.selectedVersionDetail.content || "", "Copied prompt");
});
el("copy-command").addEventListener("click", () => {
  const promptId = state.selectedPrompt || state.selectedVersionDetail?.prompt_id;
  if (!promptId) return;
  copyText(`promptledger add --id ${promptId} --file <path> --quick`, "Copied command");
});
document.addEventListener("keydown", (event) => {
  if (el("p1-editor")?.open || el("ev-model-dialog")?.open || el("ev-run-dialog")?.open) return;
  if (event.key === "Escape") closeModal();
  if (event.key === "Tab" && !el("detail-modal").classList.contains("is-hidden")) {
    const controls = [...el("detail-modal").querySelectorAll("button:not(:disabled),summary,[tabindex=\"0\"]")].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== "hidden");
    const first = controls[0], last = controls.at(-1);
    if (event.shiftKey && document.activeElement === first) {event.preventDefault(); last?.focus();}
    else if (!event.shiftKey && document.activeElement === last) {event.preventDefault(); first?.focus();}
  }
  if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "c" && !el("detail-modal").classList.contains("is-hidden")) {
    if (state.selectedVersionDetail && !window.getSelection()?.toString() && !document.activeElement?.matches("input,textarea,[contenteditable]")) {
      event.preventDefault();
      copyText(state.selectedVersionDetail.content || "", "Copied prompt");
    }
  }
  if (event.key === "/" && !document.activeElement?.matches("input, textarea, select, [contenteditable]")) {
    event.preventDefault();
    el("search").focus();
  }
});
document.addEventListener("click", (event) => {
  if (event.target.closest(".custom-select")) return;
  document.querySelectorAll(".custom-select.open").forEach((item) => item.classList.remove("open"));
  if (event.target.closest(".card-menu-button, .card-action-menu")) return;
  document.querySelectorAll(".workspace-card.menu-open").forEach((item) => item.classList.remove("menu-open"));
});

init().catch((error) => {
  el("workspace-empty").classList.remove("is-hidden");
  el("workspace-empty").querySelector("h2").textContent = "Dashboard error";
  el("workspace-empty").querySelector("p").textContent = error.message;
});
