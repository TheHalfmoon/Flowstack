"""Illustrative monthly capacity model, no vendor quotes. Run with Python 3."""
import csv, math
from pathlib import Path

def scenario(users,tier):
    # Paired demand and price sensitivities. SI GB. One user can occupy one workspace.
    load,unit,fetch,video_fraction={'low':(.5,.65,.0002,.10),'base':(1,1,.002,.25),'high':(2,1.8,.02,.5)}[tier]
    spaces=math.ceil(users/2)
    checks=spaces*10*30
    posts=math.ceil(spaces*600*load)
    videos=math.ceil(posts*video_fraction)
    reads=posts*8+users*30*40
    writes=posts*6+videos*10+checks
    gb=(posts*32000*12+videos*15000000)/1e9
    egress=(posts*150000+videos*5000000)/1e9
    cpu_seconds=videos*35+posts*.4+checks*.1
    workers=max(1,math.ceil(cpu_seconds/(30*86400*.50)))
    storage=gb*.022*unit
    bandwidth=egress*.07*unit
    media=videos*35/3600*.045*unit
    background=(posts*.4+checks*.1)/3600*.045*unit
    ai=(posts*.0015+videos*.008)*unit
    acquisition=(posts+checks)*fetch
    database=(reads+writes)/1e6*2*unit
    monitoring=(checks*.0001+spaces*.06)*unit
    fixed=(18+7*math.ceil(spaces/2000))*unit
    total=storage+bandwidth+media+background+ai+acquisition+database+monitoring+fixed
    return dict(users=users,scenario=tier,spaces=spaces,checks=checks,posts=posts,videos=videos,reads=reads,writes=writes,
                stored_GB=gb,transfer_GB=egress,cpu_hours=cpu_seconds/3600,workers=workers,storage=storage,bandwidth=bandwidth,
                media=media,background=background,inference=ai,acquisition=acquisition,db=database,monitoring=monitoring,
                fixed=fixed,total_USD=total,per_workspace=total/spaces,per_post_blended=total/posts,
                per_video_incremental=(media/videos+.008*unit+.015*.022*unit+.005*.07*unit+10*2e-6*unit),per_video_allocated=total/videos)
if __name__=='__main__':
    data=[scenario(n,t) for n in [1,10,100,1000,10000,100000] for t in ['low','base','high']]
    with Path(__file__).with_name('costs.csv').open('w',newline='') as file:
        out=csv.DictWriter(file,fieldnames=data[0]);out.writeheader()
        for row in data:out.writerow({k:round(v,7) if isinstance(v,float) else v for k,v in row.items()})
    print([(x['users'],round(x['total_USD'],2)) for x in data])
