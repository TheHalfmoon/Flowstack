"""V2 contracts augment the immutable V1 mapping at runtime."""
import copy
SCENARIOS = {"diagnose":"Diagnose the latest three posts","competitors":"Compare raw and relative leaders",
             "ideas":"Plan five shoots","meta_ads":"Compare observed Meta ad windows"}
ALIASES = dict(zip(
    "search_intelligence inspect_post inspect_format inspect_hook inspect_brand voice_of_market list_companies find_creators get_briefing manage_watchlist manage_memory log_format_status sweep send_feedback get_whats_working get_working_formats get_brand_snapshot get_hook_examples".split(),
    "research post format hook snapshot audience companies creators briefing watch memory outcome changes feedback leaders patterns snapshot openers".split()))
PAGED=set("research leaders patterns openers audience companies creators changes hook format snapshot".split())
def string(n=128):
    return dict(type="string",minLength=1,maxLength=n)
def enum(*a): return dict(type="string",enum=list(a))
LANG=enum("en","ar")
DAY=string(10)
PAGE={"offset":dict(type="integer",minimum=0,maximum=100000000),"limit":dict(type="integer",minimum=1,maximum=100)}
def catalog(tools):
    base={x["name"]:x for x in tools}
    memory=base["memory"]["inputSchema"]
    memory["properties"]["action"]["enum"].append("delete")
    memory["allOf"]=[{"if":{"properties":{"action":{"const":"delete"}}},"then":{"required":["key"]}}]
    for name,desc in SCENARIOS.items():
        base[name]=tool(name,desc,dict(language=LANG,brand=string(),product=string(60),as_of=DAY),[],tools)
    base["get_evidence"]=tool("get_evidence","Resolve an observation including archived history",{"id":string()},["id"],tools)
    from research import definitions
    for name,(desc,fields,required) in definitions.items():
        base[name]=tool(name,desc,fields,required,tools)
    for name in PAGED:
        if name not in base:continue
        t=base[name]
        t["inputSchema"]["properties"].update(PAGE)
        t["outputSchema"]=copy.deepcopy(t["outputSchema"])
        t["outputSchema"]["properties"].update(next_offset={"type":"integer"},total={"type":"integer"})
    for name,alias in ALIASES.items():
        base[name]={**base[alias],"name":name}
    for name,t in base.items():
        t["annotations"]={"readOnlyHint":ALIASES.get(name,name) not in WRITES,"openWorldHint":False}
    return list(base.values())
WRITES={"watch_limit","simulate_delivery","archive_month","watch_alerts","watch","memory","outcome","feedback","save_brand","bookmark","record_test","remove_bookmark","save_deck","save_template"}
def tool(name,desc,fields,required,tools):
    return dict(name=name,description=desc,inputSchema={"type":"object","properties":fields,
        "required":required,"additionalProperties":False},outputSchema=copy.deepcopy(tools[0]["outputSchema"]))
