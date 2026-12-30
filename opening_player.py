"""Build a standalone, silent review page for the first three seconds of a local clip."""
import base64
from html import escape
import json
from pathlib import Path
from string import Template
from tempfile import TemporaryDirectory

import media

FPS = 25
MAX_VIDEO_BYTES = 12 * 1024 * 1024


def opening_timeline(analysis, *, end=None):
    """Project a resolved transcript revision without exposing metadata or later shots."""
    duration = analysis["duration"]
    if type(duration) not in (int, float) or not 0 < duration <= 600:
        raise ValueError("invalid video duration")
    stop = min(3, duration)
    if end is not None:
        if type(end) not in (int, float) or not 0 < end <= stop:
            raise ValueError("invalid opening boundary")
        stop = end
    shots = []
    last = 0
    for number, shot in enumerate(analysis["shots"], 1):
        start, finish = shot["start"], shot["end"]
        if (type(start) not in (int, float) or type(finish) not in (int, float)
                or not last == start < finish <= duration):
            raise ValueError("expected contiguous shot intervals")
        if start < stop:
            shots.append(dict(shot=number, start=start, end=min(stop, finish)))
        last = finish
    if last != duration:
        raise ValueError("incomplete shot timeline")
    words = media.validate_words(analysis["transcript"], duration)
    return dict(duration=stop, shots=shots,
                words=[dict(start=w["start"], end=min(stop, w["end"]), text=w["text"])
                       for w in words if w["start"] < stop])


def _encode(source, duration, dest):
    # Bound the encoded bytes themselves. A seek, download or disabled script
    # cannot reveal the rest of the original recording. Never copy its audio.
    frames = int(min(duration, 3) * FPS)
    if not frames:
        raise ValueError("opening shorter than one review frame")
    filters = (f"setpts=PTS-STARTPTS,trim=end=3,fps={FPS}:round=down,"
               "scale='min(960,iw)':'min(960,ih)':force_original_aspect_ratio=decrease:"
               "force_divisible_by=2,format=yuv420p")
    media.run("ffmpeg", "-v", "error", "-nostdin", "-n", "-i", str(source),
              "-map", "0:v:0", "-map_metadata", "-1", "-map_metadata:s:v", "-1",
              "-map_chapters", "-1",
              "-an", "-sn", "-dn", "-vf", filters, "-frames:v", str(frames),
              "-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "6",
              "-threads", "2", "-b:v", "0", "-crf", "32", str(dest))
    report = json.loads(media.run("ffprobe", "-v", "error", "-show_entries",
                                  "stream=codec_type,codec_name:format=duration",
                                  "-of", "json", str(dest)))
    length = float(report["format"]["duration"])
    streams = report["streams"]
    if (not 0 < length <= min(duration, 3) or len(streams) != 1
            or streams[0]["codec_type"] != "video" or streams[0]["codec_name"] != "vp9"
            or dest.stat().st_size > MAX_VIDEO_BYTES):
        raise ValueError("could not verify a bounded silent opening")
    return length


def _page(video, timeline, language):
    if language not in ("ar", "en"):
        raise ValueError("expected en or ar")
    arabic = language == "ar"

    def t(en, ar):
        return ar if arabic else en

    def cue(item, label):
        start, end = item["start"], item["end"]
        return (f'<button class="cue" data-start="{start}" data-end="{end}">'
                f'<span dir="ltr">{start:.3f} – {end:.3f}</span>'
                f'<bdi>{escape(label)}</bdi></button>')

    shots = "".join(cue(s, t("Shot ", "لقطة ") + str(s["shot"])) for s in timeline["shots"])
    words = "".join(cue(w, w["text"]) for w in timeline["words"])
    return _HTML.substitute(
        lang=language, direction="rtl" if arabic else "ltr",
        title=t("Opening review", "مراجعة البداية"),
        video=base64.b64encode(video).decode("ascii"),
        seconds=f'{timeline["duration"]:.3f}',
        duration=t("Silent video · seconds", "فيديو صامت · بالثواني"),
        play=t("Play", "تشغيل"), pause=t("Pause", "إيقاف مؤقت"),
        replay=t("Restart", "من البداية"), loop=t("Repeat", "تكرار"),
        hint=t("Use Tab to select Play or Pause, then press Space or Enter. Select a time to pause and inspect the frame.",
               "استخدم مفتاح الجدولة للوصول إلى زر التشغيل أو الإيقاف المؤقت، ثم اضغط المسافة أو الإدخال. اختر التوقيت لإيقاف الفيديو وفحص الإطار."),
        shots=shots, shotTitle=t("Shots", "اللقطات"),
        textTitle=t("Timed text", "النص المتزامن"),
        words=words or t("No timed text available.", "لا يوجد نص متزامن."),
        missing=t("This browser cannot play the WebM preview.", "هذا المتصفح لا يدعم معاينة WebM."),
    )


def build_player(source, analysis, language="en"):
    """Encode an authorized local file and return a self-contained HTML document."""
    with TemporaryDirectory() as temp:
        video = Path(temp) / "opening.webm"
        length = _encode(source, analysis["duration"], video)
        timeline = opening_timeline(analysis, end=length)
        return _page(video.read_bytes(), timeline, language)


_HTML = Template("""<!doctype html>
<html lang="$lang" dir="$direction">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; media-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>$title · Flowstack</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f5f5fb;color:#191535;font:1rem/1.6 system-ui,sans-serif}
main{max-width:68rem;margin:auto;padding:clamp(1rem,4vw,3rem)}
header,.controls{display:flex;align-items:center;gap:.8rem;flex-wrap:wrap}
header{justify-content:space-between}strong{color:#4739bf}
h1{font-size:clamp(1.8rem,4vw,2.6rem);margin:.25rem 0 1rem}h2{font-size:1.12rem;margin:.1rem 0 .5rem}
.grid{display:grid;grid-template-columns:minmax(0,3fr) minmax(15rem,2fr);gap:1.6rem}
video{width:100%;max-height:63vh;display:block;background:#161427;border-radius:.8rem}
.controls{margin-top:1rem}label{display:flex;align-items:center;gap:.4rem;min-height:44px}
input{width:1.3rem;height:1.3rem;accent-color:#4739bf}
button{background:white;color:inherit;border:1px solid #cbc9d9;padding:.55rem .85rem;min-height:44px;border-radius:.6rem;font:inherit;cursor:pointer}
#toggle{background:#4739bf;color:white;min-width:6.5rem;border-color:#4739bf}
.cue{display:flex;width:100%;gap:.8rem;text-align:start;margin:.35rem 0;align-items:baseline}
.cue span{font-variant-numeric:tabular-nums;font-size:.85rem;color:#494368;white-space:nowrap}
bdi{overflow-wrap:anywhere}.cue[aria-current=true]{background:#e2dfff;border-color:#4739bf}
button:hover{border-color:#4739bf}:focus-visible{outline:3px solid #b24200;outline-offset:3px}
aside{min-width:0}section{margin-bottom:1.3rem}p{color:#494368}#error{color:#9c2113}
@media(max-width:48rem){.grid{grid-template-columns:minmax(0,1fr)}}
</style>
<main>
<header><strong lang="en">Flowstack</strong><span>$duration · <bdi>$seconds</bdi></span></header>
<h1>$title</h1>
<div class="grid"><div>
<video id="movie" muted playsinline loop controls aria-label="$title" aria-describedby="hint" src="data:video/webm;base64,$video"></video>
<div class="controls">
<button id="toggle" aria-controls="movie" data-play="$play" data-pause="$pause">$play</button>
<button id="restart" aria-controls="movie">$replay</button>
<label><input id="repeat" type="checkbox" checked aria-controls="movie">$loop</label>
</div>
<p id="hint">$hint</p><p id="error" role="alert" hidden>$missing</p>
</div><aside>
<section><h2>$shotTitle</h2>$shots</section>
<section><h2>$textTitle</h2>$words</section>
</aside></div>
</main>
<script>
const movie = document.querySelector('#movie'), toggle = document.querySelector('#toggle');
const cues = document.querySelectorAll('.cue');
function failed(){document.querySelector('#error').hidden=false}
function update(){
  toggle.textContent=movie.paused?toggle.dataset.play:toggle.dataset.pause;
  for(const cue of cues){
    if(movie.currentTime>=Number(cue.dataset.start) && movie.currentTime<Number(cue.dataset.end))
      cue.setAttribute('aria-current','true');
    else cue.removeAttribute('aria-current');
  }
}
for(const event of ['play','pause','timeupdate','seeked','ended'])movie.addEventListener(event,update);
toggle.onclick=()=>{if(movie.paused)movie.play().catch(failed);else movie.pause()};
document.querySelector('#restart').onclick=()=>{movie.currentTime=0;movie.play().catch(failed)};
document.querySelector('#repeat').onchange=event=>{movie.loop=event.target.checked};
for(const cue of cues)cue.onclick=()=>{movie.pause();movie.currentTime=Number(cue.dataset.start);update()};
movie.onerror=failed;
if(movie.error)failed();
update();
</script></html>
""")
