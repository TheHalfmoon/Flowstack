"""Probe the same OCR route with additional labels, independently of video decoding."""
import sys,json
from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import Image,ImageDraw,ImageFont
import arabic_reshaper
from bidi.algorithm import get_display
from fixture import media,score

def main(tesseract,tessdata,font,output):
    cases=["افتح العلبة","هل يكفي كوب واحد؟","صباح الخير","جرّب الآن","السعر ١٢ ريال",
           "أغلق الغطاء","عرض محدود","طريقة التحضير"]
    observations=[]
    face=ImageFont.truetype(font,70)
    with TemporaryDirectory() as folder:
        png=Path(folder)/"page.png"
        for label in cases:
            page=Image.new("L",(960,540),255)
            text=get_display(arabic_reshaper.reshape(label))
            ImageDraw.Draw(page).text((480,270),text,font=face,fill=0,anchor="mm")
            page.save(png)
            raw,mode=media.read_caption(png,tesseract,"ara+eng",tessdata)
            observations.append(dict(label=label,raw=raw,mode=mode,exact=label==raw,**score(label,raw)))
    n=sum(row["reference_units"] for row in observations)
    e=sum(row["edit_distance"] for row in observations)
    out=dict(exact=sum(row["exact"] for row in observations),characters=n,edits=e,cer=e/n,observations=observations)
    Path(output).write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf8")
    print(out)
if __name__=="__main__": main(*sys.argv[1:])
