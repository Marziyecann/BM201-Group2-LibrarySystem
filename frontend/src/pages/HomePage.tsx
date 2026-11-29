import { Link } from "react-router";

import { hasRole, useMe } from "@/auth/auth";
import { NAV } from "@/components/Layout";
import { Card, CardContent } from "@/components/ui/card";

export function HomePage() {
  const { data: me } = useMe();
  const links = NAV.filter((n) => n.to !== "/" && hasRole(me, ...n.roles));
  const suspended = me?.member?.status === "ASKIDA";

  return (
    <>
      <div className="grid gap-1">
        <h1 className="text-xl font-semibold">Hoş geldiniz{me?.member ? `, ${me.member.name}` : ""}</h1>
        <p className="text-sm text-muted-foreground">Rolünüz: {me?.roles.join(", ")}</p>
      </div>
      {suspended && (
        <p className="rounded-md border border-warning/40 bg-warning/10 px-3 py-2 text-sm">
          Üyeliğiniz askıda. Askıdaki üye ödünç alamaz, süre uzatamaz ve rezervasyon yapamaz.
        </p>
      )}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {links.map((n) => (
          <Link key={n.to} to={n.to}>
            <Card className="transition-colors hover:border-primary/50">
              <CardContent className="font-medium">{n.label}</CardContent>
            </Card>
          </Link>
        ))}
      </div>
    </>
  );
}

/** Henuz arayuzu yazilmamis modul sayfalari icin yer tutucu. Sahibi kendi sayfasini yazinca degistirir. */
export function ModulePlaceholder({ title, owner, api }: { title: string; owner: string; api: string }) {
  return (
    <div className="grid gap-2">
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="text-sm text-muted-foreground">
        Bu ekran {owner} tarafından eklenecek. Backend API'si hazır: <code>{api}</code>
      </p>
    </div>
  );
}

export function NotFoundPage() {
  return (
    <div className="grid gap-2">
      <h1 className="text-xl font-semibold">Sayfa bulunamadı</h1>
      <Link className="text-sm text-primary underline" to="/">
        Ana sayfaya dön
      </Link>
    </div>
  );
}
