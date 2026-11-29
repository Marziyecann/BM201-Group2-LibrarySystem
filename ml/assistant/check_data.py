"""Asistan verisi kontrolu: niyet adlari, sablon/cumle sayilari, tekrarlar, sablon sizintisi."""
import csv, re, sys, collections, unicodedata
d = sys.argv[1] if len(sys.argv) > 1 else __import__("os").path.dirname(__file__)  # varsayilan: bu klasor
IDS = {"kitap_arama","musaitlik","oneri","odunc_durumu","ceza_sorgulama","kurallar","kapsam_disi"}
def norm(s, fold=False):
    s = s.replace("İ","i").replace("I","ı").lower()
    if fold:
        s = s.translate(str.maketrans("çğıöşü","cgiosu"))
    s = re.sub(r"[^\w{}\s]", " ", s)
    return " ".join(s.split())
ok = True
t = list(csv.DictReader(open(f"{d}/templates.csv", encoding="utf-8")))
s = list(csv.DictReader(open(f"{d}/sentences_enes.csv", encoding="utf-8")))
for name, rows, key in (("templates", t, "template"), ("sentences", s, "text")):
    bad = [r for r in rows if r["intent"] not in IDS]
    if bad: ok = False; print(name, "bad intent", bad)
    dup = [k for k, v in collections.Counter((r["intent"], r[key]) for r in rows).items() if v > 1]
    if dup: ok = False; print(name, "dup rows", dup)
    dupt = [k for k, v in collections.Counter(norm(r[key]) for r in rows).items() if v > 1]
    if dupt: ok = False; print(name, "dup texts", dupt)
tc = collections.Counter(r["intent"] for r in t); sc = collections.Counter(r["intent"] for r in s)
print("templates:", len(t), dict(tc)); print("sentences:", len(s), dict(sc))
if any(not 25 <= tc[i] <= 35 for i in IDS): ok = False; print("template count out of range")
if any(sc[i] != 20 for i in IDS): ok = False; print("sentence count != 20")
if any(r["author"] != "enes" for r in s): ok = False; print("author mismatch")
# trivial slot filling: slot = 1..4 tokens, compared with and without diacritic folding
pats = []
for r in t:
    for fold in (False, True):
        p = re.escape(norm(r["template"], fold)).replace(r"\{kitap\}", r"\S+(?: \S+){0,3}").replace(r"\{yazar\}", r"\S+(?: \S+){0,3}")
        pats.append((re.compile("^" + p + "$"), fold, r["template"]))
hits = [(r["text"], tp) for r in s for rx, fold, tp in pats if rx.match(norm(r["text"], fold))]
for h in sorted(set(hits)): print("TEMPLATE MATCH:", h)
if hits: ok = False
print("OK" if ok else "FAIL")
