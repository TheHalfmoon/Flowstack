'use strict';

// Regular deferred script, loaded alongside the existing four-brief creative sprint.
let decision = {}, packet;
function scenarioLabels() {
 return {
  diagnose: ['trends', T('Last three posts','آخر ثلاثة منشورات')],
  competitors: ['brands', T('Competitor rankings','ترتيب المنافسين')],
  ideas: ['studio', T('Five filming ideas','خمس أفكار للتصوير')],
  meta_ads: ['play', T('Meta ad scripts','نصوص إعلانات ميتا')]
 };
}
function scenarioStudio(){
 const stamp = state.collection + '/' + state.revision;
 if(decision.stamp!==stamp) { decision={stamp,name:'diagnose'}; packet=null }
 const valid = packet && packet.language===T('en','ar') && packet.name===decision.name;
 const modes=Object.entries(scenarioLabels()).map(([key,[glyph,text]])=>`
   <label><input type="radio" name="decision" value="${key}" ${decision.name===key?'checked':''}>
     <span>${icon(glyph)}${text}</span></label>`).join('');
 return `<section class="scenario">
   <form id="decision">
    <fieldset><legend>${T('What are you working on?','على ماذا تعمل الآن؟')}</legend>
      <div class="scenario-tabs">${modes}</div>
    </fieldset>
    <div class="fields">
    ${select('brand',T('Brand','العلامة'),unique(state.rows,'brand'),decision.brand,T('All brands','كل العلامات'))}
    <label>${T('Product for scripts','المنتج في النصوص')}<input name="product" dir="auto" maxlength="60" placeholder="${T('Optional','اختياري')}" value="${esc(decision.product)}"></label>
    <label>${T('Through date · UTC','حتى تاريخ · UTC')}<input type="date" name="as_of" min="0001-01-01" max="9999-12-26" value="${esc(decision.as_of??(state.as_of==='unknown'?'':state.as_of))}"></label>
    ${submit(T('Run analysis','ابدأ التحليل')+icon('next'))}
    </div>
   </form>
  </section>
  <div id="decisionOutput" aria-live="polite" tabindex="-1">${valid?scenarioReport(packet):''}</div>`
}

function scenarioReport(packet) {
 const {name,response}=packet, x=response.items[0];
 const source=(r, text)=>btn(`data-citation="${esc(r.id)}"`,text||b(r.raw_id||r.id),'link');
 const badge=tag=>`<span class="demo">${tag}</span>`;
 const entry=(r)=>`<div class="sc-source">${source(r,b(r.brand)+' · '+b(r.raw_id))}<span>${b(r.account)} · ${b(r.date)}</span></div>`;
 const rankRows=list=>list.map((r,i)=>`<article class="sc-rank"><span class="sc-num">${fmt(i+1)}</span>
  <div>${source(r,b(r.hook))}<div class="meta">${b(r.brand)} · ${b(r.account)} · ${b(r.date)}</div></div>
  <div>${fmt(r.views)}<div class="meta">${T('views','مشاهدة')}</div></div>${lift(r)}</article>`).join('')||empty(T('No eligible posts.','لا توجد منشورات مؤهلة.'));
 const top=`<div class="row"><h2>${scenarioLabels()[name][1]}</h2>
   ${btn('id="decisionDownload"',icon('save')+T('Download analysis','تنزيل التحليل'))}</div>
   <div class="sc-metrics"><span>${T('In scope','ضمن النطاق')} <strong>${fmt(x.coverage)}</strong></span>
   <span>${T('Last evidence','آخر دليل')} <strong>${b(x.latest||'—')}</strong></span>
   <span>${T('Through','حتى')} <strong>${b(response.as_of==='unknown'?'—':response.as_of)}</strong></span>
   ${x.scored==null?'':`<span>${T('Scored','بخط أساس')} <strong>${fmt(x.scored)} / ${fmt(x.coverage)}</strong></span>`}
   ${x.legacy?badge(T('Legacy dates · ages unknown','بيانات قديمة · العمر مجهول')):''}
   ${x.stale?badge(T('Over 7 days old','أقدم من أسبوع')):''}
   ${x.insufficient?badge(T('Limited evidence','أدلة محدودة')):''}
   </div>`;
 let content = '';
 if(!x.coverage)content=empty(T('No matching records through this date. Change the brand or import observations.',
   'لا توجد سجلات مطابقة حتى هذا التاريخ. غيّر العلامة أو استورد سجلات.')+goBtn('data',nav().data));
 if(x.caution)content+=hint(b(x.caution));
 if(name==='diagnose')content+=x.posts.map(r=>`
   <article class="sc-post" data-ref="${esc(r.id)}">
    <div>${entry(r)}<h3>${b(r.hook)}</h3>
     <div class="sc-metrics"><span>${T('Views','المشاهدات')} <strong>${fmt(r.views)}</strong></span>
       <span>${T('Median','الوسيط')} <strong>${fmt(r.baseline)}</strong></span>${lift(r)}</div>
     ${hint(T('Age in full days','العمر بالأيام المكتملة')+' '+fmt(r.age_day)+' · '+T('Prior days','الأيام السابقة')+' '+fmt(r.prior_days))}
    </div>
    <div><small>${T('One controlled test','تجربة واحدة مضبوطة')}</small><p>${b(r.experiment)}</p>${hint(b(r.uncertainty))}</div>
   </article>`).join('');
 if(name==='competitors' && x.coverage)content+=`<div class="sc-compare">
    <div class="sc-raw"><h3>${T('By total views','حسب مجموع المشاهدات')}</h3>${rankRows(x.raw)}</div>
    <div class="sc-relative"><h3>${T('Compared with history','مقارنة بالسجل السابق')}</h3>${rankRows(x.relative)}</div></div>
    <h3>${T('Recurring formats and counterexamples','القوالب المتكررة والأمثلة المخالفة')}</h3>
    ${x.patterns.map(p=>`<article class="sc-pattern"><strong>${b(p.format)} · ${fmt(p.count)} ${T('above baseline','فوق خط الأساس')}</strong>
    ${p.counterexample?`<span>${T('Below baseline','تحت خط الأساس')} ${source(p.counterexample)} ${lift(p.counterexample)}</span>`:hint(T('No matching low performer.','لا يوجد مثال مماثل بأداء منخفض.'))}</article>`).join('')||hint(T('No repeated format above baseline.','لم يتكرر أي قالب فوق خط الأساس.'))}`;
 if(name==='ideas')content+=x.concepts.map((i,n)=>`<article class="sc-idea">
    <div><small>${i.shoot_on?b(i.shoot_on):fmt(n+1)}</small>
    <h3>${b(i.title)}</h3>${i.hypothesis?badge(T('Hypothesis','فرضية')):entry(i.evidence)}
    ${hint(b(i.basis))}</div>
    <div><p class="sc-opener">${b(i.opening)}</p>
    <details><summary>${T('Shot plan','خطة اللقطات')} · ${fmt(i.shots.length)}</summary>
    ${i.shots.map(s=>`<div class="sc-beat"><time dir="ltr">${b(s.time)}</time><div>${b(s.line)}${hint(b(s.shot))}</div></div>`).join('')}
    </details></div></article>`).join('');
 if(name==='meta_ads' && x.coverage)content+=`
    <h3>${T('Observed windows','فترات الرصد')}</h3>
    ${x.ads.map(r=>`<article class="sc-ad"><div>${source(r,b(r.brand)+' · '+b(r.raw_id))}<p>${b(r.hook)}</p></div>
       <div><strong>${b(r.start)} — ${b(r.end)}</strong>
       <span class="meta">${r.known_start?T('Known start','بداية معروفة'):T('First sighting','أول رصد')}</span></div>
       <strong>${fmt(r.days)} ${T('days','يوم')}</strong></article>`).join('')}
    <h3>${T('Scripts to test','نصوص للاختبار')}</h3>
    <div class="sc-scripts">${x.scripts.map(s=>`<article>
       <small>${b(s.title)}</small><p class="sc-opener">${b(s.line)}</p>${hint(b(s.shot))}
       ${source(x.ads.find(a=>a.id===s.source_id))}<div class="meta">${b(s.basis)}</div>
       </article>`).join('')}</div>`;
 const citations=response.evidence.length?`<details class="sc-evidence"><summary>${T('Cited observations','الأدلة المستشهد بها')} · ${fmt(response.evidence.length)}</summary>
   <ol>${response.evidence.map(id=>`<li>${source({id})}</li>`).join('')}</ol></details>`:'';
 return `<section class="scenario" data-decision="${name}">${top}${content}${citations}</section>`;
}

document.addEventListener('submit',e=>{
 if(e.target.id!=='decision')return;
 e.preventDefault();e.stopImmediatePropagation();
 run(async()=>{
  const inputs=Object.fromEntries(new FormData(e.target));
  const name=inputs.decision;delete inputs.decision;
  inputs.product=inputs.product.trim();
  decision={...inputs,name,stamp:decision.stamp};
  const args={language:T('en','ar')};
  for(const [k,v] of Object.entries(inputs))if(v)args[k]=v;
  const panel=$('#decisionOutput');
  panel.textContent=T('Checking the evidence…','جارٍ التحقق من الأدلة…');
  try{
   const response=await call(name,args);
   packet={name,arguments:args,response,language:args.language,revision:state.revision,collection:state.collection,demo:state.demo};
   panel.innerHTML=scenarioReport(packet);
   panel.focus({preventScroll:true});panel.scrollIntoView({block:'nearest'});
  }catch(err){panel.textContent='';throw err}
 });
},true);
document.addEventListener('input',e=>{
 if(e.target.closest('#decision')){packet=null;$('#decisionOutput').textContent=''}
});
document.addEventListener('click',e=>{
 const target=e.target.closest('#decisionDownload,[data-citation]');
 if(!target)return;
 e.stopImmediatePropagation();
 run(async()=>{
  if(target.id==='decisionDownload')return download(packet,packet.name+'-'+packet.response.as_of);
  const id=target.dataset.citation;
  if(rowsById.has(id))return details(id);
  const r=(await call('get_evidence',{id})).items[0];
  if(!r)throw Error(T('This source is no longer available.','لم يعد هذا المصدر متاحًا.'));
  modal(b(r.hook),`<p>${b(r.brand)} · ${b(r.account)} · ${b(r.raw_id||id)}</p>
   <p>${b(r.observed_at||r.date)} · ${fmt(r.views)} ${T('views','مشاهدة')}</p><code dir="ltr">${esc(r.url||r.source)}</code>`);
 });
},true);
