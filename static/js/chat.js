/* MediBot frontend. All server text is inserted with textContent (no innerHTML)
   so content can never inject markup. */
(() => {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const el = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = text;
    return n;
  };

  const state = {
    conversationId: null,
    sending: false,
    tts: false,
    symptomCatalogue: [],
  };

  const chatWindow = $("#chatWindow");
  const messagesEl = $("#messages");
  const welcomeEl = $("#welcome");
  const input = $("#messageInput");
  const sendBtn = $("#sendBtn");
  const exportBtn = $("#exportBtn");

  // ------------------------------------------------------------ API helper
  async function api(path, options = {}) {
    const opts = { headers: { "Content-Type": "application/json" }, credentials: "same-origin", ...options };
    if (opts.body && typeof opts.body !== "string") opts.body = JSON.stringify(opts.body);
    const res = await fetch(path, opts);
    let data = {};
    try { data = await res.json(); } catch (_) { /* non-JSON */ }
    if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
    return data;
  }

  function toast(text) {
    $("#toastBody").textContent = text;
    bootstrap.Toast.getOrCreateInstance($("#toast"), { delay: 3500 }).show();
  }

  // ------------------------------------------------------------ rendering
  function scrollToBottom() { chatWindow.scrollTop = chatWindow.scrollHeight; }
  function scrollToStart(n) { chatWindow.scrollTop += n.getBoundingClientRect().top - chatWindow.getBoundingClientRect().top - 12; }

  function addUserMessage(text) {
    welcomeEl.classList.add("d-none");
    const wrap = el("div", "msg user");
    wrap.append(el("div", "avatar", ""), el("div", "bubble", text));
    wrap.querySelector(".avatar").append(el("i", "bi bi-person"));
    messagesEl.append(wrap);
    scrollToBottom();
  }

  function addTyping() {
    const wrap = el("div", "msg bot");
    const av = el("div", "avatar"); av.append(el("i", "bi bi-heart-pulse"));
    const b = el("div", "bubble typing");
    b.setAttribute("aria-label", "MediBot is typing");
    b.append(el("span"), el("span"), el("span"));
    wrap.append(av, b);
    messagesEl.append(wrap);
    scrollToBottom();
    return wrap;
  }

  function renderBlock(block) {
    switch (block.kind) {
      case "paragraph": return el("p", null, block.text);
      case "list": {
        const frag = document.createDocumentFragment();
        if (block.title) frag.append(el("h4", null, block.title));
        const list = el(block.ordered ? "ol" : "ul");
        (block.items || []).forEach((i) => list.append(el("li", null, i)));
        frag.append(list);
        return frag;
      }
      case "warning": {
        const icons = { caution: "bi-exclamation-triangle", info: "bi-info-circle", danger: "bi-exclamation-octagon-fill" };
        const n = el("div", `note note-${block.level || "info"}`);
        n.append(el("i", `bi ${icons[block.level] || icons.info}`), el("span", null, block.text));
        return n;
      }
      case "conditions": {
        const frag = document.createDocumentFragment();
        (block.items || []).forEach((c) => {
          const card = el("div", "cond-card");
          card.append(el("div", "name", c.name),
            el("div", "shares", "Shares: " + c.matched.join(", ")),
            el("div", "small mt-1", c.description));
          const more = el("button", "chip mt-2", "Learn more");
          more.type = "button";
          more.addEventListener("click", () => sendMessage(`Tell me about ${c.name.split(" (")[0]}`));
          card.append(more);
          frag.append(card);
        });
        return frag;
      }
      case "sources": {
        if (!block.items || !block.items.length) return document.createDocumentFragment();
        const n = el("div", "sources");
        n.append(el("i", "bi bi-book me-1"), document.createTextNode("Sources: "));
        block.items.forEach((s, idx) => {
          const a = el("a", null, s.title);
          a.href = s.url; a.target = "_blank"; a.rel = "noopener noreferrer";
          n.append(a);
          if (idx < block.items.length - 1) n.append(document.createTextNode(" · "));
        });
        return n;
      }
      case "chips": {
        const n = el("div", "chips");
        (block.items || []).forEach((label) => {
          const c = el("button", "chip", label);
          c.type = "button";
          c.addEventListener("click", () => sendMessage(label));
          n.append(c);
        });
        return n;
      }
      default: return document.createDocumentFragment();
    }
  }

  function addBotMessage(resp, { speak = true } = {}) {
    welcomeEl.classList.add("d-none");
    const isEmergency = resp.type === "emergency";
    const wrap = el("div", "msg bot" + (isEmergency ? " emergency" : ""));
    const av = el("div", "avatar"); av.append(el("i", isEmergency ? "bi bi-exclamation-triangle-fill" : "bi bi-heart-pulse"));
    const bubble = el("div", "bubble");
    if (resp.title) bubble.append(el("h3", null, resp.title));
    if (isEmergency && resp.emergency) {   // PO-03: directly under the title, before the guidance text
      const call = el("a", "call-btn", `Call ${resp.emergency.number}`);
      call.href = `tel:${resp.emergency.number}`;
      call.prepend(el("i", "bi bi-telephone-fill me-2"));
      bubble.append(call);
      showEmergencyBanner(resp.title);
    }
    if (isEmergency) keepHelp(true);
    (resp.blocks || []).forEach((b) => bubble.append(renderBlock(b)));
    const actions = el("div", "msg-actions");
    const speakBtn = el("button", null);
    speakBtn.type = "button"; speakBtn.title = "Read aloud"; speakBtn.append(el("i", "bi bi-volume-up"));
    speakBtn.addEventListener("click", () => speakText(resp.text || bubble.textContent, true));
    const copyBtn = el("button", null);
    copyBtn.type = "button"; copyBtn.title = "Copy"; copyBtn.append(el("i", "bi bi-clipboard"));
    copyBtn.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(resp.text || bubble.textContent); toast("Copied"); } catch (_) { toast("Copy not available"); }
    });
    actions.append(speakBtn, copyBtn);
    bubble.append(actions);
    wrap.append(av, bubble);
    messagesEl.append(wrap);
    if (isEmergency) scrollToStart(wrap); else scrollToBottom();
    if (speak) speakText(resp.text);
  }

  function showEmergencyBanner(title) {
    $("#emergencyBannerTitle").textContent = title || "Possible medical emergency";
    $("#emergencyBanner").classList.remove("d-none");
  }
  $("#emergencyBannerClose").addEventListener("click", () => $("#emergencyBanner").classList.add("d-none"));

  // AI-04 (CAND-01): stays until the conversation ends, also when the banner above was dismissed or the chat is reopened.
  function keepHelp(on) {
    $("#helpNow").classList.toggle("lasting", on);
    $("#helpNowMore").hidden = !on;
  }

  function updateSymptomMemory(list) {
    const box = $("#symptomMemory");
    if (list && list.length) {
      $("#symptomMemoryList").textContent = list.join(", ");
      box.classList.remove("d-none");
    } else box.classList.add("d-none");
  }

  function resetChatView() {
    messagesEl.replaceChildren();
    welcomeEl.classList.remove("d-none");
    $("#emergencyBanner").classList.add("d-none");
    keepHelp(false);
    updateSymptomMemory([]);
    exportBtn.disabled = true;
  }

  // -------------------------------------------------------------- sending
  async function sendMessage(text) {
    text = (text || "").trim();
    if (!text || state.sending) return;
    if (text.length > 1000) { toast("Please keep messages under 1000 characters."); return; }
    state.sending = true; sendBtn.disabled = true;
    addUserMessage(text);
    input.value = ""; autoGrow();
    const typing = addTyping();
    try {
      const data = await api("/api/chat", { method: "POST", body: { message: text, conversation_id: state.conversationId } });
      typing.remove();
      state.conversationId = data.conversation.id;
      exportBtn.disabled = false;
      addBotMessage(data.response);
      updateSymptomMemory(data.remembered_symptoms);
      loadHistory();
    } catch (err) {
      typing.remove();
      addBotMessage({ type: "error", title: "", blocks: [
        { kind: "warning", level: "danger", text: `${err.message} If this is an emergency, call 112 now.` }] }, { speak: false });
    } finally {
      state.sending = false; sendBtn.disabled = false; input.focus();
    }
  }

  $("#chatForm").addEventListener("submit", (e) => { e.preventDefault(); sendMessage(input.value); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(input.value); }
  });
  function autoGrow() { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 160) + "px"; }
  input.addEventListener("input", autoGrow);
  document.querySelectorAll(".suggestion").forEach((b) => b.addEventListener("click", () => sendMessage(b.textContent)));

  // -------------------------------------------------------------- history
  async function loadHistory() {
    try {
      const data = await api("/api/conversations");
      $("#persistToggle").checked = !!data.persist;
      const list = $("#historyList");
      list.replaceChildren();
      $("#historyEmpty").classList.toggle("d-none", data.conversations.length > 0);
      data.conversations.forEach((c) => {
        const li = el("li", "history-item" + (c.id === state.conversationId ? " active" : ""));
        const open = el("button", "open", c.title);
        open.type = "button"; open.title = c.title;
        open.addEventListener("click", () => openConversation(c.id));
        const del = el("button", "del");
        del.type = "button"; del.setAttribute("aria-label", `Delete "${c.title}"`);
        del.append(el("i", "bi bi-x-lg"));
        del.addEventListener("click", async (e) => {
          e.stopPropagation();
          await api(`/api/conversations/${c.id}`, { method: "DELETE" });
          if (c.id === state.conversationId) { state.conversationId = null; resetChatView(); }
          loadHistory();
        });
        li.append(open, del);
        list.append(li);
      });
    } catch (_) { /* non-fatal */ }
  }

  async function openConversation(id) {
    try {
      const data = await api(`/api/conversations/${id}`);
      state.conversationId = id;
      resetChatView();
      data.messages.forEach((m) => {
        if (m.role === "user") addUserMessage(m.text);
        else addBotMessage(m.response || { type: "text", title: "", blocks: [{ kind: "paragraph", text: m.text }] }, { speak: false });
      });
      $("#emergencyBanner").classList.add("d-none");
      updateSymptomMemory(data.remembered_symptoms);
      exportBtn.disabled = data.messages.length === 0;
      loadHistory();
      closeSidebarOnMobile();
    } catch (err) { toast(err.message); }
  }

  function closeSidebarOnMobile() {
    const oc = bootstrap.Offcanvas.getInstance($("#sidebar"));
    if (oc) oc.hide();
  }

  $("#newChatBtn").addEventListener("click", () => {
    state.conversationId = null; resetChatView(); loadHistory(); closeSidebarOnMobile(); input.focus();
  });

  $("#clearAllBtn").addEventListener("click", async () => {
    if (!window.confirm("Delete all conversations, including any saved on this device?")) return;
    await api("/api/conversations", { method: "DELETE" });
    state.conversationId = null; resetChatView(); loadHistory(); toast("Chat history cleared");
  });

  $("#persistToggle").addEventListener("change", async (e) => {
    try {
      const data = await api("/api/settings", { method: "POST", body: { persist: e.target.checked } });
      toast(data.persist ? "Chats will be saved on this device" : "Chats will no longer be saved");
      loadHistory();
    } catch (err) { e.target.checked = !e.target.checked; toast(err.message); }
  });

  exportBtn.addEventListener("click", () => {
    if (state.conversationId) window.location.href = `/api/conversations/${state.conversationId}/export`;
  });

  // ------------------------------------------------------------ dark mode
  function applyTheme(dark) {
    document.documentElement.setAttribute("data-bs-theme", dark ? "dark" : "light");
    $("#darkToggle").checked = dark;
    try { localStorage.setItem("medibot-theme", dark ? "dark" : "light"); } catch (_) { /* storage blocked */ }
  }
  let savedTheme = null;
  try { savedTheme = localStorage.getItem("medibot-theme"); } catch (_) { /* ignore */ }
  applyTheme(savedTheme ? savedTheme === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches);
  $("#darkToggle").addEventListener("change", (e) => applyTheme(e.target.checked));

  // ------------------------------------------------------- voice input
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const micBtn = $("#micBtn");
  if (!Recognition) {
    micBtn.disabled = true; micBtn.title = "Voice input is not supported in this browser";
  } else {
    const rec = new Recognition();
    rec.lang = "en-IN"; rec.interimResults = true; rec.continuous = false;
    let listening = false;
    rec.onresult = (e) => {
      input.value = Array.from(e.results).map((r) => r[0].transcript).join(" ");
      autoGrow();
    };
    rec.onend = () => { listening = false; micBtn.classList.remove("listening"); };
    rec.onerror = (e) => { toast(e.error === "network" ? "Voice input needs a connection in this browser" : "Voice input error: " + e.error); };
    micBtn.addEventListener("click", () => {
      if (listening) { rec.stop(); return; }
      try { rec.start(); listening = true; micBtn.classList.add("listening"); } catch (_) { /* already started */ }
    });
  }

  // ----------------------------------------------------- text-to-speech
  const ttsBtn = $("#ttsToggle");
  function pickVoice() {
    const voices = window.speechSynthesis ? speechSynthesis.getVoices() : [];
    const english = voices.filter((v) => v.lang && v.lang.startsWith("en"));
    // Prefer on-device voices so speech works offline.
    return english.find((v) => v.localService && v.lang === "en-IN") || english.find((v) => v.localService) || english[0] || null;
  }
  function speakText(text, force = false) {
    if (!("speechSynthesis" in window) || !text) return;
    if (!state.tts && !force) return;
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text.replace(/\s+-\s+/g, ". "));
    const v = pickVoice(); if (v) u.voice = v;
    u.rate = 1;
    speechSynthesis.speak(u);
  }
  if (!("speechSynthesis" in window)) { ttsBtn.disabled = true; ttsBtn.title = "Text-to-speech not supported"; }
  ttsBtn.addEventListener("click", () => {
    state.tts = !state.tts;
    ttsBtn.setAttribute("aria-pressed", String(state.tts));
    ttsBtn.querySelector("i").className = state.tts ? "bi bi-volume-up-fill" : "bi bi-volume-mute";
    if (!state.tts && "speechSynthesis" in window) speechSynthesis.cancel();
    toast(state.tts ? "Replies will be read aloud" : "Read-aloud off");
  });

  // ------------------------------------------------------ symptom checker
  const symptomModal = new bootstrap.Modal($("#symptomModal"));
  const grid = $("#symptomGrid");
  async function openSymptomChecker() {
    if (!state.symptomCatalogue.length) {
      try {
        const data = await api("/api/symptoms");
        state.symptomCatalogue = data.symptoms;
        if (data.notice) grid.before(el("p", "alert alert-info small", data.notice));
      } catch (err) { toast(err.message); return; }
      state.symptomCatalogue.sort((a, b) => a.label.localeCompare(b.label));
      grid.replaceChildren();
      state.symptomCatalogue.forEach((s) => {
        const id = `sym-${s.id}`;
        const cb = el("input", "btn-check"); cb.type = "checkbox"; cb.id = id; cb.value = s.id; cb.autocomplete = "off";
        const lb = el("label", "btn btn-sm btn-outline-primary", s.label); lb.htmlFor = id;
        const holder = el("span", "sym-option"); holder.dataset.label = s.label.toLowerCase();
        holder.append(cb, lb);
        grid.append(holder);
      });
    }
    grid.querySelectorAll("input").forEach((i) => { i.checked = false; });
    $("#symptomOther").value = ""; $("#symptomSearch").value = ""; filterSymptoms(""); countSelected();
    closeSidebarOnMobile();
    symptomModal.show();
  }
  function filterSymptoms(q) {
    grid.querySelectorAll(".sym-option").forEach((o) => { o.classList.toggle("d-none", !o.dataset.label.includes(q.toLowerCase())); });
  }
  function countSelected() { $("#symptomSelectedCount").textContent = `${grid.querySelectorAll("input:checked").length} selected`; }
  $("#symptomSearch").addEventListener("input", (e) => filterSymptoms(e.target.value));
  grid.addEventListener("change", countSelected);
  $("#symptomSubmit").addEventListener("click", async () => {
    const chosen = Array.from(grid.querySelectorAll("input:checked")).map((i) => i.value);
    const other = $("#symptomOther").value.trim();
    if (other) chosen.push(other);
    if (!chosen.length) { toast("Select at least one symptom"); return; }
    symptomModal.hide();
    const labels = Array.from(grid.querySelectorAll("input:checked")).map((i) => i.nextSibling.textContent);
    if (other) labels.push(other);
    addUserMessage("Symptom checker: " + labels.join(", "));
    const typing = addTyping();
    try {
      const data = await api("/api/symptoms/check", { method: "POST", body: { symptoms: chosen, conversation_id: state.conversationId } });
      typing.remove();
      state.conversationId = data.conversation.id; exportBtn.disabled = false;
      addBotMessage(data.response);
      updateSymptomMemory(data.remembered_symptoms);
      loadHistory();
    } catch (err) {
      typing.remove();
      addBotMessage({ type: "error", title: "", blocks: [{ kind: "warning", level: "danger", text: err.message }] }, { speak: false });
    }
  });

  // --------------------------------------------------------------- profile
  const profileModal = new bootstrap.Modal($("#profileModal"));
  async function openProfile() {
    try {
      const { profile } = await api("/api/profile");
      $("#pAge").value = profile.age ?? "";
      $("#pSex").value = profile.sex || "";
      $("#pAllergies").value = (profile.allergies || []).join(", ");
      $("#pConditions").value = (profile.conditions || []).join(", ");
      $("#pMeds").value = (profile.medications || []).join(", ");
      $("#profileError").textContent = "";
      closeSidebarOnMobile();
      profileModal.show();
    } catch (err) { toast(err.message); }
  }
  $("#profileForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api("/api/profile", { method: "POST", body: {
        age: $("#pAge").value, sex: $("#pSex").value, allergies: $("#pAllergies").value,
        conditions: $("#pConditions").value, medications: $("#pMeds").value } });
      profileModal.hide(); toast("Profile saved for this session");
    } catch (err) { $("#profileError").textContent = err.message; }
  });
  $("#profileClear").addEventListener("click", async () => {
    await api("/api/profile", { method: "DELETE" });
    profileModal.hide(); toast("Profile cleared");
  });

  // --------------------------------------------------------------- library
  const infoModal = new bootstrap.Modal($("#infoModal"));
  async function openLibrary(section) {
    const titles = { "faq": "Medical FAQ", "first-aid": "Basic first-aid guide", "medications": "Medication information", "tips": "Health tips" };
    $("#infoModalLabel").textContent = titles[section];
    const body = $("#infoModalBody");
    body.replaceChildren(el("p", "text-body-secondary", "Loading…"));
    closeSidebarOnMobile();
    infoModal.show();
    try {
      const { items, notice, emergency } = await api(`/api/content/${section}`);
      body.replaceChildren();
      // Production shows reviewed and released content only; an empty section says so and still names where to get help.
      if (notice) body.append(el("p", "text-body-secondary", notice));
      if (notice && emergency) body.append(el("div", "alert alert-danger small", emergency.text));
      if (section === "first-aid") body.append(el("div", "alert alert-danger small", "In any emergency, call 112 first."));
      if (section === "medications") body.append(el("div", "alert alert-warning small", "General information only. MediBot does not prescribe or give doses — follow the label or your prescription and ask a pharmacist."));
      items.forEach((it) => {
        const item = el("div", "library-item");
        if (section === "faq") {
          item.append(el("div", "fw-semibold", it.question), el("div", "small mt-1", it.answer));
        } else if (section === "tips") {
          item.append(el("div", "fw-semibold", it.title), el("div", "small mt-1", it.text));
        } else {
          const name = it.title || it.name;
          item.append(el("div", "fw-semibold", name));
          const sub = section === "first-aid" ? it.steps[0] : it.drug_class;
          item.append(el("div", "small text-body-secondary", sub));
          const btn = el("button", "chip mt-2", "Open in chat");
          btn.type = "button";
          btn.addEventListener("click", () => {
            infoModal.hide();
            sendMessage(section === "first-aid" ? `First aid for ${it.aliases[0]}` : `Tell me about ${it.aliases[0]}`);
          });
          item.append(btn);
        }
        body.append(item);
      });
    } catch (err) { body.replaceChildren(el("p", "text-danger", err.message)); }
  }

  // --------------------------------------------------------- shortcut wiring
  document.querySelectorAll("[data-action]").forEach((b) => b.addEventListener("click", () => {
    const a = b.dataset.action;
    if (a === "symptoms") openSymptomChecker();
    else if (a === "emergency") { closeSidebarOnMobile(); sendMessage("What is the emergency number in India?"); }
    else if (a === "profile") openProfile();
    else openLibrary(a);
  }));

  loadHistory();
  input.focus();
})();
