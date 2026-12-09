import { AssistantChat } from "@/components/AssistantWidget";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

/** ML-5 Tam sayfa kütüphane asistani ekrani. */
export function AssistantPage() {
  return (
    <>
      <div className="grid gap-1">
        <h1 className="text-xl font-semibold">Kütüphane Asistanı</h1>
        <p className="text-sm text-muted-foreground">
          Doğal dilde kitap arayabilir, müsaitlik, öneri, ödünç, ceza ve kural sorularınızı sorabilirsiniz.
        </p>
      </div>
      <Card>
        <CardHeader>
          <CardTitle>Sohbet</CardTitle>
        </CardHeader>
        <CardContent>
          <AssistantChat />
        </CardContent>
      </Card>
    </>
  );
}
