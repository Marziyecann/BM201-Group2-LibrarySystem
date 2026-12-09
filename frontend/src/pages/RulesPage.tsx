import { useQuery } from "@tanstack/react-query";

import { ErrorAlert } from "@/components/feedback";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { RuleItem } from "@/lib/types";

/** Tum kullanicilar icin guncel kutuphane kurallari ekrani. */
export function RulesPage() {
  const rules = useQuery({
    queryKey: ["asistan-kurallar"],
    queryFn: () => api<{ rules: RuleItem[] }>("/asistan/kurallar/"),
  });

  return (
    <>
      <div className="grid gap-1">
        <h1 className="text-xl font-semibold">Kütüphane Kuralları</h1>
        <p className="text-sm text-muted-foreground">
          Sistemde geçerli güncel ödünç, uzatma, rezervasyon ve ceza kuralları.
        </p>
      </div>

      <ErrorAlert error={rules.error} />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {rules.data?.rules.map((item) => (
          <Card key={item.key}>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm font-medium text-muted-foreground">{item.label}</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-2xl font-semibold tabular-nums">
                {item.value} {item.unit}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>
    </>
  );
}
