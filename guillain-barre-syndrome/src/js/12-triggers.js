/* =============== 1.2 triggers =============== */
/* Player: infection, antibodies, then weakness, on a six-week axis. Schematic: only the order and the 1-2 week gap are sourced. */
const TRG_STEPS=[
 {from:0,at:.08,k:'Week 0',t:'An ordinary infection',
  txt:'Symptoms of an infection were reported by 556 of 768 people (72%) in IGOS. [[Leonhard2022IGOS]] Most are infections of the gut or of the nose, throat and chest. [[Vellozzi2014CID]]',
  pt:'It usually begins with something common, such as diarrhoea or a cough.',
  hook:'Antecedent infection: about two-thirds, within the 6 weeks before onset. [[Leonhard2019]]'},
 {from:.2,at:.27,k:'Days later',t:'The body makes antibodies',
  txt:'The immune system answers the germ. In a small minority, some of the antibodies also bind to nerves. After <i>C. jejuni</i> this has been shown in detail: its coat carries the same end sugar as the nerve ganglioside GM1. [[Yuki2004]]',
  pt:'The body fights the germ as it should. Very rarely, part of that defence also fits the nerves.',
  hook:'<i>C. jejuni</i>: anti-GM1 and anti-GD1b, motor. CMV: anti-GM2, motor and sensory. [[Jacobs1998]]'},
 {from:.36,at:.45,k:'After 1 to 2 weeks',t:'Weakness begins',
  txt:'GBS typically starts 1 to 2 weeks after the infection. [[Yuki2004]] In the Zika outbreak in French Polynesia the gap was shorter, a median of 6 days. [[CaoLormeau2016]] By then the first illness has often passed.',
  pt:'The infection is often over by the time the legs start to feel weak or tingly.',
  hook:'Usual gap from infection to first nerve symptom: 1 to 2 weeks. [[Yuki2004]]'},
 {from:.66,at:.8,k:'Weeks after',t:'The worst point, whatever the trigger',
  txt:'Weakness climbs and reaches its worst within 4 weeks of starting. [[Leonhard2019]] A negative search for germs does not argue against GBS: in a large trial group, most people had no infection identified by blood tests. [[Hadden2001]]',
  pt:'Not finding a germ does not mean it is not GBS.',
  hook:'No identified trigger does not exclude GBS. [[Leonhard2019]]'}
];
const TRG_BARS=[{n:'Campylobacter jejuni',v:30},{n:'Mycoplasma pneumoniae',v:10},{n:'Cytomegalovirus (CMV)',v:4},{n:'Hepatitis E virus',v:3},{n:'Epstein-Barr virus (EBV)',v:1}];
const TRG_LBL={inf:'infection',ab:'antibodies',wk:'weakness',axis:'weeks after the infection starts',gap:'usual gap: 1 to 2 weeks',body:'weakness climbs'};
inits.triggers=()=>{
  const svg=$('#trgSvg'),rg=$('#trgT');
  const bell=(x,m,w)=>Math.exp(-Math.pow((x-m)/w,2));
  const F={inf:x=>bell(x,.45,.42),ab:x=>ramp(x,.4,2.2)*(1-.25*ramp(x,3.4,6)),wk:x=>ease(ramp(x,1.55,3.8))};
  function draw(t){
    const N=vb(svg,'720 380','400 580');
    const L=N?{gx:90,gy:86,gs:84,ax:150,ay:46,bx:318,by:18,bs:190,px:24,py:270,pw:352,ph:240}
             :{gx:86,gy:100,gs:100,ax:170,ay:52,bx:640,by:20,bs:320,px:36,py:196,pw:500,ph:124};
    const w=t*6,X=v=>L.px+L.pw*v/6,Y=v=>L.py+L.ph*(1-v*.92);let s='';
    /* the germ, fading as the infection passes; antibodies gathering beside it */
    const g=.18+.82*clamp(F.inf(w)*1.3+(w<.45?.6:0));
    s+=`<g style="opacity:${f1(g)}">${campy(L.gx,L.gy,L.gs,{ph:t*4%1})}</g>`;
    const n=Math.round(F.ab(w)*(N?8:14)),cols=N?4:7;
    for(let i=0;i<n;i++)s+=antibody(L.ax+30+(i%cols)*(N?26:44),L.ay+16+Math.floor(i/cols)*48,22,{ang:(i*37)%50-25});
    s+=bodyFront(L.bx,L.by,L.bs,{level:F.wk(w)*.8,tingle:ramp(w,1.5,2)}).svg;
    /* the axis, the usual gap, and the three curves up to now */
    s+=`<rect x="${L.px}" y="${L.py}" width="${L.pw}" height="${L.ph}" style="fill:var(--field)"/>`;
    s+=`<rect x="${f1(X(1))}" y="${L.py}" width="${f1(X(2)-X(1))}" height="${L.ph}" style="fill:var(--gold);opacity:.16"/>`;
    s+=`<rect x="${f1(L.px+L.pw/2-84)}" y="${L.py+L.ph+44}" width="11" height="11" style="fill:var(--gold);opacity:.4"/><text x="${f1(L.px+L.pw/2-66)}" y="${L.py+L.ph+54}" class="t-xs">${TRG_LBL.gap}</text>`;
    [['inf','var(--bact)'],['ab','var(--antibody)'],['wk','var(--weak)']].forEach(([k,c])=>{let d='';
      for(let i=0;i<=80;i++){const v=6*i/80;if(v>w)break;d+=(i?'L':'M')+f1(X(v))+' '+f1(Y(F[k](v)))}
      if(d)s+=`<path d="${d}" style="fill:none;stroke:${c};stroke-width:3.4;stroke-linejoin:round"/>`});
    s+=kitLabel(X(.08),L.py-8,TRG_LBL.inf);
    if(w>1.7)s+=kitLabel(X(1.75),L.py-8,TRG_LBL.ab);
    if(w>3.6)s+=kitLabel(X(3.7),L.py-8,TRG_LBL.wk);
    s+=`<line x1="${L.px}" x2="${L.px+L.pw}" y1="${L.py+L.ph}" y2="${L.py+L.ph}" class="axis"/>`;
    for(let i=0;i<=6;i++)s+=`<text x="${f1(X(i))}" y="${L.py+L.ph+17}" class="t-xs t-mid">${i}</text>`;
    s+=`<text x="${f1(L.px+L.pw/2)}" y="${L.py+L.ph+36}" class="t-xs t-mid">${TRG_LBL.axis}</text>`;
    s+=`<line x1="${f1(X(w))}" x2="${f1(X(w))}" y1="${L.py}" y2="${L.py+L.ph}" style="stroke:var(--ink);stroke-width:1.2;stroke-dasharray:3 3"/>`;
    svg.innerHTML=s;
    const p=phaseOf(TRG_STEPS,t);setSt(p);$('#trgNote').innerHTML=noteHTML(TRG_STEPS[p]);
  }
  const stop=playWire(rg,$('#trgPlay'),draw,13000,'%t:player.replay%','triggers');
  const setSt=stepWire($('#trgSteps'),TRG_STEPS,rg,draw,stop);
  function bars(){
    const b=$('#trbSvg'),N=vb(b,'720 250','400 330');let s='';
    TRG_BARS.forEach((r,i)=>{const y=N?18+i*62:16+i*46,x=N?14:220,bw=(N?310:430)*r.v/30;
      s+=N?`<text x="14" y="${y+6}" class="t-sm" style="fill:var(--ink)">${r.n}</text>`:`<text x="206" y="${y+21}" class="t-sm t-end" style="fill:var(--ink)">${r.n}</text>`;
      const by=N?y+14:y+4;
      s+=`<rect x="${x}" y="${by}" width="${f1(bw)}" height="26" rx="4" style="fill:var(--brand)"/><text x="${f1(x+bw+8)}" y="${by+18}" class="t-sm" style="fill:var(--ink);font-weight:700">${r.v}%</text>`});
    b.innerHTML=s}
  draw(+rg.value);bars();
  const prev=redraws.triggers;redraws.triggers=()=>{prev&&prev();bars()};
};
