document.querySelectorAll('.like-button').forEach(button=>{
 const paint=()=>button.classList.toggle('active',button.dataset.liked==='true');paint();
 button.addEventListener('click',async()=>{
  button.disabled=true;
  try{const response=await fetch(button.dataset.url,{method:button.dataset.liked==='true'?'DELETE':'POST',headers:{'X-CSRFToken':button.dataset.csrf,'Accept':'application/json'}});
   if(!response.ok)throw Error('request');const result=await response.json();button.dataset.liked=String(result.liked);button.querySelector('span').textContent=result.count;paint();
  }catch(e){alert('Не вдалося змінити реакцію. Спробуйте ще раз.')}finally{button.disabled=false}
 });
});

document.querySelectorAll('.bookmark-form').forEach(form => {
 const button = form.querySelector('button');
 form.addEventListener('submit', async event => {
  event.preventDefault();
  button.disabled = true;
  try {
   const response = await fetch(form.action, {
    method: 'POST',
    body: new FormData(form),
    headers: {'Accept': 'application/json'}
   });
   if (!response.ok) throw Error('request');
   const result = await response.json();
   button.textContent = result.saved ? 'В обраному ✓' : 'Зберегти';
   button.setAttribute('aria-pressed', String(result.saved));
   if (!result.saved && new URLSearchParams(location.search).get('mode') === 'saved') {
    location.reload();
   }
  } catch (error) {
   alert('Не вдалося змінити обране. Спробуйте ще раз.');
  } finally {
   button.disabled = false;
  }
 });
});

const connections = document.getElementById('connections-dialog');
if (connections) {
 const tabs = [...connections.querySelectorAll('[data-connections-tab]')];
 const panels = [...connections.querySelectorAll('[data-connections-panel]')];
 function selectTab(name) {
  tabs.forEach(tab => {
   const active = tab.dataset.connectionsTab === name;
   tab.setAttribute('aria-selected', String(active));
   tab.classList.toggle('active', active);
  });
  panels.forEach(panel => panel.hidden = panel.dataset.connectionsPanel !== name);
 }
 document.querySelectorAll('[data-open-connections]').forEach(button => {
  button.addEventListener('click', () => {
   selectTab(button.dataset.openConnections);
   connections.showModal();
  });
 });
 tabs.forEach(tab => tab.addEventListener('click', () => selectTab(tab.dataset.connectionsTab)));
 connections.querySelector('[data-close-connections]').addEventListener('click', () => connections.close());
 connections.addEventListener('click', event => {
  if (event.target === connections) {
   const box = connections.getBoundingClientRect();
   if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) connections.close();
  }
 });
 connections.querySelectorAll('.connection-follow-form').forEach(form => {
  form.addEventListener('submit', async event => {
   event.preventDefault();
   const button = form.querySelector('button');
   button.disabled = true;
   try {
    const response = await fetch(form.action, {method:'POST',body:new FormData(form),headers:{'Accept':'application/json'}});
    if (!response.ok) throw Error('request');
    const result = await response.json();
    // Reopen the selected list after updating membership and counts.
    const url = new URL(location.href);
    url.searchParams.set('connections', tabs.find(tab => tab.classList.contains('active')).dataset.connectionsTab);
    location.assign(url);
   } catch (error) {
    alert('Не вдалося змінити підписку.');
    button.disabled = false;
   }
  });
 });
 const initial = new URLSearchParams(location.search).get('connections');
 if (initial === 'followers' || initial === 'following') {
  selectTab(initial);
  connections.showModal();
  const url = new URL(location.href);
  url.searchParams.delete('connections');
  history.replaceState(null, '', url);
 }
}
