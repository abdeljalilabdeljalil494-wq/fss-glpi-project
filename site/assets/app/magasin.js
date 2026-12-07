(()=>{
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const DT=s=>s?String(s).replace('T',' ').slice(0,16):'—';
const TS={1:'Nouveau',2:'En cours (attribué)',3:'En cours (planifié)',4:'En attente (bloqué)',5:'Résolu',6:'Clos'},STC={1:'muted',2:'warn',3:'warn',4:'warn',5:'ok',6:'muted'};
const MK={create:['muted','Création'],entry:['ok','Entrée'],exit:['warn','Sortie'],edit:['muted','Modification'],delete:['danger','Suppression'],transfer_in:['ok','Transfert reçu'],transfer_out:['warn','Transfert envoyé']};
const TRS={pending:['warn','En attente'],approved:['ok','Approuvé'],rejected:['muted','Refusé'],failed:['danger','Échec'],running:['warn','En cours'],needs_review:['danger','Vérification GLPI requise'],reconciled:['ok','Vérifié']};
const apiUrl=path=>window.fssApiUrl?window.fssApiUrl(path):path;
async function api(path,opt={}){const r=await fetch(apiUrl(path),{...opt,credentials:'include',headers:{'Content-Type':'application/json','X-FSS-Portal':'magasin',...(opt.headers||{})}});let j={};try{j=await r.json()}catch(e){}
 if(r.status===401){location.replace(window.fssPortalPath?window.fssPortalPath('/magasin/login'):'/magasin/login');throw new Error('Session expirée')}
 if(!r.ok)throw new Error(j.error||'Erreur '+r.status);return j}
let me=null,code=null,depts=[],items=[],hist=[],busy=false,tvId=null,mv=null,ie=null;const S={ov:null,ins:null,tr:[],inbox:[],tix:[]};
const deptName=c=>(depts.find(d=>d.code===c)||{}).name||c,isAdmin=()=>me&&me.role==='admin';
const say=(sel,t)=>{$(sel).textContent=t||''};
function show(v){document.querySelectorAll('#tabs button[data-view]').forEach(b=>b.classList.toggle('active',b.dataset.view===v));document.querySelectorAll('main>.view').forEach(s=>s.classList.toggle('hidden',s.id!==v))}
// ---------- initialisation ----------
async function init(){
 if(window.FSS_PORTAL_CONFIG?.configurationError){say('#notice',window.FSS_PORTAL_CONFIG.configurationError);return}
 try{me=(await api('/api/auth/me')).user}catch(x){return}
 $('#who').textContent=me.role==='admin'?'Administrateur':me.role==='technician'?'Technicien magasin':'Magasinier';
 $('#welcomeNewItem').title='Ajouter un article au magasin autorisé';
 if(me.role!=='user'||!me.stock_entity_code){location.replace(window.fssPortalPath?window.fssPortalPath('/magasin/login'):'/magasin/login');return}
 try{depts=(await api('/api/stock/departments')).departments}catch(x){}
 const q=new URLSearchParams(location.search).get('stock');
 code=me.stock_entity_code; $('#stEye').textContent='ESPACE MAGASIN PRIVÉ'; $('#storeScope').textContent='Accès limité à votre magasin : consultation, création et mise à jour des articles, entrées/sorties et suivi des mouvements. Les autres magasins et les fonctions d’administration restent inaccessibles.';
 if(!code){say('#notice','Aucun département lié à GLPI. Demandez à l’administrateur de synchroniser les entités.');return}
 setHead();refreshAll()}
function setHead(){const n=deptName(code);$('#deptName').textContent=code+' · '+n;$('#stTitle').textContent=n;document.title=n+' · Espace magasin FSS';
 $('#expStock').href=apiUrl('/api/stock/export.csv?kind=stock&code='+encodeURIComponent(code));$('#expMoves').href=apiUrl('/api/stock/export.csv?kind=movements&code='+encodeURIComponent(code));
 const others=depts.filter(d=>d.code!==code).map(d=>`<option value="${esc(d.code)}">${esc(d.code)} — ${esc(d.name)}</option>`).join('');$('#reqTo').innerHTML='<option value="">Tous (via l’administrateur)</option>'+others;$('#offTo').innerHTML=others}
async function refreshAll(){await Promise.allSettled([loadOverview(),loadItems(),loadInsights(),loadMoves(),loadTransfers(),loadTix()]);buildTodo()}
// ---------- stock ----------
async function loadOverview(){const r=await api('/api/stocks/overview');S.ov=r.stocks.find(s=>s.code===code)||null;const o=S.ov||{},k=(l,v,c)=>`<div class="kpi ${c||''}"><small>${l}</small><strong>${v}</strong></div>`;
 $('#kpis').innerHTML=k('Articles suivis',o.articles??'—')+k('Unités en stock',o.units??'—')+k('Sous le seuil',(o.low||[]).length,(o.low||[]).length?'alert':'good')+k('Transferts en attente',(o.transfers_in||0)+(o.transfers_out||0))+k('Transferts à vérifier',(o.transfers_review_in||0)+(o.transfers_review_out||0),(o.transfers_review_in||0)+(o.transfers_review_out||0)?'alert':'good')}
async function loadItems(){try{renderItems((await api('/api/stock/items?code='+code)).items)}catch(x){say('#itemsMsg',x.message)}}
function renderItems(list){items=list;
 $('#items').innerHTML=list.length?'<table><thead><tr><th>Article</th><th>Quantité</th><th>Seuil</th><th>État</th><th>Actions</th></tr></thead><tbody>'+list.map(i=>`<tr><td>${esc(i.name)}</td><td><strong>${i.quantity}</strong></td><td>${i.threshold}</td><td>${i.low?'<span class="badge danger">Sous le seuil</span>':'<span class="badge ok">OK</span>'}</td><td><div class="qrow"><button class="primary" data-act="entry" data-id="${i.id}">+ Entrée</button><button data-act="exit" data-id="${i.id}">− Sortie</button><button data-act="edit" data-id="${i.id}">Modifier</button>${isAdmin()?`<button data-act="del" data-id="${i.id}">Supprimer</button>`:''}</div></td></tr>`).join('')+'</tbody></table>':'<div class="empty">Aucun article. Créez le premier avec « + Nouvel article ».</div>';
 $('#offItem').innerHTML=list.map(i=>`<option value="${esc(i.name)}">${esc(i.name)} (${i.quantity})</option>`).join('')}
$('#items').addEventListener('click',async e=>{const b=e.target.closest('button[data-act]');if(!b)return;const it=items.find(x=>x.id===Number(b.dataset.id));if(!it)return;const act=b.dataset.act;
 if(act==='entry'||act==='exit'){mv={id:it.id,op:act};say('#mvTitle',(act==='entry'?'Entrée — ':'Sortie — ')+it.name);say('#mvInfo',act==='exit'?'Disponible : '+it.quantity+' unité(s).':'Stock actuel : '+it.quantity+' unité(s).');say('#mvMsg','');$('#mvForm').elements.quantity.value=1;$('#mvDlg').showModal()}
 else if(act==='edit'){ie={id:it.id};say('#itemTitle','Modifier l’article');$('#qtyLbl').classList.add('hidden');const f=$('#itemForm').elements;f.name.value=it.name;f.threshold.value=it.threshold;say('#itemMsg','');$('#itemDlg').showModal()}
 else if(act==='del'&&confirm('Supprimer « '+it.name+' » ? (corbeille GLPI, récupérable)')){try{renderItems((await api('/api/stock/items/delete',{method:'POST',body:JSON.stringify({code,item_id:it.id})})).items);refreshSide()}catch(x){say('#itemsMsg',x.message)}}});
$('#mvForm').onsubmit=async e=>{e.preventDefault();say('#mvMsg','Enregistrement…');
 try{const r=await api('/api/stock/'+mv.op,{method:'POST',body:JSON.stringify({code,item_id:mv.id,quantity:Number(e.target.elements.quantity.value)})});renderItems(r.items);$('#mvDlg').close();say('#itemsMsg',mv.op==='entry'?'Entrée enregistrée dans GLPI.':'Sortie enregistrée dans GLPI.');refreshSide()}
 catch(x){say('#mvMsg',x.message+(/GLPI user id/.test(x.message)?' — Demandez à l’administrateur de lier votre compte à votre ID utilisateur GLPI.':''))}};
$('#welcomeNewItem').onclick=()=>$('#newItemBtn').click();
$('#newItemBtn').onclick=()=>{ie=null;say('#itemTitle','Nouvel article');$('#qtyLbl').classList.remove('hidden');$('#itemForm').reset();say('#itemMsg','');$('#itemDlg').showModal()};
$('#itemForm').onsubmit=async e=>{e.preventDefault();const f=e.target.elements;say('#itemMsg','Enregistrement…');
 try{const r=ie?await api('/api/stock/items/update',{method:'POST',body:JSON.stringify({code,item_id:ie.id,name:f.name.value,threshold:Number(f.threshold.value)})}):await api('/api/stock/items',{method:'POST',body:JSON.stringify({code,name:f.name.value,quantity:Number(f.quantity.value),threshold:Number(f.threshold.value)})});renderItems(r.items);$('#itemDlg').close();say('#itemsMsg',ie?'Article modifié.':'Article créé dans GLPI.');refreshSide()}catch(x){say('#itemMsg',x.message)}};
async function refreshSide(){await Promise.allSettled([loadOverview(),loadInsights(),loadMoves()]);buildTodo()}
async function loadInsights(){try{const r=await api('/api/stock/insights?code='+code);S.ins=r;renderInsights(r)}catch(x){S.ins=null;$('#insights').innerHTML=''}}
function renderInsights(r){const todo=r.rows.filter(x=>x.priority!=='ok'||x.suggested_order>0),PB={critical:['danger','Critique'],soon:['warn','À surveiller'],ok:['ok','OK']};
 $('#insights').innerHTML=r.rows.length?`<div class="card"><div class="alerthead"><h2>📈 À commander</h2><a class="btn ghost" href="${apiUrl('/api/stock/export.csv?kind=reorder&code='+encodeURIComponent(code))}">⬇ Liste de commande (CSV)</a></div><p class="muted">${esc(r.method)}</p>${todo.length?`<div class="tablewrap"><table><thead><tr><th>Article</th><th>Qté</th><th>Seuil</th><th>Sorties 30 j</th><th>Jours restants</th><th>À commander</th><th>Priorité</th></tr></thead><tbody>${todo.map(x=>`<tr><td>${esc(x.article)}</td><td>${x.quantity}</td><td>${x.threshold}</td><td>${x.consumption_30d}</td><td>${x.days_left===null?'—':x.days_left+' j'+(x.reliable?'':' *')}</td><td><strong>${x.suggested_order||'—'}</strong></td><td><span class="badge ${PB[x.priority][0]}">${PB[x.priority][1]}</span></td></tr>`).join('')}</tbody></table></div>`:'<p class="muted">✓ Rien à commander pour le moment.</p>'}</div>`:''}
async function loadMoves(){try{const r=await api('/api/stock/movements?limit=12&code='+code);$('#moves').innerHTML=r.movements.length?'<table><thead><tr><th>Date</th><th>Par</th><th>Article</th><th>Type</th><th>Qté</th><th>Détail</th></tr></thead><tbody>'+r.movements.map(m=>{const k=MK[m.kind]||['muted',m.kind];return `<tr><td>${esc(DT(m.created_at))}</td><td>${esc(m.username||'système')}</td><td>${esc(m.item_name)}</td><td><span class="badge ${k[0]}">${k[1]}</span></td><td>${m.qty||''}</td><td>${esc(m.note||'')}</td></tr>`}).join('')+'</tbody></table>':'<div class="empty">Aucun mouvement enregistré.</div>'}catch(x){$('#moves').textContent=x.message}}
function buildTodo(){const L=[],low=(S.ov&&S.ov.low)||[];
 if(low.length)L.push(['bad',low.length+' article(s) sous le seuil : '+low.slice(0,3).map(l=>l.name).join(', ')+(low.length>3?'…':''),'exchange','Demander du stock']);
 if(S.ins&&S.ins.summary){const m=S.ins.summary;if(m.critical&&!low.length)L.push(['bad',m.critical+' article(s) critique(s) : rupture sous 7 jours','stock',''] );else if(m.soon&&!low.length)L.push(['warn',m.soon+' article(s) à surveiller (moins de 2 semaines de stock)','stock',''])}
 const pin=S.tr.filter(t=>t.to_code===code&&t.status==='pending').length,pout=S.tr.filter(t=>t.from_code===code&&t.status==='pending').length;
 const review=S.tr.filter(t=>(t.from_code===code||t.to_code===code)&&t.status==='needs_review').length;
 if(pin)L.push(['warn',pin+' transfert(s) vers votre département en attente de validation','exchange','Voir']);if(pout)L.push(['warn',pout+' de vos propositions de transfert en attente de validation','exchange','Voir']);
 if(review)L.push(['bad',review+' transfert(s) nécessitent une vérification manuelle dans GLPI','exchange','Consulter']);
 const rs=S.tix.filter(t=>String(t['12']??t.status)==='5').length;if(rs)L.push(['ok',rs+' ticket(s) résolu(s) : vérifiez la solution','tix','Voir']);
 $('#todo').innerHTML=L.length?'<ul class="todo">'+L.map(x=>`<li class="${x[0]}"><span class="dot"></span><span class="tx">${esc(x[1])}</span>${x[3]?`<button type="button" class="ghost" data-go="${x[2]}">${esc(x[3])}</button>`:''}</li>`).join('')+'</ul>':'<p class="muted">✓ Rien d’urgent pour le moment.</p>'}
// ---------- échanges ----------
async function loadTransfers(){
 try{const r=await api('/api/transfers');S.tr=r.transfers.filter(t=>t.from_code===code||t.to_code===code);
  $('#transfers').innerHTML=S.tr.length?'<table><thead><tr><th>#</th><th>Sens</th><th>Département</th><th>Article</th><th>Qté</th><th>État</th></tr></thead><tbody>'+S.tr.map(t=>{const out=t.from_code===code,o=out?t.to_code:t.from_code,s=TRS[t.status]||['muted',t.status];return `<tr><td>${t.id}</td><td><span class="dir ${out?'out':'in'}">${out?'↗ Sortant':'↘ Entrant'}</span></td><td>${esc(o)} — ${esc(deptName(o))}</td><td>${esc(t.item_name)}</td><td>${t.qty}</td><td><span class="badge ${s[0]}">${s[1]}</span>${t.note?' <small class="muted">'+esc(t.note)+'</small>':''}</td></tr>`}).join('')+'</tbody></table>':'<div class="empty">Aucun transfert pour ce département.</div>'}catch(x){S.tr=[];$('#transfers').textContent=x.message}
 try{const r=await api('/api/agents/inbox?agent='+code);S.inbox=r.messages;$('#inbox').innerHTML=r.messages.length?'<table><thead><tr><th>Date</th><th>De</th><th>À</th><th>Message</th></tr></thead><tbody>'+r.messages.map(m=>`<tr><td>${esc(DT(m.created_at))}</td><td>${esc(m.from_code)}</td><td>${esc(m.to_code)}</td><td>${esc(m.body)}</td></tr>`).join('')+'</tbody></table>':'<div class="empty">Aucun message.</div>'}catch(x){$('#inbox').textContent=x.message}}
$('#reqForm').onsubmit=async e=>{e.preventDefault();const f=e.target.elements;say('#reqMsg','Envoi…');
 try{const r=await api('/api/stock/request',{method:'POST',body:JSON.stringify({code,to_code:f.to_code.value,item_name:f.item_name.value,quantity:Number(f.quantity.value),note:f.note.value})});say('#reqMsg','Demande envoyée à l’administrateur'+(f.to_code.value?' et au département '+deptName(f.to_code.value):'')+'.');e.target.reset();loadTransfers()}catch(x){say('#reqMsg',x.message)}};
$('#offForm').onsubmit=async e=>{e.preventDefault();const f=e.target.elements;say('#offMsg','Envoi…');
 try{const r=await api('/api/transfers/propose',{method:'POST',body:JSON.stringify({code,to_code:f.to_code.value,item_name:f.item_name.value,quantity:Number(f.quantity.value)})});say('#offMsg',r.status==='approved'?'Transfert exécuté automatiquement.':'Proposition envoyée : l’administrateur doit la valider.');await Promise.allSettled([loadTransfers(),loadItems(),loadOverview()]);buildTodo()}catch(x){say('#offMsg',x.message)}};
// ---------- agent ----------
function bubble(c,t){const b=document.createElement('div');b.className='bubble '+c;b.textContent=t;$('#agMsgs').append(b)}
$('#agForm').onsubmit=async e=>{e.preventDefault();if(busy)return;const ta=e.target.elements.message,t=ta.value.trim();if(!t)return;busy=true;bubble('human',t);ta.value='';say('#agNote','Votre agent consulte GLPI…');
 try{const r=await api('/api/agents/chat',{method:'POST',body:JSON.stringify({agent:code,message:t,history:hist})});hist.push({role:'user',content:t},{role:'assistant',content:r.answer});hist=hist.slice(-6);bubble('bot',r.answer);say('#agNote','');loadTransfers().then(buildTodo)}catch(x){say('#agNote',x.message)}busy=false};
$('#sugg').addEventListener('click',e=>{const b=e.target.closest('button[data-q]');if(!b)return;$('#agForm').elements.message.value=b.dataset.q;$('#agForm').requestSubmit()});
// ---------- tickets ----------
async function loadTix(){try{const x=await api('/api/tickets');const rows=Array.isArray(x.data&&x.data.data)?x.data.data:[];S.tix=rows;
 $('#tixRows').innerHTML=rows.length?rows.map(t=>{const s=String(t['12']??t.status);return `<tr data-id="${esc(t['2']??t.id)}"><td>#${esc(t['2']??t.id)}</td><td>${esc(t['1']??t.name??'')}</td><td><span class="badge ${STC[s]||'muted'}">${esc(TS[s]||'—')}</span></td><td>${esc(DT(t['15']??t.date))}</td></tr>`}).join(''):'<tr><td colspan="4" class="empty">Aucun ticket pour l’instant.</td></tr>'}catch(e){$('#tixRows').innerHTML='<tr><td colspan="4" class="empty">'+esc(e.message)+'</td></tr>'}}
$('#tixRows').addEventListener('click',e=>{const tr=e.target.closest('tr[data-id]');if(tr)openTicket(Number(tr.dataset.id))});
$('#newTixBtn').onclick=()=>{$('#tixForm').reset();say('#tixMsg','');$('#tixNew').showModal()};
$('#tixForm').onsubmit=async e=>{e.preventDefault();say('#tixMsg','Envoi…');try{await api('/api/tickets',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(e.target)))});$('#tixNew').close();await loadTix();buildTodo()}catch(x){say('#tixMsg',x.message)}};
async function openTicket(id){tvId=id;say('#tvMsg','');say('#tvTitle','Chargement…');$('#tvFu').innerHTML='';if(!$('#tixView').open)$('#tixView').showModal();
 try{const r=await api('/api/ticket/detail?id='+id),t=r.ticket;say('#tvEye','TICKET #'+t.id);say('#tvTitle',t.title);$('#tvMeta').innerHTML=`<span class="badge ${STC[t.status]||'muted'}">${esc(t.status_label)}</span> <span class="muted">Créé le ${esc(DT(t.date))}</span>`;say('#tvDesc',t.description||'(aucune description)');
  $('#tvFu').innerHTML=(r.followups.length?r.followups.map(f=>`<div class="fu"><div><b>${esc(f.author)}</b> <small>${esc(DT(f.date))}</small></div><div class="fc">${esc(f.content)}</div></div>`).join(''):'<div class="empty">Aucun commentaire pour le moment.</div>')+r.solutions.map(s=>`<div class="fu sol"><div><b>✓ Solution</b> <small>${esc(DT(s.date))}</small></div><div class="fc">${esc(s.content)}</div></div>`).join('');$('#tvForm').classList.toggle('hidden',!r.can_comment)}catch(x){say('#tvTitle','Ticket #'+id);say('#tvMsg',x.message)}}
$('#tvForm').onsubmit=async e=>{e.preventDefault();const ta=e.target.elements.content;say('#tvMsg','Envoi…');try{await api('/api/ticket/followup',{method:'POST',body:JSON.stringify({ticket_id:tvId,content:ta.value})});ta.value='';await openTicket(tvId);say('#tvMsg','Commentaire ajouté.')}catch(x){say('#tvMsg',x.message)}};
// ---------- divers ----------
document.addEventListener('click',e=>{const c=e.target.closest('[data-close]');if(c)$('#'+c.dataset.close).close();const g=e.target.closest('[data-go]');if(g)show(g.dataset.go)});
$('#tabs').addEventListener('click',e=>{const b=e.target.closest('button[data-view]');if(b)show(b.dataset.view)});
$('#logout').onclick=async()=>{try{await api('/api/auth/logout',{method:'POST'})}catch(x){}location.replace(window.fssPortalPath?window.fssPortalPath('/magasin/login'):'/magasin/login')};
document.querySelectorAll('#insights').forEach(n=>new MutationObserver(()=>{n.querySelectorAll('.bar i[data-w]').forEach(i=>{i.style.width=i.dataset.w+'%'})}).observe(n,{childList:true}));
init();
})();
