import { Navigate, Outlet, useLocation } from "react-router";

import type { Role } from "@/lib/types";

import { hasRole, useMe } from "./auth";

export const CHANGE_PASSWORD_PATH = "/parola";

/** Oturum yoksa giris sayfasina yonlendirir; girisden sonra kullanici geldigi sayfaya doner.
 * K-4: gecici parolayla giren kullanici parolasini degistirene kadar yalnizca parola ekranini gorur
 * (backend de bu sure icinde diger API isteklerine 403 dondurur). */
export function RequireAuth() {
  const { data: me, isPending } = useMe();
  const location = useLocation();
  if (isPending) return <p className="p-8 text-sm text-muted-foreground">Yükleniyor…</p>;
  if (!me) return <Navigate to="/giris" replace state={{ from: location.pathname }} />;
  if (me.must_change_password && location.pathname !== CHANGE_PASSWORD_PATH) return <Navigate to={CHANGE_PASSWORD_PATH} replace />;
  return <Outlet />;
}

/** Rol bazli sayfa erisimi (K-2). Asil kontrol backend'de; bu yalnizca menuyu ve sayfayi gizler. */
export function RequireRole({ roles }: { roles: Role[] }) {
  const { data: me } = useMe();
  if (!hasRole(me, ...roles)) {
    return (
      <div className="grid gap-2 p-2">
        <h1 className="text-lg font-semibold">Bu sayfaya erişim yetkiniz yok</h1>
        <p className="text-sm text-muted-foreground">Bu sayfa yalnızca şu roller içindir: {roles.join(", ")}.</p>
      </div>
    );
  }
  return <Outlet />;
}
