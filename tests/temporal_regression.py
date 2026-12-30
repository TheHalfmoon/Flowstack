"""Reproduction for as-of counts and archived peers in standalone reports."""
import json, sys, tempfile, subprocess
from pathlib import Path

root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as tmp:
    db=Path(tmp)/'a.sqlite3'
    base=[sys.executable,'-B','-X','utf8']
    def cli(*args):
        return json.loads(subprocess.check_output([*base,root/'cli.py','--db',db,*args]))
    def row(n):
        return dict(platform='ig',brand='Retro',account='Retro',id=str(n),kind='video',
                    hook='A',topic='B',format='C',published_at=f'2026-04-0{n}T01:00:00Z',
                    observed_at=f'2026-04-0{n}T02:00:00Z',views=100*n,source='https://one.example/data',
                    url='https://one.example/'+str(n))
    file=Path(tmp)/'import.json'
    raw=[row(i) for i in range(1,5)]
    raw.append(dict(row(1),observed_at='2026-04-05T01:00:00Z',views=800))
    file.write_text(json.dumps(dict(schema='flowstack/2',observations=raw)))
    print(cli('ingest',file,'--approve'))
    counts=cli('call','history',json.dumps(dict(through='2026-04-04',days=4)))
    print('History, expect 4, median 250',counts['items'][0])
    print('As-of diagnose coverage',cli('call','diagnose',json.dumps(dict(as_of='2026-04-04')))['items'][0]['coverage'])
    subprocess.run([*base,root/'report.py','--db',db,'--out',Path(tmp)/'brief.html'],check=True)
    assert counts['items'][0]['count']==4 and counts['items'][0]['median_views']==250
