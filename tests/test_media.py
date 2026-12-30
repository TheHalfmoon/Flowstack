"""FS04. Offline tests use synthetic intervals and a generated six-second clip."""
import os,json,subprocess,sys,shutil,tempfile,unittest,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import media,transcript

def _record():
    return dict(observation="obs-q1",clip_sha256="c"*64,duration=6,product="كوب",
                transcript=[dict(start=1.9,end=2.1,text="cup"),dict(start=5,end=6,text="lid")],
                shots=[dict(start=0,end=2,ocr="Coffee"),dict(start=2,end=4,ocr=None),
                       dict(start=4,end=6,ocr="")])

class MediaTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.path=self.folder/"clip.sqlite"
        self.record=_record()

    def test_intervals_and_opening(self):
        self.record["transcript"]=[dict(start=a,end=b,text=text) for a,b,text in
            [(0,1,"وهنا"),(1.9,2.1,"cut"),(2.95,3.1,"crossing"),(3,4,"بعد"),(5,6,"last")]]
        projected=transcript.resolve(self.record)
        self.assertEqual([s["spoken"] for s in projected["shots"]],[["وهنا"],["cut","crossing","بعد"],["last"]])
        self.assertEqual([w["text"] for w in projected["opening"]],["وهنا","cut","crossing"])
        self.assertEqual(projected["shots"][1]["word_indices"],[1,2,3])
        self.assertNotIn("spoken",self.record["shots"][0])

    def test_invalid_words(self):
        for start,end in [(5.9,6.1),(6.1,6.5),(1,1),(-1,1),(True,2),(2,float("nan")),(3,float("inf"))]:
            with self.assertRaises(ValueError):
                media.validate_words([dict(start=start,end=end,text="reject")],6)
        for words in [None,{},[{}],[dict(start=0,end=1,text="  ")],list(reversed(self.record["transcript"]))]:
            with self.assertRaises(ValueError):
                media.validate_words(words,6)

    def test_revision_backup_and_citation(self):
        self.assertEqual(transcript.create(self.path,self.record),1)
        before=transcript.citation(self.path,1,2)
        self.assertEqual(before["spoken"],["cup"])
        self.assertEqual(before["observation"],"obs-q1")
        self.assertEqual(before["clip_sha256"],"c"*64)
        words=[dict(start=2.2,end=2.8,text="كوب")]
        self.assertEqual(transcript.edit(self.path,1,words),2)
        with self.assertRaises(ValueError):transcript.edit(self.path,1,[])
        with self.assertRaises(ValueError):transcript.edit(self.path,2,[dict(start=5.9,end=6.1,text="bad")])
        self.assertEqual(transcript.read(self.path)["revision"],2)
        self.assertTrue(transcript.read(self.path)["shots"][1]["product_mention"])
        self.assertEqual(transcript.citation(self.path,2,2)["words"],words)
        self.assertEqual(transcript.citation(self.path,1,2),before)
        bundle=json.loads(json.dumps(transcript.backup(self.path)))
        restored=self.folder/"restored.sqlite"
        self.assertEqual(transcript.restore(restored,bundle),2)
        self.assertEqual(transcript.citation(restored,1,2),before)
        self.assertEqual(transcript.read(restored),transcript.read(self.path))
        with self.assertRaises(FileExistsError):transcript.create(restored,self.record)
        with self.assertRaises(ValueError):transcript.resolve(bundle,3,2)
        with self.assertRaises(ValueError):transcript.resolve(bundle,1,0)

    def test_bad_documents_do_not_create_files(self):
        for data in [dict(self.record,clip_sha256="bad"),dict(self.record,observation=None),
                     dict(self.record,shots=[dict(start=0,end=5)]),
                     dict(self.record,shots=[dict(start=0,end=2),dict(start=3,end=6)]),
                     dict(self.record,transcript=None)]:
            with self.assertRaises(ValueError):transcript.create(self.path,data)
            self.assertFalse(self.path.exists())

    def test_one_editor_per_version(self):
        transcript.create(self.path,self.record)
        def editor(text):
            try:return transcript.edit(self.path,1,[dict(start=0,end=1,text=text)])
            except ValueError:return 0
        with ThreadPoolExecutor(2) as workers:
            self.assertEqual(sorted(workers.map(editor,["hello","أهلاً"])),[0,2])
        self.assertEqual(transcript.read(self.path)["revision"],2)

    def test_private_eval(self):
        from unittest.mock import patch
        import importlib.util
        spec=importlib.util.spec_from_file_location("media_eval",ROOT/"tests"/"test_media_eval.py")
        evaluator=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(evaluator)
        clip=self.folder/"test.mp4"
        clip.write_bytes(b"fixture")
        path=self.folder/"private.json"
        row=dict(file=clip.name,cohort="saudi_dialect",reference="كوب ماء",start=1,end=4,
                 sha256=evaluator.sha(clip),authorized=True,independent=True)
        record=dict(self.record,transcript=[dict(start=1.5,end=3,text="كوب")],
                    clip_sha256=row["sha256"],rejected_asr=[])
        path.write_text(json.dumps([row]),encoding="utf8")
        with patch.object(media,"analyze",return_value=record):
            summary=evaluator.private_cases(path,None)["saudi_dialect"]["summary"]
            self.assertEqual((summary["wer"],summary["start_gap_s_mae"],summary["end_gap_s_mae"]),(0.5,0.5,1))
            path.write_text(json.dumps([row,row]),encoding="utf8")
            with self.assertRaises(ValueError):evaluator.private_cases(path,None)
            path.write_text(json.dumps([dict(row,authorized=False)]),encoding="utf8")
            with self.assertRaises(ValueError):evaluator.private_cases(path,None)

    def test_stdio_attachment(self):
        from engine import Store
        db=self.folder/"workspace.sqlite"
        Store(db,examples=True)
        ident="P1-01"
        attached=self.folder/(hashlib.sha256(ident.encode()).hexdigest()+".json")
        transcript.create(self.path,dict(self.record,observation=ident))
        transcript.edit(self.path,1,[dict(start=2,end=3,text="كوب")])
        bundle=transcript.backup(self.path)
        def resolve_mcp():
            attached.write_text(json.dumps(bundle),encoding="utf8")
            messages=[dict(id=0,method="initialize",params=dict(protocolVersion="2025-06-18")),
                      dict(method="notifications/initialized")]
            for version in [1,2]:
                messages.append(dict(id=version,method="tools/call",
                    params=dict(name="analyze_video",arguments=dict(id=ident,shot=2,revision=version))))
            payload=b"".join(json.dumps(dict(m,jsonrpc="2.0")).encode()+b"\n" for m in messages)
            proc=subprocess.run([sys.executable,"-B",str(ROOT/"app.py"),"--db",str(db),"--stdio"],
                       input=payload,capture_output=True,timeout=20,
                       env=dict(os.environ,FLOWSTACK_MEDIA=str(self.folder)),check=True)
            return [json.loads(line)["result"] for line in proc.stdout.splitlines()[1:]]
        responses=resolve_mcp()
        self.assertEqual(len(responses),2)
        self.assertEqual([r["structuredContent"]["items"][0]["spoken"] for r in responses],[["cup"],["كوب"]])
        self.assertEqual(responses[1]["structuredContent"]["evidence"],[ident])
        bundle["analysis"]["observation"]="different"
        self.assertTrue(all(r["isError"] for r in resolve_mcp()))

    def test_cli_roundtrip(self):
        def cmd(db,*args,success=True):
            r=subprocess.run([sys.executable,"-B",str(ROOT/"transcript.py"),str(db),*args],
                              capture_output=True,timeout=15)
            self.assertEqual(r.returncode,0 if success else 1,r.stderr)
            return json.loads(r.stdout if success else r.stderr)
        source=self.folder/"input.json"
        source.write_text(json.dumps(self.record),encoding="utf8")
        cmd(self.path,"create",source)
        words=[dict(start=3.8,end=4.2,text="شاهد")]
        source.write_text(json.dumps(words),encoding="utf8")
        cmd(self.path,"edit","1",source)
        self.assertIn("stale",cmd(self.path,"edit","1",source,success=False)["error"])
        out=self.folder/"bundle.json"
        cmd(self.path,"export",out)
        next_path=self.folder/"next.sqlite"
        cmd(next_path,"restore",out)
        self.assertEqual(cmd(next_path,"show","--revision","2","--shot","3")["words"],words)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"optional FFmpeg missing")
    def test_real_video(self):
        clip=self.folder/"cuts.mp4"
        cmd=["ffmpeg","-nostdin","-v","error","-n"]
        for color in ("white","black","white"):
            cmd.extend(["-f","lavfi","-i",f"color={color}:s=160x90:r=20:d=2"])
        subprocess.run(cmd+["-filter_complex","[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]",
                            "-map","[v]","-c:v","libx264",str(clip)],check=True,timeout=30)
        for a,b in [(5.9,6.1),(6.1,6.5)]:
            with self.assertRaises(ValueError):
                media.analyze(clip,transcript=[dict(start=a,end=b,text="late")])
        video=self.folder/"opening.mp4"
        board=self.folder/"storyboard"
        report=media.analyze(clip,transcript=self.record["transcript"],observation="obs-q1",opening=video,storyboard=board)
        self.assertEqual(report["clip_sha256"],hashlib.sha256(clip.read_bytes()).hexdigest())
        self.assertEqual([s["start"] for s in report["shots"]],[0,2,4])
        self.assertEqual(report["shots"][1]["spoken"],["cup"])
        self.assertEqual(len(list(board.glob("*.png"))),3)
        length=float(media.run("ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(video)))
        self.assertEqual(length,3)
        transcript.create(self.path,report)
        self.assertEqual(transcript.citation(self.path,1,3)["spoken"],["lid"])

if __name__=="__main__":unittest.main()
