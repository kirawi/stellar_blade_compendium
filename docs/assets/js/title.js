/* The title on the front page appears like an area name in the game. The steps are taken from the popup "PARKING TOWER",
   frame by frame at 30 frames per second: white blocks, the title in coarse pixels, the barcode in coarse bars with false colours,
   both snap sharp, two lines shrink to the right while the Korean line is typed.
   Without JavaScript, or with reduced motion, the title is simply there. */
{const area=document.querySelector('.area'),h=area&&area.querySelector('h1'),bar=area&&area.querySelector('.bars'),ko=area&&area.querySelector('.ko');
/* blocks: [x, y, width, height, opacity, blur]. T is measured from the title (335 wide), B from the barcode (165 wide) */
const row=[[32,-3,24,13,.55],[56,-3,24,13,1],[80,-3,24,13,.35],[127,-3,24,13,1]],
 edge=[[-33,-24,38,20,1],[20,-24,24,6,.3],[50,-24,24,20,1],[97,-24,47,20,1]],
 tall=[[152,-17,55,56,.95,7],[85,-17,40,56,.16,7]],
 cloud=[[75,-17,40,14,.3,2],[140,-17,45,13,.9,2],[165,-4,20,20,.6,2],[95,13,110,24,.45,2],[208,13,25,26,1,2],[140,70,135,6,.7]],
 slant=[[48,-24,50,12,1],[-17,-10,25,12,1],[163,-10,45,13,1],[60,31,88,12,1],[55,44,42,12,1],[92,48,48,12,1],[140,58,45,12,1],[195,20,28,12,1],[210,32,25,12,1],[208,45,48,12,1]];
const T=[row,row,[[-33,-17,20,26,.6],[-13,-17,45,13,.6],[32,-17,22,13,1],[102,-17,46,13,1],[9,-4,68,13,.75],[127,-4,23,13,.75]],edge,edge,
 [[-33,-18,32,14,1],[24,-18,22,14,.3],[47,-18,22,14,1],[117,-24,24,6,1]],[[-33,-24,75,6,.9],[45,-18,22,14,1],[110,-24,30,6,.5],[-33,-4,30,13,.8],[20,-4,20,13,.3],[110,-4,33,13,.7],[20,22,46,14,1]],
 tall,tall,cloud,cloud,slant,slant,slant,[[150,-24,150,8,1]],[[190,-24,25,8,.3],[235,-24,40,8,.5]]];
const B={14:[[-12,-24,20,8,1]],15:[[-17,-24,45,8,1]],16:[[3,12,80,14,.6],[88,10,60,16,.5],[3,45,60,12,.6],[158,28,20,13,1]],17:[[-17,28,20,12,1],[3,40,22,14,1],[88,40,60,14,.6],[133,42,50,14,1],[43,60,100,9,.8]],
 18:[[-87,54,250,3,.8],[23,60,22,14,1],[43,62,120,6,1]],19:[[-42,0,40,16,.4],[23,-14,22,12,.5],[8,5,150,30,.35],[-2,54,125,3,1],[58,64,110,4,1]],20:[[13,-7,150,3,1],[33,55,115,3,1],[13,42,45,10,.9],[78,30,70,12,.5],[158,42,20,12,1]],
 21:[[68,-7,95,3,1],[10,42,45,10,.6],[33,68,20,8,.8],[88,55,25,10,1],[123,55,45,14,.9]],22:[[93,-7,70,3,1],[75,55,55,3,1]],23:[[110,-7,53,3,1],[88,55,40,3,1]],24:[[133,-7,30,3,1],[108,55,23,3,1]],25:[[133,-7,30,3,1],[108,55,22,3,1]],
 26:[[140,-7,22,3,1],[115,55,15,3,1]],27:[[151,-7,10,3,1],[127,55,6,3,1]],28:[[151,-7,10,3,1],[125,55,6,3,1]],29:[[156,-7,6,3,1],[127,55,3,3,1]]};
const END=32,SHARP=20,TYPE=23,TINT=['#e58fe0','#b8d84e','#8fd6a0','#f1ec8a','#6f7fd8','#d9808f','#4f9a4a'];
const rnd=s=>()=>(s=s*16807%2147483647)/2147483647;

function build(){
 const W=area.offsetWidth,H=area.offsetHeight,A=area.getBoundingClientRect(),R=e=>{const r=e.getBoundingClientRect();return{x:r.left-A.left,y:r.top-A.top,w:r.width,h:r.height}},t=R(h),b=R(bar);
 const u=t.w/335,v=b.w/165,mx=40*u,top=30*u,d=Math.min(2,devicePixelRatio||1);
 const cv=document.createElement('canvas');cv.setAttribute('aria-hidden','true');cv.width=(W+2*mx)*d;cv.height=(H+2*top)*d;cv.style.cssText=`position:absolute;left:${-mx}px;top:${-top}px;width:${W+2*mx}px;height:${H+2*top}px;pointer-events:none`;area.append(cv);
 const c=cv.getContext('2d'),cs=getComputedStyle(h),text=h.textContent.toUpperCase();
 /* the title in coarse pixels: written very small and enlarged without smoothing */
 const px=3.3*u,small=(word,colour)=>{const s=document.createElement('canvas');s.width=Math.ceil(t.w/px);s.height=Math.ceil(t.h/px)+1;const g=s.getContext('2d',{willReadFrequently:true});g.scale(1/px,1/px);
  g.font=`${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;g.letterSpacing=cs.letterSpacing;g.wordSpacing=cs.wordSpacing;const m=g.measureText(text),full=t.w-parseFloat(cs.paddingLeft)-parseFloat(cs.paddingRight);
  g.fillStyle='#e9e9e9';g.textBaseline='alphabetic';g.fillText(word,parseFloat(cs.paddingLeft),parseFloat(cs.paddingTop)+(t.h-parseFloat(cs.paddingTop)-parseFloat(cs.paddingBottom)+m.actualBoundingBoxAscent)/2,full);
  const D=g.getImageData(0,0,s.width,s.height),r=rnd(77),col=[...Array(s.width)].map(()=>r()<.42?TINT[r()*3|0]:0);
  for(let i=0;i<D.data.length;i+=4){D.data[i+3]=D.data[i+3]>95?255:0;const k=colour&&col[i/4%s.width];if(k)for(let j=0;j<3;j++)D.data[i+j]=parseInt(k.substr(1+2*j,2),16)*.55+105}
  g.putImageData(D,0,0);return s};
 const coarse=[small(text,0),small(text,1),small(text.split(' ').slice(0,2).join(' '),0)];
 /* the barcode in coarse bars, and the colour that still lies on it for one frame after it is sharp */
 const bars=(colour,n,a)=>{const r=rnd(colour?913:419);for(let i=0;i<n;i++){const l=r();if(i%2&&l<.8)continue;c.globalAlpha=a;c.fillStyle=colour?TINT[Math.min(6,(i/n*5|0)+(r()*3|0))]:`hsl(0 0% ${l<.25?45:l<.5?70:92}%)`;c.fillRect(b.x+i*b.w/n,b.y,b.w/n*(l>.6?1.05:.75),b.h*.9);
  if(!(i%3)){c.fillStyle='#ddd';c.fillRect(b.x+i*b.w/n,b.y+b.h*.94,b.w/n*1.4,b.h*.06)}}c.globalAlpha=1};
 const block=([x,y,w,k,a,blur],o,s,sl)=>{c.save();c.globalAlpha=a;c.fillStyle='#fff';c.filter=blur?`blur(${blur*s*d}px)`:'none';c.translate(o.x+x*s,o.y+y*s);if(sl)c.transform(1,0,.28,1,0,0);c.fillRect(0,0,w*s,k*s);c.restore()};
 const typed=[...ko.textContent];
 return f=>{c.setTransform(d,0,0,d,0,0);c.clearRect(0,0,cv.width,cv.height);c.translate(mx,top);c.imageSmoothingEnabled=false;
  h.style.opacity=bar.style.opacity=f<SHARP?0:1;ko.style.opacity=1;
  ko.replaceChildren(...typed.map((x,i)=>{const s=document.createElement('span');s.textContent=x;s.style.opacity=f>=TYPE+i?1:0;return s}));
  if(f>=11&&f<SHARP){const s=f===11?coarse[2]:coarse[f<15||f===19?1:0];c.globalAlpha=f===11?.7:1;c.drawImage(s,t.x,t.y,s.width*px,s.height*px);c.globalAlpha=1}
  if(f===12||f===13){c.fillStyle='#7fae8c';c.fillRect(b.x,b.y,2*v,b.h*.9)}
  if(f>=14&&f<SHARP)bars(f===14||f===19,34,1);if(f===20)bars(1,34,.35);
  for(const q of T[f]||[])block(q,t,u,f>=11&&f<14);for(const q of B[f]||[])block(q,b,v,f===17||f===21);
  if(f>=END)plain()}}

/* if anything fails, the title is simply there */
const name=ko&&ko.textContent,plain=()=>{for(const x of area.querySelectorAll('canvas'))x.remove();ko.textContent=name;area.classList.add('done');for(const e of[h,bar,ko])e.style.opacity=''};
if(area&&!matchMedia('(prefers-reduced-motion:reduce)').matches){
 const cs=getComputedStyle(h);
 /* the letters must be loaded first, but the title never waits longer than 0.8 s for them */
 Promise.race([Promise.all([document.fonts.load(`${cs.fontWeight} 40px Archivo`),document.fonts.load('300 20px GothicKo',ko.textContent)]),new Promise(r=>setTimeout(r,800))]).catch(()=>{}).then(()=>{
  area.classList.add('run');const draw=build();
  let t0;const step=t=>{t0??=t;const f=Math.min(END,(t-t0)*30/1000|0);try{draw(f)}catch{return plain()}if(f<END)requestAnimationFrame(step)};requestAnimationFrame(step)}).catch(plain)}
}
