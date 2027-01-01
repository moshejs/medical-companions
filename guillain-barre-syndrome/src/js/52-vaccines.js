/* =============== 5.2 vaccines =============== */
/* One linear scale, cases per million. g: the step that introduces the bar. */
const VAC_ROWS=[
 {g:0,n:'Seasonal influenza vaccine',v:1.03,l:'1.03',k:'v'},{g:0,n:'Influenza illness (health visit)',v:17.2,l:'17.2',k:'i'},
 {g:1,n:'1976 swine influenza vaccine',v:10,l:'just under 10',k:'v'},
 {g:2,n:'COVID-19 vaccine, ChAdOx1',v:3.8,l:'3.8',k:'v'},{g:2,n:'COVID-19 infection (positive test)',v:14.5,l:'14.5',k:'i'},
 {g:3,n:'RSV vaccine, Arexvy (US)',v:7,l:'7',k:'v'},{g:3,n:'RSV vaccine, Abrysvo (US)',v:9,l:'9',k:'v'},{g:3,n:'RSV vaccine, Abrysvo (England)',v:23,l:'23',k:'v'}];
const VAC_STEPS=[
 {from:0,at:.12,k:'Influenza',t:'The vaccine and the illness',
  txt:'In Ontario, seasonal influenza vaccine was followed by 1.03 extra GBS admissions per million doses. A health visit for influenza was followed by 17.2 per million, about 17 times as many. [[Kwong2013]] A UK study found no rise after the vaccine and a clear rise after influenza-like illness. [[Stowe2009]]',
  pt:'About 1 extra case in a million flu jabs. Flu itself was followed by GBS more often.',
  hook:'Seasonal influenza vaccine: about 1 extra case per million. [[Kwong2013,Leonhard2019]]'},
 {from:.28,at:.38,k:'1976',t:'The swine influenza campaign',
  txt:'The US programme was suspended on 16 December 1976 after reports of GBS. The risk was just under 1 per 100,000 vaccinations, most of it in the first 5 weeks. [[Schonberger1979]] Later influenza vaccines have carried a far smaller risk. [[Leonhard2019]]',
  pt:'The 1976 vaccine had a much higher risk than flu vaccines since then: about 1 in 100,000.',
  hook:'1976: just under 1 per 100,000, mostly within 5 weeks. [[Schonberger1979]]'},
 {from:.5,at:.62,k:'COVID-19',t:'It depended on the type of vaccine',
  txt:'After a first dose of ChAdOx1, England recorded an estimated 38 extra cases per 10 million people; after a positive SARS-CoV-2 test, 145 per 10 million. [[Patone2021]] US surveillance at first found no rise after mRNA vaccines. [[Hanson2022]] In the 2023–2024 season the same system found one after the Pfizer vaccine in people aged 65 and over, an estimated 4.2 extra cases per million doses <span class="ev early">Early evidence</span>. [[Wang2026VSD]] The UK surveillance authors note that such data cannot prove cause. [[Tamborska2022]]',
  pt:'One type of COVID-19 vaccine was followed by a few extra cases per million. Early studies found no rise after the mRNA vaccines; a later US study found about 4 extra cases per million doses of one of them in older adults. The infection was followed by more.',
  hook:'Adenoviral-vector vaccines: small rise. mRNA vaccines: none found at first, then a small signal in people aged 65 and over in 2023–2024. [[Patone2021,Hanson2022,Wang2026VSD]]'},
 {from:.74,at:.96,k:'RSV',t:'Vaccines for older adults',
  txt:'The FDA estimated 7 extra cases per million doses of Arexvy and 9 per million of Abrysvo in people aged 65 and over. [[FDA-RSVGBS2025]] England estimated 23 per million doses of Abrysvo in people aged 75 to 79. [[Stowe2025RSV]]',
  pt:'Studies found about 7 to 23 extra cases per million doses in older adults.',
  hook:'January 2025: the FDA added a GBS warning for Abrysvo and Arexvy. [[FDA-RSVGBS2025]]'}
];
const VAC_LBL={head:'Extra cases of GBS per million',v:'after a vaccine',i:'after the infection'};
inits.vaccines=()=>{
  const svg=$('#vacSvg'),rg=$('#vacT');
  function draw(t){
    const N=vb(svg,'720 440','400 600');
    const p=phaseOf(VAC_STEPS,t),x0=N?14:262,W=N?290:370,rh=N?62:44,y0=N?76:62;let s='';
    s+=`<text x="14" y="22" class="t-lbl" style="fill:var(--ink)">${VAC_LBL.head}</text>`;
    const ky=N?46:22,kx=N?14:400;
    s+=`<rect x="${kx}" y="${ky-11}" width="14" height="14" rx="3" style="fill:var(--brand)"/><text x="${kx+20}" y="${ky}" class="t-xs">${VAC_LBL.v}</text>`;
    s+=`<rect x="${kx+140}" y="${ky-11}" width="14" height="14" rx="3" style="fill:var(--gold)"/><text x="${kx+160}" y="${ky}" class="t-xs">${VAC_LBL.i}</text>`;
    VAC_ROWS.forEach((r,i)=>{const from=VAC_STEPS[r.g].from,q=ease(ramp(t,from,from+.1)),y=y0+i*rh,on=r.g===p,op=t<from?.25:on?1:.72,bw=W*r.v/25*q,by=N?y+14:y;
      s+=`<g style="opacity:${op}">`+(N?`<text x="${x0}" y="${y+8}" class="t-sm" style="fill:var(--ink)">${r.n}</text>`:`<text x="${x0-12}" y="${y+18}" class="t-sm t-end" style="fill:var(--ink)">${r.n}</text>`);
      s+=`<rect x="${x0}" y="${by}" width="${f1(Math.max(2,bw))}" height="26" rx="4" style="fill:var(--${r.k==='i'?'gold':'brand'})"/>`;
      if(q>.9)s+=`<text x="${f1(x0+bw+8)}" y="${by+18}" class="t-sm" style="fill:var(--ink);font-weight:700">${r.l}</text>`;
      s+='</g>'});
    svg.innerHTML=s;setSt(p);$('#vacNote').innerHTML=noteHTML(VAC_STEPS[p]);
  }
  const stop=playWire(rg,$('#vacPlay'),draw,14000,'%t:player.replay%','vaccines');
  const setSt=stepWire($('#vacSteps'),VAC_STEPS,rg,draw,stop);
  draw(+rg.value);
};
