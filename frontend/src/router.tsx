import { createBrowserRouter } from "react-router";

import { RequireAuth, RequireRole } from "@/auth/guards";
import { Layout } from "@/components/Layout";
import { AssistantPage } from "@/pages/AssistantPage";
import { AuditLogsPage } from "@/pages/AuditLogsPage";
import { BookDetailPage } from "@/pages/BookDetailPage";
import { CatalogPage } from "@/pages/CatalogPage";
import { CopiesPage } from "@/pages/CopiesPage";
import { FinesPage } from "@/pages/FinesPage";
import { HomePage, NotFoundPage } from "@/pages/HomePage";
import { LoansPage } from "@/pages/LoansPage";
import { LoginPage } from "@/pages/LoginPage";
import { MembersPage } from "@/pages/MembersPage";
import { ModelStatusPage } from "@/pages/ModelStatusPage";
import { MyLoansPage } from "@/pages/MyLoansPage";
import { NotificationsPage } from "@/pages/NotificationsPage";
import { RecommendationsPage } from "@/pages/RecommendationsPage";
import { ReportsPage } from "@/pages/ReportsPage";
import { ReservationsPage } from "@/pages/ReservationsPage";
import { RulesPage } from "@/pages/RulesPage";
import { SettingsPage } from "@/pages/SettingsPage";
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
          { path: "katalog", element: <CatalogPage /> },
          { path: "kitap/:id", element: <BookDetailPage /> },
          { path: "asistan", element: <AssistantPage /> },
          { path: "kurallar", element: <RulesPage /> },
          { path: "rezervasyonlar", element: <ReservationsPage /> },
          { path: "oneriler", element: <RecommendationsPage /> },
          { path: "cezalar", element: <FinesPage /> },
          { path: "bildirimler", element: <NotificationsPage /> },
          {
            element: <RequireRole roles={["Admin", "Kütüphaneci"]} />,
            children: [
              { path: "nushalar", element: <CopiesPage /> },
              { path: "odunc", element: <LoansPage /> },
              { path: "uyeler", element: <MembersPage /> },
            ],
          },
          { element: <RequireRole roles={["Üye"]} />, children: [{ path: "oduncler", element: <MyLoansPage /> }] },
          {
            element: <RequireRole roles={["Admin"]} />,
            children: [
              { path: "raporlar", element: <ReportsPage /> },
              { path: "ayarlar", element: <SettingsPage /> },
              { path: "audit-log", element: <AuditLogsPage /> },
              { path: "modeller", element: <ModelStatusPage /> },
              { path: "personel", element: <StaffPage /> },
            ],
          },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
]);
