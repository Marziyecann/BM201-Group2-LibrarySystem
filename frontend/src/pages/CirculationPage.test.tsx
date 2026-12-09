import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import { renderRoutes, stubBackend } from "@/test/backend";

import { CirculationPage } from "./CirculationPage";

const LOAN = {
  id: 3,
  copy: 9,
  copy_barcode: "KB000009",
  book: 1,
  book_title: "Dune",
  member: 7,
  member_name: "Ayşe",
  loan_date: "2026-11-01",
  due_date: "2026-11-15",
  return_date: "2026-12-09",
  renew_count: 0,
  status: "IADE_EDILDI",
  status_display: "İade edildi",
  is_overdue: false,
};
const SUMMARY = {
  loans: { total: 4, active: 1, overdue: 0, returned: 3, lost: 0, max_active: 5 },
  debt: { unpaid_fines: "10.00", accrued_late_fees: "0.00", total: "10.00", limit: "50.00" },
  can_borrow: true,
  blockers: [],
};
const MEMBER = { id: 7, name: "Ayşe", status: "AKTIF", status_display: "Aktif" };

const page = () => renderRoutes([{ path: "/hizli-islem", element: <CirculationPage /> }], "/hizli-islem");
const log = async () => within(await screen.findByRole("list", { name: "İşlem günlüğü" }));

it("O-5: barkodla iade gecikme cezasini ve rezervasyonu gunluge yazar, alan temizlenir", async () => {
  const calls = stubBackend({
    "POST /odunc/loans/return-by-barcode/": (body) =>
      (body as { barcode: string }).barcode === "KB000009"
        ? [200, { ...LOAN, late_fee: "48.00", reserved_for: { id: 2, member: 8, member_name: "Mehmet" } }]
        : [400, { detail: "YOK1 barkodlu bir nüsha yok." }],
  });
  page();
  const user = userEvent.setup();
  const input = screen.getByLabelText("Nüsha barkodu");
  await user.type(input, "KB000009{Enter}");
  expect(await (await log()).findByText(/Gecikme cezası yazıldı: 48,00 TL\. Nüsha rezervasyon sırasındaki Mehmet \(#8\) için ayrıldı/)).toBeTruthy();
  expect((input as HTMLInputElement).value).toBe("");
  expect(document.activeElement).toBe(input); // arka arkaya okutulabilsin

  await user.type(input, "YOK1{Enter}");
  expect(await (await log()).findByText("YOK1: YOK1 barkodlu bir nüsha yok.")).toBeTruthy();
  expect(calls.filter((c) => c.method === "POST").map((c) => c.body)).toEqual([{ barcode: "KB000009" }, { barcode: "YOK1" }]);
});

it("O-5: once uye secilir, ozeti gorulur; sonra okutulan barkod o uyeye verilir", async () => {
  const calls = stubBackend({
    "GET /uyelik/members/7/": () => [200, MEMBER],
    "GET /uyelik/members/7/summary/": () => [200, SUMMARY],
    "POST /odunc/loans/": () => [201, { ...LOAN, status: "AKTIF", return_date: null, due_date: "2026-12-23" }],
  });
  page();
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Üye no"), "7{Enter}");
  expect(await screen.findByText("Ödünç alabilir")).toBeTruthy();
  expect(screen.getByText("1 / 5")).toBeTruthy();

  const barcodes = screen.getAllByLabelText("Nüsha barkodu");
  await user.type(barcodes[1], "KB000009{Enter}");
  expect(await (await log()).findByText(/Dune \(KB000009\) Ayşe adlı üyeye verildi\. Son teslim: 23\.12\.2026\./)).toBeTruthy();
  expect(calls.find((c) => c.method === "POST")?.body).toEqual({ member: 7, barcode: "KB000009" });
});

it("O-5: odunc alamayacak uyede engeller gosterilir ve barkod alani kapali kalir", async () => {
  stubBackend({
    "GET /uyelik/members/7/": () => [200, { ...MEMBER, status: "ASKIDA", status_display: "Askıda" }],
    "GET /uyelik/members/7/summary/": () => [200, { ...SUMMARY, can_borrow: false, blockers: ["Askıdaki üye ödünç alamaz."] }],
  });
  page();
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Üye no"), "7{Enter}");
  expect(await screen.findByText("Askıdaki üye ödünç alamaz.")).toBeTruthy();
  expect((screen.getAllByLabelText("Nüsha barkodu")[1] as HTMLInputElement).disabled).toBe(true);
});
