"""Compare complete analysis with each native library against the generated fixture report."""
import json,platform,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from bench import media

def main(fixture,report,libraries,tesseract,tessdata,model,destination):
    expected=json.loads(Path(report).read_text(encoding="utf8"))
    suffix={"Windows":"dll","Darwin":"dylib"}.get(platform.system(),"so")
    reference_keys={"metadata","frames","sample_rate","opening","shots","transcript","structure","summary","limits"}
    results={}
    for method in ("c","cpp","rust"):
        kernel=media.load_native(Path(libraries)/f"delta_{method}.{suffix}")
        with TemporaryDirectory() as folder:
            result=media.analyze(Path(fixture)/"cuts.mp4",kernel=kernel,
                marker=(Path(fixture)/"patch.png",120,218),product="cup",
                ocr=tesseract,tessdata=tessdata,lang="ara+eng",asr=model,
                opening=Path(folder)/"opening.mp4",storyboard=Path(folder)/"board")
            if set(result)!=reference_keys: raise AssertionError("analysis fields changed")
            results[method]={k:result[k]==expected[k] for k in sorted(reference_keys)}
    Path(destination).write_text(json.dumps(results,indent=2),encoding="utf8")
    print(results)
    if not all(all(fields.values()) for fields in results.values()): raise SystemExit("mismatch")

if __name__=="__main__": main(*sys.argv[1:])
