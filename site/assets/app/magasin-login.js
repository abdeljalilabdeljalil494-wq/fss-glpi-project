(()=>{
const form=document.getElementById('magasinLogin'),error=document.getElementById('error'),btn=document.getElementById('submitBtn');
form.addEventListener('submit',async e=>{e.preventDefault();error.textContent='';btn.disabled=true;btn.textContent='Connexion…';
try{const fd=new FormData(form);if(window.FSS_PORTAL_CONFIG?.configurationError)throw new Error(window.FSS_PORTAL_CONFIG.configurationError);const r=await fetch((window.fssApiUrl?window.fssApiUrl('/api/auth/magasin-login'):'/api/auth/magasin-login'),{method:'POST',credentials:'include',headers:{'Content-Type':'application/json','X-FSS-Portal':'magasin'},body:JSON.stringify({username:fd.get('username'),password:fd.get('password')})});let data={};try{data=await r.json()}catch{}if(!r.ok)throw new Error(data.error||'Connexion impossible');location.replace(window.fssPortalPath?window.fssPortalPath('/magasin'):'/magasin');}
catch(err){error.textContent=err.message||'Une erreur est survenue';btn.disabled=false;btn.textContent='Accéder à mon espace';}
});
})();
