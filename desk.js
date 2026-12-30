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
function deskPanel(k){
 if(k==='settings')return wrap(T('Decision history','سجلّ القرارات'),[...(state.settings.log||[])].reverse().map(x=>'<article>'+b(x.date)+' · '+b(x.format)+' · '+b(x.status)+'</article>').join('')||hint(T('Save a format decision to begin.','سجّل قرارًا بشأن قالب للبدء.')));
 if(k==='home'&&state.rows.length)return wrap(T('Share a brief','مشاركة الموجز'),hint(T('Markdown includes source links and the comparison IDs. Review before sharing.','يحتوي التقرير على روابط المصادر ومعرّفات المقارنة. راجعه قبل المشاركة.'))+btn('data-desk="markdown"',icon('save')+T('Save Markdown','حفظ Markdown')));
 if(k==='data')return wrap(T('File format','تنسيق الملف'),hint(T('Use one row per observation with the original ID, UTC timestamp and a source you may use. Use empty publication and views only for ad sightings.','استخدم صفًا لكل مشاهدة مع المعرف الأصلي وتوقيت عالمي ومصدر مرخص. يمكن ترك وقت النشر والمشاهدات فارغين لرصد الإعلانات فقط.'))+btn('data-desk="csv"',icon('save')+T('CSV template','نموذج CSV'))+hint(T('Offline by default. No telemetry or automatic posting.','يعمل محليًا بشكل افتراضي. لا يرسل بيانات استخدام ولا ينشر تلقائيًا.')));
 if(k==='brands'){
  const profiles=recordList('save_brand');
  return wrap(T('Brand profiles','ملفات العلامات'),profiles.map((x,i)=>'<article><div class="row"><strong>'+b(x.brand)+' · '+b(x.product)+'</strong>'+btn('data-desk="profile" data-pos="'+i+'"',T('Edit','تحرير'))+'</div>'+hint(b(x.audience)+' · '+b(x.voice))+'</article>').join('')+
   formDesk('save_brand',field('brand','Brand','العلامة')+field('product','Product','المنتج')+field('audience','Audience','الجمهور','text',500)+field('voice','Tone of voice','نبرة الخطاب','text',500,false)+field('website','Website (optional)','الموقع (اختياري)','url',500,false),T('Save profile','حفظ الملف')))
 }
 if(k==='library'){
  return wrap(T('Saved evidence','الأدلة المحفوظة'),recordList('bookmark').map(x=>'<div class="row">'+detailBtn(x.id,b(rowsById.get(x.id)?.hook||x.id))+btn('data-desk="unmark" data-ref="'+esc(x.id)+'"',T('Remove','إزالة'))+'</div>').join('')||hint(T('Open an example to save it here.','افتح مثالًا لحفظه هنا.')))+
  wrap(T('Across the full history','البحث في السجل الكامل'),formDesk('market',field('q','Keyword, link or account','كلمة أو رابط أو حساب','text',500,true)+select('sort',T('Order','ترتيب'),[['lift',T('Lift','الأداء')],['velocity',T('Views per hour','مشاهدات في الساعة')],['date',T('Latest','الأحدث')],['days',T('Days observed','أيام الرصد')]]),T('Search','بحث'))+'<div id="deskResults"></div>')
 }
 if(k==='trends'){
  return wrap(T('Explore patterns','استكشف الأنماط'),formDesk('index',select('group',T('Group by','تجميع حسب'),[['topic',T('Topic','الموضوع')],['product',T('Product','المنتج')],['hour',T('UTC hour','الساعة العالمية')],['month',T('Month','الشهر')],['family',T('Opening','الافتتاحية')],['format',T('Format','النمط')],['platform',T('Platform','المنصة')],['account',T('Account','الحساب')]]),T('Compare','قارن'))+
  formDesk('history',field('through','Ending on','حتى تاريخ','date',10,true,state.as_of)+field('days','Days in each period','أيام كل فترة','number',3,true,'7'),T('Compare periods','قارن الفترتين'))+'<div id="deskResults" role="status"></div>')
 }
 if(k==='studio'&&state.rows.length){
  const tests=recordList('record_test'),decks=recordList('save_deck');
  return wrap(T('Creative tests','الاختبارات الإبداعية'),formDesk('record_test',idChoice()+field('campaign','Campaign','الحملة')+field('variant','Variant','النسخة')+field('hypothesis','Hypothesis','الفرضية','text',500)+field('metric','Metric','المقياس')+field('successes','Successes','النجاحات','number')+field('trials','Trials','المحاولات','number')+field('date','Date','التاريخ','date',10,true,state.as_of),T('Log result','سجّل النتيجة'))+
   tests.map(t=>'<article>'+detailBtn(t.id,b(t.campaign)+' · '+b(t.variant))+' '+b(t.metric)+' · '+fmt(t.successes)+' / '+fmt(t.trials)+' · '+fmt(100*t.successes/t.trials)+'%'+hint(b(t.hypothesis)+' · '+b(t.date))+'</article>').join(''))+
  wrap(T('Carousel editor','محرّر الشرائح'),formDesk('save_deck',idChoice()+field('title','Deck title','عنوان المجموعة')+'<label>'+T('One slide per line, 2–12 slides','شريحة في كل سطر من ٢ إلى ١٢')+'<textarea required rows="3" maxlength="2000" name="slides"></textarea></label>',T('Save slides','حفظ الشرائح'))+
   decks.map((x,i)=>'<article class="row"><strong>'+b(x.title)+'</strong>'+btn('data-desk="deck" data-pos="'+i+'"',T('Edit','تحرير'))+btn('data-desk="slides" data-pos="'+i+'"',T('Open slideshow','فتح الشرائح'))+'</article>').join(''))+
  wrap(T('Postral draft','مسودة Postral'),hint(T('Downloads a pending proposal. Only a local operator can transfer it.','تنزيل مقترح بانتظار الاعتماد. نقله يتطلب موافقة محلية.'))+
  formDesk('create_postral_draft',idChoice()+field('postral_brand','Postral brand ID','معرّف العلامة في Postral','text',100)+select('account',T('Target','الوجهة'),['x','threads'])+'<label>'+T('Draft','المسودة')+'<textarea name="body" maxlength="2000" required></textarea></label>',T('Download proposal','تنزيل المقترح')))
 }
 return ''
}
let deskQuery;
async function deskSearch(query){
 const x=await call('market',query);deskQuery=query;
 for(const r of x.items)rowsById.set(r.id,r);
 $('#deskResults').innerHTML=hint(fmt(x.total)+' '+T('matches','نتيجة'))+listing(x.items)+(x.next_offset?btn('data-desk="more" data-at="'+x.next_offset+'"',T('Next page','التالي')):'')
}
document.addEventListener('submit',e=>{
 const op=e.target.dataset.task;if(!op)return;
 e.preventDefault();e.stopImmediatePropagation();
 run(async()=>{
  const args=Object.fromEntries([...new FormData(e.target)].filter(([k,v])=>v.trim()));
  for(const k of ['days','trials','successes'])if(k in args)args[k]=Number(args[k]);
  if(op==='market'){
   if(!args.q){$('#deskResults').innerHTML=empty(T('Enter a search term.','أدخل كلمة للبحث.'));return}
   return deskSearch({...args,q:args.q.trim(),limit:12})
  }
  const x=await call(op,args);
  if(op==='create_postral_draft')return download(x.items[0],'postral-pending');
  if(op==='index'||op==='history'){
   $('#deskResults').innerHTML=x.items.map(g=>'<article><div class="row"><strong>'+b(g.value==='unknown'?T('Unknown','غير معروف'):g.value??(g.period==='current'?T('Current','الحالية'):T('Previous','السابقة')))+'</strong>'+fmt(g.count)+' '+T('examples','مثال')+'</div>'+hint(T('Median views','وسيط المشاهدات')+' · '+fmt(g.median_views)+' · '+T('Median lift','وسيط الأداء')+' · '+fmt(g.median_lift))+(g.ids.length?detailBtn(g.ids[0],T('See evidence','عرض الدليل')):'')+'</article>').join('')||empty();
   return
  }
  await saved()
 })
},true);
document.addEventListener('click',e=>{
 const target=e.target.closest('[data-desk]');if(!target)return;e.stopImmediatePropagation();
 run(async()=>{
 const d=target.dataset;
 if(d.desk==='markdown'){
  const result=await call('export_report',{language:T('en','ar'),format:'markdown'});return textFile(result.items[0].body,'text/markdown','Flowstack-'+state.as_of+'.md')
 }
 if(d.desk==='csv')return textFile('platform,account,id,brand,kind,hook,topic,format,published_at,observed_at,views,source,url\r\n','text/csv','Flowstack.csv');
 if(d.desk==='unmark'){await call('remove_bookmark',{id:d.ref});return saved()}
 if(d.desk==='more')return deskSearch({...deskQuery,offset:Number(d.at)});
 if(d.desk==='deck'||d.desk==='profile'){
  const op=d.desk==='deck'?'save_deck':'save_brand',el=$('[data-task="'+op+'"]'),row=recordList(op)[d.pos];
  el.reset();for(const [key,value] of Object.entries(row))el.elements.namedItem(key).value=value;
  el.querySelector('input').focus();return
 }
 if(d.desk==='slides'){
  const row=recordList('save_deck')[d.pos],src=(await call('get_evidence',{id:row.id})).items[0];
  const slides=row.slides.split('\n').filter(s=>s.trim()).map(s=>'<section><h1>'+b(s)+'</h1><small>'+b(src.source)+'</small></section>').join('');
  textFile('<!doctype html><html lang="'+T('en','ar')+'" dir="'+T('ltr','rtl')+'"><meta charset="utf-8"><title>'+esc(row.title)+'</title><style>body{margin:0;background:#191535;color:#fff;font:4vmin system-ui}section{box-sizing:border-box;padding:11vw;display:grid;align-content:center;min-height:100vh;overflow-wrap:anywhere;break-after:page}section:nth-child(even){background:#5242d5}small{font-size:2vmin;color:#cff8ac}</style>'+slides+'</html>','text/html','Flowstack-slides.html')
 }
 })
},true);
