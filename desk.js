function welcome(){
 return '<section class="focus"><p>'+T('Local workspace','مساحة العمل المحلية')+'</p><h2>'+T('Find the evidence behind a strong post.','اكتشف سرّ المنشور الناجح.')+'</h2><p>'+T('Start with your own export or explore a fictional collection. All analysis stays on this device.','ابدأ بملفك أو استكشف مجموعة تجريبية. تبقى التحليلات على هذا الجهاز.')+'</p>'+goBtn('data',T('Import observations','استيراد المشاهدات'),'white')+' '+btn('id="demo"',T('Explore demo','تجربة العرض'))+'</section>'+
 wrap(T('How to start','خطوات البدء'),'<div class="desk-grid">'+[
 [T('01 · Add your data','٠١ · أضف بياناتك'),T('Bring a CSV or JSON file. Review every rejected row before saving.','استورد ملفًا وراجع السجلات المرفوضة قبل الحفظ.')],
 [T('02 · Compare results','٠٢ · قارن النتائج'),T('See the strongest posts against the same account’s previous results.','قارن أفضل المنشورات بالنتائج السابقة للحساب نفسه.')],
 [T('03 · Plan a shoot','٠٣ · خطط للتصوير'),T('Turn examples into a five-day calendar or a controlled creative test.','حوّل الأمثلة إلى جدول لخمسة أيام أو اختبار إبداعي مضبوط.')]
 ].map(([a,z])=>'<article><strong>'+a+'</strong>'+hint(z)+'</article>').join('')+'</div>');
}
const field=(key,en,arabic,type='text',max=128,req=true,value='')=>'<label>'+T(en,arabic)+'<input type="'+type+'" name="'+key+'" maxlength="'+max+'" '+(req?'required':'')+' value="'+esc(value)+'" '+(type==='number'?'min="0"':'')+'></label>';
const formDesk=(op,body,action)=>'<form data-task="'+op+'" class="desk-form">'+body+'<button class="primary" type="submit">'+action+'</button></form>';
function recordList(op){return Object.entries(state.settings.records||{}).filter(([k])=>k.startsWith(op+'/')).map(([k,v])=>v)}
function textFile(body,mime,name){
 const url=URL.createObjectURL(new Blob([body],{type:mime})),a=document.createElement('a');
 a.download=name;a.href=url;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000)
}
function idChoice(){
 return '<label>'+T('Example','المثال')+'<select name="id" required>'+options(state.rows.map(x=>[x.id,x.brand+' · '+x.hook.slice(0,70)]))+'</select></label>'
}
const researchModes=()=>[
 ['reach',T('30-day views','مشاهدات ٣٠ يومًا')],['official',T('Verified by operator','توثيق المشغّل')],
 ['companies',T('Company IDs','معرّفات الشركات')],['categories',T('Categories','الفئات')],
 ['niches',T('Niches','التخصصات')],['formats',T('Format versions','إصدارات القوالب')],
 ['slideshows',T('Photo sequences','تسلسل الصور')],['publishing_hours',T('Publishing hours','ساعات النشر')],
 ['hooks',T('Opening rules','قواعد الافتتاحيات')],['momentum',T('Format momentum','زخم القوالب')],
 ['daily_metrics',T('Daily measurements','القياسات اليومية')]
];
function analysisPanel(k){
 if(k==='library')return wrap(T('Practice with public examples','تدرّب على أمثلة عامة'),hint(T('Fictional travel products · Up to eight examples · Live search is disabled. Your records stay separate.','منتجات سفر خيالية · ثمانية أمثلة كحد أقصى · البحث المباشر معطّل وسجلاتك منفصلة.'))+
  formDesk('public_lookup',select('method',T('Show','عرض'),[['get_whats_working',T('Strong posts','منشورات ناجحة')],['get_working_formats',T('Formats','القوالب')],['get_brand_snapshot',T('Brand','العلامة')],['get_hook_examples',T('Openings','الافتتاحيات')]])+select('exampleBrand',T('Brand for snapshots','العلامة للملخصات'),['Sage','Dune','Birch']),T('Browse examples','تصفح الأمثلة'))+'<div id="examples" aria-live="polite"></div>');
 if(k==='brands')return wrap(T('Watch updates','تحديثات المتابعة'),hint(T('View and acknowledge up to 100 new observations from followed brands.','اعرض حتى ١٠٠ سجل جديد للعلامات المتابعة وعلّمها كمقروءة.'))+btn('data-desk="alerts"',T('Read updates','قراءة التحديثات'))+formDesk('watch_limit',field('limit','Local watch limit · 1–500','حد المتابعة المحلي · ١–٥٠٠','number',3,true,state.settings.watch_limit||500),T('Set limit','تعيين الحد')))+
 wrap(T('Ad history','سجل الإعلانات'),hint(T('Imported observations only. A missed scan cannot confirm an ad stopped.','السجلات المستوردة فقط. تعذّر الرصد لا يثبت توقف الإعلان.'))+
 formDesk('research_ads',select('provider',T('Provider','المصدر'),[['meta','Meta'],['google','Google Ads']])+
 field('q','Campaign or wording','الحملة أو النص','text',500,false)+field('account','Account','الحساب','text',128,false)+field('as_of','As of','حتى تاريخ','date',10,false)+
 field('failed_scans','Failed dates for this account · YYYY-MM-DD, …','تواريخ تعذّر الرصد لهذا الحساب · YYYY-MM-DD','text',58,false),T('Compare ads','قارن الإعلانات'))+'<div id="analysis" aria-live="polite"></div>');
 if(k==='trends')return wrap(T('Research explorer','استكشاف البيانات'),hint(T('30-day totals use the latest measurement per declared source. Momentum compares two seven-day publication windows.','تحسب الإجماليات آخر قياس لكل مصدر معلن خلال ٣٠ يومًا. يقارن الزخم فترتين مدة كل منهما ٧ أيام.'))+
 formDesk('explore',select('mode',T('Analysis','نوع التحليل'),researchModes())+select('zone',T('Time zone for hours','المنطقة الزمنية للساعات'),['UTC','Asia/Riyadh','America/New_York'])+field('brand_id','Company ID','معرّف الشركة','text',128,false)+field('platform','Platform','المنصة','text',128,false)+field('as_of','As of','حتى تاريخ','date',10,false),T('Analyze','تحليل'))+
 '<div id="analysis" aria-live="polite"></div>');
 if(k==='home'&&state.rows.length)return wrap(T('Publication archive','أرشيف المنشورات'),hint(T('Includes all brands in this profile, independent of your watchlist. Earlier editions are preserved.','يشمل جميع العلامات في هذا الملف بغض النظر عن قائمة المتابعة. تُحفظ الإصدارات السابقة.'))+
 formDesk('archive_month',field('month','Month','الشهر','month',7,true,state.as_of.slice(0,7)),T('Save monthly report','حفظ التقرير الشهري'))+btn('data-desk="editions"',T('Earlier editions','الإصدارات السابقة')));
 return ''
}
let lastAnalysis;
function analysisRow(g){
 const refs=g.evidence||g.ids||[g.id],source=refs.filter(Boolean);
 const names={unknown:T('Unknown','غير معروف'),early:T('Early','مبكر'),rising:T('Rising','متصاعد'),falling:T('Falling','متراجع'),steady:T('Steady','مستقر'),crowded:T('Crowded','مزدحم')};
 const fields=[g.company_key,g.term_id,g.version,g.retired?T('Retired','متقاعد'):'',g.media_type,g.account,g.platform,
 g.rule,g.language,g.state?names[g.state]:'',g.current!=null?fmt(g.current)+' / '+fmt(g.prior):'',
 g.count!=null?fmt(g.count)+' '+T('records','سجل'):'',g.views!=null?fmt(g.views)+' '+T('views','مشاهدة'):'',
 g.excluded_copies?fmt(g.excluded_copies)+' '+T('copies excluded','نسخ مستبعدة'):'',g.status_label].filter(Boolean);
 return '<article class="analysis-row"><strong>'+b(g.value||g.hook)+'</strong>'+hint(fields.map(b).join(' · '))+
 (g.summary?'<p>'+b(g.summary)+'</p>'+hint(b(g.notice)):'')+
 (source.length?'<details class="source-list"><summary>'+T('Sources','المصادر')+' · '+fmt(source.length)+'</summary>'+source.slice(0,50).map(id=>detailBtn(id,b(id),'plain')).join('')+(source.length>50?hint(T('First 50 shown. Download for all IDs.','تظهر أول ٥٠ نتيجة. نزّل جميع المعرّفات.')):'')+'</details>':'')+'</article>'
}
async function showAnalysis(op,args){
 const response=await call(op,args),start=args.offset||0;
 lastAnalysis={op,args};
 const next=response.next_offset??(op==='research_ads'&&response.items.length===args.limit?start+args.limit:null);
 $('#analysis').innerHTML=(response.items.map(analysisRow).join('')||empty())+'<div class="help-tools">'+
 (start?btn('data-desk="more-analysis" data-start="'+(start-args.limit)+'"',T('Previous','السابق')):'')+
 (next?btn('data-desk="more-analysis" data-start="'+next+'"',T('Next','التالي')):'')+
 (response.items.length?btn('id="saveAnalysis"',T('Export this page','تصدير هذه الصفحة')):'')+'</div>';
 if($('#saveAnalysis'))$('#saveAnalysis').onclick=e=>{e.stopPropagation();download(response,op+'-'+response.as_of)}
}
function showEdition(e){
 modal(b(e.month)+' · '+T('Revision ','إصدار ')+fmt(e.number),hint(b(e.notice||'')+' · '+(e.closed?T('Closed month','شهر مغلق'):T('Open month','شهر جارٍ')))+
 '<p>'+fmt(e.count)+' '+T('posts','منشورات')+' · '+fmt(e.accounts)+' '+T('accounts','حسابات')+' · '+fmt(e.standouts)+' '+T('standouts','منشورات متفوقة')+'</p>'+
 '<code dir="ltr">'+b(e.citation)+'</code>'+btn('data-desk="edition-save" data-ref="'+esc(e.citation)+'"',T('Download edition','تنزيل الإصدار'))+
 e.records.slice(0,50).map(x=>detailBtn(x.id,b(x.brand)+' · '+b(x.date)+' · '+fmt(x.views),'note')).join(''))
}
function deskPanel(k){
 if(k==='settings')return wrap(T('Local controls','إعدادات محلية'),helpControls()+(state.settings.memory.audience?btn('data-help="forget"',T('Forget audience','نسيان الجمهور')):''))+wrap(T('Decision history','سجلّ القرارات'),[...(state.settings.log||[])].reverse().map(x=>'<article>'+b(x.date)+' · '+b(x.format)+' · '+b(x.status)+'</article>').join('')||hint(T('Save a format decision to begin.','سجّل قرارًا بشأن قالب للبدء.')));
 if(k==='home'&&state.rows.length)return wrap(T('Share a brief','مشاركة الموجز'),hint(T('Markdown includes source links and the comparison IDs. Review before sharing.','يحتوي التقرير على روابط المصادر ومعرّفات المقارنة. راجعه قبل المشاركة.'))+select('reportBrand',T('Share scope','نطاق المشاركة'),state.settings.watch.length?state.settings.watch:unique(state.rows,'brand'),'',T('Current watch scope','نطاق المتابعة الحالي'))+
 hint(T('Includes accounts, dated counts, source links, hooks, views and comparison records. Private notes and settings are excluded.','يشمل الحسابات والأعداد المؤرخة والروابط والافتتاحيات والمشاهدات وسجلات المقارنة. تُستبعد الملاحظات والإعدادات الخاصة.'))+
 '<div class="help-tools">'+btn('data-desk="reviewReport"',T('Preview report','معاينة التقرير'))+btn('data-desk="markdown"',icon('save')+T('Save Markdown','حفظ Markdown'))+btn('data-desk="html"',T('Save HTML','حفظ HTML'))+'</div>');
 if(k==='data')return wrap(T('File format','تنسيق الملف'),hint(T('Use one row per observation with the original ID, UTC timestamp and a source you may use. Use empty publication and views only for ad sightings.','استخدم صفًا لكل مشاهدة مع المعرف الأصلي وتوقيت عالمي ومصدر مرخص. يمكن ترك وقت النشر والمشاهدات فارغين لرصد الإعلانات فقط.'))+btn('data-desk="csv"',icon('save')+T('CSV template','نموذج CSV'))+hint(T('Offline by default. No telemetry or automatic posting.','يعمل محليًا بشكل افتراضي. لا يرسل بيانات استخدام ولا ينشر تلقائيًا.')));
 if(k==='brands'){
  const profiles=recordList('save_brand');
  return wrap(T('Brand profiles','ملفات العلامات'),btn('data-help="setup"',T('Guided setup','إعداد خطوة بخطوة'))+profiles.map((x,i)=>'<article><div class="row"><strong>'+b(x.brand)+' · '+b(x.product)+'</strong>'+btn('data-desk="profile" data-pos="'+i+'"',T('Edit','تحرير'))+'</div>'+hint(b(x.audience)+' · '+b(x.voice))+'</article>').join('')+
   formDesk('save_brand',field('brand','Brand','العلامة')+field('product','Product','المنتج')+field('audience','Audience','الجمهور','text',500)+field('voice','Tone of voice','نبرة الخطاب','text',500,false)+field('handle','Handle','الحساب','text',128,false)+field('website','Website (optional)','الموقع (اختياري)','url',500,false),T('Save profile','حفظ الملف')))
 }
 if(k==='library'){
  return wrap(T('Saved evidence','الأدلة المحفوظة'),recordList('bookmark').map(x=>'<div class="row">'+detailBtn(x.id,b(rowsById.get(x.id)?.hook||x.id))+btn('data-desk="unmark" data-ref="'+esc(x.id)+'"',T('Remove','إزالة'))+'</div>').join('')||hint(T('Open an example to save it here.','افتح مثالًا لحفظه هنا.')))+
  wrap(T('Across the full history','البحث في السجل الكامل'),formDesk('market',field('q','Keyword, link or account','كلمة أو رابط أو حساب','text',500,false)+field('offer','Exact offer','العرض المطابق','text',2048,false)+select('metric',T('Metric','المقياس'),[['views',T('Views','المشاهدات')],['likes',T('Carousel likes','إعجابات الشرائح')]])+'<label>'+T('Minimum multiple','الحد الأدنى للمضاعف')+'<input name="minimum_lift" type="number" min="0" max="100000" step="any" placeholder="2.0"></label>'+select('sort',T('Order','ترتيب'),[['lift',T('Lift','الأداء')],['velocity',T('Views per hour','مشاهدات في الساعة')],['date',T('Latest','الأحدث')],['days',T('Days observed','أيام الرصد')]]),T('Search','بحث'))+'<div id="searchState" role="status"></div><div id="deskResults"></div>')
 }
 if(k==='trends'){
  return wrap(T('Explore patterns','استكشف الأنماط'),formDesk('index',select('group',T('Group by','تجميع حسب'),[['topic',T('Topic','الموضوع')],['offer',T('Offer','العرض')],['product',T('Product','المنتج')],['hour',T('UTC hour','الساعة العالمية')],['month',T('Month','الشهر')],['family',T('Opening','الافتتاحية')],['format',T('Format','النمط')],['platform',T('Platform','المنصة')],['account',T('Account','الحساب')]])+select('min_accounts',T('Account breadth','عدد الحسابات'),[['',T('All · by count','الكل · حسب العدد')],['3',T('3+ · by accounts, then count','٣ فأكثر · حسب الحسابات ثم العدد')]]),T('Compare','قارن'))+
  formDesk('history',field('niche','Exact topic','الموضوع المطابق','text',128,false)+field('format','Exact format','القالب المطابق','text',128,false)+field('through','Ending on','حتى تاريخ','date',10,true,state.as_of)+field('days','Days in each period','أيام كل فترة','number',3,true,'7'),T('Compare periods','قارن الفترتين'))+'<div id="deskResults" role="status"></div>')
 }
 if(k==='studio'&&state.rows.length){
  const tests=recordList('record_test'),decks=recordList('save_deck');
  const templates=recordList('save_template');
  return wrap(T('Opening templates','قوالب الافتتاحية'),
   hint(T('Use one or more slots. For example, Try {{product}} for {{audience}}. The third slot is {{topic}}.','استخدم متغيرًا أو أكثر. مثال، جرّب {{product}} مع {{audience}}. المتغير الثالث هو {{topic}}.'))+
   formDesk('save_template',field('title','Template name','اسم القالب')+'<label>'+T('Opening','الافتتاحية')+'<textarea required name="pattern" dir="auto" maxlength="1000"></textarea></label>',T('Save template','حفظ القالب'))+
   templates.map((x,i)=>'<article class="row"><strong>'+b(x.title)+'</strong>'+b(x.pattern)+btn('data-desk="edit-template" data-pos="'+i+'"',T('Edit','تحرير'))+'</article>').join('')+
   (templates.length?formDesk('fill_template',select('title',T('Template','القالب'),templates.map(x=>x.title))+field('product','Product','المنتج','text',128,false)+field('audience','Audience','الجمهور','text',128,false)+field('topic','Topic','الموضوع','text',128,false),T('Download opening','تنزيل الافتتاحية')):''))+
  wrap(T('Compare two openings','قارن افتتاحيتين'),formDesk('generate_campaign',field('product','Product','المنتج','text',60)+field('brand','Brand · optional','العلامة · اختياري','text',128,false),T('Plan an A/B test','خطط لاختبار نسختين'))+
   (tests.length?formDesk('compare_campaigns',select('campaign',T('Recorded campaign','حملة مسجّلة'),[...new Set(tests.map(t=>t.campaign))]),T('Review results','راجع النتائج')):''))+
  wrap(T('Creative tests','الاختبارات الإبداعية'),formDesk('record_test',idChoice()+field('campaign','Campaign','الحملة')+field('variant','Variant','النسخة')+field('hypothesis','Hypothesis','الفرضية','text',500)+field('metric','Metric','المقياس')+field('successes','Successes','النجاحات','number')+field('trials','Trials','المحاولات','number')+field('date','Date','التاريخ','date',10,true,state.as_of),T('Log result','سجّل النتيجة'))+
   tests.map(t=>'<article>'+detailBtn(t.id,b(t.campaign)+' · '+b(t.variant))+' '+b(t.metric)+' · '+fmt(t.successes)+' / '+fmt(t.trials)+' · '+fmt(100*t.successes/t.trials)+'%'+hint(b(t.hypothesis)+' · '+b(t.date))+'</article>').join(''))+
  wrap(T('Carousel editor','محرّر الشرائح'),formDesk('save_deck',idChoice()+field('title','Deck title','عنوان المجموعة')+select('direction',T('Reading direction','اتجاه القراءة'),[['rtl',T('Right to left','من اليمين إلى اليسار')],['ltr',T('Left to right','من اليسار إلى اليمين')]],T('ltr','rtl'))+'<label>'+T('One slide per line, 2–12 slides','شريحة في كل سطر من ٢ إلى ١٢')+'<textarea required rows="3" maxlength="2000" name="slides"></textarea></label>',T('Save slides','حفظ الشرائح'))+
   decks.map((x,i)=>'<article class="row"><strong>'+b(x.title)+'</strong>'+btn('data-desk="deck" data-pos="'+i+'"',T('Edit','تحرير'))+btn('data-desk="slides" data-pos="'+i+'"',T('Open slideshow','فتح الشرائح'))+btn('data-desk="images" data-pos="'+i+'"',T('Export images','تصدير الصور'))+'</article>').join(''))+
  wrap(T('Postral draft','مسودة Postral'),hint(T('Downloads a pending proposal. Only a local operator can transfer it.','تنزيل مقترح بانتظار الاعتماد. نقله يتطلب موافقة محلية.'))+
  formDesk('create_postral_draft',idChoice()+field('postral_brand','Postral brand ID','معرّف العلامة في Postral','text',100)+select('account',T('Target','الوجهة'),['x','threads'])+'<label>'+T('Draft','المسودة')+'<textarea name="body" maxlength="2000" required></textarea></label>',T('Download proposal','تنزيل المقترح')))
 }
 return ''
}
function coverageDetails(g){
 return '<details class="coverage"><summary>'+b(g.start)+' — '+b(g.end)+' · '+T('Coverage','التغطية')+'</summary>'+
 hint(T('Imported counts only. No day is assumed complete.','أعداد مستوردة فقط. لا نفترض اكتمال أي يوم.'))+
 '<ol>'+g.coverage.map(x=>'<li>'+b(x.date)+' · '+fmt(x.count)+' · '+(x.coverage==='partial'?T('Partial','جزئي'):T('Unknown','غير معروف'))+'</li>').join('')+'</ol></details>'
}
document.addEventListener('change',e=>{
 if(e.target.matches('[data-task=save_deck] select[name=direction]'))e.target.form.elements.slides.dir=e.target.value
});
let deskQuery,retryQuery;
async function deskSearch(query){
 const status=$('#searchState'),results=$('#deskResults');
 const control=new AbortController();
 status.innerHTML=T('Searching the local collection…','جارٍ البحث في المجموعة المحلية…')+btn('id="cancelSearch"',T('Cancel','إلغاء'));
 const cancelled=new Promise(resolve=>{
  $('#cancelSearch').onclick=e=>{e.stopPropagation();resolve(null);control.abort()}
 });
 let x;
 try{
  x=await Promise.race([request('call',{name:'market',arguments:query,approve:false},control.signal),cancelled])
 }catch(err){
  if(!control.signal.aborted){
   retryQuery=query;
   status.innerHTML=T('Source unavailable. Previous results are unchanged.','المصدر غير متاح. لم تتغير النتائج السابقة.')+btn('data-desk="retry"',T('Retry','إعادة المحاولة'))+btn('id="refresh"',T('Refresh','تحديث'));
   return
  }
 }
 if(!x||control.signal.aborted){status.textContent=T('Search canceled.','أُلغي البحث.');return}
 deskQuery=query;status.textContent='';
 for(const r of x.items)rowsById.set(r.id,r);
 const label=query.metric==='likes'?T('Carousel likes','إعجابات الشرائح'):T('Views','المشاهدات');
 const cards=x.items.map(r=>listing([{...r,lift:r.metric_lift}])+hint(label+' · '+fmt(r.metric_value)+' / '+fmt(r.metric_baseline))).join('');
 results.innerHTML=hint(fmt(x.total)+' '+T('matches','نتيجة')+' · '+label)+(cards||empty(T('No matching observations.','لا توجد مشاهدات مطابقة.')+goBtn('library',T('Clear','مسح'))))+(x.next_offset?btn('data-desk="more" data-at="'+x.next_offset+'"',T('Next page','التالي')):'')
}
document.addEventListener('submit',e=>{
 const op=e.target.dataset.task;if(!op)return;
 e.preventDefault();e.stopImmediatePropagation();
 run(async()=>{
  const args=Object.fromEntries([...new FormData(e.target)].filter(([k,v])=>v.trim()));
  for(const k of ['days','trials','successes','min_accounts','minimum_lift'])if(k in args)args[k]=Number(args[k]);
  if(op==='generate_campaign'){
   const result=await call(op,{...args,language:T('en','ar')}),plan=result.items[0];
   modal(T('Change only the opening','غيّر الافتتاحية فقط'),hint(b(plan.method))+
    (plan.review_required?hint(T('Review the sources before use. Evidence is incomplete, older or undated.','راجع المصادر قبل الاستخدام. الأدلة ناقصة أو قديمة أو غير مؤرخة.')):'')+
    plan.variants.map(v=>'<article><strong>'+v.variant+' · '+b(v.opening)+'</strong>'+hint(b(v.opening_visual))+(v.source_id?detailBtn(v.source_id,b(v.source_id),'link'):hint(T('Untested hypothesis','فرضية غير مختبرة')))+'</article>').join('')+
    '<h3>'+T('Shared script','النص المشترك')+'</h3>'+plan.common_script.map(z=>'<p>'+b(z.time)+' · '+b(z.line)+'</p>').join('')+
    hint(T('Compare completed views per start','قارن المشاهدات المكتملة لكل بدء')+' · '+b(plan.variants[0].test_day||T('Choose a date','اختر تاريخًا')))+hint(b(plan.caution))+btn('id="exportTest"',T('Save test plan','حفظ خطة الاختبار')));
   $('#exportTest').onclick=()=>download(result,'campaign');return
  }
  if(op==='compare_campaigns'){
   const r=await call(op,{...args,limit:100});
   modal(b(args.campaign),hint(T('95% Wilson intervals assume independent, non-overlapping binary trials. Check dates and hypotheses before comparing. These are descriptive results.','تفترض فترات ويلسون بنسبة ٩٥٪ محاولات ثنائية مستقلة وغير متداخلة. تحقق من التواريخ والفرضيات قبل المقارنة. النتائج وصفية.'))+
   r.items.map(v=>'<article><strong>'+b(v.variant)+' · '+b(v.metric)+' · '+fmt(v.rate*100)+'%</strong>'+hint(b(v.hypothesis)+' · '+b(v.start)+' – '+b(v.end))+
    '<p>'+fmt(v.successes)+' / '+fmt(v.trials)+' · '+v.wilson95.map(x=>fmt(100*x)+'%').join(' – ')+'</p>'+v.ids.map(id=>detailBtn(id,b(id),'link')).join('')+'</article>').join('')+
   (r.next_offset?hint(T('First 100 groups shown. Use compare_campaigns with offset for more.','تظهر أول ١٠٠ مجموعة. استخدم أداة المقارنة مع الإزاحة للمزيد.')):''));return
  }
  if(op==='public_lookup'){
   const x=(await call(op,{method:args.method,...(args.method==='get_brand_snapshot'?{brand:args.exampleBrand}:{})})).items[0];
   $('#examples').innerHTML=hint(T('Fictional examples','أمثلة خيالية')+' · '+b(x.as_of))+
    x.items.map(r=>'<article><strong>'+b(r.format)+'</strong> · '+b(r.brand||T('All brands','كل العلامات'))+hint(b(r.hook||fmt(r.examples)+' '+T('examples','مثال')))+(r.lift||r.median_lift?hint(fmt(r.lift||r.median_lift)+'×'):'')+'</article>').join('');
   return
  }
  if(op==='watch_limit')args.limit=Number(args.limit);
  if(op==='withdraw'){
   if((args.scope==='workspace')===Boolean(args.account))throw Error(T('Enter an account only for Instagram.','أدخل الحساب لخيار إنستغرام فقط.'));
   const plan=await request('removal',args);
   modal(T('Permanent local removal','حذف محلي دائم'),
    '<strong>'+b(args.account||T('Entire workspace','المساحة بالكامل'))+' · '+fmt(plan.affected)+' '+T('observations','مشاهدة')+'</strong>'+
    hint(T('This also clears all settings, journals, saved drafts, reports and test results for the entire profile. Remote posts, other databases, media, provider caches and external backups remain.','يحذف ذلك أيضًا جميع الإعدادات والسجلات والمسودات والتقارير ونتائج الاختبار للملف بأكمله. تبقى المنشورات الخارجية والقواعد الأخرى والوسائط وذاكرة المزود والنسخ المنفصلة.'))+
    hint(T('A local marker blocks matching restores in this database. This does not securely erase disk sectors or prevent altered copies.','يمنع سجل محلي استعادة النسخ المطابقة داخل هذه القاعدة. لا يمسح قطاعات القرص بأمان ولا يمنع النسخ المعدلة.'))+
    btn('data-help="privacy"',T('Cancel','إلغاء'))+btn('id="applyRemoval"',T('Remove permanently','حذف نهائي'),'danger'));
   $('#applyRemoval').onclick=e=>{
    e.stopPropagation();
    run(async()=>{
     await request('removal',{...args,confirm:true,receipt:plan.receipt});
     replacement=null;lastAnalysis=deskQuery=retryQuery=undefined;filters={};
     dialog.close();await refresh()
    })
   };return
  }
  if(op==='market'){
   if(!args.q&&!args.offer&&args.minimum_lift==null){$('#deskResults').innerHTML=empty(T('Enter a search term.','أدخل كلمة للبحث.'));return}
   if(args.q)args.q=args.q.trim();return deskSearch({...args,limit:12})
  }
  if(['explore','research_ads'].includes(op)){
   if(op==='research_ads'){
    args.language=T('en','ar');
    if(args.failed_scans)args.failed_scans=args.failed_scans.split(',').map(x=>x.trim());
   }
   return showAnalysis(op,{...args,limit:12})
  }
  if(op==='archive_month'){
   const response=await call(op,{...args,language:T('en','ar')});
   await refresh();return showEdition(response.items[0])
  }
  const x=await call(op,args);
  if(op==='fill_template')return textFile(x.items[0].text,'text/plain;charset=utf-8','Flowstack-opening.txt');
  if(op==='create_postral_draft')return download(x.items[0],'postral-pending');
  if(op==='index'||op==='history'){
   $('#deskResults').innerHTML=x.items.map(g=>'<article><div class="row"><strong>'+b(g.value==='unknown'?T('Unknown','غير معروف'):g.value??(g.period==='current'?T('Current','الحالية'):T('Previous','السابقة')))+'</strong>'+fmt(g.count)+' '+T('examples','مثال')+'</div>'+hint(T('Median views','وسيط المشاهدات')+' · '+fmt(g.median_views)+' · '+T('Median lift','وسيط الأداء')+' · '+fmt(g.median_lift))+hint((g.rank?'#'+fmt(g.rank)+' · ':'')+fmt(g.accounts)+' '+T('accounts','حسابات')+' · '+fmt(g.outliers)+' '+T('standouts','منشورات متفوقة')+(g.formats!=null?' · '+fmt(g.formats)+' '+T('formats','قوالب'):''))+(g.coverage?coverageDetails(g):'')+(g.ids.length?detailBtn(g.ids[0],T('See evidence','عرض الدليل')):'')+'</article>').join('')||empty();
   return
  }
  await saved()
 })
},true);
document.addEventListener('click',e=>{
 const target=e.target.closest('[data-desk]');if(!target)return;e.stopImmediatePropagation();
 run(async()=>{
 const d=target.dataset;
 if(d.desk==='more-analysis')return showAnalysis(lastAnalysis.op,{...lastAnalysis.args,offset:Number(d.start)});
 if(d.desk==='editions'){
  const response=await call('report_editions',{language:T('en','ar'),limit:50,offset:Number(d.start||0)});
  return modal(T('Monthly archive','الأرشيف الشهري'),response.items.map(e=>'<article>'+btn('data-desk="edition" data-ref="'+esc(e.citation)+'"',b(e.month)+' · '+T('Revision ','إصدار ')+fmt(e.number))+' '+fmt(e.count)+' '+T('posts','منشورات')+hint(b(e.notice||''))+'</article>').join('')+(response.next_offset?btn('data-desk="editions" data-start="'+response.next_offset+'"',T('Next','التالي')):'')||empty())
 }
 if(d.desk==='edition'||d.desk==='edition-save'){
  const e=(await call('report_editions',{language:T('en','ar'),citation:d.ref})).items[0];
  if(d.desk==='edition-save')return download(e,e.month+'-r'+e.number);
  return showEdition(e)
 }
 if(d.desk==='alerts'){
  const response=await call('watch_alerts',{});
  await refresh();
  return modal(T('New watch matches','نتائج المتابعة الجديدة'),response.items.map(r=>detailBtn(r.id,b(r.brand)+' · '+b(r.hook),'note')).join('')||empty(T('No new matches.','لا توجد نتائج جديدة.')))
 }
 if(['markdown','html','reviewReport'].includes(d.desk)){
  const brand=$('[name=reportBrand]').value,html=d.desk==='html';
  const result=await call('export_report',{language:T('en','ar'),format:html?'html':'markdown',...(brand?{only_brand:brand}:{})});
  const body=result.items[0].body;
  if(d.desk==='reviewReport')return modal(T('Review before sharing','راجع قبل المشاركة'),hint(fmt(result.evidence.length)+' '+T('source records','سجل مصدر'))+'<pre dir="auto">'+esc(body)+'</pre>');
  return textFile(body,html?'text/html':'text/markdown','Flowstack-'+state.as_of+(html?'.html':'.md'))
 }
 if(d.desk==='csv')return textFile('platform,account,id,brand,kind,hook,topic,format,published_at,observed_at,views,source,url\r\n','text/csv','Flowstack.csv');
 if(d.desk==='unmark'){await call('remove_bookmark',{id:d.ref});return saved()}
 if(d.desk==='retry')return deskSearch(retryQuery);
 if(d.desk==='more')return deskSearch({...deskQuery,offset:Number(d.at)});
 if(d.desk==='wording'){
  const args={id:d.ref,language:T('en','ar')},post=(await call('breakdown',args)).items[0];
  const groups=(await call('analyze_comments',args)).items;
  const spans=post.spans.map(s=>'<li>'+b(s.text)+' <small dir="ltr">['+s.start+', '+s.end+')</small></li>').join('');
  const pairs=groups.map(g=>g.quotes.map((q,i)=>'<article class="desk-grid"><div><strong>'+T('Original quote','النص الأصلي')+'</strong><p>'+b(q.text)+'</p><small>'+token(q.source)+' · '+b(q.id)+'</small></div><div><strong>'+T('Suggested reply · unsent','رد مقترح · لم يُرسل')+'</strong><p>'+b(g.suggestions[i].draft)+'</p></div></article>').join('')).join('');
  return modal(T('Wording and replies','النص والردود'),hint(T('Source character ranges. End positions are excluded.','مواضع النص الأصلي. موضع النهاية غير مشمول.'))+'<ol>'+spans+'</ol>'+pairs)
 }
 if(d.desk==='edit-template'){
  const el=$('[data-task="save_template"]'),row=recordList('save_template')[d.pos];
  el.elements.title.value=row.title;el.elements.pattern.value=row.pattern;el.elements.pattern.focus();return
 }
 if(d.desk==='deck'||d.desk==='profile'){
  const op=d.desk==='deck'?'save_deck':'save_brand',el=$('[data-task="'+op+'"]'),row=recordList(op)[d.pos];
  el.reset();for(const [key,value] of Object.entries(row))el.elements.namedItem(key).value=value;
  if(op==='save_deck')el.elements.slides.dir=el.elements.direction.value;
  el.querySelector('input').focus();return
 }
 if(d.desk==='images'){
  modal(T('Carousel images','صور الشرائح'),'<div id="exportPreview"></div>');
  return FlowstackExport.carousel($('#exportPreview'),recordList('save_deck')[d.pos],T('en','ar'))
 }
 if(d.desk==='slides'){
  const row=recordList('save_deck')[d.pos],src=(await call('get_evidence',{id:row.id})).items[0];
  const direction=row.direction||T('ltr','rtl');
  const slides=row.slides.split('\n').filter(s=>s.trim()).map(s=>'<section><h1>'+b(s)+'</h1><small>'+b(src.source)+'</small></section>').join('');
  textFile('<!doctype html><html lang="'+(direction==='rtl'?'ar':'en')+'" dir="'+direction+'"><meta charset="utf-8"><title>'+esc(row.title)+'</title><style>body{margin:0;background:#191535;color:#fff;font:4vmin system-ui}section{box-sizing:border-box;padding:11vw;display:grid;align-content:center;min-height:100vh;overflow-wrap:anywhere;break-after:page}section:nth-child(even){background:#5242d5}small{font-size:2vmin;color:#cff8ac}</style>'+slides+'</html>','text/html','Flowstack-slides.html')
 }
 })
},true);


// This pane is entirely local. It never looks up a domain, handle or agent host.
function helpControls(){
 return '<div class="help-tools">'+
 btn('data-help="setup"',T('Set up a brand','إعداد علامة'))+
 btn('data-help="tour"',T('Try an example','جرّب مثالًا'))+
 btn('data-help="guides"',T('Guides','الأدلة'))+
 btn('data-help="agent"',T('Connect an assistant','ربط مساعد'))+
 btn('data-help="privacy"',T('Privacy & removal','الخصوصية والحذف'))+'</div>'
}
function showHelp(view){
 if(view==='home')return modal(T('Help & privacy','المساعدة والخصوصية'),
  hint(T('This workspace lives in one database on this device. Export a backup from Data & backup before changing it.','مساحة العمل محفوظة في قاعدة بيانات على هذا الجهاز. احفظ نسخة من صفحة البيانات قبل تعديلها.'))+helpControls());
 if(view==='tour')return modal(T('A post in context','منشور في سياقه'),
  hint(T('Fictional example · This walkthrough leaves your collection unchanged.','مثال خيالي · لا يغيّر هذا الشرح مجموعتك.'))+
  '<article id="walkthrough"><h3>'+T('One cup, two lids. Which fits your commute?','كوب واحد وغطاءان. أيهما يناسب تنقلك؟')+'</h3>'+
  '<p>'+T('The account’s previous three daily medians were 800, 1,000 and 1,200 views. Their median is 1,000.','كانت القيم الوسيطة اليومية السابقة للحساب ٨٠٠ و١٠٠٠ و١٢٠٠ مشاهدة. وسيطها ١٠٠٠.')+'</p>'+
  '<p dir="ltr"><strong>3,200 ÷ 1,000 = 3.2×</strong></p>'+
  '<p>'+T('This post clears the 3× threshold. Open the source and check how old the measurements are. A spike alone says nothing about sales.','يتجاوز المنشور عتبة ثلاثة أضعاف. افتح المصدر وتحقق من عمر القياسات. لا تثبت القفزة تحقيق مبيعات.')+'</p>'+
  '<p>'+T('To test the question, keep the footage fixed and compare two openings using completion rate.','لاختبار السؤال، ثبّت المشاهد وقارن افتتاحيتين باستخدام معدل الإكمال.')+'</p></article>'+
  btn('data-help="home"',T('Back to help','العودة للمساعدة')));
 if(view==='guides')return modal(T('Guides','الأدلة'),
  '<details open data-guide="current"><summary>'+T('Compare posts of the same age','مقارنة المنشورات في العمر نفسه')+'</summary>'+
  hint(T('Import observations with both timestamps. In Creative studio choose Last three posts, select the brand and date, then inspect the earlier records. A comparison needs three prior publication dates in the same age group.','أضف وقت النشر ووقت الرصد. في الاستوديو اختر آخر ثلاثة منشورات وحدد العلامة والتاريخ ثم راجع السجلات. يلزم وجود ثلاثة تواريخ نشر سابقة ضمن الفئة العمرية نفسها.'))+'</details>'+
  '<details data-guide="archive"><summary>'+T('Publication-day charts','مخططات يوم النشر')+'</summary><p class="warning">'+T('Archived guide · Only for legacy imports without measurement times.','دليل مؤرشف · للملفات القديمة دون أوقات قياس فقط.')+'</p>'+
  hint(T('Compare publication dates in Trends. Do not treat these results as first-day views.','قارن تواريخ النشر في الاتجاهات. لا تعتبر هذه الأرقام مشاهدات اليوم الأول.'))+'</details>');
 if(view==='agent'){
  modal(T('Connect an assistant','ربط مساعد'),hint(T('Choose the client. Replace the two path placeholders on its host. Connections start read-only. No records or account details are included.','اختر التطبيق واستبدل المسارين على جهازه. الاتصال للقراءة فقط ولا يتضمن أي سجلات أو معلومات حساب.'))+
   '<label>'+T('Client','التطبيق')+'<select id="agent-client"><option>Claude Desktop</option><option>Cursor</option><option>Codex</option></select></label>'+
   '<label>'+T('Local configuration','إعداد محلي')+'<textarea id="agent-config" rows="8" dir="ltr" readonly></textarea></label>'+
   btn('data-help="copy"',T('Copy configuration','نسخ الإعداد'))+'<div role="status" id="agent-status"></div>');
  const show=()=>{
   const args=['-B','/absolute/Flowstack/app.py','--stdio','--db','/absolute/workspace.db'];
   $('#agent-config').value=$('#agent-client').value==='Codex'?'[mcp_servers.flowstack]\ncommand = "python"\nargs = '+JSON.stringify(args):JSON.stringify({mcpServers:{flowstack:{command:'python',args}}},null,2);
   $('#agent-status').textContent=''
  };$('#agent-client').onchange=show;return show()
 }
 if(view==='privacy'){
  const enabled=state.settings.memory['local.diagnostics']==='on';
  return modal(T('Privacy & removal','الخصوصية والحذف'),
   hint(T('There are no diagnostic uploads. Optional counts are kept only in this window and cleared on close.','لا نرسل بيانات تشخيصية. الأعداد الاختيارية تبقى في هذه النافذة وتُمحى عند إغلاقها.'))+
   btn('data-help="diagnostics" aria-pressed="'+enabled+'"',enabled?T('Stop counting errors','إيقاف عدّ الأخطاء'):T('Count local errors','عدّ الأخطاء محليًا'))+
   btn('data-help="preview"',T('Review diagnostic summary','مراجعة ملخص التشخيص'))+
   '<h3>'+T('Remove local records','حذف السجلات المحلية')+'</h3>'+
   hint(T('This clears observations and settings in this workspace. Separate backups, exported files, media and provider caches remain. For device disposal, also remove those files under your operating system’s data policy.','يمسح هذا الإجراء سجلات وإعدادات هذه المساحة. تبقى النسخ المنفصلة والملفات والوسائط والبيانات المؤقتة. احذفها وفق سياسة جهازك عند التخلص منه.'))+
   btn('data-help="clear"',T('Review removal','مراجعة الحذف'),'danger')+
   '<h3>'+T('Block local restoration','منع الاستعادة محليًا')+'</h3>'+
   hint(T('Remove all workspace data or one Instagram account. Both actions clear all profile settings, saved work and journals. Other accounts retain their observations when you choose Instagram.','احذف بيانات المساحة كاملة أو حساب إنستغرام واحدًا. يحذف الخياران جميع إعدادات الملف والأعمال المحفوظة والسجلات. عند اختيار إنستغرام تبقى مشاهدات الحسابات الأخرى.'))+
   formDesk('withdraw',select('scope',T('Remove','حذف'),[['instagram',T('Instagram account','حساب إنستغرام')],['workspace',T('Entire workspace','المساحة بالكامل')]])+
   field('account','Account · leave blank for entire workspace','الحساب · اتركه فارغًا لحذف المساحة كلها','text',128,false),T('Preview impact','معاينة الأثر')))
 }
 if(view==='preview'){
  modal(T('Local preview','معاينة محلية'),'<div id="exportPreview"></div>');
  return FlowstackExport.diagnostics($('#exportPreview'),{language:T('en','ar'),mode:state.mode,errors:state.settings.memory['local.diagnostics']==='on'?deskErrors:null})
 }
 if(view==='setup'){
  let v={};
  try{const raw=JSON.parse(state.settings.memory['local.brandDraft']||'{}');if(raw&&typeof raw==='object')v=raw}catch{}
  profileWizard(v,1,v.brand)
 }
}
function profileWizard(v,step,original){
 const title=T('Brand setup','إعداد العلامة')+' · '+step+' / 3';
 const input=(k,en,arLabel,n=128)=>field(k,en,arLabel,'text',n,false,v[k]||'');
 const summary=['brand','product','audience','website','handle'].map((k,i)=>v[k]?'<p><strong>'+T(['Brand','Product','Audience','Website','Handle'][i],['العلامة','المنتج','الجمهور','الموقع','الحساب'][i])+'</strong> · '+b(v[k])+'</p>':'').join('');
 const body=step===1?input('brand','Brand name','اسم العلامة')+input('website','Domain (optional)','النطاق (اختياري)',500)+input('handle','Handle (optional)','الحساب (اختياري)'):
 step===2?input('product','Product','المنتج')+input('audience','Audience to confirm','الجمهور المقترح',500):summary+hint(T('Local preview only. Nothing has been fetched. Confirm to replace the profile of the same name.','معاينة محلية فقط. لم نتصل بالموقع. التأكيد يستبدل ملف العلامة بالاسم نفسه.'));
 modal(title,'<form id="setup-form">'+body+'<div class="help-tools">'+(step>1?btn('data-help="previous"',T('Back','رجوع')):'')+
  btn('data-help="draft"',T('Save draft','حفظ المسودة'))+
  '<button type="submit" class="primary">'+(step===3?T('Confirm profile','تأكيد الملف'):T('Continue','متابعة'))+'</button></div></form>');
 const el=$('#setup-form');
 const move=async action=>{
  for(const [key,val] of new FormData(el)){if(val.trim())v[key]=val.trim();else delete v[key]}
  if(action==='previous')return profileWizard(v,step-1,original);
  if(!v.brand)throw Error(T('Enter a brand name.','أدخل اسم العلامة.'));
  if(step===1&&v.website){
   let u;try{u=new URL(v.website.includes('://')?v.website:'https://'+v.website)}catch{}
   if(!u||u.protocol!=='https:'||u.username||u.password||u.search||u.hash||u.pathname!=='/'||!u.hostname.includes('.'))throw Error(T('Enter a plain domain.','أدخل نطاقًا فقط.'));
   v.website=u.origin
  }
  if(step===1&&v.handle&&!/^@?[\p{L}\p{N}_.-]+$/u.test(v.handle))throw Error(T('Check the handle.','تحقق من الحساب.'));
  if(action==='draft'){
   await call('memory',{action:'save',key:'local.brandDraft',value:JSON.stringify(v)});dialog.close();return saved()
  }
  if(step===2&&(!v.product||!v.audience))throw Error(T('Confirm the product and audience.','أكّد المنتج والجمهور.'));
  if(step<3)return profileWizard(v,step+1,original);
  await call('save_brand',original?{...v,draft_brand:original}:v);dialog.close();await saved()
 };
 el.onsubmit=e=>{e.preventDefault();e.stopPropagation();run(()=>move('next'))};
 el.onclick=e=>{const target=e.target.closest('[data-help]');if(target){e.stopPropagation();run(()=>move(target.dataset.help))}}
}
let deskErrors=0;
document.addEventListener('click',e=>{
 const t=e.target.closest('button[data-help]');if(!t)return;
 e.stopImmediatePropagation();
 run(async()=>{
  const action=t.dataset.help;
  if(action==='clear'){
   const payload={bytes:btoa('{"rows":[]}'),format:'json'};
   const plan=await request('preview',payload);
   replacement={...payload,receipt:plan.receipt};
   return modal(T('Clear this workspace?','مسح مساحة العمل؟'),hint(T('This removes all records and preferences from this profile. It cannot be undone here.','سيتم حذف كل السجلات والتفضيلات من هذا الملف. لا يمكن التراجع هنا.'))+
     btn('id="cancel"',T('Cancel','إلغاء'))+btn('id="confirm"',T('Clear workspace','مسح مساحة العمل'),'danger'))
  }
  if(action==='diagnostics'){
   const enabled=state.settings.memory['local.diagnostics']==='on';
   await call('memory',{action:'save',key:'local.diagnostics',value:enabled?'off':'on'});
   deskErrors=0;await refresh();return showHelp('privacy')
  }
  if(action==='forget'){await call('memory',{action:'delete',key:'audience'});return saved()}

  if(action==='copy'){
   const config=$('#agent-config');config.focus();config.select();
   try{await navigator.clipboard.writeText(config.value);$('#agent-status').textContent=T('Copied','تم النسخ')}
   catch{$('#agent-status').textContent=T('Copy the selected text manually.','انسخ النص المحدد يدويًا.')}
   return
  }
  showHelp(action)
 })
});
