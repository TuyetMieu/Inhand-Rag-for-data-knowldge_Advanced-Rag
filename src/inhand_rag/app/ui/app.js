"use strict";
// Giao diện InHand RAG. Gọi Python qua QWebChannel (window.api), không có máy chủ hay cổng mạng.

let api = null;
const handlers = {};            // req id -> {step, token, done, error}
const S = { tab: "chat", ma: "KH002", sid: null, ready: false, busy: false, customers: [], cust: null,
            ocrFile: null, ocrResult: null, citeLabels: {} };
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const call = (name, ...args) => new Promise(res => api[name](...args, res));
const callJson = async (name, ...args) => JSON.parse(await call(name, ...args));
const money = v => (v === null || v === undefined || v === "") ? "—" :
  (typeof v === "number" ? Math.round(v).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".") + " đ" : esc(v));

function toast(msg) {
  const t = $("#toast"); t.textContent = msg; t.classList.add("show");
  clearTimeout(toast._t); toast._t = setTimeout(() => t.classList.remove("show"), 2600);
}

// Chạy việc nền bên Python: trả về Promise, nhận các sự kiện step/token trong lúc chờ.
function job(name, args, { step, token } = {}) {
  return new Promise(async (resolve, reject) => {
    const req = await call(name, ...args);
    handlers[req] = { step, token, done: resolve, error: reject };
  });
}

function onEvent(json) {
  const e = JSON.parse(json), h = handlers[e.req];
  if (!h) return;
  if (e.type === "step") h.step && h.step(e.text);
  else if (e.type === "token") h.token && h.token(e.text);
  else if (e.type === "done") { delete handlers[e.req]; h.done(e.data); }
  else if (e.type === "error") { delete handlers[e.req]; h.error(new Error(e.message)); }
}

// Khởi động ------------------------------------------------------------------------------------------
new QWebChannel(qt.webChannelTransport, async ch => {
  api = ch.objects.api;
  api.event.connect(onEvent);
  bindUi();
  S.customers = await callJson("customers");
  renderCustomers();
  setCustomer("KH002", false);
  await renderSessions();
  $("#splash").classList.add("hidden");
  pollStatus();
});

async function pollStatus() {
  const st = await callJson("status");
  const el = $("#model-status");
  if (st.state === "san_sang") {
    S.ready = true; el.textContent = "● " + st.detail; el.style.color = "var(--ok)";
    $("#input").placeholder = "Nhập câu hỏi… (Enter để gửi, Shift+Enter xuống dòng)";
    updateSend(); updateOcrButtons(); return;
  }
  if (st.state === "loi") {
    $("#splash").classList.remove("hidden"); $("#splash").classList.add("error");
    $("#splash-detail").textContent = "Không nạp được model:\n" + st.error; return;
  }
  el.textContent = "◌ " + (st.detail || "Đang nạp model…");
  $("#input").placeholder = "Đang nạp Granite lên GPU, chờ một chút…";
  setTimeout(pollStatus, 800);
}

function bindUi() {
  $$(".nav").forEach(b => b.onclick = () => showTab(b.dataset.tab));
  $("#btn-new-chat").onclick = () => newChat();
  $("#btn-send").onclick = send;
  const inp = $("#input");
  inp.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } });
  inp.addEventListener("input", () => { inp.style.height = "auto"; inp.style.height = Math.min(inp.scrollHeight, 200) + "px"; updateSend(); });
  $$(".suggest button").forEach(b => b.onclick = () => { inp.value = b.textContent; updateSend(); send(); });
  $("#cust-search").oninput = renderCustomers;
  $("#only-hoso").onchange = renderCustomers;
  // OCR
  const dz = $("#dropzone");
  ["dragenter", "dragover"].forEach(ev => dz.addEventListener(ev, e => { e.preventDefault(); dz.classList.add("over"); }));
  ["dragleave", "drop"].forEach(ev => dz.addEventListener(ev, e => { e.preventDefault(); dz.classList.remove("over"); }));
  dz.addEventListener("drop", e => { const f = e.dataTransfer.files[0]; if (f) dropFile(f); });
  document.addEventListener("dragover", e => e.preventDefault());
  document.addEventListener("drop", e => e.preventDefault());
  $("#btn-pick").onclick = async () => { const r = await callJson("pickImage"); if (r.path) setOcrFile(r); };
  $("#btn-ocr").onclick = runOcr;
  $("#btn-save-doc").onclick = saveDoc;
  $$("input[name=ocrview]").forEach(r => r.onchange = () => {
    if (S.ocrResult) $("#ocr-text").value = r.value === "raw" ? S.ocrResult.raw : S.ocrResult.text;
  });
  $("#ocr-text").oninput = updateOcrButtons;
}

function showTab(tab) {
  S.tab = tab;
  $$(".nav").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
  $$(".tab").forEach(t => t.classList.toggle("active", t.id === "tab-" + tab));
}

function setCustomer(ma, toastIt = true) {
  S.ma = ma;
  const c = S.customers.find(x => x.ma_kh === ma);
  const label = c ? `${ma} · ${c.ho_ten}` : ma;
  $("#current-customer").textContent = label;
  $("#chat-customer-chip").textContent = "Hồ sơ: " + label;
  $("#ocr-customer-chip").textContent = "Lưu vào: " + label;
  if (toastIt) toast("Đang làm việc với " + label);
}

// Chat -----------------------------------------------------------------------------------------------
async function renderSessions() {
  const list = await callJson("sessions");
  $("#sessions").innerHTML = list.map(s => `
    <div class="sess ${s.id === S.sid ? "active" : ""}" data-id="${s.id}" data-ma="${esc(s.ma)}">
      <span class="t">${esc(s.tieu_de)}</span><span class="m">${esc(s.ma)}</span>
      <button class="x" title="Xóa">✕</button></div>`).join("");
  $$(".sess").forEach(el => {
    el.onclick = () => openSession(el.dataset.id, el.dataset.ma, el.querySelector(".t").textContent);
    el.querySelector(".x").onclick = async e => {
      e.stopPropagation(); await call("deleteSession", el.dataset.id);
      if (el.dataset.id === S.sid) newChat(); else renderSessions();
    };
  });
}

function newChat() {
  S.sid = null; $("#messages").innerHTML = ""; $("#chat-empty").classList.remove("hidden");
  $("#chat-title").textContent = "Cuộc trò chuyện mới"; showTab("chat"); renderSessions(); $("#input").focus();
}

async function openSession(sid, ma, title) {
  S.sid = sid; setCustomer(ma, false); showTab("chat");
  $("#chat-title").textContent = title; $("#chat-empty").classList.add("hidden");
  const msgs = await callJson("messages", sid);
  $("#messages").innerHTML = "";
  msgs.forEach(m => m.role === "user" ? addUser(m.content) : addBot().finish(m));
  renderSessions(); scrollDown();
}

function updateSend() { $("#btn-send").disabled = !S.ready || S.busy || !$("#input").value.trim(); }
function scrollDown() { const el = $("#chat-scroll"); el.scrollTop = el.scrollHeight; }

function addUser(text) {
  const d = document.createElement("div"); d.className = "msg user";
  d.innerHTML = `<div class="bubble">${esc(text)}</div>`; $("#messages").appendChild(d);
}

function addBot() {
  const d = document.createElement("div"); d.className = "msg bot";
  d.innerHTML = `<div class="steps"></div><div class="draft hidden"></div><div class="body"></div>`;
  $("#messages").appendChild(d);
  const steps = $(".steps", d), draft = $(".draft", d), body = $(".body", d);
  return {
    step(text) { $$(".step", steps).forEach(s => s.classList.remove("now"));
      const s = document.createElement("span"); s.className = "step now"; s.textContent = text; steps.appendChild(s); scrollDown(); },
    token(t) { draft.classList.remove("hidden"); draft.textContent += t; scrollDown(); },
    finish(out) {
      steps.remove(); draft.remove();
      (out.citations || []).forEach(c => S.citeLabels[c.key] = c);
      body.innerHTML = renderAnswer(out.answer || out.content || "") + renderSources(out);
      bindCites(body); scrollDown();
    },
    fail(msg) { steps.remove(); draft.remove(); body.innerHTML = `<p style="color:var(--bad)">Lỗi: ${esc(msg)}</p>`; },
  };
}

async function send() {
  const q = $("#input").value.trim();
  if (!q || !S.ready || S.busy) return;
  S.busy = true; $("#input").value = ""; $("#input").style.height = "auto"; updateSend();
  if (!S.sid) { S.sid = await call("newSession", S.ma); $("#chat-title").textContent = q.slice(0, 60); }
  $("#chat-empty").classList.add("hidden");
  addUser(q); const bot = addBot(); scrollDown();
  try {
    const out = await job("ask", [S.sid, S.ma, q], { step: t => bot.step(t), token: t => bot.token(t) });
    bot.finish(out);
  } catch (e) { bot.fail(e.message); }
  S.busy = false; updateSend(); renderSessions();
}

const VERDICT = { "VI PHẠM": "v-bad", "THIẾU": "v-warn", "LỆCH": "v-warn", "ĐẠT": "v-ok", "Lưu ý": "v-info", "CHƯA KIỂM TỰ ĐỘNG": "v-info" };

function citeChips(inner) {
  return inner.split(/[,;]/).map(s => s.trim()).filter(Boolean).map(k => {
    const cls = k.startsWith("KQ-") ? "c-rule" : (/^[A-Z]{2}\d{3}-/.test(k) ? "c-hoso" : "c-luat");
    return `<span class="cite ${cls}" data-k="${esc(k)}">${esc(k)}</span>`;
  }).join("");
}

function inline(s) {
  let h = esc(s);
  h = h.replace(/\*\*([^*]+)\*\*/g, (m, w) => VERDICT[w] ? `<span class="verdict ${VERDICT[w]}">${w}</span>` : `<b>${w}</b>`);
  h = h.replace(/\[([A-Za-zĐđ0-9][^\[\]]{1,80})\]/g, (m, inner) => citeChips(inner));
  return h;
}

function renderAnswer(text) {
  const out = []; let list = false;
  for (const raw of text.split("\n")) {
    const line = raw.trim();
    if (!line) { if (list) { out.push("</ul>"); list = false; } continue; }
    if (line.startsWith("- ")) { if (!list) { out.push("<ul>"); list = true; } out.push(`<li>${inline(line.slice(2))}</li>`); continue; }
    if (list) { out.push("</ul>"); list = false; }
    if (/^_.*_$/.test(line)) out.push(`<p class="note">${esc(line.slice(1, -1))}</p>`);
    else if (line === "Giải thích:") out.push(`<p><b>Giải thích</b></p>`);
    else out.push(`<p>${inline(line)}</p>`);
  }
  if (list) out.push("</ul>");
  return out.join("");
}

function renderSources(out) {
  const cits = out.citations || [];
  const meta = out.giay ? `<div class="meta">${out.giay}s · ${Object.entries(out.timing || {}).map(([k, v]) => `${k} ${v}s`).join(" · ")}</div>` : "";
  if (!cits.length) return meta;
  return `<details class="sources"><summary>Nguồn (${cits.length})</summary>${cits.map(c =>
    `<div class="src-item"><span class="k" data-k="${esc(c.key)}">${esc(c.key)}</span><span>${esc(c.label)}</span></div>`).join("")}</details>${meta}`;
}

function bindCites(el) {
  $$("[data-k]", el).forEach(c => c.onclick = () => openCite(c.dataset.k));
}

function openCite(k) {
  if (/^[A-Z]{2}\d{3}-/.test(k)) { openCustomer(k.split("-")[0], k); return; }
  if (k.startsWith("KQ-")) { openCustomer(S.ma, null, true); return; }
  const c = S.citeLabels[k]; toast(c ? c.label : k);
}

// Hồ sơ ----------------------------------------------------------------------------------------------
function renderCustomers() {
  const q = $("#cust-search").value.trim().toLowerCase(), only = $("#only-hoso").checked;
  const list = S.customers.filter(c => (!only || c.co_ho_so) &&
    (!q || [c.ma_kh, c.ho_ten, c.vo_chong_ho_ten, c.ma_can].join(" ").toLowerCase().includes(q)));
  $("#customers").innerHTML = list.map(c => `
    <div class="cust ${S.cust && S.cust.ma === c.ma_kh ? "active" : ""}" data-ma="${c.ma_kh}">
      <div class="n">${esc(c.ma_kh)} · ${esc(c.ho_ten)}${c.co_ho_so ? '<span class="badge">hồ sơ</span>' : ""}</div>
      <div class="s">${esc(c.ma_can || "")} ${c.vo_chong_ho_ten ? "· " + esc(c.vo_chong_ho_ten) : ""}</div></div>`).join("")
    || `<div class="small muted">Không có khách phù hợp.</div>`;
  $$(".cust").forEach(el => el.onclick = () => openCustomer(el.dataset.ma));
}

async function openCustomer(ma, docId = null, toRules = false) {
  showTab("hoso");
  if (!S.cust || S.cust.ma !== ma) {
    $("#cust-detail").innerHTML = `<div class="empty small muted">Đang tải…</div>`;
    S.cust = await callJson("customer", ma);
    renderDetail();
  }
  renderCustomers();
  if (docId) openDoc(docId);
  if (toRules) { const r = $("#rules-h"); r && r.scrollIntoView({ behavior: "smooth" }); }
}

function card(l, v) { return `<div class="card"><div class="l">${l}</div><div class="v">${v}</div></div>`; }

function renderDetail() {
  const c = S.cust, kh = c.info.khach_hang || {}, gd = c.info.giao_dich || {}, mb = c.info.mua_ban || {}, bg = c.info.ban_giao || {};
  const rules = c.checks.ket_qua.map(r => {
    const v = { vi_pham: ["VI PHẠM", "v-bad"], thieu: ["THIẾU", "v-warn"], lech: ["LỆCH", "v-warn"], dat: ["ĐẠT", "v-ok"], chua_kiem: ["CHƯA KIỂM", "v-info"] }[r.ket_qua] || [r.ket_qua, "v-info"];
    return `<div class="rule"><span class="verdict ${v[1]}">${v[0]}</span><div><div>${esc(r.ten)}</div><div class="d">${esc(r.ket_qua === "chua_kiem" ? (r.nhan_xet_chuyen_gia || r.chi_tiet) : r.chi_tiet)}</div></div></div>`;
  }).join("");
  const bo = c.checks.bo_sung.map(b => `<div class="rule"><span class="verdict v-warn">CẦN</span><div><div>${esc(b.ten)}</div><div class="d">Giai đoạn ${esc(b.giai_doan)} · theo quy tắc ${esc(b.quy_tac)}</div></div></div>`).join("");
  const groups = c.groups.map(g => `
    <details class="stage" ${g.stage === 1 || g.stage === 6 ? "open" : ""}><summary>${esc(g.ten)} <span class="muted small">(${g.docs.length})</span></summary>
      ${g.docs.map(d => `<div class="doc" data-id="${d.id}"><span>${esc(d.title)}</span><span class="id">${d.id}</span></div>`).join("")}
    </details>`).join("");
  $("#cust-detail").innerHTML = `
    <div class="section-h" style="margin-top:0"><div><h2>${esc(c.ho_ten)}</h2><div class="muted small">${esc(c.ma)} · ${c.so_tai_lieu} tài liệu</div></div>
      <button class="btn primary" id="btn-chat-cust">Hỏi về khách này</button></div>
    <div class="cards">
      ${card("CCCD", esc(kh.cccd || "—"))}${card("Vợ/chồng", esc(kh.vo_chong_ho_ten || "—"))}
      ${card("Căn", esc((mb.ma_can || "—") + (mb.loai_hinh ? " · " + mb.loai_hinh : "")))}${card("Giá trị HĐMB", money(gd.gia_tri_hdmb))}
      ${card("Tiền đặt cọc", money(gd.tien_dat_coc))}${card("Vay", gd.vay_ngan_hang === "Có" ? esc(gd.ngan_hang) + " · " + money(gd.so_tien_vay) : "Không")}
      ${card("Bàn giao", esc(bg.ngay_ban_giao || bg.ngay_du_kien_ban_giao || "—"))}${card("Trạng thái", esc(bg.trang_thai || "—"))}
    </div>
    ${c.checks.co ? `<div class="section-h" id="rules-h">Kiểm hồ sơ bằng quy tắc <span class="muted small">code tính, không dùng LLM</span></div>${rules}
      ${bo ? `<div class="section-h">Giấy tờ cần bổ sung</div>${bo}` : ""}` :
      `<p class="muted small">Khách này chưa có bộ hồ sơ tài liệu trong kho, chỉ có dữ liệu bảng.</p>`}
    <div class="section-h">Tài liệu</div>${groups || '<p class="muted small">Chưa có tài liệu. Có thể thêm ảnh ở tab OCR.</p>'}`;
  $$(".doc", $("#cust-detail")).forEach(el => el.onclick = () => openDoc(el.dataset.id));
  $("#btn-chat-cust").onclick = () => { setCustomer(c.ma); newChat(); };
  $("#doc-viewer").innerHTML = `<div class="empty small muted">Bấm vào một tài liệu để xem nội dung</div>`;
}

async function openDoc(id) {
  $$(".doc").forEach(d => d.classList.toggle("active", d.dataset.id === id));
  const el = $(`.doc[data-id="${id}"]`); if (el) { el.closest("details").open = true; el.scrollIntoView({ block: "nearest" }); }
  const d = await callJson("docText", id);
  $("#doc-viewer").innerHTML = `<h3>${esc(d.title)}</h3><div class="muted small">${esc(d.id)}</div><pre>${esc(d.text)}</pre>`;
  $("#doc-viewer").scrollTop = 0;
}

// OCR ------------------------------------------------------------------------------------------------
function dropFile(f) {
  if (!/\.(png|jpe?g|bmp|tiff?|webp|pdf)$/i.test(f.name)) { toast("Chỉ nhận ảnh hoặc PDF"); return; }
  const r = new FileReader();
  r.onload = async () => setOcrFile(await callJson("saveDropped", f.name, r.result));
  r.readAsDataURL(f);
}

function setOcrFile(f) {
  S.ocrFile = f; S.ocrResult = null;
  const p = $("#ocr-preview"); p.classList.remove("hidden");
  p.innerHTML = f.preview ? `<img src="${f.preview}">` : `<div class="muted" style="padding:30px">📄 ${esc(f.name)}</div>`;
  $("#ocr-status").textContent = f.name; $("#ocr-text").value = ""; $("#ocr-meta").textContent = ""; $("#ocr-fixes").textContent = "";
  $("#ocr-saved").textContent = ""; $("#ocr-title").value = f.name.replace(/^[0-9a-f]{6}_/, "").replace(/\.[^.]+$/, "");
  updateOcrButtons();
}

function updateOcrButtons() {
  $("#btn-ocr").disabled = !S.ocrFile || S.ocrBusy;
  $("#btn-save-doc").disabled = !S.ready || S.ocrBusy || !$("#ocr-text").value.trim();
  $("#btn-save-doc").title = S.ready ? "" : "Chờ nạp xong model";
}

async function runOcr() {
  S.ocrBusy = true; updateOcrButtons();
  try {
    const r = await job("ocr", [S.ocrFile.path], { step: t => $("#ocr-status").textContent = t + "…" });
    S.ocrResult = r; $("input[name=ocrview][value=text]").checked = true;
    $("#ocr-text").value = r.text;
    $("#ocr-meta").textContent = `${r.so_trang} trang · ${r.giay}s · sửa dấu ${r.so_sua} chữ`;
    $("#ocr-fixes").textContent = r.vi_du_sua.length ? "Ví dụ đã sửa: " + r.vi_du_sua.join(", ") : "";
    $("#ocr-status").textContent = "Xong. Kiểm tra, sửa tay nếu cần rồi lưu vào hồ sơ.";
  } catch (e) { $("#ocr-status").textContent = "Lỗi OCR: " + e.message; }
  S.ocrBusy = false; updateOcrButtons();
}

async function saveDoc() {
  S.ocrBusy = true; updateOcrButtons(); $("#ocr-saved").textContent = "Đang lưu và đưa vào chỉ mục…";
  try {
    const r = await job("addDocument", [S.ma, $("#ocr-title").value, $("#ocr-text").value]);
    $("#ocr-saved").innerHTML = `Đã lưu <b>${esc(r.id)}</b> – ${esc(r.title)} (${r.so_doan} đoạn). Có thể hỏi về tài liệu này ở tab Chat.`;
    S.customers = await callJson("customers"); renderCustomers();
    if (S.cust && S.cust.ma === S.ma) { S.cust = await callJson("customer", S.ma); renderDetail(); }
  } catch (e) { $("#ocr-saved").textContent = "Lỗi khi lưu: " + e.message; }
  S.ocrBusy = false; updateOcrButtons();
}
