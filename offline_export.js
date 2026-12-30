// Explicit local downloads. This module reads neither workspace state nor storage.
(() => {
  'use strict';
  const WIDTH=1080, HEIGHT=1350, BLEED_X=120, BLEED_Y=150;
  const pad=n=>String(n).padStart(2,'0');
  const tr=lang=>(en,ar)=>lang==='ar'?ar:en;

  function element(parent,tag,text,attrs={}) {
    const node=document.createElement(tag);
    if(text!=null)node.textContent=text;
    for(const [name,value] of Object.entries(attrs))node.setAttribute(name,value);
    parent.append(node);
    return node;
  }
  function button(parent,text,key,handler) {
    const node=element(parent,'button',text,{type:'button','data-export':key});
    node.onclick=e=>{e.stopPropagation();handler()};
    return node;
  }
  function save(blob,name) {
    const url=URL.createObjectURL(blob);
    const anchor=element(document.body,'a',null,{download:name,href:url,hidden:''});
    try { anchor.click() }
    finally { anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),30000) }
  }

  // Stored ZIP entries with fixed ASCII names and dates. Each payload already
  // contains compressed media. Keep the central directory in slide order.
  const crcTable=Uint32Array.from({length:256},(_,n)=>{
    for(let bit=0;bit<8;bit++)n=n&1?0xedb88320^(n>>>1):n>>>1;
    return n>>>0;
  });
  function zip(entries) {
    const files=[],directory=[];
    const u16=n=>[n&255,n>>>8&255];
    const u32=n=>[...u16(n),...u16(n>>>16)];
    let offset=0,size=0;
    for(const [name,bytes] of entries) {
      const filename=new TextEncoder().encode(name);
      let crc=0xffffffff;
      for(const byte of bytes)crc=crcTable[(crc^byte)&255]^(crc>>>8);
      const common=[...u16(20),...u16(0),...u16(0),...u16(0),...u16(33),
        ...u32(~crc),...u32(bytes.length),...u32(bytes.length),...u16(filename.length),...u16(0)];
      const local=Uint8Array.of(...u32(0x04034b50),...common,...filename);
      const record=Uint8Array.of(...u32(0x02014b50),...u16(20),...common,
        ...u16(0),...u16(0),...u16(0),...u32(0),...u32(offset),...filename);
      files.push(local,bytes);
      directory.push(record);
      offset+=local.length+bytes.length;
      size+=record.length;
    }
    const tail=Uint8Array.of(...u32(0x06054b50),...u32(0),...u16(entries.length),
      ...u16(entries.length),...u32(size),...u32(offset),...u16(0));
    return new Blob([...files,...directory,tail],{type:'application/zip'});
  }

  function validateCrop({x,y,width,height}) {
    if(!Number.isInteger(x)||!Number.isInteger(y)||width!==WIDTH||height!==HEIGHT||
       x<0||y<0||x>BLEED_X||y>BLEED_Y)throw new RangeError('Invalid 1080 × 1350 crop');
  }

  function layout(ctx,text) {
    const segmenter=new Intl.Segmenter(undefined,{granularity:'grapheme'});
    for(let size=88;size>=24;size-=4) {
      ctx.font='700 '+size+'px system-ui, sans-serif';
      const lines=[];
      let line='';
      for(const word of text.trim().split(/\s+/u)) {
        const next=line?line+' '+word:word;
        if(ctx.measureText(next).width<=800){line=next;continue}
        if(line)lines.push(line);
        line='';
        for(const {segment} of segmenter.segment(word)) {
          if(line&&ctx.measureText(line+segment).width>800){lines.push(line);line=''}
          line+=segment;
        }
      }
      if(line)lines.push(line);
      const step=Math.ceil(size*1.55);
      if(lines.length*step<=830 && lines.every(s=>ctx.measureText(s).width<=800))
        return {lines,step};
    }
    throw new RangeError('Slide text exceeds the printable area');
  }

  function paint(canvas,text,rtl,index,count,crop) {
    validateCrop(crop);
    canvas.width=WIDTH;
    canvas.height=HEIGHT;
    const ctx=canvas.getContext('2d',{alpha:false});
    ctx.translate(-crop.x,-crop.y);
    const [paper,ink,accent]=[
      ['#171436','#fffefa','#bef2a4'],['#eae6ff','#211839','#5044be'],['#284635','#fbfff8','#cfef95']
    ][index%3];
    ctx.fillStyle=paper;
    ctx.fillRect(0,0,WIDTH+BLEED_X,HEIGHT+BLEED_Y);
    ctx.lineWidth=22;
    ctx.strokeStyle=accent;
    for(const radius of [150,210,270]) {
      ctx.beginPath();
      ctx.arc(rtl?0:1200,0,radius,0,Math.PI*2);
      ctx.stroke();
    }
    ctx.fillStyle=accent;
    ctx.font='600 40px system-ui, sans-serif';
    ctx.textAlign=rtl?'right':'left';
    ctx.direction='ltr';
    ctx.fillText(pad(index+1)+' / '+pad(count),rtl?1000:200,250);
    ctx.fillStyle=ink;
    ctx.direction=rtl?'rtl':'ltr';
    ctx.textBaseline='middle';
    const {lines,step}=layout(ctx,text);
    lines.forEach((s,i)=>ctx.fillText(s,rtl?1000:200,750+(i-(lines.length-1)/2)*step));
    ctx.fillStyle=accent;
    const segment=800/count;
    for(let i=0;i<count;i++) {
      ctx.globalAlpha=i===index?1:.3;
      ctx.fillRect(200+(rtl?count-i-1:i)*segment,1245,segment-7,10);
    }
  }

  function session(root,reset) {
    const dialog=root.closest('dialog'), owner=root.firstChild;
    let active=true;
    const stop=()=>{active=false;reset()};
    dialog?.addEventListener('close',stop,{once:true});
    return {stop,active:()=>active&&root.isConnected&&root.firstChild===owner&&(!dialog||dialog.open)};
  }

  function carousel(root,deck,language='en') {
    const t=tr(language);
    const slides=deck.slides.split(/\r\n|[\r\n\u0085\u2028\u2029]/u).filter(s=>s.trim());
    if(slides.length<2||slides.length>12||Array.from(deck.slides).length>2000)
      throw new RangeError(t('Use 2–12 slides up to 2,000 characters.','استخدم من شريحتين إلى ١٢ شريحة بما لا يتجاوز ٢٠٠٠ حرف.'));
    const rtl=(deck.direction||(language==='ar'?'rtl':'ltr'))==='rtl';
    const crops=slides.map(()=>({x:60,y:75,width:WIDTH,height:HEIGHT}));
    root.replaceChildren();
    const title=element(root,'strong',deck.title,{dir:'auto'});
    title.style.overflowWrap='anywhere';
    element(root,'p',t('1080 × 1350 PNGs. Only the slide text and numbering appear. Adjust each crop in pixels.',
                       'صور PNG بمقاس ١٠٨٠ × ١٣٥٠. يظهر فقط نص الشرائح وترقيمها. اضبط القص لكل شريحة بالبكسل.'));
    const canvas=element(root,'canvas',null,{role:'img'});
    canvas.style.cssText='display:block;width:min(100%,18rem);height:auto;margin:1rem auto;border-radius:8px';
    const controls=element(root,'div',null,{class:'help-tools'});
    let index=0;
    const previous=button(controls,t('Previous','السابق'),'previous',()=>show(index-1));
    const position=element(controls,'bdi','',{dir:'ltr','aria-live':'polite'});
    const next=button(controls,t('Next','التالي'),'next',()=>show(index+1));
    function input(label,key,max) {
      const field=element(controls,'label',label);
      const node=element(field,'input',null,{type:'number',min:0,max,step:1,required:'','data-crop':key});
      node.oninput=draw;
      return node;
    }
    const x=input(t('Left (0–120)','من اليسار (٠–١٢٠)'),'x',BLEED_X);
    const y=input(t('Top (0–150)','من الأعلى (٠–١٥٠)'),'y',BLEED_Y);
    const error=element(root,'p','',{role:'alert'});
    const download=button(root,t('Save PNGs as ZIP','حفظ الصور في ملف ZIP'),'images',exportImages);
    const task=session(root,()=>{canvas.width=0});
    function show(i) {
      index=i;
      position.textContent=pad(index+1)+' / '+pad(slides.length);
      x.value=crops[i].x;y.value=crops[i].y;
      draw();
    }
    function draw() {
      const crop={x:x.valueAsNumber,y:y.valueAsNumber,width:WIDTH,height:HEIGHT};
      try {
        validateCrop(crop);
        crops[index]=crop;
        paint(canvas,slides[index],rtl,index,slides.length,crop);
        canvas.setAttribute('aria-label',position.textContent+' · '+slides[index]);
        error.textContent='';
        download.disabled=false;
        previous.disabled=index===0;
        next.disabled=index===slides.length-1;
      } catch(e) {
        error.textContent=t('Check the crop bounds or shorten the slide.','تحقق من حدود القص أو اختصر النص.');
        download.disabled=previous.disabled=next.disabled=true;
      }
    }
    async function exportImages() {
      if(download.disabled)return;
      const entries=[];
      const out=document.createElement('canvas');
      download.disabled=x.disabled=y.disabled=previous.disabled=next.disabled=true;
      error.textContent='';
      try {
        for(let i=0;i<slides.length;i++) {
          paint(out,slides[i],rtl,i,slides.length,crops[i]);
          const blob=await new Promise(resolve=>out.toBlob(resolve,'image/png'));
          if(!task.active())return;
          entries.push(['slide-'+pad(i+1)+'.png',new Uint8Array(await blob.arrayBuffer())]);
        }
        if(task.active())save(zip(entries),'Flowstack-carousel.zip');
      } catch(e) {
        error.textContent=t('Export failed. Check the text length on slide ','تعذر التصدير. تحقق من طول النص في الشريحة ')+(entries.length+1);
      } finally {
        out.width=0;
        download.disabled=x.disabled=y.disabled=false;
        previous.disabled=index===0;
        next.disabled=index===slides.length-1;
      }
    }
    show(0);
  }

  function diagnostics(root,summary) {
    const language=summary.language==='ar'?'ar':'en';
    const t=tr(language);
    const mode=['empty','history','legacy'].includes(summary.mode)?summary.mode:'unknown';
    const errors=Number.isSafeInteger(summary.errors)&&summary.errors>=0?summary.errors:null;
    const types=new Map([['video/mp4','mp4'],['video/webm','webm'],['video/quicktime','mov']]);
    root.replaceChildren();
    element(root,'p',t('Only the fields below are saved. Nothing is uploaded.',
                      'تُحفظ الحقول الظاهرة أدناه فقط. لا يتم رفع أي بيانات.'));
    const pre=element(root,'pre',null,{dir:'ltr'});
    const label=element(root,'label',null,{class:'check'});
    const opt=element(label,'input',null,{type:'checkbox','data-export':'opt-in'});
    label.append(t('Include one video I have permission to use','إرفاق فيديو واحد لديّ إذن باستخدامه'));
    element(root,'p',t('Optional MP4, MOV or WebM, up to 25 MiB. The original video includes its audio and embedded metadata. Review it before sharing.',
                      'فيديو اختياري MP4 أو MOV أو WebM حتى ٢٥ ميبيبايت. يتضمن الفيديو الأصلي الصوت والبيانات المضمّنة. راجعه قبل المشاركة.'));
    const file=element(root,'input',null,{type:'file',accept:[...types.keys()].join(','),
      'aria-label':t('Choose video','اختر فيديو')});
    const error=element(root,'p','',{role:'alert'});
    const download=button(root,t('Save locally','حفظ محلي'),'diagnostics',write);
    const cancel=element(root,'button',t('Cancel','إلغاء'),{type:'button','data-help':'privacy'});
    let version=0;
    function preview() {
      version++;
      file.disabled=!opt.checked;
      if(!opt.checked)file.value='';
      const clip=file.files[0];
      const media=[];
      if(opt.checked&&clip&&types.has(clip.type)&&clip.size>0&&clip.size<=25*1024*1024)
        media.push({name:'clip.'+types.get(clip.type),bytes:clip.size,type:clip.type});
      download.disabled=opt.checked&&!media.length;
      error.textContent=download.disabled?t('Choose one supported video or uncheck the option.','اختر فيديو مدعومًا أو ألغِ التحديد.'):'';
      const json=JSON.stringify({schema:1,language,mode,errors,media},null,2);
      pre.textContent=json;
      return {json,clip:media.length?clip:null,name:media[0]?.name};
    }
    const task=session(root,()=>{opt.checked=false;preview()});
    cancel.onclick=task.stop;
    opt.onchange=file.onchange=preview;
    async function write() {
      const {json,clip,name}=preview();
      if(download.disabled||!task.active())return;
      if(!clip)return save(new Blob([json],{type:'application/json'}),'Flowstack-diagnostics.json');
      const requested=version;
      download.disabled=true;
      try {
        const data=new Uint8Array(await clip.arrayBuffer());
        if(!task.active()||version!==requested||!opt.checked||file.files[0]!==clip)return;
        save(zip([['diagnostics.json',new TextEncoder().encode(json)],[name,data]]),'Flowstack-diagnostics.zip');
        opt.checked=false;preview();
      } catch(e) {
        if(version===requested)error.textContent=t('Could not read the selected video.','تعذرت قراءة الفيديو المحدد.');
      } finally {if(version===requested)download.disabled=false}
    }
    preview();
  }

  window.FlowstackExport=Object.freeze({carousel,diagnostics,validateCrop});
})();
