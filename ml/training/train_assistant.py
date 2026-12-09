"""ML-5 Asistan egitim ve degerlendirme scripti (TF-IDF + Lojistik Regresyon ve BERTurk -> ONNX).

Kullanim:
    python ml/training/train_assistant.py
    python ml/training/train_assistant.py --skip-berturk
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[2]
TRAINING_DIR = ROOT / "ml" / "training"
if str(TRAINING_DIR) not in sys.path:
    sys.path.insert(0, str(TRAINING_DIR))

import assistant  # noqa: E402

BERTURK_MODEL_NAME = "dbmdz/bert-base-turkish-cased"
MAX_LENGTH = 64
C_CANDIDATES = [0.1, 0.5, 1.0, 2.0, 5.0, 10.0]


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def train_tfidf(
    train_texts: list[str],
    train_labels: list[str],
    val_texts: list[str],
    val_labels: list[str],
) -> tuple[Pipeline, float, float, dict, list[dict]]:
    """Yalnizca duzenlilestirme katsayisi C'yi dogrulama kumesinde secer (7.4)."""
    t0 = time.perf_counter()
    search_log: list[dict] = []
    best_pipe = None
    best_c = 1.0
    best_val_f1 = -1.0

    for c_val in C_CANDIDATES:
        pipe = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)),
            ("clf", LogisticRegression(C=c_val, max_iter=1000, random_state=assistant.SEED)),
        ])
        pipe.fit(train_texts, train_labels)
        val_preds = pipe.predict(val_texts).tolist()
        metrics = assistant.evaluate_predictions(val_labels, val_preds)
        search_log.append({"C": c_val, "val_accuracy": metrics["accuracy"], "val_macro_f1": metrics["macro_f1"]})
        if metrics["macro_f1"] > best_val_f1:
            best_val_f1 = metrics["macro_f1"]
            best_c = c_val
            best_pipe = pipe

    # Secilen model icin sinif sirasini INTENTS ile hizala ve dogrulamada guven esigini sec.
    classes = list(best_pipe.classes_)
    raw_val_probs = best_pipe.predict_proba(val_texts)
    val_probs = np.zeros((len(val_texts), len(assistant.INTENTS)), dtype=np.float64)
    for src_idx, cls_name in enumerate(classes):
        val_probs[:, assistant.INTENTS.index(cls_name)] = raw_val_probs[:, src_idx]

    raw_val_preds = best_pipe.predict(val_texts).tolist()
    val_raw_metrics = assistant.evaluate_predictions(val_labels, raw_val_preds)
    best_th, _ = assistant.select_confidence_threshold(val_probs, val_labels)
    val_th_preds = assistant.apply_threshold(val_probs, best_th)
    val_th_metrics = assistant.evaluate_predictions(val_labels, val_th_preds)

    return (
        best_pipe,
        best_c,
        best_th,
        {
            "validation_raw": val_raw_metrics,
            "validation_thresholded": val_th_metrics,
            "fit_seconds": round(time.perf_counter() - t0, 2),
        },
        search_log,
    )


def train_and_export_berturk(
    train_texts: list[str],
    train_labels: list[str],
    val_texts: list[str],
    val_labels: list[str],
    export_dir: Path,
    epochs: int = 3,
    lr: float = 2e-5,
    batch_size: int = 16,
) -> tuple[float, dict]:
    """BERTurk ince ayari (lr=2e-5, 3 epoch) ve ONNX'e aktarma (7.4)."""
    import onnx
    import onnxruntime as ort
    import torch
    from torch.utils.data import DataLoader, TensorDataset
    from transformers import AutoModelForSequenceClassification, AutoTokenizer, get_linear_schedule_with_warmup

    t0 = time.perf_counter()
    torch.manual_seed(assistant.SEED)
    np.random.seed(assistant.SEED)

    if torch.cuda.is_available():
        device = torch.device("cuda")
    elif getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        device = torch.device("mps")
    else:
        device = torch.device("cpu")

    tokenizer = AutoTokenizer.from_pretrained(BERTURK_MODEL_NAME, use_fast=True)
    label2id = {intent: i for i, intent in enumerate(assistant.INTENTS)}
    id2label = {i: intent for i, intent in enumerate(assistant.INTENTS)}

    model = AutoModelForSequenceClassification.from_pretrained(
        BERTURK_MODEL_NAME,
        num_labels=len(assistant.INTENTS),
        id2label=id2label,
        label2id=label2id,
    ).to(device)

    enc_train = tokenizer(train_texts, padding=True, truncation=True, max_length=MAX_LENGTH, return_tensors="pt")
    y_train = torch.tensor([label2id[y] for y in train_labels], dtype=torch.long)
    train_loader = DataLoader(
        TensorDataset(enc_train["input_ids"], enc_train["attention_mask"], y_train),
        batch_size=batch_size,
        shuffle=True,
    )

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    total_steps = len(train_loader) * epochs
    scheduler = get_linear_schedule_with_warmup(optimizer, num_warmup_steps=max(1, total_steps // 10), num_training_steps=total_steps)
    use_amp = device.type == "cuda"
    scaler = torch.amp.GradScaler("cuda", enabled=use_amp)

    model.train()
    for _epoch in range(epochs):
        for input_ids, attention_mask, labels in train_loader:
            input_ids = input_ids.to(device)
            attention_mask = attention_mask.to(device)
            labels = labels.to(device)
            optimizer.zero_grad()
            with torch.amp.autocast("cuda", enabled=use_amp):
                out = model(input_ids=input_ids, attention_mask=attention_mask, labels=labels)
                loss = out.loss
            if use_amp:
                scaler.scale(loss).backward()
                scaler.step(optimizer)
                scaler.update()
            else:
                loss.backward()
                optimizer.step()
            scheduler.step()

    # ONNX aktarimi icin CPU + eval moduna al.
    model_cpu = model.to("cpu").eval()
    export_dir.mkdir(parents=True, exist_ok=True)
    onnx_path = export_dir / "model.onnx"
    tok_path = export_dir / "tokenizer.json"

    dummy = tokenizer(["kitap arıyorum"], padding="max_length", truncation=True, max_length=MAX_LENGTH, return_tensors="pt")
    torch.onnx.export(
        model_cpu,
        (dummy["input_ids"], dummy["attention_mask"]),
        str(onnx_path),
        input_names=["input_ids", "attention_mask"],
        output_names=["logits"],
        dynamic_axes={
            "input_ids": {0: "batch", 1: "seq"},
            "attention_mask": {0: "batch", 1: "seq"},
            "logits": {0: "batch"},
        },
        opset_version=17,
        dynamo=False,
    )
    # Tek dosyalik ONNX modeli olarak kaydet (harici .data dosyasi kalmasin).
    model_proto = onnx.load(str(onnx_path), load_external_data=True)
    onnx.save_model(model_proto, str(onnx_path), save_as_external_data=False)
    for extra in export_dir.glob("model.onnx.*"):
        extra.unlink(missing_ok=True)

    tokenizer.backend_tokenizer.save(str(tok_path))

    # PyTorch vs ONNX Runtime dogrulamasi + validation olasiliklari
    enc_val = tokenizer(val_texts, padding="max_length", truncation=True, max_length=MAX_LENGTH, return_tensors="pt")
    with torch.no_grad():
        pt_logits = model_cpu(input_ids=enc_val["input_ids"], attention_mask=enc_val["attention_mask"]).logits.numpy()

    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    ort_logits = session.run(
        None,
        {
            "input_ids": enc_val["input_ids"].numpy().astype(np.int64),
            "attention_mask": enc_val["attention_mask"].numpy().astype(np.int64),
        },
    )[0]
    max_onnx_diff = float(np.max(np.abs(pt_logits - ort_logits)))

    val_probs = assistant._softmax(ort_logits)
    raw_val_preds = [assistant.INTENTS[int(i)] for i in np.argmax(val_probs, axis=1)]
    val_raw_metrics = assistant.evaluate_predictions(val_labels, raw_val_preds)
    best_th, _ = assistant.select_confidence_threshold(val_probs, val_labels)
    val_th_preds = assistant.apply_threshold(val_probs, best_th)
    val_th_metrics = assistant.evaluate_predictions(val_labels, val_th_preds)

    return best_th, {
        "device": str(device),
        "epochs": epochs,
        "lr": lr,
        "max_length": MAX_LENGTH,
        "onnx_max_abs_diff": round(max_onnx_diff, 6),
        "validation_raw": val_raw_metrics,
        "validation_thresholded": val_th_metrics,
        "fit_seconds": round(time.perf_counter() - t0, 2),
    }


def _eval_predictor(predictor: assistant.AssistantPredictor, texts: list[str], y_true: list[str]) -> tuple[dict, dict]:
    probs = predictor.predict_proba(texts)
    raw_preds = [predictor.intents[int(i)] for i in np.argmax(probs, axis=1)]
    th_preds = assistant.apply_threshold(probs, predictor.threshold, predictor.intents)
    return (
        assistant.evaluate_predictions(y_true, raw_preds, predictor.intents),
        assistant.evaluate_predictions(y_true, th_preds, predictor.intents),
    )


def _write_markdown(report: dict, out_path: Path) -> None:
    lines = [
        "# Asistan Model Karşılaştırması (ML-5)",
        "",
        f"- **Tarih:** {report['date']}",
        f"- **Eğitim verisi (şablonlardan üretilen):** {report['data']['train_count']} cümle",
        f"- **Serbest cümle yazarları:** {', '.join(report['data']['authors'])} "
        f"(toplam {report['data']['free_total']}: doğrulama {report['data']['val_count']}, test {report['data']['test_count']})",
        f"- **Seçilen model:** `{report['selected']['active_model']}` (güven eşiği: `{report['selected']['threshold']}`)",
        f"- **Seçim kuralı (7.4):** Doğrulama makro F1 farkı < 0,01 ise hız ve sadelik nedeniyle TF-IDF seçilir.",
        "",
        "## Doğrulama ve Test Sonuçları",
        "",
        "| Model | Seçilen Ayar | Doğrulama Makro F1 | Test Doğruluk (Ham) | Test Makro F1 (Ham) | Eşik | Test Doğruluk (Eşikli) | Test Makro F1 (Eşikli) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, m in report["models"].items():
        val_f1 = m["validation_raw"]["macro_f1"]
        tr = m["test_raw"]
        tt = m["test_thresholded"]
        lines.append(
            f"| {name} | {m['param_summary']} | {val_f1:.4f} | {tr['accuracy']:.4f} | {tr['macro_f1']:.4f} | {m['threshold']:.2f} | {tt['accuracy']:.4f} | {tt['macro_f1']:.4f} |"
        )

    lines.extend(["", "## Niyet Bazında Test F1 (Ham)", "", "| Niyet | TF-IDF | BERTurk (ONNX) |", "|---|---:|---:|"])
    tfidf_f1 = report["models"]["TF-IDF + LogisticRegression"]["test_raw"]["per_intent_f1"]
    bert_f1 = report["models"].get("BERTurk (ONNX)", {}).get("test_raw", {}).get("per_intent_f1", {})
    for intent in assistant.INTENTS:
        b_str = f"{bert_f1[intent]:.4f}" if intent in bert_f1 else "–"
        lines.append(f"| `{intent}` | {tfidf_f1[intent]:.4f} | {b_str} |")

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Asistan modellerini egit ve ONNX'e aktar.")
    parser.add_argument("--skip-berturk", action="store_true", help="Yalnizca TF-IDF egit.")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--lr", type=float, default=2e-5)
    parser.add_argument("--batch-size", type=int, default=16)
    args = parser.parse_args()

    assistant_dir = ROOT / "ml" / "assistant"
    artifacts_dir = ROOT / "ml" / "artifacts"
    results_dir = ROOT / "ml" / "results"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)

    books_rows = _read_csv(ROOT / "ml" / "data" / "processed" / "books.csv")
    turkish_rows = _read_csv(ROOT / "ml" / "data" / "turkish_titles.csv")
    train_rows = assistant.generate_training_data(
        assistant_dir / "templates.csv",
        books_rows=books_rows,
        turkish_titles_rows=turkish_rows,
        target_size=2000,
        seed=assistant.SEED,
    )
    free_rows = assistant.load_free_sentences(assistant_dir)
    if not free_rows:
        raise SystemExit("Hata: ml/assistant/sentences_*.csv bulunamadi.")
    val_rows, test_rows = assistant.split_val_test(free_rows, seed=assistant.SEED)

    train_texts = [r["text"] for r in train_rows]
    train_labels = [r["intent"] for r in train_rows]
    val_texts = [r["text"] for r in val_rows]
    val_labels = [r["intent"] for r in val_rows]
    test_texts = [r["text"] for r in test_rows]
    test_labels = [r["intent"] for r in test_rows]

    print(f"Veri: train={len(train_rows)}, val={len(val_rows)}, test={len(test_rows)}, yazarlar={sorted({r['author'] for r in free_rows})}")

    # 1. TF-IDF + Lojistik Regresyon
    tfidf_pipe, best_c, tfidf_th, tfidf_val_info, c_search = train_tfidf(train_texts, train_labels, val_texts, val_labels)
    tfidf_path = artifacts_dir / "assistant_tfidf.joblib"
    joblib.dump(tfidf_pipe, tfidf_path)
    tfidf_pred = assistant.AssistantPredictor("tfidf", tfidf_th, assistant.INTENTS, {}, tfidf_pipeline=tfidf_pipe)
    tfidf_test_raw, tfidf_test_th = _eval_predictor(tfidf_pred, test_texts, test_labels)
    print(f"TF-IDF: C={best_c}, val_macro_f1={tfidf_val_info['validation_raw']['macro_f1']:.4f}, test_macro_f1={tfidf_test_raw['macro_f1']:.4f}, th={tfidf_th}")

    models_report = {
        "TF-IDF + LogisticRegression": {
            "param_summary": f"C={best_c}, ngram=(1,2)",
            "params": {"C": best_c, "ngram_range": [1, 2]},
            "search_log": c_search,
            "threshold": tfidf_th,
            **tfidf_val_info,
            "test_raw": tfidf_test_raw,
            "test_thresholded": tfidf_test_th,
        }
    }

    active_model = "tfidf"
    active_threshold = tfidf_th

    # 2. BERTurk + ONNX
    if not args.skip_berturk:
        bert_dir = artifacts_dir / "assistant_berturk"
        bert_th, bert_val_info = train_and_export_berturk(
            train_texts,
            train_labels,
            val_texts,
            val_labels,
            bert_dir,
            epochs=args.epochs,
            lr=args.lr,
            batch_size=args.batch_size,
        )
        # ONNX yukleyip test kumesini tek kez olc.
        import onnxruntime as ort
        from tokenizers import Tokenizer

        tok = Tokenizer.from_file(str(bert_dir / "tokenizer.json"))
        tok.enable_truncation(max_length=MAX_LENGTH)
        tok.enable_padding(length=MAX_LENGTH)
        sess = ort.InferenceSession(str(bert_dir / "model.onnx"), providers=["CPUExecutionProvider"])
        bert_pred = assistant.AssistantPredictor("berturk_onnx", bert_th, assistant.INTENTS, {}, onnx_session=sess, tokenizer=tok)
        bert_test_raw, bert_test_th = _eval_predictor(bert_pred, test_texts, test_labels)

        models_report["BERTurk (ONNX)"] = {
            "param_summary": f"lr={args.lr}, epochs={args.epochs}",
            "params": {"model": BERTURK_MODEL_NAME, "lr": args.lr, "epochs": args.epochs, "max_length": MAX_LENGTH},
            "threshold": bert_th,
            **bert_val_info,
            "test_raw": bert_test_raw,
            "test_thresholded": bert_test_th,
        }
        print(f"BERTurk: val_macro_f1={bert_val_info['validation_raw']['macro_f1']:.4f}, test_macro_f1={bert_test_raw['macro_f1']:.4f}, th={bert_th}, onnx_diff={bert_val_info['onnx_max_abs_diff']}")

        # Model secimi (7.4): fark >= 0.01 (1 puan) ise BERTurk secilir, yoksa TF-IDF.
        if (bert_val_info["validation_raw"]["macro_f1"] - tfidf_val_info["validation_raw"]["macro_f1"]) >= 0.01:
            active_model = "berturk_onnx"
            active_threshold = bert_th

    now_iso = datetime.now(timezone.utc).isoformat()
    meta = {
        "version": 1,
        "trained_at": now_iso,
        "active_model": active_model,
        "threshold": active_threshold,
        "max_length": MAX_LENGTH,
        "intents": assistant.INTENTS,
        "authors_included": sorted({r["author"] for r in free_rows if r["author"]}),
        "selection_rule": "validation_macro_f1_margin_0.01",
    }
    (artifacts_dir / "assistant_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    comparison = {
        "date": datetime.now(timezone.utc).date().isoformat(),
        "data": {
            "train_count": len(train_rows),
            "free_total": len(free_rows),
            "val_count": len(val_rows),
            "test_count": len(test_rows),
            "authors": sorted({r["author"] for r in free_rows if r["author"]}),
        },
        "selected": {
            "active_model": active_model,
            "threshold": active_threshold,
        },
        "models": models_report,
    }
    (results_dir / "assistant_comparison.json").write_text(
        json.dumps(comparison, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _write_markdown(comparison, results_dir / "assistant_comparison.md")
    print(f"Secilen aktif model: {active_model} (esik={active_threshold})")


if __name__ == "__main__":
    main()
