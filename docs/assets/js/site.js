const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)],esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;'),el=(t,c,h='')=>Object.assign(document.createElement(t),{className:c,innerHTML:h});
const pic=i=>i?`<img src="assets/img/${i}.webp" alt="">`:'',PAGE=location.pathname.split('/').pop()||'index.html',root=document.documentElement;root.classList.add('js');
const modal=(c,label)=>{const d=document.body.appendChild(el('dialog',c));d.setAttribute('aria-label',label);d.addEventListener('click',e=>{if(e.target===d)d.close()});return d};

/* ---- search: names first, then the opening text of every entry */
{const dlg=modal('sr','Search');dlg.innerHTML='<input type="search" role="combobox" aria-expanded="false" aria-controls="hits" aria-autocomplete="list" aria-label="Search the compendium" placeholder="Search a person, a scene, an enemy" autocomplete="off"><div id="res"></div><p class="vh" role="status"></p>';
const box=$('input',dlg),res=$('#res',dlg),told=$('[role=status]',dlg);let on=0;
/* what a screen reader hears: how many results there are, and which one is chosen */
const mark=()=>{const A=$$('a',res);A.forEach((a,i)=>{a.classList.toggle('on',i===on);a.setAttribute('aria-selected',i===on)});box.setAttribute('aria-expanded',!!A.length);A.length?box.setAttribute('aria-activedescendant','hit'+on):box.removeAttribute('aria-activedescendant')};
const RANK={Person:3,Place:2.5,Enemy:2,World:2,'Data Bank':2};
const said=i=>`<li role="presentation"><a href="dialogue.html?q=${encodeURIComponent(box.value.trim())}" id="hit${i}" role="option"><span class="no"></span><span>Look for it in the dialogue<small>Every spoken line that contains “${esc(box.value.trim())}”</small></span></a></li>`;
const look=()=>{const q=box.value.trim().toLowerCase().replace(/’/g,"'");on=0;if(!q){res.innerHTML='';told.textContent='';mark();return}
 const w=q.split(/\s+/),L=[];for(const e of INDEX){const t=e[1].toLowerCase().replace(/’/g,"'"),d=(e[3]+' '+e[2]).toLowerCase();let s=t===q?12:0;for(const x of w)s+=t.startsWith(x)?6:t.includes(' '+x)?5:t.includes(x)?3:d.includes(x)?1:-99;if(s>0)L.push([s+(RANK[e[2]]||(e[2].startsWith('Mission')?1.5:0))+(e[0].includes('#')?0:2.5),e])}
 L.sort((a,b)=>b[0]-a[0]);res.innerHTML=L.length?'<ul id="hits" role="listbox" aria-label="Results">'+L.slice(0,14).map(([,e],i)=>`<li role="presentation"><a href="${e[0]}" id="hit${i}" role="option">${pic(e[4])||'<span class="no"></span>'}<span>${esc(e[1])}<em>${esc(e[2])}</em><small>${esc(e[3])}</small></span></a></li>`).join('')+said(Math.min(14,L.length))+'</ul>':`<p>Nothing found for “${esc(box.value)}”. Try a name or a place.</p><ul id="hits" role="listbox" aria-label="Results">${said(0)}</ul>`;
 told.textContent=L.length>14?`${L.length} results, the first 14 are shown`:L.length===1?'1 result':L.length?`${L.length} results`:'Nothing found';mark()};
box.oninput=look;const open=()=>{if(!dlg.open)dlg.showModal();box.select()};
$$('#find,[data-find]').forEach(b=>b.onclick=open);res.onclick=e=>{if(e.target.closest('a'))dlg.close()};
addEventListener('keydown',e=>{if(e.key==='/'&&!$('dialog[open]')&&!e.target.matches('input')){e.preventDefault();open()}
 else if(dlg.open){const A=$$('a',res);if(!A.length)return;if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();on=(on+(e.key==='ArrowDown'?1:-1)+A.length)%A.length;mark();A[on].scrollIntoView({block:'nearest'})}else if(e.key==='Enter'){e.preventDefault();A[on].click()}}})}

/* ---- contents and bars follow the reading position */
{const heads=$$('.text :is(h2,h3)[id]').filter(h=>!h.closest('details,.reader')),links=$$('.toc a,.head .bars a');let last;
const mark=()=>{let c=heads.find(h=>h.offsetParent);for(const h of heads)if(h.offsetParent&&h.getBoundingClientRect().top<150)c=h;if(!c||c===last)return;last=c;links.forEach(a=>{const y=a.hash==='#'+c.id;if(y&&a.closest('.toc')){const o=a.closest('ol');o.scrollTop=a.parentNode.offsetTop-o.offsetTop-o.clientHeight/2}a.classList.toggle('now',y)})};
if(heads.length&&links.length){let t;addEventListener('scroll',()=>{t=t||requestAnimationFrame(()=>{t=0;mark()})},{passive:true});mark()}}

/* ---- a small box beside a word: preview of a link, or the conversation around a quoted line */
let box,timer;const hide=()=>{clearTimeout(timer);box&&box.remove();box=0};
const beside=(a,node)=>{hide();box=document.body.appendChild(node);const r=(a.getClientRects()[0]||a.getBoundingClientRect()),l=[...a.getClientRects()].pop()||r,h=box.offsetHeight,w=box.offsetWidth;box.style.left=Math.max(10,Math.min(innerWidth-w-18,r.left))+'px';box.style.top=scrollY+(l.bottom+h+14>innerHeight&&r.top-h-8>70?r.top-h-8:l.bottom+8)+'px'};
const hover=(sel,make)=>{let cur;const start=e=>{const a=e.target.closest?.(sel);if(!a||a===cur)return;cur=a;clearTimeout(timer);timer=setTimeout(async()=>{const n=await make(a);if(n&&cur===a)beside(a,n)},e.type==='focusin'?0:200)},stop=e=>{if(cur&&e.target.closest?.(sel)===cur&&!cur.contains(e.relatedTarget)){cur=null;hide()}};
 document.addEventListener('mouseover',start);document.addEventListener('mouseout',stop);document.addEventListener('focusin',e=>{if(e.target.matches(':focus-visible'))start(e)});document.addEventListener('focusout',stop)};
addEventListener('keydown',e=>{if(e.key==='Escape')hide()});
const by=new Map(INDEX.map(e=>[e[0],e]));
hover('.text a,.lead a,.head dd a',a=>{if(a.closest('.pn,.toc,.shots,.mobs')||a.matches('.shot'))return;const h=a.getAttribute('href'),e=by.get(h)||by.get(PAGE+h);return e&&el('div','pre',`${pic(e[4])}<b>${esc(e[1])}</b><em>${esc(e[2])}</em>${esc(e[3])}`)});

/* ---- dialogue. The lines of a mission are loaded when they are first needed */
const WHO={EVE:'#6fd6cf',Adam:'#dfe07a',Lily:'#c79be8',Tachy:'#f0707f',Raven:'#5fa3f0',Orcal:'#f1e6b8',Mann:'#e9cf8a','Mother Sphere':'#dfe9ee'},got={};
const talk=k=>got[WHERE[k]]??=new Promise(ok=>{const s=document.createElement('script');s.src=`assets/data/t-${String(WHERE[k]).padStart(2,'0')}.js`;s.onload=ok;s.onerror=ok;document.head.append(s)});
const lines=(L,from,to,on)=>{let who='',h='';for(let i=from;i<to;i++){const[t,w,s]=L[i];if(i>from&&t&&L[i-1][0]&&t-L[i-1][0]>40)h+='<hr>',who='';h+=`<p class="${i===on?'on':''}" data-i="${i}"><b style="color:${WHO[w]||'#aab3bd'}">${w===who?'':esc(w)}</b><span>${esc(s)}</span></p>`;who=w}return h};
const split=q=>{const i=q.lastIndexOf(':');return[q.slice(0,i),+q.slice(i+1)]};
hover('.say-q',async a=>{const[k,i]=split(a.dataset.q);await talk(k);const T=window.TALK?.[k];if(!T)return;return el('div','pre tp',`<h4>${esc(T[0])}</h4><div class="ln">${lines(T[2],Math.max(0,i-3),Math.min(T[2].length,i+4),i)}</div><small>Click for the whole conversation</small>`)});
const td=modal('tr','Dialogue');
const openTalk=async(k,i=-1)=>{hide();await talk(k);const T=window.TALK?.[k];if(!T)return;const side=WHERE[k]==='quests',free=WHERE[k]==='free',p=free?'dialogue.html':side?'quests.html':`mission-${String(WHERE[k]).padStart(2,'0')}.html`;
 td.innerHTML=`<header><div><small>Dialogue, word for word</small><h2>${esc(T[0])}</h2></div>${p===PAGE?'':`<a href="${p}#${T[1]}">${free?'Go to all the dialogue':side?'Go to the side story':'Go to the scene'}</a>`}<button class="x" aria-label="Close">Close <kbd>Esc</kbd></button></header><div class="ln" tabindex="0">${lines(T[2],0,T[2].length,i)}</div>`;
 $('.x',td).onclick=()=>td.close();td.showModal();const o=$('.on',td),b=$('.ln',td);b.scrollTop=o?o.offsetTop-b.offsetTop-b.clientHeight/2+20:0;b.focus()};
document.addEventListener('click',e=>{const q=e.target.closest('.say-q'),b=e.target.closest('[data-t]');if(q&&!e.target.closest('a'))openTalk(...split(q.dataset.q));else if(b)openTalk(b.dataset.t)});
document.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.matches?.('.say-q')){e.preventDefault();openTalk(...split(e.target.dataset.q))}});

/* ---- all the dialogue: a word, a speaker, or both */
{const F=$('.find-line');if(F){const q=F.elements.q,who=F.elements.who,every=$('[data-every]',F),told=$('.told'),D=$$('details.dl').map(d=>[d,$$('.ln p',d).map(p=>[p,p.dataset.w,$('span',p),$('span',p).textContent])]),flat=s=>s.toLowerCase().replace(/[’‘]/g,"'").replace(/[“”]/g,'"');
D.forEach(([,P])=>P.forEach(([p,w])=>{$('b',p).style.color=WHO[w]||'#aab3bd'}));
const set=v=>{D.forEach(([d])=>d.open=v);every.setAttribute('aria-pressed',v);every.textContent=v?'Close everything':'Open everything'};every.onclick=()=>set(every.getAttribute('aria-pressed')!=='true');
let was=false,t;const sift=()=>{const x=flat(q.value.trim()),w=who.value,on=!!(x||w);let n=0,k=0;$('.say-all').classList.toggle('sifted',on);
 for(const[d,P]of D){let c=0;for(const[p,s,e,text]of P){const i=x?flat(text).indexOf(x):0,y=i>=0&&(!w||w===s);p.hidden=on&&!y;if(e.firstElementChild)e.textContent=text;if(y&&x){e.innerHTML=esc(text.slice(0,i))+'<mark>'+esc(text.slice(i,i+x.length))+'</mark>'+esc(text.slice(i+x.length))}c+=y}
  d.hidden=on&&!c;if(on)d.open=c>0;else if(was)d.open=false;if(c){n+=c;k++}}
 $$('.say-all section').forEach(s=>s.hidden=!$('details:not([hidden])',s));every.hidden=on;if(was&&!on)set(false);was=on;told.textContent=!on?'':n?`${n} line${n>1?'s':''} in ${k} conversation${k>1?'s':''}`:'No line found. Try fewer words.';dispatchEvent(new Event('scroll'))};
q.oninput=()=>{clearTimeout(t);t=setTimeout(sift,150)};who.onchange=sift;F.onsubmit=e=>{e.preventDefault();sift()};
const u=new URLSearchParams(location.search);if(u.get('q')){q.value=u.get('q');sift()}}}

/* ---- full accounts: one by one, or all of them; the choice is kept */
{const D=$$('details.acc'),b=$('[data-all]');if(b){const set=(v,keep)=>{D.forEach(d=>d.open=v);b.setAttribute('aria-pressed',v);b.textContent=v?'Close the full accounts':'Open every full account';if(keep)try{localStorage['sb-full']=v?1:''}catch{}};
b.onclick=()=>{const y=b.getBoundingClientRect().top;set(b.getAttribute('aria-pressed')!=='true',1);scrollBy({top:b.getBoundingClientRect().top-y,behavior:'instant'})};let k;try{k=localStorage['sb-full']}catch{}if(k)set(true)}
const jump=()=>{const t=location.hash?document.getElementById(decodeURIComponent(location.hash.slice(1))):null;const d=t?.closest('details');if(d&&!d.open)d.open=true;if(t&&!t.closest('.reader'))t.scrollIntoView({behavior:'instant'})};
addEventListener('hashchange',jump);addEventListener('load',jump)}

/* ---- enemies by place */
$$('.mobf button').forEach(b=>b.onclick=()=>{$$('.mobf button').forEach(x=>x.setAttribute('aria-pressed',x===b));const p=b.dataset.p;$$('.mobs li').forEach(s=>s.hidden=!!p&&!s.dataset.p.split(' ').includes(p));$$('section[data-r]').forEach(s=>s.hidden=!$('li:not([hidden])',s))});

/* ---- Data Bank: list on the left, text on the right */
{const R=$('.reader');if(R){const A=$$('article',R),items=$$('.lst li[data-g] a',R).map(a=>[a,document.getElementById(a.hash?decodeURIComponent(a.hash.slice(1)):'')]),f=$('.fi input',R),list=$('.lst ul',R);let group='';
const show=(id,focus)=>{const t=A.find(a=>a.id===id)||items.find(([a])=>!a.parentNode.hidden)?.[1]||A[0];A.forEach(a=>a.hidden=a!==t);items.forEach(([a,x])=>{const y=x===t;a.toggleAttribute('aria-current',y);if(y){const p=a.parentNode;if(p.hidden){group='';$$('.flt button').forEach((b,i)=>b.setAttribute('aria-pressed',!i));f.value='';sift()}list.scrollTop=p.offsetTop-list.offsetTop-list.clientHeight/2;if(focus)a.focus({preventScroll:true})}});$$('.tree',R).forEach(g=>{g.hidden=g.dataset.g!==t.dataset.g;$$('svg a',g).forEach(a=>a.toggleAttribute('aria-current',a.getAttribute('href')==='#'+t.id))});t.classList.remove('in');void t.offsetWidth;t.classList.add('in')};
const sift=()=>{const q=f.value.trim().toLowerCase();items.forEach(([a,x])=>a.parentNode.hidden=(!!group&&x.dataset.g!==group)||(!!q&&!x.textContent.toLowerCase().includes(q)));$$('.gr',R).forEach(g=>g.hidden=!items.some(([a,x])=>x.dataset.g===g.dataset.g&&!a.parentNode.hidden))};
const trees=$$('.tree',R);trees.forEach(g=>g.addEventListener('click',e=>{const a=e.target.closest('svg a');if(!a)return;e.preventDefault();const h=a.getAttribute('href');history.replaceState(null,'',h);show(h.slice(1))}));
$$('.rd .flt button').forEach(b=>b.onclick=()=>{group=b.dataset.g;$$('.rd .flt button').forEach(x=>x.setAttribute('aria-pressed',x===b));sift();const v=items.find(([a])=>!a.parentNode.hidden);v&&show(v[1].id)});
f.oninput=sift;const here=()=>decodeURIComponent(location.hash.slice(1));
list.onclick=e=>{const a=e.target.closest('a');if(!a)return;e.preventDefault();history.replaceState(null,'',a.hash);show(decodeURIComponent(a.hash.slice(1)));if(innerWidth<821)$('.reader main').scrollIntoView()};
R.addEventListener('keydown',e=>{if(e.key!=='ArrowDown'&&e.key!=='ArrowUp')return;const V=items.filter(([a])=>!a.parentNode.hidden),i=V.findIndex(([a])=>a.hasAttribute('aria-current')),n=V[Math.max(0,Math.min(V.length-1,i+(e.key==='ArrowDown'?1:-1)))];if(n){e.preventDefault();history.replaceState(null,'',n[0].hash);show(n[1].id,e.target!==f)}});
addEventListener('hashchange',()=>show(here()));show(here());addEventListener('load',()=>scrollTo({top:0,behavior:'instant'}))}}

/* ---- pictures large */
{const S=$$('a.shot');if(S.length){const d=modal('lb','Picture');d.innerHTML='<button class="pv" aria-label="Previous picture">‹</button><figure><img alt=""><figcaption></figcaption></figure><button class="nx" aria-label="Next picture">›</button><button class="x" aria-label="Close">Close <kbd>Esc</kbd></button>';const im=$('img',d),cp=$('figcaption',d);let i=0;
const show=n=>{i=(n+S.length)%S.length;im.src=$('img',S[i]).src;const big=new Image;const u=S[i].href;big.onload=()=>{if(S[i].href===u)im.src=u};big.src=u;im.alt=S[i].dataset.cap;cp.innerHTML=`${esc(S[i].dataset.cap)}<small>${i+1} / ${S.length}</small>`};
S.forEach((a,n)=>a.addEventListener('click',e=>{if(e.ctrlKey||e.metaKey||e.shiftKey)return;e.preventDefault();show(n);d.showModal()}));$('.pv',d).onclick=()=>show(i-1);$('.nx',d).onclick=()=>show(i+1);$('.x',d).onclick=()=>d.close();
d.addEventListener('keydown',e=>{if(e.key==='ArrowLeft')show(i-1);if(e.key==='ArrowRight')show(i+1)});d.addEventListener('close',()=>S[i].focus({preventScroll:false}));$('figure',d).onclick=e=>{if(e.target.tagName==='FIGURE')d.close()}}}

/* ---- the header gets its dark fade as soon as text passes under it */
{const f=()=>root.classList.toggle('down',scrollY>($('.band,.hero,.head')?.offsetHeight-110||12));addEventListener('scroll',f,{passive:true});f()}
