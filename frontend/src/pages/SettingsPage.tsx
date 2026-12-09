import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";

import { ErrorAlert, SuccessAlert } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { api } from "@/lib/api";
import type { SettingItem } from "@/lib/types";

/** Y-1 ayarlar ekrani (yalnizca Admin). Tablo 9'daki is kurali degerlerini gunceller. */
export function SettingsPage() {
  const qc = useQueryClient();
  const [values, setValues] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");

  const list = useQuery({
    queryKey: ["settings"],
    queryFn: () => api<SettingItem[]>("/yonetim/settings/"),
  });

  useEffect(() => {
    if (list.data) {
      const next: Record<string, string> = {};
      for (const item of list.data) next[item.key] = item.value;
      setValues(next);
    }
  }, [list.data]);

  const save = useMutation({
    mutationFn: (payload: Record<string, string>) =>
      api<SettingItem[]>("/yonetim/settings/", { method: "PATCH", body: payload }),
    onSuccess: (updated) => {
      qc.setQueryData(["settings"], updated);
      setNotice("Ayarlar kaydedildi ve değişiklikler audit log'a işlendi.");
    },
  });

  function submit(e: FormEvent) {
    e.preventDefault();
    setNotice("");
    save.mutate(values);
  }

  function resetDefaults() {
    if (!list.data) return;
    const defaults: Record<string, string> = {};
    for (const item of list.data) defaults[item.key] = item.default;
    setValues(defaults);
    setNotice("");
  }

  return (
    <>
      <h1 className="text-xl font-semibold">Sistem ayarları</h1>
      <Card>
        <CardHeader>
          <CardTitle>İş kuralı parametreleri</CardTitle>
          <p className="text-sm text-muted-foreground">
            Ödünç süresi, limit, ceza oranları ve rezervasyon kuralları buradan yönetilir. Yapılan her değişiklik audit log'a kaydedilir.
          </p>
        </CardHeader>
        <CardContent className="grid gap-4">
          <ErrorAlert error={list.error ?? save.error} />
          {notice && <SuccessAlert>{notice}</SuccessAlert>}

          {list.isLoading ? (
            <p className="text-sm text-muted-foreground">Yükleniyor…</p>
          ) : (
            <form className="grid gap-4" onSubmit={submit}>
              <div className="grid gap-4 sm:grid-cols-2">
                {list.data?.map((item) => (
                  <Label key={item.key}>
                    <span>
                      {item.label} <span className="text-xs font-normal text-muted-foreground">({item.unit})</span>
                    </span>
                    <Input
                      id={`setting-${item.key}`}
                      type="number"
                      step={item.value_type === "decimal" ? "0.5" : "1"}
                      min="0"
                      required
                      value={values[item.key] ?? item.value}
                      onChange={(e) => setValues({ ...values, [item.key]: e.target.value })}
                    />
                    <span className="text-xs font-normal text-muted-foreground">
                      Varsayılan: {item.default} {item.unit}
                    </span>
                  </Label>
                ))}
              </div>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={save.isPending}>
                  Değişiklikleri kaydet
                </Button>
                <Button type="button" variant="outline" onClick={resetDefaults}>
                  Varsayılanları doldur
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>
    </>
  );
}
