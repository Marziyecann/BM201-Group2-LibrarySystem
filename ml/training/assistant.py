"""ML-5 Asistan egitimi, degerlendirme, kitap adi eslestirme ve cikarim kodu.

Egitim (train_assistant.py), testler (ml/tests/test_assistant.py) ve web uygulamasi
(backend/asistan/services.py) ayni kodu kullanir. Calisma aninda PyTorch veya
Transformers gerektirmez; yalnizca scikit-learn/joblib veya ONNX Runtime + tokenizers
kullanir.
"""
from __future__ import annotations

import csv
import glob
import json
import os
import random
import re
from pathlib import Path
from typing import Iterable

import joblib
import numpy as np
from rapidfuzz import fuzz

INTENTS = [
    "kitap_arama",
    "musaitlik",
    "oneri",
    "odunc_durumu",
    "ceza_sorgulama",
    "kurallar",
    "kapsam_disi",
]
SEED = 42
_TR_FOLD = str.maketrans("çğıöşü", "cgiosu")

# Niyet kaliplari ve baglaclar: kitap adi cikarmada mesajdan temizlenir (oneri raporu 7.4).
_STOP_PHRASES = [
    r"kütüphanede\s+var\s+mı",
    r"kutuphanede\s+var\s+mi",
    r"ödünç\s+alabilir\s+miyim",
    r"odunc\s+alabilir\s+miyim",
    r"ödünç\s+alınabilir\s+mi",
    r"odunc\s+alinabilir\s+mi",
    r"müsait\s+mi(?:dir)?",
    r"musait\s+mi(?:dir)?",
    r"uygun\s+mu(?:dur)?",
    r"rafta\s+mı",
    r"rafta\s+mi",
    r"boşta\s+mı",
    r"bosta\s+mi",
    r"var\s+mı(?:dır)?",
    r"var\s+mi(?:dir)?",
    r"buna\s+benzer",
    r"bunun\s+gibi",
    r"adlı\s+kitabı?",
    r"adli\s+kitabi?",
    r"isimli\s+kitabı?",
    r"isimli\s+kitabi?",
]

_STOP_WORDS = {
    "acaba", "adli", "adlı", "alabilir", "alinabilir", "almak", "ara", "ariyorum",
    "arıyorum", "bana", "benzer", "benzeri", "bir", "bosta", "boşta", "bu", "bul",
    "bulabilir", "bulunuyor", "ceza", "cezasi", "cezası", "da", "de", "durumu",
    "edecek", "eder", "ediyor", "gibi", "gore", "göre", "goster", "göster", "hakkinda",
    "hakkında", "hangi", "icinde", "içinde", "icin", "için", "ile", "isimli", "istiyorum",
    "istiyom", "kac", "kaç", "katalogda", "kitab", "kitabi", "kitabı", "kitabini",
    "kitabını", "kitap", "kitaplar", "kitaplari", "kitapları", "kutuphanede",
    "kütüphanede", "listele", "lutfen", "lütfen", "mi", "midir", "misiniz", "miyim",
    "mu", "mudur", "musait", "müsait", "mı", "mıdır", "mü", "müdür", "ne", "nerede",
    "odunc", "ödünç", "olan", "olur", "oner", "öner", "oneri", "öneri", "onerir",
    "önerir", "rafta", "roman", "romani", "romanı", "serisi", "serisinin", "sistemde",
    "sor", "sormak", "su", "şu", "tarzda", "tarzi", "uygun", "var", "ve", "ya",
    "yardim", "yardım", "yazar", "yazarin", "yazarın", "yazarinin", "yazarının",
}


def norm_tr(text: str, fold: bool = False) -> str:
    """Turkce kucuk harfe cevirir; fold=True ise aksanlari kaldirir ve noktalama temizler."""
    s = (text or "").replace("İ", "i").replace("I", "ı").lower()
    if fold:
        s = s.translate(_TR_FOLD)
    s = re.sub(r"[^\w\s]", " ", s)
    return " ".join(s.split())


def _case_variant(text: str, rng: random.Random) -> str:
    """Egitim cumlelerine gercekci yazim cesitliligi katar (kucuk harf / Turkce karaktersiz)."""
    mode = rng.random()
    if mode < 0.25:
        return text.replace("İ", "i").replace("I", "ı").lower()
    if mode < 0.40:
        return text.replace("İ", "i").replace("I", "ı").lower().translate(_TR_FOLD)
    return text


def generate_training_data(
    templates_path: str | Path,
    books_rows: Iterable[dict] | None = None,
    turkish_titles_rows: Iterable[dict] | None = None,
    target_size: int = 2000,
    seed: int = SEED,
) -> list[dict]:
    """templates.csv sablonlarindan katalog kitaplari/yazarlari ile ~2000 egitim cumlesi uretir."""
    rng = random.Random(seed)
    with open(templates_path, encoding="utf-8") as f:
        templates = list(csv.DictReader(f))

    by_intent: dict[str, list[str]] = {intent: [] for intent in INTENTS}
    for row in templates:
        if row["intent"] in by_intent:
            by_intent[row["intent"]].append(row["template"])

    tr_titles = [r["turkish_title"].strip() for r in (turkish_titles_rows or []) if r.get("turkish_title", "").strip()]
    en_titles: list[str] = []
    authors: list[str] = []
    seen_authors: set[str] = set()
    for r in (books_rows or []):
        title = (r.get("title") or "").strip()
        if title:
            en_titles.append(title)
        for a in (r.get("authors") or "").split(","):
            name = a.strip()
            if name and name not in seen_authors:
                seen_authors.add(name)
                authors.append(name)

    if not tr_titles:
        tr_titles = ["Uçurtma Avcısı", "Cesur Yeni Dünya", "Vakıf", "Da Vinci Şifresi"]
    if not en_titles:
        en_titles = ["The Kite Runner", "The Hobbit", "Brave New World", "Foundation"]
    if not authors:
        authors = ["Khaled Hosseini", "George Orwell", "Aldous Huxley", "Isaac Asimov"]

    per_intent = max(1, round(target_size / len(INTENTS)))
    extras = ["", " lütfen", " acaba", "?"]
    prefixes = ["", "merhaba, ", "bir sorum var: "]

    dataset: list[dict] = []
    for intent in INTENTS:
        tmpl_list = by_intent[intent]
        if not tmpl_list:
            continue
        for i in range(per_intent):
            tmpl = tmpl_list[i % len(tmpl_list)]
            use_tr = rng.random() < 0.50
            book = rng.choice(tr_titles) if use_tr else rng.choice(en_titles)
            author = rng.choice(authors)
            text = tmpl.replace("{kitap}", book).replace("{yazar}", author)
            if "{kitap}" not in tmpl and "{yazar}" not in tmpl and i >= len(tmpl_list):
                text = f"{rng.choice(prefixes)}{text}{rng.choice(extras)}".strip()
            text = _case_variant(text, rng)
            dataset.append({"intent": intent, "text": text})

    rng.shuffle(dataset)
    return dataset


def load_free_sentences(assistant_dir: str | Path) -> list[dict]:
    """Klasordeki tum sentences_*.csv dosyalarini deterministik sirada yukler."""
    rows: list[dict] = []
    for path in sorted(glob.glob(str(Path(assistant_dir) / "sentences_*.csv"))):
        with open(path, encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("intent") in INTENTS and row.get("text", "").strip():
                    rows.append({
                        "intent": row["intent"].strip(),
                        "text": row["text"].strip(),
                        "author": (row.get("author") or "").strip(),
                    })
    return rows


def split_val_test(rows: list[dict], val_ratio: float = 240 / 560, seed: int = SEED) -> tuple[list[dict], list[dict]]:
    """Serbest cumleleri (intent, author) bazinda katmanli olarak dogrulama ve test kumesine ayirir."""
    rng = random.Random(seed)
    strata: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        key = (row["intent"], row.get("author", ""))
        strata.setdefault(key, []).append(row)

    val_rows: list[dict] = []
    test_rows: list[dict] = []
    for key in sorted(strata):
        bucket = list(strata[key])
        rng.shuffle(bucket)
        n_val = max(1, round(len(bucket) * val_ratio)) if len(bucket) > 1 else 0
        val_rows.extend(bucket[:n_val])
        test_rows.extend(bucket[n_val:])

    rng.shuffle(val_rows)
    rng.shuffle(test_rows)
    return val_rows, test_rows


def evaluate_predictions(y_true: list[str], y_pred: list[str], intents: list[str] = INTENTS) -> dict:
    """Dogruluk, makro F1 ve niyet bazinda F1 skorlarini hesaplar."""
    n = len(y_true)
    accuracy = sum(t == p for t, p in zip(y_true, y_pred)) / n if n else 0.0
    per_intent: dict[str, float] = {}
    for intent in intents:
        tp = sum(1 for t, p in zip(y_true, y_pred) if t == intent and p == intent)
        fp = sum(1 for t, p in zip(y_true, y_pred) if t != intent and p == intent)
        fn = sum(1 for t, p in zip(y_true, y_pred) if t == intent and p != intent)
        denom = 2 * tp + fp + fn
        per_intent[intent] = (2 * tp / denom) if denom > 0 else 0.0
    macro_f1 = sum(per_intent.values()) / len(intents) if intents else 0.0
    return {
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_intent_f1": {k: round(v, 4) for k, v in per_intent.items()},
        "count": n,
    }


def apply_threshold(probs: np.ndarray, threshold: float, intents: list[str] = INTENTS) -> list[str]:
    """Olasilik matrisine guven esigi uygular; esik altindaki tahminler kapsam_disi olur."""
    out: list[str] = []
    for row in probs:
        idx = int(np.argmax(row))
        conf = float(row[idx])
        if conf < threshold:
            out.append("kapsam_disi")
        else:
            out.append(intents[idx])
    return out


def select_confidence_threshold(
    probs: np.ndarray, y_true: list[str], intents: list[str] = INTENTS
) -> tuple[float, float]:
    """Dogrulama kumesinde makro F1'i en yuksek yapan guven esigini secer (7.4)."""
    best_th = 0.35
    best_f1 = -1.0
    for step in range(20, 91, 2):
        th = round(step / 100.0, 2)
        preds = apply_threshold(probs, th, intents)
        score = evaluate_predictions(y_true, preds, intents)["macro_f1"]
        if score > best_f1:
            best_f1 = score
            best_th = th
    return best_th, round(best_f1, 4)


def extract_book_query(message: str) -> str:
    """Mesajdan niyet kaliplarini ve baglaclari cikararak kitap/yazar aday ifadesini dondurur."""
    text = message or ""
    for pat in _STOP_PHRASES:
        text = re.sub(pat, " ", text, flags=re.IGNORECASE)
    cleaned = norm_tr(text, fold=True)
    tokens = [tok for tok in cleaned.split() if tok not in _STOP_WORDS]
    return " ".join(tokens)


def match_books(
    message: str,
    catalog_books: Iterable[tuple[int, str, str, str]],
    threshold: float = 85.0,
    max_suggestions: int = 3,
    close_margin: float = 5.0,
) -> dict:
    """Mesajdaki ifadeyi katalog kitap basliklariyla rapidfuzz kullanarak eslestirir (7.4).

    Kurallar:
    - Yalnizca skoru >= 85 olan eslesmeler kabul edilir.
    - 4 karakterden kisa basliklar icin tam eslesme aranir.
    - Ilk iki aday birbirine yakinsa (<= close_margin) en fazla 3 secenek sunulur.
    """
    q_norm = extract_book_query(message)
    if not q_norm:
        return {"status": "none", "query": "", "matches": []}

    q_tokens = q_norm.split()
    hits: list[dict] = []

    for book_id, title, turkish_title, _authors in catalog_books:
        best_score = 0.0
        best_len_diff = 9999
        for cand in (title, turkish_title):
            if not cand:
                continue
            c_norm = norm_tr(cand, fold=True)
            if not c_norm:
                continue
            if len(c_norm) < 4:
                # 4 karakterden kisa basliklarda yalnizca tam eslesme kabul edilir (7.4).
                if q_norm == c_norm or (len(q_tokens) <= 2 and c_norm in q_tokens):
                    score = 100.0
                else:
                    score = 0.0
            else:
                if len(q_norm) < 4:
                    score = float(fuzz.ratio(q_norm, c_norm))
                else:
                    score = float(max(fuzz.ratio(q_norm, c_norm), fuzz.WRatio(q_norm, c_norm)))
            if score >= threshold:
                diff = abs(len(c_norm) - len(q_norm))
                if score > best_score or (score == best_score and diff < best_len_diff):
                    best_score = score
                    best_len_diff = diff
        if best_score >= threshold:
            hits.append({
                "book_id": int(book_id),
                "title": title,
                "turkish_title": turkish_title or "",
                "score": round(best_score, 2),
                "_diff": best_len_diff,
            })

    hits.sort(key=lambda h: (-h["score"], h["_diff"], h["book_id"]))
    for h in hits:
        h.pop("_diff", None)

    if not hits:
        return {"status": "none", "query": q_norm, "matches": []}
    if len(hits) == 1:
        return {"status": "exact", "query": q_norm, "matches": hits[:1]}
    if hits[0]["score"] == 100.0 and hits[1]["score"] < 100.0:
        return {"status": "exact", "query": q_norm, "matches": hits[:1]}
    if (hits[0]["score"] - hits[1]["score"]) <= close_margin:
        return {"status": "ambiguous", "query": q_norm, "matches": hits[:max_suggestions]}
    return {"status": "exact", "query": q_norm, "matches": hits[:1]}


def _softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits, axis=-1, keepdims=True)
    exp = np.exp(shifted)
    return exp / np.sum(exp, axis=-1, keepdims=True)


class AssistantPredictor:
    """TF-IDF (joblib) veya BERTurk (ONNX Runtime) ile calisan birlesik asistan tahmincisi."""

    def __init__(
        self,
        model_type: str,
        threshold: float,
        intents: list[str],
        meta: dict,
        tfidf_pipeline=None,
        onnx_session=None,
        tokenizer=None,
    ):
        self.model_type = model_type
        self.threshold = float(threshold)
        self.intents = list(intents)
        self.meta = meta
        self._tfidf = tfidf_pipeline
        self._onnx = onnx_session
        self._tokenizer = tokenizer

    @classmethod
    def load_from_artifacts(cls, artifacts_dir: str | Path) -> "AssistantPredictor | None":
        adir = Path(artifacts_dir)
        meta_path = adir / "assistant_meta.json"
        if not meta_path.exists():
            return None
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        model_type = meta.get("active_model", "tfidf")
        threshold = float(meta.get("threshold", 0.35))
        intents = meta.get("intents", INTENTS)

        if model_type == "berturk_onnx":
            onnx_path = adir / "assistant_berturk" / "model.onnx"
            tok_path = adir / "assistant_berturk" / "tokenizer.json"
            if onnx_path.exists() and tok_path.exists():
                import onnxruntime as ort
                from tokenizers import Tokenizer

                session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
                tokenizer = Tokenizer.from_file(str(tok_path))
                max_len = int(meta.get("max_length", 64))
                tokenizer.enable_truncation(max_length=max_len)
                tokenizer.enable_padding(length=max_len)
                return cls(
                    model_type="berturk_onnx",
                    threshold=threshold,
                    intents=intents,
                    meta=meta,
                    onnx_session=session,
                    tokenizer=tokenizer,
                )

        tfidf_path = adir / "assistant_tfidf.joblib"
        if tfidf_path.exists():
            pipeline = joblib.load(tfidf_path)
            return cls(
                model_type="tfidf",
                threshold=threshold,
                intents=intents,
                meta=meta,
                tfidf_pipeline=pipeline,
            )
        return None

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        if self.model_type == "tfidf":
            raw_probs = self._tfidf.predict_proba(texts)
            classes = list(self._tfidf.classes_)
            if classes == self.intents:
                return raw_probs
            aligned = np.zeros((len(texts), len(self.intents)), dtype=np.float64)
            for src_idx, cls_name in enumerate(classes):
                if cls_name in self.intents:
                    aligned[:, self.intents.index(cls_name)] = raw_probs[:, src_idx]
            return aligned

        encodings = self._tokenizer.encode_batch(texts)
        input_ids = np.array([e.ids for e in encodings], dtype=np.int64)
        attention_mask = np.array([e.attention_mask for e in encodings], dtype=np.int64)
        inputs = {"input_ids": input_ids, "attention_mask": attention_mask}
        input_names = {i.name for i in self._onnx.get_inputs()}
        if "token_type_ids" in input_names:
            inputs["token_type_ids"] = np.array([e.type_ids for e in encodings], dtype=np.int64)
        logits = self._onnx.run(None, inputs)[0]
        return _softmax(logits)

    def predict(self, text: str) -> dict:
        probs_row = self.predict_proba([text])[0]
        best_idx = int(np.argmax(probs_row))
        raw_intent = self.intents[best_idx]
        confidence = float(probs_row[best_idx])
        understood = raw_intent != "kapsam_disi" and confidence >= self.threshold
        final_intent = raw_intent if confidence >= self.threshold else "kapsam_disi"
        return {
            "intent": final_intent,
            "raw_intent": raw_intent,
            "confidence": round(confidence, 4),
            "understood": understood,
            "probs": {intent: round(float(probs_row[i]), 4) for i, intent in enumerate(self.intents)},
        }
