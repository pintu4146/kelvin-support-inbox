"use strict";
const $ = id => document.getElementById(id);
const embedded = JSON.parse($("data").textContent);
async function loadInbox() {
 if (embedded) return embedded;
 const response = await fetch("/api/inbox", {cache:"no-store"});
 if (!response.ok) throw Error("Inbox unavailable");
 return response.json();
}
loadInbox().then(start).catch(() => {
 $("date").textContent = "Could not load the inbox. Check the FastAPI server and reload.";
 $("download").disabled = true;
});
function start(report) {
const rows = report.messages;
const urgentCount = rows.filter(r=>r.priority === "urgent").length;
$("urgent").hidden = !urgentCount;
$("urgentCount").textContent = urgentCount + " urgent";
const paths = {
 auto_reply:"M9 5 2 12l7 7 M2 12h12q7 0 7 7",
 review:"M16 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2 M13.5 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M19 7v5m0 4v.1",
 route:"M14 5h6v6 M20 5l-9 9 M11 5H5v14h14v-6",
 urgent:"M12 3 1 21h22L12 3Z M12 10v4m0 3v.1",
 search:"M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0M16 16l5 5",
 left:"m15 6-6 6 6 6",right:"m9 6 6 6-6 6",check:"m5 12 4 4L20 5",
 down:"M12 3v12m-5-5 5 5 5-5 M4 15v5h16v-5",
 edit:"m3 21 5-1L21 7l-4-4L4 16l-1 5ZM14 6l4 4",
 flag:"M5 21V4q3-3 7 0t7 0v10q-3 3-7 0t-7 0",plus:"M12 4v16M4 12h16"
};
function icon(key) {
 return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[key]}"/></svg>`;
}
document.querySelectorAll("[data-icon]").forEach(i => i.outerHTML = icon(i.dataset.icon));
function esc(value) {
 const el = document.createElement("span");
 el.textContent = value;
 return el.innerHTML;
}
const ist = (val, opts) => new Date(val).toLocaleString("en-GB", {timeZone:"Asia/Kolkata", ...opts});
const clock = val => ist(val, {hour:"2-digit",minute:"2-digit"});
const day = val => ist(val, {day:"numeric",month:"short",year:"numeric"});
const labels = {all:"All mail",auto_reply:"Auto-replies",review:"Needs review",route:"Routed"};
const badge = r => r.action === "auto_reply" ? "Auto-reply" : labels[r.action];
$("date").textContent = day(report.snapshot) + "  ·  Ticket snapshot at " + clock(report.snapshot) + " IST";
let filter = "all", current, visible, flagged = false;
const feedback = new Map();
// Bind feedback to the exact decision so a different replay won't inherit it.
const key = r => "kelvin-v1:" + report.snapshot + ":" + JSON.stringify(r);
function storageError() {
 $("storage").textContent = "Session only. Export before leaving this page.";
}
try {
 for (const row of rows) {
  const saved = localStorage.getItem(key(row));
  if (saved) feedback.set(row.id, JSON.parse(saved));
 }
} catch { storageError(); }
function save(value) {
 if (value) feedback.set(current.id, value);
 else feedback.delete(current.id);
 try {
  if (value) localStorage.setItem(key(current), JSON.stringify(value));
  else localStorage.removeItem(key(current));
 } catch { storageError(); }
 render();
}
function matches(row, group) {
 return group === "all" || row.action === group;
}
function changeFilter(group) {
 filter = group;
 flagged = false;
 $("query").value = "";
 current = null;
 document.body.classList.remove("open");
 render();
}
for (const [group,label] of Object.entries(labels)) {
 const btn = document.createElement("button");
 btn.innerHTML = `${label} <span class="count ${group}">${rows.filter(r=>matches(r, group)).length}</span>`;
 btn.dataset.group = group;
 btn.onclick = () => changeFilter(group);
 $("tabs").append(btn);
}
function select(row) {
 current = row;
 document.body.classList.add("open");
 render();
 $("reader").scrollTop = 0;
 if (matchMedia("(max-width:740px)").matches) window.scrollTo(0,0);
 else $("list").querySelector("[aria-current=true]")?.scrollIntoView({block:"nearest"});
}
function render() {
 for (const tab of $("tabs").children) tab.setAttribute("aria-pressed", tab.dataset.group === filter);
 $("urgent").setAttribute("aria-pressed",flagged);
 const q = $("query").value.trim().toLowerCase();
 visible = rows.filter(r => matches(r,filter) && (!flagged || r.priority === "urgent") &&
   [r.id,r.subject,r.body,r.category,r.queue,...r.refs].join(" ").toLowerCase().includes(q)).reverse();
 if (filter === "review") {
  const order = {urgent:0, high:1, normal:2};
  visible.sort((a,b) => order[a.priority] - order[b.priority]);
 }
 if (!visible.includes(current)) {
  current = visible[0];
  $("reader").scrollTop = 0;
  $("list").scrollTop = 0;
 }
 $("progress").textContent = `${feedback.size} of ${rows.length} reviewed · ${visible.length} shown`;
 $("reader").hidden = !current;
 $("list").replaceChildren();
 if (!current) {
  $("list").innerHTML = '<p class="empty">No messages match these filters.</p>';
  document.body.classList.remove("open");
  return;
 }
 for (const r of visible) {
  const button = document.createElement("button");
  button.className = "item";
  button.setAttribute("aria-current",r === current);
  const tone = r.priority === "urgent" ? "urgent" : r.action;
  button.innerHTML = `<span class="glyph ${tone}" title="${badge(r)}">${icon(tone)}</span>
   <span class="summary">
    <span class="spread"><span class="truncate">${esc(r.subject)}</span><small>${clock(r.received)}</small></span>
    <span class="preview truncate">${esc(r.body)}</span>
    <span class="meta row">
     ${r.priority !== "normal" ? '<b style="color:#b53d28">'+esc(r.priority.toUpperCase())+'</b>' : ""}
     <b class="truncate">${esc(r.category)}</b>
     ${r.refs.length ? '<span class="ref truncate">· '+esc(r.refs.join(", "))+'</span>' : ""}
     ${feedback.has(r.id) ? '<span class="checked" title="Reviewed">'+icon("check")+'</span>' : ""}
    </span>
   </span>`;
  button.onclick = () => select(r);
  $("list").append(button);
 }
 details();
}
function details() {
 const r = current, t = r.ticket, idx = visible.indexOf(r);
 $("position").textContent = `${idx+1} / ${visible.length}`;
 $("prev").disabled = !idx;
 $("next").disabled = idx === visible.length-1;
 $("badges").innerHTML = `<span class="pill ${r.action}">${icon(r.action)}${badge(r)}</span>
   ${r.priority !== "normal" ? '<b class="pill urgent">'+esc(r.priority.toUpperCase())+'</b>' : ""}
   <small>${esc(r.id)} · ${clock(r.received)} IST</small>`;
 $("message").innerHTML = `<h2>${esc(r.subject)}</h2><p>${esc(r.body)}</p>`;
 const facts = t ? {
   "Service ticket": t.ticket, Appliance:t.product || "Unknown", Status:String(t.status || "Unknown").replaceAll("_"," "),
   "Visit (IST)": t.visit_date && t.slot ? day(t.visit_date) + " · " + t.slot : "No slot listed"
 } : {"Category":r.category, "Service ticket":r.refs.length ? "No unique match" : "No reference"};
 $("ticket").innerHTML = '<div class="facts">'+Object.entries(facts).map(([k,v])=>
    `<div><small>${k}</small>${esc(v)}</div>`).join("")+'</div>';
 if (r.previous.length) {
  const line = document.createElement("div");
  line.className = "history row wrap";
  line.textContent = "Earlier messages for this ticket";
  for (const id of r.previous) {
   const link = document.createElement("button");
   link.textContent = id;
   link.onclick = () => {changeFilter("all"); select(rows.find(m=>m.id === id));};
   line.append(link);
  }
  $("ticket").append(line);
 }
 $("result").innerHTML = r.reply ?
   `<div class="response"><div class="spread"><h3 class="row">${icon("auto_reply")} Automatic reply</h3>
    <small>Local outbox</small></div><p>${esc(r.reply)}</p></div><p class="reason">${esc(r.reason)}</p>` :
   `<div class="handoff ${r.priority === "urgent" ? "urgentBox" : ""}"><h3>${esc(r.queue)} · ${esc(r.category)}</h3>
    <p>${esc(r.reason)}</p></div><p class="reason">No automatic reply generated.</p>`;
 const mark = feedback.get(r.id);
 $("reviewed").textContent = mark ? (mark.note ? "Correction saved · " : "Reviewed · ") : "Review this decision";
 if (mark) {
  const undo = document.createElement("button");
  undo.id = "undo";
  undo.textContent = "Undo";
  undo.onclick = () => save(null);
  $("reviewed").append(undo);
 }
 $("accept").hidden = !!mark;
}
$("query").oninput = () => {document.body.classList.remove("open"); render();};
$("urgent").onclick = () => {
 const enable = !flagged;
 changeFilter("all");
 flagged = enable;
 render();
 if (flagged && visible.length === 1) select(visible[0]);
};
$("prev").onclick = () => select(visible[visible.indexOf(current)-1]);
$("next").onclick = () => select(visible[visible.indexOf(current)+1]);
$("back").onclick = () => document.body.classList.remove("open");
$("accept").onclick = () => save({action:current.action, note:""});
$("edit").onclick = () => {
 const mark = feedback.get(current.id);
 $("suggestion").value = mark?.action || current.action;
 $("note").value = mark?.note || "";
 $("correction").showModal();
};
$("correctionForm").onsubmit = e => {
 e.preventDefault();
 const note = $("note").value.trim();
 if (!note) return $("note").focus();
 save({action:$("suggestion").value, note});
 $("correction").close();
};
document.querySelectorAll("[data-close]").forEach(btn => btn.onclick = () => btn.closest("dialog").close());
$("download").onclick = () => {
 const reviewed = rows.map(r=>({...r, feedback:feedback.get(r.id) || null}));
 const content = JSON.stringify({...report, messages:reviewed}, null, 2);
 const a = document.createElement("a");
 a.href = URL.createObjectURL(new Blob([content],{type:"application/json"}));
 a.download = "reviews.json";
 a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
if (!embedded) {
 $("try").hidden = false;
 $("trialForm").oninput = () => $("trialResult").hidden = true;
 $("try").onclick = () => {
  $("trialHelp").textContent = "Use fictional details only. Each trial runs independently at the snapshot time and leaves the sample unchanged.";
  $("trialResult").hidden = true;
  $("trial").showModal();
 };
 $("trialForm").onsubmit = async e => {
  e.preventDefault();
  const result = $("trialResult");
  result.hidden = false;
  result.textContent = "Checking…";
  try {
   const response = await fetch("/api/trial",{method:"POST",headers:{"Content-Type":"application/json"},
     body:JSON.stringify({subject:$("trialSubject").value,body:$("trialBody").value})});
   if (!response.ok) throw Error();
   const r = await response.json();
   result.textContent = badge(r) + " · " + r.queue + "\n\n" + (r.reply || r.reason);
  } catch {
   result.textContent = "Could not run the test. Check the local server and message length.";
  }
 };
}
render();
}
