"""Independent V2 acceptance. No product imports or supplied test fixtures."""
from pathlib import Path
import time,zipfile,platform
import base64,hashlib,json,subprocess,sys,urllib.request,urllib.error,os,tempfile,contextlib,re,statistics,datetime,psutil
HERE=Path(__file__).resolve().parent
SOURCE=Path(os.environ.get('FLOWSTACK_CHECKOUT',Path.cwd())).resolve()
enc=lambda value:json.dumps(value,ensure_ascii=False,separators=(',',':'))
digest=lambda b:hashlib.sha256(b).hexdigest()
lang='ماء Water'
cases=['diagnose','competitors','ideas','meta_ads']
results={}
def ok(k,v=True):
    results[k]=v;print(k,v,flush=True)
def generate():
    rows=[]
    for d,count in enumerate([90,100,110,400,5,610,107,300,87,800,166,290,299,4000,130,1200],1):
        rows.append(dict(platform='Instagram',account='Mix',brand='Blends',kind='video',id=f'organic{d}',
          hook=f'Why ماء Water {d}؟',topic=lang,format='Hands',views=count,comments=['بكم؟','Price?'],
          source='https://source.example/authorized',url=f'https://posts.example/{d}',
          published_at=f'2026-04-{d:02d}T03:00:00+03:00',observed_at=f'2026-04-{d:02d}T08:00:00Z'))
    rows[-1]['comments'].extend(['too expensive','too expensive','غالي كثير'])
    rows.append(dict(rows[8],observed_at='2026-04-17T05:00:00Z',views=200))
    for i,(start,end,channel) in enumerate([(1,10,'Meta'),(None,3,'Facebook'),(6,7,'Instagram'),(1,18,'Other')]):
        rows.append(dict(rows[0],id=f'spot{i}',platform=channel,kind='ad',views=None,url=f'https://ads.example/{i}',
          published_at=f'2026-04-{start:02d}T00:00:00Z' if start else None,observed_at=f'2026-04-{end:02d}T06:00:00Z'))
    rows.append(dict(rows[-3],observed_at='2026-04-14T06:00:00Z'))
    rows.reverse()
    rows.extend([dict(rows[-1],views=-1),dict(rows[-1],views=222),rows[-1]])
    return dict(schema='flowstack/2',observations=rows)
def ui(url,inputs,facts,tmp,key):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as api:
        browser=api.chromium.launch(channel='msedge',headless=True,
          args=['--disable-background-networking','--no-proxy-server','--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        page=browser.new_page(accept_downloads=True)
        page.set_default_timeout(120000)
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(url) else r.abort())
        page.goto(url)
        page.locator('nav [data-page=studio]').click()
        for n,a in inputs:
            l=a['language']
            if page.locator('html').get_attribute('lang')!=l:page.locator('#lang').click()
            assert page.locator('html').get_attribute('dir')==('ltr' if l=='en' else 'rtl')
            page.locator('#decision [value='+n+'] + span').click()
            page.locator('#decision [name=product]').fill(a['product'])
            page.locator('#decision [type=submit]').click()
            area=page.locator('#decisionOutput [data-decision='+n+']')
            area.wait_for()
            assert area.locator('.sc-evidence [data-citation]').count()==len(facts[l,n]['evidence'])
            with page.expect_download() as box:area.locator('#decisionDownload').click()
            packet=json.loads(box.value.path().read_bytes())
            assert packet['response']==facts[l,n] and packet['arguments']==a and packet['name']==n
        form=page.locator('form[data-task=create_postral_draft]')
        form.locator('[name=id]').select_option(key)
        form.locator('[name=postral_brand]').fill('Blends')
        form.locator('[name=account]').select_option('threads')
        form.locator('[name=body]').fill('ماء Water للمراجعة')
        with page.expect_download() as box:form.locator('[type=submit]').click()
        draft=json.loads(box.value.path().read_bytes())
        assert draft['sources'][0]['id']==key and draft['approval']=='pending' and draft['draft']['body']=='ماء Water للمراجعة'
        page.locator('nav [data-page=library]').click()
        queries=[]
        def trace(req):
            if req.url==url+'call' and req.method=='POST':
                data=req.post_data_json
                if data.get('name')=='market':queries.append(data['arguments'])
        page.on('request',trace)
        market=page.locator('form[data-task=market]')
        market.locator('[name=q]').fill('   ')
        market.locator('[type=submit]').click()
        page.locator('#deskResults').get_by_text('أدخل كلمة للبحث.').wait_for()
        assert not queries,queries
        market.locator('[name=q]').fill('   ماء   ')
        market.locator('[type=submit]').click()
        page.locator('#deskResults [data-desk=more]').wait_for()
        assert len(queries)==1 and queries[0]['q']=='ماء',queries
        ok('P002_blank_0_valid_1_market_calls')
        assert not errors,errors
        ok('edge_ui_downloads_agree',len(inputs))
        ok('edge_ui_pending_draft')
        ok('edge_version',browser.version)
        browser.close()
def run(tmp,root,installed):
    db=tmp/'سجل 1.sqlite3'
    file=tmp/'mine.json'
    payload=generate()
    file.write_text(enc(payload),encoding='utf8')
    def cmd(role):
        if installed:return [str(root/('Flowstack-'+role+'.exe')),'--db',str(db)]
        return [sys.executable,'-B','-X','utf8',str(root/('cli.py' if role=='CLI' else 'app.py')),'--db',str(db)]+(['--stdio'] if role=='MCP' else [])
    def cli(*args,good=True):
        p=subprocess.run([*cmd('CLI'),*args],capture_output=True,timeout=120)
        assert p.returncode==(0 if good else 2),p.stderr
        return json.loads(p.stdout if good else p.stderr)
    t0=cli('token')
    preview=cli('ingest',file)
    assert t0==cli('token')
    assert (preview['accepted'],preview['duplicates'],[r['row'] for r in preview['rejected']])==(22,1,[23,24]),preview
    cli('ingest',file,'--receipt','mismatch','--approve',good=False)
    assert t0==cli('token')
    assert cli('ingest',file,'--receipt',preview['receipt'],'--approve')==preview
    token=cli('token')
    assert cli('ingest',file,'--approve')['duplicates']==23
    assert token==cli('token')
    ok('preview_receipt_quarantine_replay')
    def mcp(calls):
        req=[{'method':'initialize','id':1,'params':{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'independent','version':'1'}}},{'method':'notifications/initialized'}]
        for i,(n,a) in enumerate(calls,2):req.append({'method':'tools/call','id':i,'params':{'name':n,'arguments':a}})
        msgs=''.join(enc(dict(jsonrpc='2.0',**r))+'\n' for r in req)
        p=subprocess.run(cmd('MCP'),input=msgs.encode(),capture_output=True,timeout=120)
        assert p.returncode==0,p.stderr
        replies=[json.loads(x) for x in p.stdout.splitlines()]
        assert [r['id'] for r in replies]==list(range(1,len(req)))
        return [r['result'] for r in replies[1:]]
    server=subprocess.Popen(cmd('Server'),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        url=re.search('http://127.0.0.1:[0-9]+/',server.stdout.readline().decode('utf8','replace')).group()
        local=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def http(path,data=None,code=200):
            req=urllib.request.Request(url+path,enc(data).encode() if data is not None else None,headers={'Content-Type':'application/json'})
            try:r=local.open(req,timeout=120)
            except urllib.error.HTTPError as e:r=e
            with r:
                raw=r.read()
                assert r.code==code,(r.code,raw[:200])
                return json.loads(raw) if r.headers.get_content_type()=='application/json' else raw.decode()
        def call(n,a={},code=200,**other):
            return http('call',dict(**token,name=n,arguments=a,**other),code)
        inputs=[(n,dict(language=l,product=lang,as_of='2026-04-18')) for l in ('en','ar') for n in cases]
        replies=mcp(inputs+[('watch',dict(action='add',brand='Blends'))])
        assert replies[-1]['isError']
        facts={};ids=set()
        for (n,a),res in zip(inputs,replies):
            value=call(n,a)
            assert not res['isError'] and res['structuredContent']==json.loads(res['content'][0]['text'])==value==cli('call',n,enc(a)),n
            facts[a['language'],n]=value
            ids.update(value['evidence'])
        for n in cases:
            assert facts['en',n]['evidence']==facts['ar',n]['evidence']
        ok('CLI_HTTP_MCP_agreement',len(inputs)*3)
        source={i:call('get_evidence',dict(id=i))['items'][0] for i in ids}
        assert all(k==r['id'] for k,r in source.items())
        originals={(r['id'],r['observed_at']):r for r in payload['observations'][:22]}
        for record in source.values():
            raw=originals[record['raw_id'],record['observed_at']]
            assert all(record[k]==raw[k] for k in ('views','url','source','account','platform','hook','brand'))
        ok('citations_resolved',len(source))
        counts=[raw['views'] for raw in reversed(payload['observations'][:22]) if raw['kind']=='video'][:16]
        current={f'organic{n+1}':v if n!=8 else 200 for n,v in enumerate(counts)}
        ratios={f'organic{n+1}':v/statistics.median(counts[max(0,n-12):n]) for n,v in enumerate(counts) if n>=3 and n!=8}
        for l in ('ar','en'):
            d,c,i,m=[facts[l,n]['items'][0] for n in cases]
            assert [p['raw_id'] for p in d['posts']]==['organic16','organic15','organic14']
            for p in d['posts']:
                no=int(p['raw_id'][7:])
                peers=[source[key] for key in p['peers']]
                assert len(peers)==12 and all(r['age_day']==0 for r in peers)
                assert [r['raw_id'] for r in peers]==['organic'+str(j) for j in range(no-12,no)]
                assert p['baseline']==statistics.median(r['views'] for r in peers)
                assert p['experiment'] and p['uncertainty']
            assert (c['coverage'],c['scored'],len(c['raw']),len(c['relative']))==(16,12,10,10)
            assert [row['views'] for row in c['raw']]==sorted(current.values(),reverse=True)[:10]
            assert [ratios[row['raw_id']] for row in c['relative']]==sorted(ratios.values(),reverse=True)[:10]
            assert c['raw'][0]['raw_id']=='organic14' and c['patterns'][0]['counterexample']['raw_id']=='organic5'
            assert len({x['title'] for x in i['concepts'] if len(x['shots'])>=2 and x['opening']})==5
            assert len({enc(x['shots']) for x in i['concepts']})==5
            ok('unique_openings_'+l,len({x['opening'] for x in i['concepts']}))
            assert len({x['opening'] for x in i['concepts']})==5
            assert [(x['days'],x['known_start']) for x in m['ads']]==[(12,False),(10,True),(2,True)]
            assert len({s['line'] for s in m['scripts'] if s['source_id'] in ids})==3
            assert ('\u0600'<=m['caution'][0]<='\u06ff')==(l=='ar')
            report=http('weekly-'+l+'?rev='+str(token['revision'])+'&collection='+token['collection'])
            assert 'lang="'+l+'"' in report and d['posts'][0]['id'] in report
            html,md=[call('export_report',dict(language=l,format=fmt)) for fmt in ('html','markdown')]
            assert html['as_of']==md['as_of']=='2026-04-18' and html['evidence']==md['evidence']
            rich=[re.sub('<[^>]+>','',line) for line in re.findall('<li>(.*?)</li>',html['items'][0]['body'])]
            plain=[line[2:] for line in md['items'][0]['body'].splitlines() if line.startswith('- ')]
            def citations(lines):
                return {(fields[0],fields[5]) for fields in (line.split(' · ') for line in lines)}
            assert citations(rich)==citations(plain)
            assert {i for i,day in citations(plain)}==set(html['evidence'])
            assert all(day==call('get_evidence',dict(id=i))['items'][0]['date'] for i,day in citations(plain))
            ok('P025_unique_id_date_pairs_'+l,len(citations(plain)))
        groups={row['label']:row for row in call('analyze_comments')['items']}
        g=groups['purchase']
        assert g['count']==2 and g['occurrences']==40 and len(g['ids'])==20,g
        g=groups['objection']
        assert g['count']==2 and g['occurrences']==3 and g['ids']==[d['posts'][0]['id']],g
        assert {q['text'] for q in g['quotes']}=={'too expensive','غالي كثير'}
        ok('P043_repeated_quotes_counts_sources')
        ok('independent_baseline_ads_scripts_reports')
        ok('all_ranked_values_and_citation_provenance')
        assert call('diagnose',{'as_of':'2026-05-01'})['items'][0]['stale']
        assert call('diagnose',{'as_of':'2026-04-02'})['items'][0]['insufficient']
        assert not call('diagnose',{'as_of':'2026-03-31'})['evidence']
        assert all(x['hypothesis'] for x in call('ideas',{'brand':'absent'})['items'][0]['concepts'])
        ok('stale_sparse_empty')
        key=d['posts'][0]['id']
        a=dict(id=key,postral_brand='Blends',account='threads',body='هل تفضل Water؟')
        for v in [call('create_postral_draft',a),cli('call','create_postral_draft',enc(a)),mcp([('create_postral_draft',a)])[0]['structuredContent']]:
            obj=v['items'][0]
            assert obj['approval']=='pending' and obj['draft']['body']==a['body'] and obj['draft']['op']=='draft'
            assert obj['sources']==[dict(id=key,url=source[key]['url'],source=source[key]['source'])]
        assert token==cli('token')
        ok('pending_drafts_only')
        before=call('history',dict(through='2026-04-16',days=16,platform='Instagram'))
        assert before['items'][0]['count']==17 and before['items'][0]['measured']==16,before
        original9=next(k for k,x in source.items() if x['raw_id']=='organic9' and x['views']==87)
        assert original9 in before['evidence']
        out=tmp/'from_cli.html'
        python=[root/'runtime/python.exe','-I'] if installed else [sys.executable]
        subprocess.run([*python,'-B','-X','utf8',root/'report.py','--db',db,'--out',out],check=True,timeout=120)
        assert original9 in out.read_text(encoding='utf8')
        ok('temporal_counts_archived_peer_report')
        ui(url,inputs,facts,tmp,key)
        call('watch',dict(action='add',brand='Blends'),400)
        call('watch',dict(action='add',brand='Blends'),approve=True)
        call('watch',dict(action='list'),409)
        token=cli('token')
        prior=token['revision']
        states=['Test planned','جرّبنا الفكرة']
        for status in states:
            call('outcome',dict(format='Hands',status=status),approve=True)
            token=cli('token')
        saved=cli('state')['settings']
        assert saved['outcomes']['Hands']==states[-1]
        assert [(entry['revision'],entry['format'],entry['status']) for entry in saved['log']]==[(prior+j,'Hands',v) for j,v in enumerate(states,1)]
        assert all(datetime.date.fromisoformat(entry['date']) for entry in saved['log'])
        ok('P051_dated_outcomes_reopened')
        backup=tmp/'original.json'
        cli('backup',backup)
        doc=json.loads(backup.read_bytes())
        broken=tmp/'broken.json'
        corrupted=json.loads(backup.read_bytes())
        corrupted['observations'][-1]['views']=-100
        broken.write_text(enc(corrupted),encoding='utf8')
        cli('ingest',broken,'--approve',good=False)
        after=tmp/'after.json'
        cli('backup',after)
        assert json.loads(after.read_bytes())==doc and token==cli('token')
        db=tmp/'fresh.sqlite3'
        assert cli('state')['mode']=='empty'
        cli('ingest',backup,'--approve')
        assert cli('token')['collection']!=token['collection']
        restored=cli('state')['settings']
        assert restored['watch']==['Blends'] and restored['log']==saved['log']
        for n,a in inputs:
            assert cli('call',n,enc(a))==facts[a['language'],n]
        ok('stale_write_failed_restore_rollback_fresh_restore')
        if installed:
            path=tmp/'render.json'
            subprocess.run([root/'Flowstack.exe','--smoke-report',path,'--db',db],timeout=120,check=True)
            assert json.loads(path.read_bytes())['loaded']
            ok('desktop_headless_render_restored_workspace')
    finally:
        if server.poll() is None:
            for p in psutil.Process(server.pid).children(recursive=True):
                try:p.terminate()
                except psutil.NoSuchProcess:pass
            server.terminate()
            server.wait(timeout=120)
def windows(tmp,archive,revision):
    sha=digest(archive.read_bytes())
    if Path(str(archive)+'.sha256').is_file():
        assert Path(str(archive)+'.sha256').read_text().split()[0]==sha
        ok('sha256_sidecar')
    ok('archive_sha256',sha)
    unpack=tmp/'ZIP'
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        z.extractall(unpack)
    target=tmp/'Programs'/'Flowstack Installed'
    profile=tmp/'isolated'
    profile.mkdir()
    def action(name,expected,dist=unpack,rev=revision):
        p=subprocess.run([dist/(name+'.cmd'),target],cwd=dist,capture_output=True,timeout=120,
          env=dict(os.environ,LOCALAPPDATA=str(profile)))
        if expected=='blocked':assert p.returncode!=0 and target.exists()
        else:
            assert not p.returncode,p.stderr
            item=json.loads(p.stdout)
            assert item['revision']==rev and item['action']==expected,item
        ok('installer_'+expected)
    action('install','installed')
    meta=json.loads((target/'build.json').read_bytes())
    assert meta['revision']==revision and meta['product']=='Flowstack-Windows-x64'
    ok('revision',revision)
    inventory={p.relative_to(target).as_posix():digest(p.read_bytes()) for p in target.rglob('*') if p.is_file() and p.name!='build.json'}
    assert meta['files']==inventory
    ok('inventory_hashes',len(inventory))
    git_zip=tmp/'source.zip'
    subprocess.run(['git','archive','--format=zip','-o',git_zip,revision],cwd=SOURCE,check=True)
    compared=[]
    with zipfile.ZipFile(git_zip) as git:
        for rel,h in inventory.items():
            if rel.startswith('runtime/') or rel.endswith('.exe'):continue
            src={'Read me.md':'packaging/Windows.md','desktop.py':'packaging/desktop.py'}.get(rel,rel)
            assert digest(git.read(src))==h,src
            compared.append(src)
        assert git.read('packaging/install.py')==(unpack/'install.py').read_bytes()
        compared.append('packaging/install.py')
    ok('byte_identical_to_commit',compared)
    run(tmp,target,True)
    marker=target/'independent-marker.txt'
    marker.write_text('Keep')
    action('install','blocked')
    assert marker.read_text()=='Keep'
    marker.unlink()
    stores={p:digest(p.read_bytes()) for p in tmp.glob('*.sqlite3')}
    assert len(stores)==2
    action('install','upgraded')
    for path,h in stores.items():
        assert digest(path.read_bytes())==h
        value=json.loads(subprocess.check_output([target/'Flowstack-CLI.exe','--db',path,'state'],timeout=120))
        assert value['total']==20 and value['settings']['watch']==['Blends']
    action('remove','removed')
    assert not target.exists() and all(digest(p.read_bytes())==h for p,h in stores.items())
    ok('same_build_reinstall_remove_preserves_two_stores')
    if len(sys.argv)>3:
        previous=Path(sys.argv[3]).resolve()
        prior=tmp/'previous'
        prevsha=digest(previous.read_bytes())
        if Path(str(previous)+'.sha256').exists():assert prevsha==Path(str(previous)+'.sha256').read_text().split()[0]
        with zipfile.ZipFile(previous) as z:z.extractall(prior)
        rev=json.loads((prior/'Flowstack/build.json').read_bytes())['revision']
        assert revision!=rev
        ok('previous_build',dict(revision=rev,sha256=prevsha))
        action('install','installed',prior,rev)
        old=tmp/'upgrade.sqlite3'
        def prior_cli(*args):
            return json.loads(subprocess.check_output([target/'Flowstack-CLI.exe','--db',old,*args],timeout=120))
        prior_cli('ingest',tmp/'mine.json','--approve')
        prior_cli('call','watch',enc(dict(action='add',brand='Blends')),'--approve')
        before=prior_cli('state')
        fingerprint=digest(old.read_bytes())
        action('install','upgraded')
        assert digest(old.read_bytes())==fingerprint and json.loads((target/'build.json').read_bytes())==meta
        after=prior_cli('state')
        for k in ('collection','revision','total','as_of','rows','sequence','briefing'):
            assert after[k]==before[k],k
        assert before['settings']['watch']==after['settings']['watch']==['Blends']
        action('remove','removed')
        assert old.exists() and not target.exists()
        ok('upgrade_from_prior_revision_with_existing_profile')
if __name__=='__main__':
    started=time.monotonic()
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        tmp=Path(folder)
        ok('synthetic_only',True)
        ok('platform',platform.platform())
        if len(sys.argv)==1:run(tmp,SOURCE,False)
        else:windows(tmp,Path(sys.argv[1]).resolve(),sys.argv[2])
    ok('elapsed_seconds',round(time.monotonic()-started,2))
    ok('harness_sha256',digest(Path(__file__).read_bytes()))
    output='source.json' if len(sys.argv)==1 else 'windows-'+sys.argv[2][:10]+'.json'
    (HERE/output).write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
