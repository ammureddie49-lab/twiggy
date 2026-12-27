"""Conservative parsing of restrictions, separate from catalogue matching."""
import re
from .domain import norm,allergens,ALIASES,GROUPS

LEAD=r"(?:allergic to|allergies to|allergy to|allergies|allergy|intolerant to|intolerance to|cannot tolerate|cannot have|cannot eat|can t eat|can t have|can t tolerate|avoid|without|no|don t eat|dont eat|nothing with|sensitive to|exclude|free of)"
TAIL=r"(?:makes? me (?:sick|ill)|gives? me (?:hives|a rash|an upset stomach)|se allergy(?: hai)?|ki allergy(?: hai)?|allergy|intolerance|intolerant|free|nahi|mat)"
TERMS=sorted({norm(v) for v in [*ALIASES,*GROUPS,"sesame","fish","mustard seeds","mustard","vegan"]},key=len,reverse=True)
def exclusions(text):
    raw=text.casefold().replace("’","'").replace("'"," ")
    raw=re.sub(r"[-_]"," ",raw)
    raw=re.sub(r"\s+"," ",raw)
    found=set()
    def add(value):
        value=norm(value)
        if value in {"thanks","thank you","problem","worries","preference","idea","more","need","rush","hurry","spice","spicy","meat"}:return
        if not value:
            found.add("unspecified allergy");return
        for key in TERMS:
            if value==key or value.startswith(key+" "):
                found.update(allergens([key]))
                rest=value[len(key):].strip()
                if rest and rest not in {"please","allergy","allergies","products","free","intolerance"}:
                    if rest.split()[0] not in {"i","im","in","under","within","for","order","please","with","is","hai","ka","ki","se","nahi","mat","only","to","that"}:
                        add(rest)
                return
        found.add(value[:60])
    for segment in re.split(r"[.!?;\n]",raw):
        active=False
        for part in re.split(r"[,/&+]|\b(?:and|or|nor|aur|ya|also)\b",segment):
            phrase=norm(part)
            if not phrase:continue
            lead=re.search(r"\b"+LEAD+r"\b\s*(.*)",phrase)
            tail=re.search(r"\b"+TAIL+r"$",phrase)
            hinge=re.search(r"\b(\w+) (?:se|ki) allergy\b",phrase)
            if hinge:
                add(hinge[1]);active=True
            elif tail and not lead:
                before=phrase[:tail.start()].strip()
                before=re.sub(r"^(?:i am |i m |im |mujhe |i have |i have a |i have an )","",before)
                term=next((k for k in TERMS if before==k or before.endswith(" "+k)),None)
                add(term or before)
                active=True
            elif lead:
                value=lead[1]
                if not value and phrase.endswith("allergy") and phrase!="allergy":
                    value=re.sub(r"^(?:i have an? |mujhe )","",phrase[:-7].strip())
                    value=re.sub(r" (se|ki)$","",value)
                add(value);active=True
            elif active:
                if re.match(r"^(?:i |im |please |order |add |get |show |find |suggest |under |within |for |in |make |send |deliver |\d)",phrase):
                    active=False
                else:add(phrase)
    # A trailing symptom can govern a whole list ("milk and eggs make me sick").
    for m in re.finditer(r"(?:^|[.;!?])\s*([^.;!?]+?)\s+(?:make(?:s)? me (?:sick|ill)|give(?:s)? me hives|se allergy)",raw):
        for x in re.split(r"[,/&+]|\b(?:and|or|nor|aur|ya)\b",m[1]):
            item=re.sub(r"^(?:mujhe |i am |i m )","",norm(x))
            if item:add(item)
    t=norm(text)
    if re.search(r"\b(?:celiac|coeliac|lactose intolerance|lactose intolerant)\b",t):
        found.add("gluten" if "celiac" in t or "coeliac" in t else "dairy")
    for term in TERMS:
        if re.search(r"\b"+re.escape(term)+r"\s+"+TAIL+r"\b",t):
            found.update(allergens([term]))
    if re.search(r"\bvegan\b",t):found.add("vegan")
    if not found and re.search(r"\b(?:allerg\w*|intoleran\w*|makes? me sick)\b",t):
        found.add("unspecified allergy")
    return sorted(found)

