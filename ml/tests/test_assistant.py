"""ML-5 Asistan birim testleri: veri uretimi, ayirma, metrikler, kitap eslestirme ve cikarim."""
import json
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

ML_TRAINING = Path(__file__).resolve().parents[1] / "training"
if str(ML_TRAINING) not in sys.path:
    sys.path.insert(0, str(ML_TRAINING))

import assistant  # noqa: E402


def test_generate_training_data_balanced_and_clean():
    templates_path = Path(__file__).resolve().parents[1] / "assistant" / "templates.csv"
    books = [{"title": "Brave New World", "authors": "Aldous Huxley"}, {"title": "Foundation", "authors": "Isaac Asimov"}]
    tr_titles = [{"turkish_title": "Cesur Yeni Dünya"}, {"turkish_title": "Vakıf"}]
    rows = assistant.generate_training_data(templates_path, books, tr_titles, target_size=2002, seed=42)
    assert len(rows) == 2002
    counts = {intent: sum(1 for r in rows if r["intent"] == intent) for intent in assistant.INTENTS}
    assert all(c == 286 for c in counts.values())
    assert all("{kitap}" not in r["text"] and "{yazar}" not in r["text"] for r in rows)


def test_split_val_test_stratified_and_disjoint():
    rows = [
        {"intent": intent, "author": author, "text": f"{intent}_{author}_{i}"}
        for author in ("enes", "marziye")
        for intent in assistant.INTENTS
        for i in range(20)
    ]
    val, test = assistant.split_val_test(rows, seed=42)
    assert len(val) + len(test) == len(rows)
    assert {r["text"] for r in val}.isdisjoint({r["text"] for r in test})
    assert {r["intent"] for r in val} == set(assistant.INTENTS)
    assert {r["intent"] for r in test} == set(assistant.INTENTS)


def test_metrics_and_threshold_hand_computed():
    y_true = ["kitap_arama", "kitap_arama", "kurallar", "kapsam_disi"]
    y_pred = ["kitap_arama", "kurallar", "kurallar", "kapsam_disi"]
    # accuracy = 3/4 = 0.75
    m = assistant.evaluate_predictions(y_true, y_pred, intents=["kitap_arama", "kurallar", "kapsam_disi"])
    assert m["accuracy"] == 0.75
    # kitap_arama F1 = 2*1/(2*1+0+1) = 0.6667; kurallar F1 = 2*1/(2*1+1+0) = 0.6667; kapsam_disi F1 = 1.0
    assert abs(m["macro_f1"] - (0.6667 + 0.6667 + 1.0) / 3) < 0.002

    probs = np.array([
        [0.9, 0.05, 0.05],
        [0.35, 0.33, 0.32],  # low confidence -> should become kapsam_disi when th >= 0.40
        [0.05, 0.9, 0.05],
        [0.05, 0.05, 0.9],
    ])
    th, f1 = assistant.select_confidence_threshold(
        probs, ["kitap_arama", "kapsam_disi", "kurallar", "kapsam_disi"], intents=["kitap_arama", "kurallar", "kapsam_disi"]
    )
    assert th >= 0.36 and f1 == 1.0


def test_match_books_rules():
    catalog = [
        (11, "The Kite Runner", "Uçurtma Avcısı", "Khaled Hosseini"),
        (24, "Harry Potter and the Goblet of Fire", "Harry Potter ve Ateş Kadehi", "J.K. Rowling"),
        (25, "Harry Potter and the Prisoner of Azkaban", "Harry Potter ve Azkaban Tutsağı", "J.K. Rowling"),
        (99, "It", "", "Stephen King"),
    ]
    # Turkce baslik + ekler
    r1 = assistant.match_books("Uçurtma Avcısı müsait mi?", catalog)
    assert r1["status"] == "exact" and r1["matches"][0]["book_id"] == 11

    # Yazim hatasi >= 85
    r2 = assistant.match_books("Ucurtma Avcisi var mi acaba", catalog)
    assert r2["status"] == "exact" and r2["matches"][0]["book_id"] == 11

    # Eslesme yok (<85)
    r3 = assistant.match_books("xyzzzz bilinmeyen eser", catalog)
    assert r3["status"] == "none" and r3["matches"] == []

    # 4 karakterden kisa baslik: yalnizca tam eslesme
    r4 = assistant.match_books("It müsait mi?", catalog)
    assert r4["status"] == "exact" and r4["matches"][0]["book_id"] == 99
    r4_no = assistant.match_books("Itsy müsait mi?", catalog)
    assert r4_no["status"] == "none"

    # Belirsiz adaylar -> en fazla 3 secenek
    r5 = assistant.match_books("Harry Potter arıyorum", catalog)
    assert r5["status"] == "ambiguous" and 2 <= len(r5["matches"]) <= 3


def test_predictor_missing_and_loaded(tmp_path):
    assert assistant.AssistantPredictor.load_from_artifacts(tmp_path) is None

    texts = ["kitap ara", "uçurtma bul", "cezam ne kadar", "borcum var mı", "hava durumu nasıl", "kaç gün ödünç"]
    labels = ["kitap_arama", "kitap_arama", "ceza_sorgulama", "ceza_sorgulama", "kapsam_disi", "kurallar"]
    pipe = Pipeline([("tfidf", TfidfVectorizer()), ("clf", LogisticRegression(max_iter=200))])
    pipe.fit(texts, labels)
    joblib.dump(pipe, tmp_path / "assistant_tfidf.joblib")
    (tmp_path / "assistant_meta.json").write_text(
        json.dumps({"active_model": "tfidf", "threshold": 0.20, "intents": assistant.INTENTS}),
        encoding="utf-8",
    )

    pred = assistant.AssistantPredictor.load_from_artifacts(tmp_path)
    assert pred is not None
    res = pred.predict("cezam ne kadar")
    assert res["intent"] == "ceza_sorgulama" and res["understood"] is True
