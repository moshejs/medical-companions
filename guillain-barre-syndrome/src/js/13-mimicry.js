/* =============== 1.3 molecular mimicry =============== */
const MIM_STEPS=[
 {from:0,at:.06,k:'Look-alikes',t:'One sugar, two places',
  txt:'The bacterium <i>Campylobacter jejuni</i> is coated in sugar chains called lipo-oligosaccharide. In some strains the end of the chain is identical to the end of GM1, a ganglioside in nerve membranes. [[Yuki2004]]',
  pt:'The germ and the nerve carry the same small sugar on their surface.',
  hook:'Shared epitope: the terminal sugars of GM1, carried on <i>C. jejuni</i> LOS. [[Yuki2004]]'},
 {from:.2,at:.28,k:'Defence',t:'Antibodies against the germ',
  txt:'The immune system makes IgG antibodies that fit the sugar on the germ. Rabbits given this bacterial sugar made anti-GM1 antibodies and developed limb weakness. [[Yuki2004]]',
  pt:'The body makes antibodies to clear the infection. That is a normal response.',
  hook:'Anti-GM1 IgG after <i>C. jejuni</i> goes with motor, axonal GBS. [[Jacobs1998,Ogawara2000]]'},
 {from:.38,at:.47,k:'Mistaken identity',t:'The same antibodies bind the nerve',
  txt:'The antibodies settle on the nerve at the nodes of Ranvier, the gaps in the myelin where the signal is renewed. In animals immunised with gangliosides, IgG and complement were found there. [[Susuki2007]]',
  pt:'The antibodies stick to the gaps between the insulated parts of the nerve.',
  hook:'Site of attack in AMAN: the axon membrane at the node of Ranvier. [[Susuki2007]]'},
 {from:.56,at:.68,k:'Injury',t:'Complement opens pores',
  txt:'Bound antibody switches on complement, which builds pores in the membrane. Calcium floods in and an enzyme, calpain, cuts up proteins that hold the node together. [[Campbell2022]] Sodium channel clusters break up or vanish. [[Susuki2007]] The impulse stops here.',
  pt:'Part of the immune system punches tiny holes in the nerve. The message cannot get past, so the muscle goes weak.',
  hook:'Antibody, complement, membrane attack complex, calcium, calpain, loss of sodium channels. [[Campbell2022,Susuki2007]]'},
 {from:.82,at:.94,k:'Repair',t:'The node can recover',
  txt:'During recovery in the animal model, complement at the node decreased and sodium channels gathered again on both sides of it. [[Susuki2007]] If the axon itself has broken down, recovery depends on regrowth and is slower: see <a href="#subtypes" data-go="subtypes">Subtypes</a>.',
  pt:'If the nerve fibre has survived, it can start working again.',
  hook:'Rapidly reversible conduction failure fits nodes that recover without losing the axon. [[Susuki2007]]'}
];
const MIM_LBL={germ:'Campylobacter jejuni',same:'same end sugar',node:'node of Ranvier on a motor nerve'};
inits.mimicry=()=>{
  const svg=$('#mimSvg'),rg=$('#mimT');
  function draw(t){
    const N=vb(svg,'720 390','400 560');
    const L=N?{gx:120,gy:110,gs:150,sx:290,sy:160,zx:20,zy:290,zs:1.2}:{gx:118,gy:120,gs:160,sx:118,sy:318,zx:270,zy:74,zs:1.42};
    let s='';
    const gone=ramp(t,.45,.7);
    s+=`<g style="opacity:${f1(1-.75*gone)}">${campy(L.gx,L.gy,L.gs,{ph:t*5%1})}</g>`+kitLabel(L.gx,L.gy-L.gs*.42-8,MIM_LBL.germ,{a:'m'});
    /* the two look-alike sugars, side by side */
    s+=ganglioside(L.sx-34,L.sy,56,{kind:'GM1',col:'var(--los)'})+ganglioside(L.sx+34,L.sy,56,{kind:'GM1'});
    s+=kitLabel(L.sx,L.sy+42,MIM_LBL.same,{a:'m'});
    /* antibodies: first round the germ, then across to the node */
    const mk=ramp(t,.18,.34),go=ease(ramp(t,.36,.5)),Z=nodeZoom(L.zx,L.zy,L.zs,{mode:'aman',ab:ramp(t,.4,.54)*(1-ramp(t,.84,1)),c3:ramp(t,.56,.68)*(1-ramp(t,.82,.97)),nav:ramp(t,.58,.76)*(1-ramp(t,.84,1)),labels:true});
    s+=Z.svg+kitLabel(L.zx+Z.w/2,L.zy-10,MIM_LBL.node,{a:'m'});
    const tgt=Z.at.node;
    for(let i=0;i<8;i++){if(mk*8<i+.5||go>=.98)continue;const a=i/8*Math.PI*2,x0=L.gx+Math.cos(a)*L.gs*.62,y0=L.gy+Math.sin(a)*L.gs*.42;
      s+=antibody(lerp(x0,tgt[0]+(i-4)*9,go),lerp(y0,tgt[1]-24,go),20,{ang:lerp(a*57.3+90,180,go)*(1-go),op:1-ramp(go,.85,1)})}
    svg.innerHTML=s;
    const p=phaseOf(MIM_STEPS,t);setSt(p);$('#mimNote').innerHTML=noteHTML(MIM_STEPS[p]);
  }
  const stop=playWire(rg,$('#mimPlay'),draw,15000,'%t:player.replay%','mimicry');
  const setSt=stepWire($('#mimSteps'),MIM_STEPS,rg,draw,stop);
  draw(+rg.value);
};
