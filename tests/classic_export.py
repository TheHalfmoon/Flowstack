"""P072 and P077. Run with Playwright Chromium using only generated test data."""
import base64
import io
import json
from pathlib import Path
import struct
import zipfile
from playwright.sync_api import sync_playwright


def downloaded(page, selector):
    with page.expect_download() as pending:
        page.locator(selector).click()
    return pending.value.path().read_bytes()


def carousel(page):
    lines=["أول عرض · A1", "Second · ٢", "النهاية <b>3</b>"]
    deck=dict(slides="\n".join(lines), direction="rtl", title="Internal campaign", id="private-key")
    page.evaluate("deck=>FlowstackExport.carousel(document.querySelector('#root'),deck,'en')",deck)
    canvas=page.locator("canvas")
    x=page.locator('[data-crop="x"]')
    y=page.locator('[data-crop="y"]')
    export='[data-export="images"]'
    page.evaluate("window.expected=[]")
    for i,(left,top) in enumerate([(0,0),(60,75),(120,150)]):
        if i:
            page.locator('[data-export="next"]').click()
        x.fill(str(left))
        y.fill(str(top))
        assert canvas.get_attribute("aria-label").endswith(lines[i])
        canvas.evaluate("c=>expected.push(c.getContext('2d').getImageData(0,0,c.width,c.height).data)")
    assert page.evaluate("expected.every((a,i)=>expected.slice(i+1).every(b=>a.some((v,k)=>v!==b[k])))")
    for invalid in ("121","-1","1.5",""):
        x.fill(invalid)
        assert page.locator(export).is_disabled()
        assert page.locator('[role="alert"]').inner_text()
    x.fill("120")
    y.fill("151")
    assert page.locator(export).is_disabled()
    y.fill("150")
    assert page.evaluate("""()=>{
      try {FlowstackExport.validateCrop({x:0,y:0,width:1080,height:1351})}
      catch(e){return e instanceof RangeError}
      return false
    }""")
    assert page.evaluate("window.textCalls.some(([s,d])=>s.includes('Second')&&d==='rtl')")
    data=downloaded(page,export)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        ordered=["slide-01.png","slide-02.png","slide-03.png"]
        assert archive.namelist()==ordered and archive.testzip() is None
        for i,name in enumerate(ordered):
            png=archive.read(name)
            assert png[:8]==b"\x89PNG\r\n\x1a\n"
            assert struct.unpack(">II",png[16:24])==(1080,1350)
            assert page.evaluate("""async ([index,encoded])=>{
              const data=Uint8Array.from(atob(encoded),c=>c.charCodeAt(0));
              const bitmap=await createImageBitmap(new Blob([data],{type:'image/png'}));
              const copy=document.createElement('canvas');
              copy.width=1080;copy.height=1350;
              const ctx=copy.getContext('2d',{alpha:false});
              ctx.drawImage(bitmap,0,0);
              bitmap.close();
              const pixels=ctx.getImageData(0,0,1080,1350).data;
              const reference=expected[index];
              return pixels.length===reference.length && pixels.every((v,k)=>v===reference[k]);
            }""",[i,base64.b64encode(png).decode("ascii")])
    assert b"private-key" not in data and b"Internal campaign" not in data


def diagnostics(page,downloads):
    def mount():
        page.evaluate("""()=>{
          FlowstackExport.diagnostics(document.querySelector('#root'),{
            language:'ar',mode:'history',errors:3,path:'private-path',message:'private-note',
            media:['unapproved.mp4']
          })
        }""")
    def preview():
        return json.loads(page.locator("pre").inner_text())
    opt=page.locator('[data-export="opt-in"]')
    video=page.locator('input[type=file]')
    save='[data-export="diagnostics"]'
    clean=dict(schema=1,language="ar",mode="history",errors=3,media=[])
    mount()
    assert preview()==clean and video.is_disabled()
    count=len(downloads)
    page.locator('[data-help="privacy"]').click()
    assert len(downloads)==count
    mount()
    assert json.loads(downloaded(page,save))==clean
    opt.check()
    assert page.locator(save).is_disabled()
    video.set_input_files(dict(name="notes.txt",mimeType="text/plain",buffer=b"private-note"))
    assert preview()==clean and page.locator(save).is_disabled()
    # This fixture exercises explicit video file inclusion, not decoding.
    sample=dict(name="private-name.mp4",mimeType="video/mp4",buffer=b"\x00\x00\x00\x10ftypisomtest")
    video.set_input_files(sample)
    opt.uncheck()
    assert video.input_value()=="" and preview()==clean
    opt.check()
    video.set_input_files(sample)
    approved=preview()
    assert approved["media"]==[dict(name="clip.mp4",type="video/mp4",bytes=len(sample["buffer"]))]
    with zipfile.ZipFile(io.BytesIO(downloaded(page,save))) as archive:
        assert archive.namelist()==["diagnostics.json","clip.mp4"]
        assert json.loads(archive.read("diagnostics.json"))==approved
        assert archive.read("clip.mp4")==sample["buffer"]
    assert not opt.is_checked() and preview()==clean
    opt.check()
    video.set_input_files(sample)
    count=len(downloads)
    page.evaluate("""()=>{
      File.prototype.arrayBuffer=()=>new Promise(resolve=>window.finishRead=resolve);
      document.querySelector('[data-export=diagnostics]').click();
      document.querySelector('[data-help=privacy]').click();
      finishRead(new ArrayBuffer(16));
    }""")
    page.wait_for_timeout(150)
    assert len(downloads)==count and preview()==clean


def main():
    if not __debug__:
        raise RuntimeError("Assertions required")
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        try:
            page=browser.new_page(accept_downloads=True,offline=True)
            page.set_default_timeout(20000)
            errors,requests,downloads=[],[],[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.on("request",lambda r:requests.append(r.url) if not r.url.startswith("blob:") else None)
            page.on("download",lambda d:downloads.append(d.suggested_filename))
            page.set_content('<dialog open><div id="root"></div></dialog>')
            page.add_script_tag(path=str(Path(__file__).resolve().parents[1]/"offline_export.js"))
            page.evaluate("""()=>{
              window.textCalls=[];
              const draw=CanvasRenderingContext2D.prototype.fillText;
              CanvasRenderingContext2D.prototype.fillText=function(...args){
                textCalls.push([args[0],this.direction]);
                return draw.apply(this,args);
              };
            }""")
            carousel(page)
            diagnostics(page,downloads)
            assert downloads==["Flowstack-carousel.zip","Flowstack-diagnostics.json","Flowstack-diagnostics.zip"]
            assert not requests and not errors,(requests,errors)
            print("PASS three 1080 x 1350 PNGs, crop bounds, RTL, reviewed diagnostics, cancellation, no requests")
        finally:
            browser.close()


if __name__=="__main__":
    main()
