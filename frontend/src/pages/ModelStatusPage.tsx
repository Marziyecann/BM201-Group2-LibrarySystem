import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { ErrorAlert, SuccessAlert } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, Td, Th } from "@/components/ui/table";
import { api } from "@/lib/api";
import type { ModelStatusResponse, RetrainResponse } from "@/lib/types";
import { formatDate } from "@/lib/utils";

/** ML-6 Admin Model Durumu Paneli: metrikler, egitim gecmisi ve oneri modellerini yeniden egitme. */
export function ModelStatusPage() {
  const qc = useQueryClient();
  const [notice, setNotice] = useState("");

  const status = useQuery({
    queryKey: ["model-durumu"],
    queryFn: () => api<ModelStatusResponse>("/asistan/model-durumu/"),
  });

  const retrain = useMutation({
    mutationFn: () => api<RetrainResponse>("/asistan/model-durumu/yeniden-egit/", { method: "POST" }),
    onSuccess: (res) => {
      const alsDecision = typeof res.als.metrics?.decision === "string" ? res.als.metrics.decision : "";
      const knnDecision = typeof res.item_knn.metrics?.decision === "string" ? res.item_knn.metrics.decision : "";
      const summary = [
        `ALS v${res.als.version}${alsDecision ? ` (${alsDecision})` : ""}`,
        `Item-kNN v${res.item_knn.version}${knnDecision ? ` (${knnDecision})` : ""}`,
      ].join(" · ");
      setNotice(
        `Öneri modelleri yeniden eğitildi: ${summary}. (${res.recommendation_count} öneri, ${res.similar_book_count} benzer kitap)`,
      );
      qc.invalidateQueries({ queryKey: ["model-durumu"] });
    },
  });

  const recChartData = status.data?.recommender.comparison
    ? Object.entries(status.data.recommender.comparison.final).map(([name, m]) => ({
        name,
        ndcg10: Number(m.test["ndcg@10"].toFixed(4)),
        recall10: Number(m.test["recall@10"].toFixed(4)),
      }))
    : [];

  const assistantComparison = status.data?.assistant.comparison;
  const intentChartData = assistantComparison
    ? Object.keys(
        Object.values(assistantComparison.models)[0]?.test_raw.per_intent_f1 ?? {},
      ).map((intent) => {
        const tfidf = assistantComparison.models["TF-IDF + LogisticRegression"]?.test_raw.per_intent_f1[intent] ?? 0;
        const bert = assistantComparison.models["BERTurk (ONNX)"]?.test_raw.per_intent_f1[intent] ?? 0;
        return {
          intent,
          tfidf: Number(tfidf.toFixed(4)),
          berturk: Number(bert.toFixed(4)),
        };
      })
    : [];

  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Model Durumu Paneli</h1>
          <p className="text-sm text-muted-foreground">
            Öneri ve asistan modellerinin aktif sürümleri, değerlendirme metrikleri ve eğitim geçmişi.
          </p>
        </div>
        <Button disabled={retrain.isPending} onClick={() => { setNotice(""); retrain.mutate(); }}>
          {retrain.isPending ? "Eğitiliyor..." : "Öneri Modellerini Yeniden Eğit"}
        </Button>
      </div>

      {notice && <SuccessAlert>{notice}</SuccessAlert>}
      <ErrorAlert error={status.error || retrain.error} />

      {status.data && (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            {(["ALS", "ITEM_KNN"] as const).map((key) => {
              const run = status.data.recommender.active_runs[key];
              return (
                <Card key={key}>
                  <CardHeader className="pb-2">
                    <div className="flex items-center justify-between">
                      <CardTitle className="text-base">{key === "ALS" ? "ALS (Sana Önerilenler)" : "Item-kNN (Benzer Kitaplar)"}</CardTitle>
                      <Badge tone={run ? "success" : "neutral"}>{run ? `v${run.version} Aktif` : "Eğitilmedi"}</Badge>
                    </div>
                  </CardHeader>
                  <CardContent className="grid gap-1 text-sm">
                    <p>
                      <span className="text-muted-foreground">Son eğitim:</span>{" "}
                      {run ? formatDate(run.trained_at) : "—"}
                    </p>
                    <p>
                      <span className="text-muted-foreground">Kayıt sayısı:</span>{" "}
                      {key === "ALS"
                        ? `${status.data.recommender.recommendation_count} öneri`
                        : `${status.data.recommender.similar_book_count} benzerlik`}
                    </p>
                  </CardContent>
                </Card>
              );
            })}

            <Card>
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-base">Asistan Modeli (ML-5)</CardTitle>
                  <Badge tone={status.data.assistant.model_loaded ? "success" : "warning"}>
                    {status.data.assistant.model_loaded ? "Yüklü" : "Seçenek Butonları"}
                  </Badge>
                </div>
              </CardHeader>
              <CardContent className="grid gap-1 text-sm">
                <p>
                  <span className="text-muted-foreground">Aktif model:</span>{" "}
                  {status.data.assistant.active_model ?? "Yok"}
                </p>
                <p>
                  <span className="text-muted-foreground">Güven eşiği:</span>{" "}
                  {status.data.assistant.threshold ?? "—"}
                </p>
                <p className="text-xs text-muted-foreground">
                  Asistan modeli PyTorch/GPU gerektirdiği için panelden değil, eğitim ortamından güncellenir (7.5).
                </p>
              </CardContent>
            </Card>
          </div>

          {status.data.recommender.comparison && (
            <Card>
              <CardHeader>
                <CardTitle>Öneri Modelleri Karşılaştırması (Test Kümesi)</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-6 2xl:grid-cols-2">
                <Table>
                  <thead>
                    <tr>
                      <Th>Model</Th>
                      <Th>Precision@10</Th>
                      <Th>Recall@10</Th>
                      <Th>NDCG@10</Th>
                      <Th>Kapsama</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(status.data.recommender.comparison.final).map(([name, m]) => (
                      <tr key={name}>
                        <Td className="font-medium">{name}</Td>
                        <Td>{m.test["precision@10"].toFixed(4)}</Td>
                        <Td>{m.test["recall@10"].toFixed(4)}</Td>
                        <Td>{m.test["ndcg@10"].toFixed(4)}</Td>
                        <Td>%{(m.test.coverage * 100).toFixed(1)}</Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>

                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={recChartData}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="name" />
                      <YAxis />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="ndcg10" name="NDCG@10" fill="#2563eb" />
                      <Bar dataKey="recall10" name="Recall@10" fill="#16a34a" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>
          )}

          {assistantComparison && (
            <Card>
              <CardHeader>
                <CardTitle>Asistan Model Karşılaştırması ({assistantComparison.data.authors.join(", ")})</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-6 2xl:grid-cols-2">
                <Table>
                  <thead>
                    <tr>
                      <Th>Model</Th>
                      <Th>Doğrulama F1</Th>
                      <Th>Test Doğruluk</Th>
                      <Th>Test Makro F1</Th>
                      <Th>Eşik</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(assistantComparison.models).map(([name, m]) => (
                      <tr key={name}>
                        <Td className="font-medium">{name}</Td>
                        <Td>{m.validation_raw.macro_f1.toFixed(4)}</Td>
                        <Td>{m.test_raw.accuracy.toFixed(4)}</Td>
                        <Td>{m.test_raw.macro_f1.toFixed(4)}</Td>
                        <Td>{m.threshold.toFixed(2)}</Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>

                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={intentChartData}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="intent" tick={{ fontSize: 11 }} />
                      <YAxis domain={[0, 1]} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="tfidf" name="TF-IDF" fill="#2563eb" />
                      <Bar dataKey="berturk" name="BERTurk" fill="#d97706" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader>
              <CardTitle>Eğitim Geçmişi (ModelRun)</CardTitle>
            </CardHeader>
            <CardContent>
              <Table>
                <thead>
                  <tr>
                    <Th>Model</Th>
                    <Th>Sürüm</Th>
                    <Th>Durum</Th>
                    <Th>Tarih</Th>
                    <Th>Karar / Özet</Th>
                  </tr>
                </thead>
                <tbody>
                  {status.data.recommender.history.map((r) => {
                    const decision = typeof r.metrics?.decision === "string" ? r.metrics.decision : null;
                    const valNdcg =
                      r.metrics?.val && typeof r.metrics.val === "object" && "ndcg@10" in r.metrics.val
                        ? Number((r.metrics.val as Record<string, unknown>)["ndcg@10"])
                        : null;
                    return (
                      <tr key={r.id}>
                        <Td className="font-medium">{r.model_display}</Td>
                        <Td>v{r.version}</Td>
                        <Td>
                          <Badge tone={r.is_active ? "success" : "neutral"}>{r.is_active ? "Aktif" : "Pasif"}</Badge>
                        </Td>
                        <Td>{formatDate(r.trained_at)}</Td>
                        <Td className="text-xs text-muted-foreground">
                          {decision ? (
                            <div className="grid gap-0.5">
                              <span className="text-foreground">{decision}</span>
                              {valNdcg !== null && Number.isFinite(valNdcg) && (
                                <span>Doğrulama NDCG@10: {valNdcg.toFixed(4)}</span>
                              )}
                            </div>
                          ) : (
                            JSON.stringify(r.metrics)
                          )}
                        </Td>
                      </tr>
                    );
                  })}
                </tbody>
              </Table>
              {status.data.recommender.history.length === 0 && (
                <p className="text-sm text-muted-foreground">Henüz ModelRun kaydı bulunmuyor.</p>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </>
  );
}
