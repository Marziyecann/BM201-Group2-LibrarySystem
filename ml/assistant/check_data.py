"""Asistan verisi kontrolu: niyet adlari, sablon/cumle sayilari, tekrarlar, sablon sizintisi."""
import collections
import csv
import glob
import os
import re
import sys

d = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(__file__)
IDS = {"kitap_arama", "musaitlik", "oneri", "odunc_durumu", "ceza_sorgulama", "kurallar", "kapsam_disi"}


def norm(s, fold=False):
    s = s.replace("İ", "i").replace("I", "ı").lower()
    if fold:
        s = s.translate(str.maketrans("çğıöşü", "cgiosu"))
    s = re.sub(r"[^\w{}\s]", " ", s)
    return " ".join(s.split())


def main():
    ok = True
    templates = list(csv.DictReader(open(f"{d}/templates.csv", encoding="utf-8")))
    bad_t = [r for r in templates if r["intent"] not in IDS]
    if bad_t:
        ok = False
        print("templates bad intent", bad_t)
    dup_t = [k for k, v in collections.Counter((r["intent"], r["template"]) for r in templates).items() if v > 1]
    if dup_t:
        ok = False
        print("templates dup rows", dup_t)
    dupt_t = [k for k, v in collections.Counter(norm(r["template"]) for r in templates).items() if v > 1]
    if dupt_t:
        ok = False
        print("templates dup texts", dupt_t)
    tc = collections.Counter(r["intent"] for r in templates)
    print("templates:", len(templates), dict(tc))
    if any(not 25 <= tc[i] <= 35 for i in IDS):
        ok = False
        print("template count out of range")

    pats = []
    for r in templates:
        for fold in (False, True):
            p = (
                re.escape(norm(r["template"], fold))
                .replace(r"\{kitap\}", r"\S+(?: \S+){0,3}")
                .replace(r"\{yazar\}", r"\S+(?: \S+){0,3}")
            )
            pats.append((re.compile("^" + p + "$"), fold, r["template"]))

    sentence_files = sorted(glob.glob(f"{d}/sentences_*.csv"))
    if not sentence_files:
        print("FAIL: no sentences_*.csv found")
        sys.exit(1)

    all_sentences = []
    for path in sentence_files:
        fname = os.path.basename(path)
        expected_author = fname[len("sentences_") : -len(".csv")]
        rows = list(csv.DictReader(open(path, encoding="utf-8")))
        bad = [r for r in rows if r["intent"] not in IDS]
        if bad:
            ok = False
            print(fname, "bad intent", bad)
        dup = [k for k, v in collections.Counter((r["intent"], r["text"]) for r in rows).items() if v > 1]
        if dup:
            ok = False
            print(fname, "dup rows", dup)
        dupt = [k for k, v in collections.Counter(norm(r["text"]) for r in rows).items() if v > 1]
        if dupt:
            ok = False
            print(fname, "dup texts", dupt)
        sc = collections.Counter(r["intent"] for r in rows)
        print(f"{fname}:", len(rows), dict(sc))
        if any(sc[i] != 20 for i in IDS):
            ok = False
            print(fname, "sentence count != 20")
        if any(r["author"] != expected_author for r in rows):
            ok = False
            print(fname, "author mismatch")
        hits = [(r["text"], tp) for r in rows for rx, _fold, tp in pats if rx.match(norm(r["text"], _fold))]
        for h in sorted(set(hits)):
            print(fname, "TEMPLATE MATCH:", h)
        if hits:
            ok = False
        all_sentences.extend((fname, r) for r in rows)

    cross_dups = [k for k, v in collections.Counter(norm(r["text"]) for _, r in all_sentences).items() if v > 1]
    if cross_dups:
        print("CROSS-FILE DUPLICATE TEXTS (warning):", cross_dups)

    print("total sentences:", len(all_sentences), dict(collections.Counter(r["intent"] for _, r in all_sentences)))
    print("OK" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
