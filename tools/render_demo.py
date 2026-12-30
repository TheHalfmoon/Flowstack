"""Rebuild the portable bilingual report from reviewed, public inputs only."""
import base64
import json
from pathlib import Path

from django.template.loader import render_to_string
from django.utils.translation import override
from saas.showcase import reading, edition

ROOT = Path(__file__).resolve().parents[1]


def render_demo():
    folder = ROOT/"saas/static/saas"
    css = "\n".join((folder/k).read_text(encoding="utf8") for k in ("site.css","insights.css"))
    result = ['''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer"><title>Flowstack · MedScale</title>
<style>''',css,'''
#english:checked ~ #ar,#arabic:checked ~ #en {display:none}
body{display:block}.mast-row {padding-block:1rem}
body>input{position:absolute;inset-inline-start:-200vw}
.mast label {cursor:pointer;padding:.6rem .85rem;border-radius:.6rem}
#english:checked ~ .mast label[for=english],#arabic:checked ~ .mast label[for=arabic] {background:var(--ink);color:white}
#english:focus-visible ~ .mast label[for=english],#arabic:focus-visible ~ .mast label[for=arabic]{outline:3px solid #a34410}
</style></head><body>
<input type="radio" name="lang" id="english" checked><input type="radio" name="lang" id="arabic">
<header class="mast"><div class="wrap between mast-row"><strong class="brand">Flowstack</strong>
<div class="actions"><label for="english">English</label><label lang="ar" for="arabic">العربية</label></div></div></header>''']
    for lang, direction in (("en","ltr"),("ar","rtl")):
        with override(lang):
            body = render_to_string("saas/edition.html", reading(lang, offline=True))
        for obj in edition()["drafts"]:
            if obj["language"] == lang:
                file = f'day-{obj["day"]:02d}-{lang}.json'
                source = f'download href="medscale/drafts/{file}"'
                if body.count(source) != 1:
                    raise ValueError(file)
                payload = json.dumps(obj["proposal"],ensure_ascii=False).encode()
                uri = base64.b64encode(payload).decode()
                body = body.replace(source, f'download="{file}" href="data:application/json;base64,{uri}"')
        result.append(f'<main id="{lang}" lang="{lang}" dir="{direction}">{body}</main>')
    return "".join(result)+"</body></html>\n"


if __name__=="__main__":
    import django
    django.setup()
    (ROOT/"docs/flowstack/v31/MedScale.html").write_text(render_demo(),encoding="utf8",newline="\n")
