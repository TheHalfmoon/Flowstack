'use strict';
const $ = s=>document.querySelector(s), main=$('#main'), dialog=$('#dialog');
let ar=false, state, rowsById, page='home', filters={}, offset=0, draft, pending=false, form={}, comparison;
try { ar=localStorage.getItem('flowstack-ui')==='ar' } catch {}
const T=(en,arabic)=>ar?arabic:en;
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const b=v=>'<bdi>'+esc(v)+'</bdi>', fmt=n=>n==null?'—':Number(n).toLocaleString(ar?'ar':'en',{maximumFractionDigits:2});
const unique=(arr,key)=>[...new Set(arr.map(r=>r[key]))].filter(Boolean).sort();
const icons={
 home:'M3 4h7v7H3zM14 4h7v4h-7zM3 15h7v5H3zM14 12h7v8h-7z',
 library:'M3 4h7v16H3zM14 4l4-1 4 16-4 1zM4 8h5',
 trends:'M2 18l7-8 4 4 8-10M14 4h7v7',
 audience:'M10 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8M2 21a8 6 0 0 1 16 0M17 4q6 4 0 8M19 15q3 2 3 5',
 brands:'M3 20V4h11v16M14 9h7v11M1 20h22M7 8h3M7 12h3M7 16h3',
 studio:'M9 3Q9 11 1 12Q9 13 9 21Q10 13 17 12Q10 11 9 3ZM19 2v6M16 5h6M18 16v6M15 19h6',
 settings:'M4 6h7m4 0h5M4 18h4m4 0h8M13 4a2 2 0 1 0 .1 0M10 16a2 2 0 1 0 .1 0',
 data:'M3 6a9 3 0 1 0 18 0 9 3 0 1 0-18 0M3 6v12a9 3 0 0 0 18 0V6M3 12a9 3 0 0 0 18 0',
 close:'M5 5l14 14M5 19L19 5', next:'M4 12h16m-6-6 6 6-6 6',
 save:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
 search:'M10 3a7 7 0 1 0 0 14 7 7 0 1 0 0-14M15 15l6 6',
 globe:'M12 2a10 10 0 1 0 0 20 10 10 0 1 0 0-20M2 12h20M12 2q-9 10 0 20 9-10 0-20',
 pin:'M6 4h12v17l-6-4-6 4z', play:'M6 4l13 8-13 8z'
};
const icon=k=>`<svg aria-hidden="true" class="icon ${k}" viewBox="0 0 24 24"><path d="${icons[k]}"/></svg>`;
const btn=(attrs,text,cls='')=>`<button type="button" class="${cls}" ${attrs}>${text}</button>`;
const goBtn=(k,text,cls='')=>btn('data-page="'+k+'"',text,cls);
const detailBtn=(id,body,cls='plain')=>btn('data-id="'+esc(id)+'"',body,cls);
const empty=(text=T('No observations match.','لا توجد نتائج مطابقة.'))=>'<div class="empty">'+text+'</div>';
const wrap=(title,body,action='')=>`<section><div class="row"><h2>${title}</h2>${action}</div>${body}</section>`;
const options=(xs,v='',label='')=>(label?`<option value="">${label}</option>`:'')+xs.map(x=>{
 const [key,title]=Array.isArray(x)?x:[x,x];
 return `<option value="${esc(key)}" ${key===v?'selected':''}>${esc(title)}</option>`
}).join('');
const select=(key,label,xs,value,all='')=>`<label>${label}<select name="${key}">${options(xs,value,all)}</select></label>`;
const submit=label=>`<button type="submit" class="primary">${label}</button>`;
const searchBtn=()=>goBtn('library',T('Explore all','عرض الكل')+icon('next'),'link');
const hint=s=>'<p class="muted">'+s+'</p>';
const nav=()=>({home:T('Briefing','الموجز'),library:T('Library','المكتبة'),trends:T('Trends','الاتجاهات'),audience:T('Audience','الجمهور'),brands:T('Brands','العلامات'),studio:T('Creative studio','استوديو الإبداع'),settings:T('Memory','الذاكرة'),data:T('Data & backup','البيانات والنسخ')});
const mark='<svg viewBox="0 0 36 36" width="32" height="32" aria-hidden="true"><path fill="#272267" d="M2 32V20L19 10v12z"/><path fill="#6152ed" d="M2 17V7L13 1h21L17 11H7z"/><path fill="#8d82ff" d="M20 13h14L17 23H3z"/></svg>';
const warn=()=>state.demo?`<span class="demo">${T('Demo · fictional data','تجربة · بيانات خيالية')}</span>`:'';
function chrome(){
 document.documentElement.dir=ar?'rtl':'ltr';
 document.documentElement.lang=ar?'ar':'en';
 document.querySelector('.skip').textContent=T('Skip to content','انتقل إلى المحتوى');
 const names=nav();
 document.title=names[page]+' · Flowstack';
 $('#side').innerHTML=`<div class="brand" dir="ltr">${mark}Flowstack</div><nav>${Object.keys(names).map((k,i)=>(i===0||i===5||i===6?`<small>${i===0?T('Research','البحث'):i===5?T('Create','الإنتاج'):T('Workspace','مساحة العمل')}</small>`:'')+btn('data-page="'+k+'"'+(page===k?' aria-current="page"':''),icon(k)+names[k],'nav')).join('')}</nav>
 <footer><div class="online">${T('Local workspace','مساحة عمل محلية')}</div>${fmt(state.rows.length)} ${T('observations','سجلًا')}<div>${btn('data-help="home"',T('Help & privacy','المساعدة والخصوصية'),'plain')}</div></footer>`;
 $('#top').innerHTML=`<div class="brand compact" dir="ltr">${mark}Flowstack</div>${btn('data-help="home"',T('Help','مساعدة'),'compact plain')}<div class="crumb">${icon(page)}${names[page]}</div>
 <div class="actions">${warn()}${btn('id="lang" lang="'+T('ar','en')+'"',icon('globe')+T('العربية','English'),'plain')}</div>`;
}
function render(){
 chrome();
 const titles={home:T('Your briefing','موجزك'),library:T('Evidence library','مكتبة الأدلة'),trends:T('Topic trends','اتجاهات المواضيع'),audience:T('Audience signals','إشارات الجمهور'),brands:T('Brand watch','متابعة العلامات'),studio:T('Creative studio','استوديو الإبداع'),settings:T('Workspace memory','ذاكرة مساحة العمل'),data:T('Data & backup','البيانات والنسخ الاحتياطي')};
 main.innerHTML=`<div class="heading"><div><div class="eyebrow">${T('Snapshot','لقطة بتاريخ')} · ${b(state.as_of)}</div><h1>${titles[page]}</h1></div>${page==='studio'?goBtn('data',icon('data')+T('Data','البيانات')):goBtn('studio',icon('studio')+T('New sprint','خطة جديدة'),'primary')}</div>`+
 (state.total>state.rows.length?hint(T('Showing the first 5,000. The research tools search all records.','أول ٥٠٠٠ سجل. تبحث الأدوات في جميع السجلات.')):'')+({home,library,trends,audience,brands,studio,settings,data})[page]()+deskPanel(page)+analysisPanel(page);
}
function navigate(k,f={}){
 dialog.close(); page=k; filters=f; offset=0; render(); main.focus({preventScroll:true}); window.scrollTo(0,0);
 $('#side nav [aria-current]').scrollIntoView({block:'nearest',inline:'nearest'});
}
function lift(r){
 return r.lift==null?'<span class="muted">'+T('Unscored','بلا تقييم')+'</span>':`<span dir="ltr" class="lift ${r.lift<1?'down':''}">${fmt(r.lift)}×</span>`
}
function listing(rows){
 return rows.map(r=>detailBtn(r.id,`<span class="avatar">${b(r.brand.slice(0,1))}</span><span class="grow"><strong>${b(r.hook)}</strong><span class="meta">${b(r.brand)} · ${b(r.platform)} · ${b(r.format)} · ${r.date}</span></span><span class="views">${fmt(r.metric==='likes'?r.metric_value:r.views)}<span class="meta">${r.metric==='likes'?T('likes','إعجاب'):T('views','مشاهدة')}</span></span>${lift(r)}${icon('next')}`,'item')).join('')||empty()
}
function chart(r){
 const series=[...r.peers.map(id=>rowsById.get(id)).filter(Boolean).sort((x,y)=>x.date.localeCompare(y.date)),r];
 const max=Math.max(1,...series.map(r=>r.views)), w=304/series.length;
 return `<svg class="chart" viewBox="0 0 320 130" role="img" aria-label="${T('Earlier views and selected observation','المشاهدات السابقة والسجل المختار')}">
 <path d="M0 15h320M0 65h320M0 115h320" stroke="currentColor" opacity=".14" stroke-dasharray="4 3"/>
 ${series.map((x,i)=>{const h=100*x.views/max;return `<rect rx="2" x="${8+i*w}" y="${115-h}" width="${w*.72}" height="${h}" fill="${x===r?'#bbf49f':'#9895fc'}"><title>${x.date} · ${fmt(x.views)}</title></rect>`}).join('')}</svg>`
}
function home(){
 if(!state.rows.length)return welcome();
 const briefs=state.briefing.filter(x=>rowsById.has(x.id)), lead=briefs[0], r=lead&&rowsById.get(lead.id);
 const focus=r?`<section class="focus"><div class="row"><small>${icon('trends')}${T('In focus','تحت المجهر')}</small>${lift(r)}</div>
 <div class="pair"><div><p>${b(r.brand)} · ${b(r.platform)}</p><h2>${b(r.hook)}</h2>
 <p>${ar?fmt(r.peers.length)+' سجل سابق · '+b(r.format):b(lead.reason)}</p>${detailBtn(r.id,T('See evidence','عرض الأدلة')+icon('next'),'white')}</div>
 <div>${chart(r)}<div class="row"><span>${T('Prior views','المشاهدات السابقة')}</span><strong>${fmt(r.views)} ${T('views','مشاهدة')}</strong></div></div></div></section>`:
 empty(T('No briefing yet. A lift score needs at least three matching earlier dates and a positive baseline.','لا يوجد موجز بعد. يتطلب قياس الأداء ثلاثة تواريخ سابقة مطابقة على الأقل وخط أساس موجبًا.'));
 const sorted=state.rows.filter(x=>x.lift!=null).sort((x,y)=>y.lift-x.lift);
 return focus+`<div class="row" style="margin:12px 0 18px"><small>${T('Weekly snapshot · local data','لقطة أسبوعية · بيانات محلية')}</small><a id="weekly" style="color:#4936bb;font-weight:600" href="/weekly-${ar?'ar':'en'}?rev=${state.revision}&collection=${state.collection}" download>${T('Download briefing','تنزيل الموجز')}</a></div><div class="columns"><div>${wrap(T('Top lifts','أعلى أداء'),listing(sorted.slice(0,6)),searchBtn())}</div>
 <div>${wrap(T('Topic activity','نشاط المواضيع'),trendBars(3),goBtn('trends',icon('next'),'plain'))}
 ${wrap(T('Next tests','تجارب مقترحة'),(lead?hint(ar&&lead.action==='Change only the opening. Hold the audience and format fixed.'?'غيّر الافتتاحية فقط وثبّت الجمهور والقالب.':b(lead.action)):'')+(briefs.slice(0,3).map(x=>detailBtn(x.id,'<strong>'+b(x.brand)+' · '+b(rowsById.get(x.id).format)+'</strong>'+b(x.hook)+(x.action===lead.action?'':hint(b(x.action))),'note')).join('')||empty()))}</div></div>`
}
function library(){
 const choose=(k,label,items=unique(state.rows,k))=>select(k,label,items,filters[k],T('All','الكل'));
 return `<section><form id="filter" class="fields">
 <label class="wide">${T('Search hooks, topics, accounts or IDs','ابحث في الافتتاحيات والمواضيع والحسابات والمعرّفات')}<input name="q" type="search" value="${esc(filters.q)}"></label>
 ${choose('kind',T('Type','النوع'))}${choose('brand',T('Brand','العلامة'))}${choose('platform',T('Platform','المنصة'))}
 ${choose('format',T('Format','القالب'))}${choose('visual',T('Visual setup','التصوير'))}${choose('topic',T('Topic','الموضوع'))}
 ${field('since','Published from','بداية النشر','date',10,false,filters.since)}${field('through','Published through','نهاية النشر','date',10,false,filters.through)}
 <label>${T('Min. ad days','أقل مدة للإعلان')}<input type="number" name="days" min="0" value="${esc(filters.days)}"></label>
 ${select('sort',T('Sort by','ترتيب حسب'),[['auto',T('Automatic','تلقائي')],['days',T('Observed ad days','أيام رصد الإعلان')],['lift',T('Lift','الأداء')],['views',T('Views','المشاهدات')],['date',T('Newest','الأحدث')]],filters.sort)}
 ${submit(icon('search')+T('Search','بحث'))}${goBtn('library',T('Clear','مسح'))}</form></section><section id="results">${results()}</section>`
}
function results(){
 const fold=v=>v.toLowerCase().normalize('NFKD').replace(/[\p{Mn}ـ]/gu,'').replace(/ى/g,'ي').trim();
 const q=fold(filters.q||''), key=!filters.sort||filters.sort==='auto'?(filters.kind==='ad'||filters.days?'days':'lift'):filters.sort;
 const rows=state.rows.filter(r=>['kind','brand','platform','format','visual','topic'].every(k=>!filters[k]||r[k]===filters[k])&&(!filters.since||r.date>=filters.since)&&(!filters.through||r.date<=filters.through)&&(!filters.days||r.kind==='ad'&&r.days>=Number(filters.days))&&(!q||[r.id,r.account,r.hook,r.topic,r.family].some(v=>fold(v).includes(q))));
 rows.sort((x,y)=>key==='date'?y.date.localeCompare(x.date):key==='days'?((y.kind==='ad'?y.days:0)-(x.kind==='ad'?x.days:0)||y.views-x.views||(x.id<y.id?-1:x.id>y.id?1:0)):(y[key]??-1)-(x[key]??-1));
 const pager=`<div class="actions">${offset?btn('data-move="-20"',T('Previous','السابق')):''}${offset+20<rows.length?btn('data-move="20"',T('Next','التالي')):''}</div>`;
 return `<div class="row"><h2>${fmt(rows.length)} ${T('results','نتيجة')}</h2>${pager}</div>${state.total?listing(rows.slice(offset,offset+20)):empty(T('No observations imported yet.','لم تُستورد مشاهدات بعد.')+goBtn('data',T('Import','استيراد')))}${pager}`
}

function trendBars(limit){
 return hint(T('Last 7 days in violet · previous 7 in gray','آخر ٧ أيام بالبنفسجي · السابقة بالرمادي'))+state.trends.slice(0,limit).map(x=>{
 const max=Math.max(x.prior,x.current,1);
 return `<div class="trend"><div class="row">${btn('data-topic="'+esc(x.topic)+'"',b(x.topic),'link')}<strong dir="ltr">${fmt(x.current)} / ${fmt(x.prior)}</strong></div>
 <div class="bar" style="width:${x.current/max*100}%"></div><div class="bar alt" style="width:${x.prior/max*100}%"></div>
 ${limit?'':hint(T('Accounts','حسابات')+' '+fmt(x.breadth)+' · '+T('Saturation','التشبع')+' '+(x.saturation==null?'—':fmt(x.saturation*100)+'%')+' · '+T('Score','المؤشر')+' '+fmt(x.score))}</div>`
 }).join('')+(state.trends.length?'':empty())
}
function trends(){return wrap(T('Observations by topic','السجلات حسب الموضوع'),trendBars()+hint(T('Bars scale per topic. Saturation is the share of active accounts. Select a topic for its full history.','المقياس خاص بكل موضوع. التشبع هو نسبة الحسابات النشطة. اختر موضوعًا لعرض السجل بالكامل.')))}
const token=s=>({purchase:T('Purchase intent','نية الشراء'),question:T('Question','سؤال'),objection:T('Objection','اعتراض'),other:T('Other','أخرى'),review:T('Review','مراجعة'),comment:T('Comment','تعليق'),direct:T('Direct','مباشر'),number:T('Number','رقم')})[s]||s;
function signal(x,r){
 return detailBtn(r.id,`<span class="meta">${b(r.brand)} · ${token(x.source)} · ${token(x.label)}</span>${b(x.text)}`,'note')
}
function audience(){
 const signals=state.rows.flatMap(r=>r.signals.filter(x=>!filters.label||x.label===filters.label).map(x=>[x,r]));
 return '<div class="columns"><div>'+wrap(T('Comments & reviews','التعليقات والمراجعات'),
 '<div class="actions">'+['','purchase','question','objection','other'].map(s=>btn('data-label="'+s+'"',s?token(s):T('All','الكل'),s===(filters.label||'')?'primary':'')).join('')+'</div>'+
 hint(T('Keyword estimates. Check the original wording.','تقديرات بالكلمات المفتاحية. راجع النص الأصلي.'))+
 (signals.slice(offset,offset+20).map(([x,r])=>signal(x,r)).join('')||empty())+
 (offset?btn('data-move="-20"',T('Previous','السابق')):'')+(offset+20<signals.length?btn('data-move="20"',T('Next','التالي')):''))+'</div><div>'+
 wrap(T('Creator signals','إشارات صناع المحتوى'),hint(T('Intent signals / distinct comments per post · Sales are unknown.','إشارات النية / التعليقات المختلفة لكل منشور · المبيعات غير معروفة.'))+ (state.creators.map(x=>btn('data-account="'+esc(x.account)+'" data-platform="'+esc(x.platform)+'"',b(x.account)+' · '+b(x.platform)+'<strong>'+fmt(x.purchase)+' / '+fmt(x.comments)+' · '+fmt(x.raw_comments)+' '+T('raw','قبل الدمج')+' · '+(x.score==null?T('Unscored','بلا تقييم'):fmt(x.score))+'</strong>','note')).join('')||empty()))+'</div></div>'
}
function brands(){
 const watch=state.settings.watch;
 const names=[...new Set([...watch,...unique(state.rows,'brand')])];
 return wrap(T('Watchlist','قائمة المتابعة'),hint(T('Following a brand limits the briefing to watched brands. Select up to five brands to compare.','عند متابعة علامة يقتصر الموجز على العلامات المتابعة. اختر حتى خمس علامات للمقارنة.'))+
 '<form id="compare">'+names.map(n=>`<div class="row line"><label class="check"><input type="checkbox" name="brands" value="${esc(n)}" ${comparison?.args.includes(n)?'checked':''}>${b(n)}</label><div class="actions">
 ${btn('data-brand="'+esc(n)+'"',T('View','عرض'),'link')}${btn('data-watch="'+esc(n)+'"',icon('pin')+(watch.includes(n)?T('Unfollow','إلغاء المتابعة'):T('Follow','متابعة')),watch.includes(n)?'selected':'')}</div></div>`).join('')+(names.length?submit(T('Compare','مقارنة')):empty())+'</form>')+
 (comparison?wrap(T('Comparison','المقارنة'),comparison.items.map(x=>`<div class="row line"><strong>${b(x.brand)}</strong>${fmt(x.posts)} ${T('records','سجل')} · ${fmt(x.accounts)} ${T('accounts','حساب')} · ${fmt(x.ads)} ${T('ads','إعلان')}</div><details class="source-list"><summary>${T('Sources','المصادر')} · ${fmt(x.sources.length)}</summary>${x.sources.map(z=>detailBtn(z.id,[z.account,z.platform,z.date,z.id].map(b).join(' · '),'plain')).join('')}</details>`).join('')||empty()):'')
}
function settings(){
 const s=state.settings, save=submit(T('Save','حفظ'));
 return wrap(T('Target audience','الجمهور المستهدف'),hint(T('Matching words help prioritize your briefing.','تساعد الكلمات المتطابقة في ترتيب الموجز.'))+
 `<form id="memory"><textarea name="value" required maxlength="2000" aria-label="${T('Target audience','الجمهور المستهدف')}">${esc(s.memory.audience)}</textarea>${save}</form>`)+
 wrap(T('Format decisions','قرارات القوالب'),hint(T('Recorded formats move down the briefing.','تظهر القوالب المسجلة لاحقًا في الموجز.'))+
 `<form id="outcome" class="fields">${select('format',T('Format','القالب'),unique(state.rows,'format'))}<label>${T('Outcome','النتيجة')}<input required name="status" maxlength="2000"></label>${save}</form>`+
 Object.entries(s.outcomes).map(([k,v])=>'<p>'+b(k)+' · '+b(v)+'</p>').join(''))+
 wrap(T('Private notes','ملاحظات محلية'),`<form id="feedback"><textarea name="message" required maxlength="2000" aria-label="${T('Note','ملاحظة')}"></textarea>${save}</form>`+s.feedback.map(x=>'<p>'+b(x)+'</p>').join(''))
}
function studio(){
 return scenarioStudio()+wrap(T('Plan a creative test','تخطيط تجربة إبداعية'),`<form id="sprint" class="fields">
 <label>${T('Product','المنتج')}<input name="product" required maxlength="60" value="${esc(form.product)}"></label>
 ${select('brand',T('Brand','العلامة'),unique(state.rows,'brand'),form.brand,T('All brands','كل العلامات'))}
 ${select('language',T('Script language','لغة النص'),[['en','English'],['ar','العربية']],form.language||T('en','ar'))}
 <label>${T('Total budget','الميزانية الإجمالية')}<input type="number" required name="budget" min="0" max="10000000" step="any" value="${esc(form.budget??0)}"></label>
 ${submit(icon('studio')+T('Build sprint','أنشئ الخطة'))}</form>`+
 hint(T('Drafts use local templates. Check claims and rights before use. Download to keep a draft.','تستخدم المسودات قوالب محلية. تحقق من الادعاءات والحقوق قبل الاستخدام. نزّل المسودة لحفظها.')))+
 (draft?output(draft.response.items[0]):'')
}
function output(x){
 return wrap(b(x.product),warn()+'<p>'+b(x.status)+'</p>'+hint(b(x.test))+'<strong>'+b(x.allocation)+'</strong><ol>'+x.schedule.map(s=>'<li>'+b(s)+'</li>').join('')+'</ol>',btn('id="exportDraft"',icon('save')+T('Download evidence pack','تنزيل الخطة والأدلة'),'primary'))+
 x.briefs.map(z=>wrap(b(z.angle),'<p>'+b(z.basis)+'</p>'+
 (z.source_id?detailBtn(z.source_id,T('Evidence','الدليل')+' · '+b(z.source_id),'link'):'<span class="demo">'+T('Insufficient evidence','أدلة غير كافية')+'</span>')+
 '<h3>'+T('Hooks','الافتتاحيات')+'</h3>'+z.hooks.map(h=>'<article><strong>'+b(h.spoken)+'</strong>'+hint(T('Overlay','على الشاشة')+' · '+b(h.overlay)) +b(h.visual)+'</article>').join('')+
 '<h3>'+T('Shot list','قائمة اللقطات')+'</h3>'+z.script.map(s=>'<article><strong>'+b(s.time)+' · '+b(s.line)+'</strong>'+hint(b(s.shot))+'</article>').join(''))).join('')
}
function data(){
 return wrap(T('Local snapshot','لقطة محلية'),hint(b(state.collection)+' · '+fmt(state.rows.length)+' '+T('records','سجل'))+
 btn('id="backup"',icon('save')+T('Download backup','تنزيل نسخة احتياطية'),'primary'))+
 wrap(T('Import or restore','استيراد أو استعادة'),hint(T('Add Flowstack 2 JSON or CSV observations, or restore a backup. Up to 32 MiB. Legacy JSON replaces the workspace. Back up first.','أضف مشاهدات JSON أو CSV أو استعد نسخة احتياطية حتى ٣٢ ميبيبايت. الملفات القديمة تستبدل البيانات. احتفظ بنسخة أولًا.'))+
 `<form id="import"><label>${T('Choose JSON or CSV','اختر ملف JSON أو CSV')}<input id="file" type="file" accept=".json,.csv,application/json,text/csv" required></label>
 <label class="check"><input id="rights" type="checkbox" required>${T('I have the right to use all records and comments in this file.','أملك حق استخدام جميع السجلات والتعليقات في هذا الملف.')}</label>
 <button id="replace" type="submit">${T('Review file','مراجعة الملف')}</button></form>`)+
 wrap(T('Reset to demo','استعادة التجربة'),btn('id="demo"',T('Load fictional data','تحميل بيانات خيالية')))
}
function modal(title,body){
 dialog.innerHTML=`<div class="row"><h2 id="dialogTitle">${title}</h2>${btn('id="close" aria-label="'+T('Close','إغلاق')+'"',icon('close'))}</div>${body}<div id="modalError" role="alert"></div>`;
 if(!dialog.open)dialog.showModal();
 dialog.scrollTop=0;
}
async function details(id){
 if(!rowsById.has(id)){
   const item=(await call('get_evidence',{id})).items[0];
   if(!item)throw Error(T('Evidence unavailable','الدليل غير متاح'));
   rowsById.set(id,item);
 }
 const r=rowsById.get(id);

 modal(b(r.hook),`<p>${b(r.brand)} · ${b(r.account)} · ${b(r.platform)} · ${b(r.kind)}</p>
 <p>${b(r.id)} · ${r.date} — ${r.last_seen} · ${fmt(r.days)} ${T('days','يوم')}</p>
 <p>${b(r.topic)} · ${b(r.format)} · ${token(r.family)} · ${b(r.visual)}</p>
 <div class="row"><strong>${fmt(r.views)} ${T('views','مشاهدة')}</strong>${T('Baseline','خط الأساس')} ${fmt(r.baseline)}${lift(r)}</div>
 ${hint(T('Lift compares views to the median of daily medians for the same brand, account, platform and type. It needs 3–12 prior dates and a positive baseline.','يقارن الأداء المشاهدات بوسيط القيم اليومية الوسيطة للعلامة والحساب والمنصة والنوع نفسه. يتطلب ٣ إلى ١٢ تاريخًا سابقًا وخط أساس موجبًا.'))}
 <p>${b(r.platform)} · ${r.observed_at?T('Observed','وقت الرصد')+' '+b(r.observed_at):T('Legacy record · measurement time unknown','سجل سابق · وقت القياس غير معروف')}</p>
 <a class="original" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer" href="${esc(r.url||r.source)}">${r.url?T('Original post','المنشور الأصلي'):T('Source','المصدر')} · ${b(r.platform)} ↗</a>
 <code dir="ltr">${esc(r.url||r.source)}</code>
 ${r.raw_id?hint(b(r.raw_id)+' · '+b(r.observed_at)+' · '+T('Matched age in days','العمر بالأيام')+' '+fmt(r.age_day)):''}
 ${btn('data-mark="'+esc(r.id)+'"',icon('pin')+T('Save evidence','حفظ الدليل'))}
 ${r.signals.length||r.kind==='text'?btn('data-desk="wording" data-ref="'+esc(r.id)+'"',T('Inspect wording and replies','راجع النص والردود')):''}
 ${r.signals.map(x=>signal(x,r)).join('')}
 <h3>${T('Earlier observations','السجلات السابقة')}</h3>${listing(r.peers.map(id=>rowsById.get(id)).filter(Boolean))+r.peers.filter(id=>!rowsById.has(id)).map(id=>detailBtn(id,b(id))).join("")}`)
}
let replacement;
function confirmReplace(doc){
 replacement=doc;
 modal(T('Replace workspace?','استبدال مساحة العمل؟'),hint((doc?fmt(doc.rows.length)+' '+T('incoming records','سجل وارد'):T('Demo collection','بيانات خيالية'))+' · '+T('All current rows, preferences and drafts will be replaced. This cannot be undone here.','سيتم استبدال السجلات والتفضيلات والمسودات الحالية. لا يمكن التراجع هنا.'))+btn('id="cancel"',T('Cancel','إلغاء'))+' '+btn('id="confirm"',T('Replace workspace','استبدال مساحة العمل'),'danger'))
}
function download(doc,name){
 const url=URL.createObjectURL(new Blob([JSON.stringify(doc)],{type:'application/json'}));
 const a=document.createElement('a');a.href=url;a.download='flowstack-'+name+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000)
}
async function request(path,body,signal){
 const res=await fetch('/'+path,body?{signal,method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:state.revision,collection:state.collection,...body})}:{cache:'no-store'});
 const x=await res.json();
 if(!res.ok||x.error)throw Error(x.error||res.status);
 return x
}
const writes=new Set(['watch_limit','archive_month','watch_alerts','save_template','save_brand','bookmark','remove_bookmark','record_test','save_deck','feedback','outcome','watch','memory']);
async function call(name,args){
 const body={name,arguments:args,approve:true};
 const changing=writes.has(name)&&!(name==='memory'&&args.action==='read')&&!(name==='watch'&&args.action==='list');
 if(!changing||!globalThis.crypto?.randomUUID)return request('call',body);
 body.write_id=crypto.randomUUID();
 body.revision=state.revision;body.collection=state.collection;
 try{return await request('call',body)}
 catch(error){
  // Only a missing or truncated reply is retried, using the same approved envelope.
  if(!(error instanceof TypeError||error instanceof SyntaxError))throw error;
  return request('call',body)
 }
}
async function refresh(){
 const next=await request('state');
 if(!Array.isArray(next.rows))throw Error('Invalid collection');
 if(next.collection!==state?.collection){deskErrors=0;draft=null;form={};comparison=null}
 state=next;rowsById=new Map(state.rows.map(r=>[r.id,r]));render()
}
let dismiss;
async function run(fn){
 if(pending)return;
 pending=true;document.body.setAttribute('aria-busy','true');$('#alert').textContent='';$('#toast').textContent='';
 if($('#modalError'))$('#modalError').textContent='';
 try{await fn()}catch(e){
 if(state?.settings?.memory?.['local.diagnostics']==='on')deskErrors++;
 const msg=T('Could not finish. ','تعذر الإكمال. ')+e.message;
 if(!state)main.innerHTML=empty(esc(msg)+btn('id="refresh"',T('Retry','إعادة المحاولة')));
 else if(dialog.open)$('#modalError').textContent=msg;
 else $('#alert').innerHTML=esc(msg)+' '+btn('id="refresh"',T('Refresh','تحديث'))
 }finally{pending=false;document.body.removeAttribute('aria-busy')}
}
async function saved(){
 await refresh();$('#toast').textContent=T('Saved locally','تم الحفظ محليًا');clearTimeout(dismiss);dismiss=setTimeout(()=>$('#toast').textContent='',2300)
}
document.addEventListener('click',e=>{
 const target=e.target.closest('button[type=button]');if(!target)return;
 run(async()=>{
 const d=target.dataset;
 if(d.mark){await call('bookmark',{id:d.mark});dialog.close();return saved()}
 if(d.page)return navigate(d.page);
 if(d.id)return await details(d.id);
 if(d.topic)return navigate('library',{topic:d.topic});
 if(d.account)return navigate('library',{q:d.account,platform:d.platform});
 if(d.brand)return navigate('library',{brand:d.brand});
 if(d.label!==undefined)return navigate('audience',{label:d.label});
 if(d.move){offset+=Number(d.move);render();($('#results')||main).scrollIntoView();return}
 if(d.watch){await call('watch',{action:state.settings.watch.includes(d.watch)?'remove':'add',brand:d.watch});return saved()}
 switch(target.id){
 case 'lang':ar=!ar;try{localStorage.setItem('flowstack-ui',T('en','ar'))}catch{}render();break;
 case 'close':case 'cancel':dialog.close();break;
 case 'refresh':await refresh();break;
 case 'exportDraft':download(draft,'sprint');break;
 case 'backup':download(await request('backup?rev='+state.revision+'&collection='+state.collection),'backup');break;
 case 'demo':confirmReplace(null);break;
 case 'confirm':
 await request(replacement?'ingest':'demo',replacement?{confirm:true,...replacement}:{confirm:true});
 dialog.close();replacement=null;await saved();navigate('home');break;
 }
 })
});
document.addEventListener('submit',e=>{
 e.preventDefault();
 run(async()=>{
 const fd=new FormData(e.target), args=Object.fromEntries(fd), key=e.target.id;
 if(key==='filter'){
 if(args.since&&args.through&&args.through<args.since)throw Error(T('Choose an end date on or after the start.','اختر تاريخ نهاية يوافق البداية أو يليها.'));
 filters=args;offset=0;$('#results').innerHTML=results();return}
 if(key==='import'){
 const file=$('#file').files[0];
 if(file.size>33554432)throw Error(T('File exceeds 32 MiB','الملف أكبر من ٣٢ ميبيبايت'));
 let raw='',bytes=new Uint8Array(await file.arrayBuffer());
 for(let i=0;i<bytes.length;i+=16384)raw+=String.fromCharCode(...bytes.subarray(i,i+16384));
 const payload={bytes:btoa(raw),format:file.name.toLowerCase().endsWith('.csv')?'csv':'json',new_history:state.mode==='legacy'};
 const plan=await request('preview',payload);
 const append=plan.mode==='append'&&!payload.new_history;
 replacement={...payload,receipt:plan.receipt};
 modal(append?T('Add observations','إضافة مشاهدات'):T('Replace workspace?','استبدال مساحة العمل؟'),
  hint([T('Accepted','مقبول'),fmt(plan.accepted),T('Repeated','مكرر'),fmt(plan.duplicates),T('Rejected','مرفوض'),fmt(plan.rejected.length)].join(' · '))+
  (append?'':hint(T('This replaces the entire current workspace. Save your backup first.','سيتم استبدال مساحة العمل بالكامل. احفظ نسخة احتياطية أولًا.')))+
  plan.rejected.slice(0,20).map(x=>hint(fmt(x.row)+' · '+b(x.reason))).join('')+
  btn('id="cancel"',T('Cancel','إلغاء'))+' '+(append&&!plan.accepted?'':btn('id="confirm"',append?T('Import approved rows','استيراد السجلات المقبولة'):T('Replace workspace','استبدال مساحة العمل'),append?'primary':'danger')));
 return
 }
 if(key==='compare'){
 const brands=fd.getAll('brands');
 const response=await call('compare_competitors',{brands});
 comparison={items:response.items,args:brands};render();return
 }
 if(key==='sprint'){
 args.product=args.product.trim();args.budget=Number(args.budget);if(!args.brand)delete args.brand;
 const response=await call('sprint',args), x=response.items?.[0];
 if(!Array.isArray(response.items)||!Array.isArray(response.evidence)||!Array.isArray(x?.schedule)||!Array.isArray(x.briefs)||!x.briefs.every(b=>Array.isArray(b.hooks)&&Array.isArray(b.script)))throw Error(T('Incomplete draft','مسودة غير مكتملة'));
 const ids=new Set(response.evidence);
 for(const id of response.evidence)for(const peer of rowsById.get(id)?.peers||[])ids.add(peer);
 draft={response,collection:state.collection,revision:state.revision,demo:state.demo,rows:state.rows.filter(r=>ids.has(r.id))};
 form=args;render();$('#exportDraft').focus();return
 }
 if(key==='memory')Object.assign(args,{action:'save',key:'audience'});
 await call(key,args);await saved()
 })
});
run(refresh);

