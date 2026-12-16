const tbody = document.getElementById('password_records');
const statusBox = document.getElementById('status');
const modal = document.getElementById('password-modal');
const form = document.getElementById('password-form');
const title = document.getElementById('modal-title');
let editingId = null;
let records = [];

function status(message, isError=false) { statusBox.textContent = message; statusBox.dataset.error = String(isError); }
function cell(value) { const td = document.createElement('td'); td.textContent = value ?? ''; return td; }
function actionButton(label, className, handler) { const b=document.createElement('button'); b.type='button'; b.textContent=label; b.className=className; b.addEventListener('click',handler); return b; }
function renderRows() {
  tbody.replaceChildren();
  if (!records.length) { const tr=document.createElement('tr'); const td=cell('Your vault is empty. Save your first password.'); td.colSpan=4; tr.append(td); tbody.append(tr); return; }
  records.forEach(record => {
    const tr=document.createElement('tr');
    tr.append(cell(record.Appname), cell(record.Username));
    const pass=cell('••••••••'); pass.dataset.password=record.Password; pass.dataset.visible='false';
    const reveal=actionButton('Show','reveal-btn',()=>{const visible=pass.dataset.visible==='true'; pass.textContent=visible?'••••••••':pass.dataset.password; pass.dataset.visible=String(!visible); reveal.textContent=visible?'Show':'Hide';});
    const passwordCell=document.createElement('td'); passwordCell.append(pass,reveal); tr.append(passwordCell);
    const actions=document.createElement('td');
    actions.append(actionButton('Edit','edit-btn',()=>openModal(record)), actionButton('Delete','delete-btn',()=>deleteRecord(record.pass_id)));
    tr.append(actions); tbody.append(tr);
  });
}
async function loadRecords() {
  try { const r=await fetch('/api/records'); const d=await r.json(); if(!r.ok) throw new Error(d.message||'Could not load records'); records=d.records||[]; renderRows(); }
  catch(e) { status(e.message,true); tbody.replaceChildren(); const tr=document.createElement('tr'); const td=cell('Unable to load your vault.'); td.colSpan=4; tr.append(td); tbody.append(tr); }
}
function openModal(record=null) {
  editingId=record?.pass_id ?? null; title.textContent=editingId===null?'Save a password':'Edit password';
  form.elements.appname.value=record?.Appname||''; form.elements.username.value=record?.Username||''; form.elements.password.value=record?.Password||'';
  modal.hidden=false; form.elements.appname.focus();
}
function closeModal(){modal.hidden=true;form.reset();editingId=null;}
document.getElementById('save_but1').addEventListener('click',()=>openModal());
document.getElementById('cancel-modal').addEventListener('click',closeModal);
modal.addEventListener('click',e=>{if(e.target===modal)closeModal();});
form.addEventListener('submit',async e=>{
  e.preventDefault(); const payload={appname:form.elements.appname.value.trim(),username:form.elements.username.value.trim(),password:form.elements.password.value};
  const url=editingId===null?'/api/records':`/api/records/${editingId}`;
  try { const r=await fetch(url,{method:editingId===null?'POST':'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)}); const d=await r.json(); if(!r.ok)throw new Error(d.message||'Save failed'); closeModal();status(d.message);await loadRecords(); }
  catch(err){status(err.message,true);}
});
async function deleteRecord(id){if(!confirm('Delete this saved password?'))return;try{const r=await fetch(`/api/records/${id}`,{method:'DELETE'});const d=await r.json();if(!r.ok)throw new Error(d.message);status(d.message);await loadRecords();}catch(e){status(e.message,true);}}
document.getElementById('logout').addEventListener('click',()=>{window.location.href='/logout';});
document.getElementById('delete-account').addEventListener('click',async()=>{if(!confirm('Permanently delete your account and all saved passwords?'))return;try{const r=await fetch('/api/account',{method:'DELETE'});const d=await r.json();if(!r.ok)throw new Error(d.message);alert(d.message);window.location.href='/Login';}catch(e){status(e.message,true);}});
loadRecords();
