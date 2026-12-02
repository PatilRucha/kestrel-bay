/* chat.js - the optional assistant panel.
   Messages are kept in sessionStorage (this browser tab only), so they survive moving between
   the board and an item page. Nothing is saved on the server. "Minimize" keeps them; "Close"
   clears them. Each question sends the last 10 messages. */
(function () {
  var panel = document.querySelector("[data-chat]");
  var log = panel.querySelector(".chat-log");
  var form = panel.querySelector(".chat-form");
  var input = form.elements.q;
  var maxBtn = panel.querySelector("[data-chat-max]");
  var hint = log.innerHTML;     // the starting tip, shown again after Close
  var messages = [];            // { role: "user" | "assistant", content: "..." }
  var session = 0;              // bumped by Close, so a late reply cannot land in a cleared chat
  var KEY = "kb-chat";

  function save() {
    try { sessionStorage.setItem(KEY, JSON.stringify(messages)); } catch (e) {}   // private windows can block storage
  }

  function open() { panel.hidden = false; input.focus(); }
  function show(cls, text) {
    var p = document.createElement("p");
    p.className = "chat-msg " + cls;
    p.textContent = text;       // textContent, never innerHTML: replies are shown as plain text
    log.appendChild(p);
    log.scrollTop = log.scrollHeight;
    return p;
  }

  try { messages = JSON.parse(sessionStorage.getItem(KEY)) || []; } catch (e) {}
  messages.forEach(function (m) { show(m.role, m.content); });   // put back this tab's earlier messages

  /* ---- chat panel: open, minimize, maximize, close ---- */
  document.querySelector("[data-chat-open]").addEventListener("click", function () {
    if (panel.hidden) open(); else panel.hidden = true;
  });
  panel.querySelector("[data-chat-min]").addEventListener("click", function () {
    panel.hidden = true;        // keeps the messages
  });
  maxBtn.addEventListener("click", function () {
    var big = panel.classList.toggle("is-max");
    maxBtn.setAttribute("aria-label", big ? "Restore" : "Maximize");
    maxBtn.title = big ? "Restore" : "Maximize";
  });
  panel.querySelector("[data-chat-close]").addEventListener("click", function () {
    panel.hidden = true;        // hides AND forgets everything
    messages = [];
    try { sessionStorage.removeItem(KEY); } catch (e) {}
    session++;
    log.innerHTML = hint;
    input.value = "";
  });
  document.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); open(); }
  });

  /* ---- send a question, then show the reply ---- */
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var text = input.value.trim();
    if (!text || form.dataset.busy) return;
    messages.push({ role: "user", content: text });
    save();
    show("user", text);
    input.value = "";
    form.dataset.busy = "1";
    var thinking = show("thinking", "thinking...");
    var mine = session;

    fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ messages: messages.slice(-10) }),
    })
      .then(function (res) { return res.json(); })
      .then(function (data) { return data.reply || "The assistant is unavailable right now."; })
      .catch(function () { return "The assistant is unavailable right now."; })
      .then(function (reply) {
        delete form.dataset.busy;
        if (mine !== session) return;   // the chat was closed while waiting
        thinking.remove();
        messages.push({ role: "assistant", content: reply });
        save();
        show("assistant", reply);
      });
  });
})();
