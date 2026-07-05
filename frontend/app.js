/* TripMate AI — frontend logic (vanilla JS, no dependencies). */
(() => {
  "use strict";

  const API = "/api";
  const els = {
    messages: document.getElementById("messages"),
    welcome: document.getElementById("welcome"),
    input: document.getElementById("input"),
    composer: document.getElementById("composer"),
    sendBtn: document.getElementById("sendBtn"),
    history: document.getElementById("historyList"),
    newChat: document.getElementById("newChatBtn"),
    themeToggle: document.getElementById("themeToggle"),
    menuBtn: document.getElementById("menuBtn"),
    sidebar: document.getElementById("sidebar"),
    title: document.getElementById("chatTitle"),
  };

  let conversationId = null;

  // ---------- Minimal markdown renderer (headings, tables, lists, etc.) ----
  function escapeHtml(s) {
    return s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }
  function inline(text) {
    let t = escapeHtml(text);
    t = t.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    t = t.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    t = t.replace(/(^|[^*])\*([^*]+)\*/g, "$1<em>$2</em>");
    t = t.replace(/`([^`]+)`/g, "<code>$1</code>");
    return t;
  }
  function renderMarkdown(md) {
    const lines = md.split("\n");
    const html = [];
    let i = 0;
    const closeList = (stack) => { while (stack.length) html.push(stack.pop()); };
    const listStack = [];

    while (i < lines.length) {
      const line = lines[i];

      // Tables: a header row followed by a |---| separator.
      if (/^\s*\|.*\|\s*$/.test(line) && /^\s*\|[-:\s|]+\|\s*$/.test(lines[i + 1] || "")) {
        closeList(listStack);
        const rows = [];
        while (i < lines.length && /^\s*\|.*\|\s*$/.test(lines[i])) { rows.push(lines[i]); i++; }
        const cells = (r) => r.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
        const head = cells(rows[0]);
        html.push("<table><thead><tr>" + head.map((c) => `<th>${inline(c)}</th>`).join("") + "</tr></thead><tbody>");
        for (let r = 2; r < rows.length; r++) {
          html.push("<tr>" + cells(rows[r]).map((c) => `<td>${inline(c)}</td>`).join("") + "</tr>");
        }
        html.push("</tbody></table>");
        continue;
      }

      let m;
      if ((m = line.match(/^(#{1,6})\s+(.*)$/))) {
        closeList(listStack);
        const lvl = m[1].length;
        html.push(`<h${lvl}>${inline(m[2])}</h${lvl}>`);
      } else if ((m = line.match(/^\s*[-*]\s+(.*)$/))) {
        if (!listStack.length) { html.push("<ul>"); listStack.push("</ul>"); }
        html.push(`<li>${inline(m[1])}</li>`);
      } else if ((m = line.match(/^\s*>\s?(.*)$/))) {
        closeList(listStack);
        html.push(`<blockquote>${inline(m[1])}</blockquote>`);
      } else if (line.trim() === "") {
        closeList(listStack);
      } else {
        closeList(listStack);
        html.push(`<p>${inline(line)}</p>`);
      }
      i++;
    }
    closeList(listStack);
    return html.join("\n");
  }

  // ---------- UI helpers ---------------------------------------------------
  function bubble(role, contentHtml) {
    const wrap = document.createElement("div");
    wrap.className = `msg msg--${role}`;
    wrap.innerHTML = `
      <div class="msg__avatar">${role === "user" ? "🧑" : "🤖"}</div>
      <div class="msg__body ${role === "assistant" ? "md" : ""}">${contentHtml}</div>`;
    return wrap;
  }
  function clearWelcome() { if (els.welcome) els.welcome.remove(); }
  function scrollDown() { els.messages.scrollTop = els.messages.scrollHeight; }

  function addUser(text) {
    clearWelcome();
    els.messages.appendChild(bubble("user", escapeHtml(text)));
    scrollDown();
  }
  function addTyping() {
    clearWelcome();
    const node = bubble("assistant", '<div class="typing"><span></span><span></span><span></span></div>');
    node.id = "typing";
    els.messages.appendChild(node);
    scrollDown();
    return node;
  }

  // ---------- API calls ----------------------------------------------------
  async function api(path, opts) {
    const res = await fetch(API + path, { headers: { "Content-Type": "application/json" }, ...opts });
    if (!res.ok) {
      let detail = res.statusText;
      try { detail = (await res.json()).error?.message || detail; } catch (_) {}
      throw new Error(detail);
    }
    return res.status === 204 ? null : res.json();
  }

  async function sendMessage(text) {
    addUser(text);
    els.input.value = ""; autosize();
    els.sendBtn.disabled = true;
    const typing = addTyping();
    try {
      const data = await api("/chat", {
        method: "POST",
        body: JSON.stringify({ message: text, conversation_id: conversationId }),
      });
      conversationId = data.conversation_id;
      typing.remove();
      const node = bubble("assistant", renderMarkdown(data.reply || "_No response._"));
      els.messages.appendChild(node);
      scrollDown();
      loadHistory();
    } catch (err) {
      typing.remove();
      els.messages.appendChild(bubble("assistant", `<p class="err">⚠️ ${escapeHtml(err.message)}</p>`));
      scrollDown();
    } finally {
      els.sendBtn.disabled = false;
      els.input.focus();
    }
  }

  async function loadHistory() {
    try {
      const items = await api("/history");
      els.history.innerHTML = "";
      items.forEach((c) => {
        const row = document.createElement("div");
        row.className = "history__item" + (c.id === conversationId ? " active" : "");
        row.innerHTML = `<span class="title">${escapeHtml(c.title)}</span><button class="del" title="Delete">🗑</button>`;
        row.querySelector(".title").onclick = () => openConversation(c.id);
        row.querySelector(".del").onclick = (e) => { e.stopPropagation(); deleteConversation(c.id); };
        els.history.appendChild(row);
      });
    } catch (_) { /* history is best-effort */ }
  }

  async function openConversation(id) {
    const convo = await api(`/history/${id}`);
    conversationId = id;
    els.messages.innerHTML = "";
    els.title.textContent = convo.title;
    convo.messages.forEach((m) => {
      els.messages.appendChild(
        m.role === "user" ? bubble("user", escapeHtml(m.content)) : bubble("assistant", renderMarkdown(m.content))
      );
    });
    scrollDown();
    loadHistory();
    els.sidebar.classList.remove("open");
  }

  async function deleteConversation(id) {
    await api(`/history/${id}`, { method: "DELETE" });
    if (id === conversationId) { conversationId = null; els.messages.innerHTML = ""; location.reload(); }
    loadHistory();
  }

  function newChat() {
    conversationId = null;
    els.messages.innerHTML = "";
    els.title.textContent = "Plan your next adventure";
    location.reload();
  }

  // ---------- Theme & composer --------------------------------------------
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("tripmate-theme", theme);
    els.themeToggle.textContent = theme === "dark" ? "☀️ Light" : "🌙 Dark";
  }
  function autosize() {
    els.input.style.height = "auto";
    els.input.style.height = Math.min(els.input.scrollHeight, 160) + "px";
  }

  // ---------- Wire up ------------------------------------------------------
  els.composer.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = els.input.value.trim();
    if (text) sendMessage(text);
  });
  els.input.addEventListener("input", autosize);
  els.input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); els.composer.requestSubmit(); }
  });
  els.newChat.addEventListener("click", newChat);
  els.themeToggle.addEventListener("click", () =>
    applyTheme(document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark"));
  els.menuBtn.addEventListener("click", () => els.sidebar.classList.toggle("open"));
  document.querySelectorAll(".sample").forEach((b) =>
    b.addEventListener("click", () => sendMessage(b.textContent.trim())));

  applyTheme(localStorage.getItem("tripmate-theme") || "dark");
  loadHistory();
})();
