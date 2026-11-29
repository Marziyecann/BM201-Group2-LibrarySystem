import { createBrowserRouter } from "react-router";

import { RequireAuth, RequireRole } from "@/auth/guards";
import { Layout } from "@/components/Layout";
import { HomePage, ModulePlaceholder, NotFoundPage } from "@/pages/HomePage";
import { LoansPage } from "@/pages/LoansPage";
import { LoginPage } from "@/pages/LoginPage";
import { MembersPage } from "@/pages/MembersPage";
import { MyLoansPage } from "@/pages/MyLoansPage";
import { StaffPage } from "@/pages/StaffPage";

/** Sayfa yonlendirme. Her modul kendi sayfasini buraya ve Layout'taki NAV listesine ekler. */
export const router = createBrowserRouter([
  { path: "/giris", element: <LoginPage /> },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <Layout />,
        children: [
          { index: true, element: <HomePage /> },
          { path: "katalog", element: <ModulePlaceholder title="Katalog" owner="Enes Tekneci" api="/api/katalog/books/?search=" /> },
          {
            path: "rezervasyonlar",
            element: <ModulePlaceholder title="Rezervasyonlar" owner="Marziye Can" api="/api/rezervasyon/" />,
          },
          {
            element: <RequireRole roles={["Admin", "Kütüphaneci"]} />,
            children: [
              { path: "odunc", element: <LoansPage /> },
              { path: "uyeler", element: <MembersPage /> },
            ],
          },
          { element: <RequireRole roles={["Üye"]} />, children: [{ path: "oduncler", element: <MyLoansPage /> }] },
          { element: <RequireRole roles={["Admin"]} />, children: [{ path: "personel", element: <StaffPage /> }] },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
]);
