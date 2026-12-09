import { Link, NavLink, Outlet, useNavigate } from "react-router";

import { hasRole, useLogout, useMe } from "@/auth/auth";
import { AssistantWidget } from "@/components/AssistantWidget";
import { Button } from "@/components/ui/button";
import { NotificationBell } from "@/pages/NotificationsPage";
import type { Role } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Menu: her modul kendi sayfasini buraya ekler. Rolu olmayan kullanici o maddeyi gormez. */
export const NAV: { to: string; label: string; roles: Role[] }[] = [
  { to: "/", label: "Ana sayfa", roles: ["Admin", "Kütüphaneci", "Üye"] },
  { to: "/katalog", label: "Katalog", roles: ["Admin", "Kütüphaneci", "Üye"] },
  { to: "/asistan", label: "Asistan", roles: ["Admin", "Kütüphaneci", "Üye"] },
  { to: "/kurallar", label: "Kurallar", roles: ["Admin", "Kütüphaneci", "Üye"] },
  { to: "/nushalar", label: "Nüshalar", roles: ["Admin", "Kütüphaneci"] },
  { to: "/hizli-islem", label: "Hızlı ödünç/iade", roles: ["Admin", "Kütüphaneci"] },
  { to: "/odunc", label: "Ödünç kayıtları", roles: ["Admin", "Kütüphaneci"] },
  { to: "/gecikenler", label: "Geciken ödünçler", roles: ["Admin", "Kütüphaneci"] },
  { to: "/profil", label: "Profilim", roles: ["Üye"] },
  { to: "/oduncler", label: "Ödünçlerim", roles: ["Üye"] },
  { to: "/uyeler", label: "Üyeler", roles: ["Admin", "Kütüphaneci"] },
  { to: "/rezervasyonlar", label: "Rezervasyonlar", roles: ["Admin", "Kütüphaneci", "Üye"] },
  { to: "/oneriler", label: "Öneriler", roles: ["Admin", "Kütüphaneci", "Üye"] },
  { to: "/cezalar", label: "Ceza ve borç", roles: ["Admin", "Kütüphaneci", "Üye"] },
  { to: "/bildirimler", label: "Bildirimler", roles: ["Admin", "Kütüphaneci", "Üye"] },
  { to: "/raporlar", label: "Raporlar", roles: ["Admin"] },
  { to: "/ayarlar", label: "Ayarlar", roles: ["Admin"] },
  { to: "/audit-log", label: "Audit Log", roles: ["Admin"] },
  { to: "/modeller", label: "Model Durumu", roles: ["Admin"] },
  { to: "/personel", label: "Personel", roles: ["Admin"] },
];

export function Layout() {
  const { data: me } = useMe();
  const logout = useLogout();
  const navigate = useNavigate();
  const items = NAV.filter((item) => hasRole(me, ...item.roles));

  return (
    <div className="min-h-screen md:grid md:grid-cols-[220px_1fr]">
      <aside className="border-b bg-card md:min-h-screen md:border-r md:border-b-0">
        <div className="px-5 py-4">
          <p className="text-sm font-semibold">Kütüphane</p>
          <p className="text-xs text-muted-foreground">Yönetim Sistemi</p>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-3 md:grid md:overflow-visible" aria-label="Ana menü">
          {items.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                cn("whitespace-nowrap rounded-md px-3 py-2 text-sm hover:bg-muted", isActive && "bg-muted font-medium text-primary")
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="min-w-0">
        <header className="flex items-center justify-end gap-3 border-b bg-card px-6 py-3 text-sm">
          <NotificationBell />
          <span className="text-muted-foreground">
            {me?.member?.name ?? me?.username} · {me?.roles.join(", ")}
          </span>
          <Link className="text-primary underline" to="/parola">
            Parola
          </Link>
          <Button variant="outline" size="sm" onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/giris") })}>
            Çıkış
          </Button>
        </header>
        {/* grid-cols-1 = minmax(0, 1fr): genis tablolar sayfayi tasirmaz, kendi icinde kayar */}
        <main className="mx-auto grid max-w-6xl grid-cols-1 gap-6 px-6 py-6">
          <Outlet />
        </main>
        <AssistantWidget />
      </div>
    </div>
  );
}
