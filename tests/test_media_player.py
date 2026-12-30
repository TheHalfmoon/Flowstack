"""P036 duration, redaction and optional installed-browser keyboard checks."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import media
from opening_player import _page, opening_timeline
from transcript import resolve


def fixture():
    return dict(duration=6, clip_sha256="a"*64, observation="unshared observation",
                shots=[dict(start=0,end=2), dict(start=2,end=4,ocr="unshared OCR"),
                       dict(start=4,end=6)],
                transcript=[dict(start=0,end=1,text="مرحبا <script>"),
                            dict(start=2.75,end=3.2,text="Cup & tea"),
                            dict(start=3,end=4,text="later secret")])


def encode(folder, seconds, language):
    file=folder / "source.mov"
    player=folder / "opening.html"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-n",
                    "-f","lavfi","-i",f"testsrc2=size=160x90:rate=25:duration={seconds}",
                    "-f","lavfi","-i",f"sine=frequency=220:duration={seconds}",
                    "-metadata","title=private-metadata","-c:a","pcm_s16le","-c:v","libx264",
                    "-threads","2",str(file)],check=True,timeout=35)
    record=media.analyze(file,transcript=fixture()["transcript"][:1 if seconds==2 else 3],
                         player=player,player_language=language)
    return file,player,record


class Opening(unittest.TestCase):
    def test_projection(self):
        raw=fixture()
        timeline=opening_timeline(resolve(raw))
        self.assertEqual(timeline,dict(duration=3,
            shots=[dict(shot=1,start=0,end=2),dict(shot=2,start=2,end=3)],
            words=[raw["transcript"][0],dict(start=2.75,end=3,text="Cup & tea")]))
        self.assertEqual(raw["transcript"][1]["end"],3.2)
        self.assertEqual(opening_timeline(raw,end=2)["shots"],timeline["shots"][:1])
        corrected=resolve(dict(schema="flowstack/media/2",analysis=raw,edits=[[]]))
        self.assertFalse(opening_timeline(corrected)["words"])

    def test_bounds(self):
        for end in (0,3.0001,True,float("nan")):
            with self.assertRaises(ValueError):
                opening_timeline(fixture(),end=end)
        for field, value in (("shots",[]),("shots",[dict(start=1,end=6)]),
                             ("duration",7),("duration",False),
                             ("transcript",[dict(start=1,end=7,text="bad")])):
            with self.assertRaises(ValueError):
                opening_timeline(dict(fixture(),**{field:value}))

    def test_export_scope(self):
        for language,direction in (("ar","rtl"),("en","ltr")):
            page=_page(b"stand-in",opening_timeline(fixture()),language)
            self.assertIn(f'lang="{language}" dir="{direction}"',page)
            self.assertIn("مرحبا &lt;script&gt;",page)
            self.assertIn("Cup &amp; tea",page)
            for private in ("unshared","later secret","autoplay","file://","https://"):
                self.assertNotIn(private,page)
            self.assertIn("muted playsinline loop controls",page)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires FFmpeg")
    def test_review_video(self):
        import base64,json,re
        for seconds,language in ((2,"en"),(6,"ar")):
            with self.subTest(seconds=seconds), tempfile.TemporaryDirectory() as folder:
                file,player,record=encode(Path(folder),seconds,language)
                html=player.read_text("utf8")
                self.assertNotIn("later secret",html)
                webm=Path(folder)/"check.webm"
                webm.write_bytes(base64.b64decode(re.search(r'base64,([^"]+)',html)[1],validate=True))
                meta=json.loads(media.run("ffprobe","-v","error","-show_format","-show_streams",
                                          "-of","json",str(webm)))
                self.assertEqual(float(meta["format"]["duration"]),min(3,seconds))
                self.assertEqual([s["codec_type"] for s in meta["streams"]],["video"])
                self.assertNotIn("private-metadata",str(meta))
                self.assertEqual(record["duration"],seconds)
                with self.assertRaises(FileExistsError):
                    media.analyze(file,player=player)
                self.assertEqual(player.read_text("utf8"),html)


def wait_for_movie(page, predicate):
    """Poll a fixed Playwright expression without in-page eval under strict CSP."""
    deadline=time.monotonic()+30
    while not page.evaluate(predicate):
        if time.monotonic()>=deadline:
            raise AssertionError("Movie condition timed out: "+predicate)
        page.wait_for_timeout(20)


def browser_check():
    """Open the exported file directly with no web server and use actual keyboard events."""
    from playwright.sync_api import sync_playwright
    if not __debug__:
        raise RuntimeError("assertions required")
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        try:
            for seconds,language in ((2,"en"),(6,"ar")):
                with tempfile.TemporaryDirectory() as folder:
                    _,player,_=encode(Path(folder),seconds,language)
                    page=browser.new_page(viewport=dict(width=390,height=800),offline=True)
                    errors=[]
                    page.on("pageerror",lambda error:errors.append(str(error)))
                    page.goto(player.as_uri())
                    wait_for_movie(page, "()=>movie.readyState>=1")
                    assert page.evaluate("movie.duration")==min(3,seconds)
                    assert page.evaluate("movie.paused && movie.loop && movie.muted")
                    assert page.evaluate("document.body.scrollWidth<=innerWidth")
                    page.locator("#toggle").focus()
                    page.keyboard.press("Enter")
                    wait_for_movie(page, "()=>!movie.paused && movie.currentTime>0.1")
                    page.keyboard.press("Space")
                    wait_for_movie(page, "()=>movie.paused")
                    position=page.evaluate("movie.currentTime")
                    page.wait_for_timeout(180)
                    assert page.evaluate("movie.currentTime")==position
                    page.evaluate("movie.currentTime=movie.duration-0.3")
                    wait_for_movie(page, "()=>!movie.seeking && movie.currentTime>1.5")
                    page.keyboard.press("Space")
                    wait_for_movie(page, "()=>!movie.paused && movie.currentTime<1")
                    page.locator(".cue").first.press("Enter")
                    wait_for_movie(page, "()=>movie.paused && movie.currentTime===0")
                    page.locator("#repeat").press("Space")
                    assert page.evaluate("!movie.loop")
                    assert not errors,errors
                    page.close()
                    print(f"PASS {language} {seconds}s source, {min(3,seconds)}s opening, keyboard pause, repeat and seek")
        finally:
            browser.close()


if __name__=="__main__":
    if sys.argv[1:]==["--browser"]:
        browser_check()
    else:
        unittest.main()
