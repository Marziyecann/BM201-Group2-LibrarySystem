import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it } from "vitest";

import { RequireAuth } from "@/auth/guards";
import { ME, renderRoutes, stubBackend } from "@/test/backend";

import { ChangePasswordPage, ResetPasswordPage } from "./PasswordPages";

const ROUTES = [
  {
    element: <RequireAuth />,
    children: [
      { path: "/parola", element: <ChangePasswordPage /> },
      { path: "/", element: <p>Ana sayfa</p> },
      { path: "/oduncler", element: <p>Ödünçlerim</p> },
    ],
  },
];

it("K-4: gecici parolali kullanici her sayfadan parola ekranina yonlendirilir", async () => {
  stubBackend({ "GET /kimlik/me/": () => [200, { ...ME, must_change_password: true }] });
  const router = renderRoutes(ROUTES, "/oduncler");
  expect(await screen.findByText("Parolanızı değiştirin")).toBeTruthy();
  expect(router.state.location.pathname).toBe("/parola");
  expect(screen.queryByText("Ödünçlerim")).toBeNull();
});

it("K-4: tekrar uyusmazsa istek gonderilmez; dogruysa parola degisir ve ana sayfaya gecilir", async () => {
  const calls = stubBackend({
    "GET /kimlik/me/": () => [200, { ...ME, must_change_password: true }],
    "POST /kimlik/password/": () => [200, ME],
  });
  renderRoutes(ROUTES, "/parola");
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("Geçici parola"), "Gecici-123");
  await user.type(screen.getByLabelText(/^Yeni parola$/), "Yeni-Parola-2026");
  await user.type(screen.getByLabelText("Yeni parola (tekrar)"), "Yeni-Parola-2025");
  await user.click(screen.getByRole("button", { name: "Parolayı değiştir" }));
  expect((await screen.findByRole("alert")).textContent).toBe("Yeni parola ile tekrarı aynı değil.");
  expect(calls.some((c) => c.path === "/kimlik/password/")).toBe(false);

  await user.clear(screen.getByLabelText("Yeni parola (tekrar)"));
  await user.type(screen.getByLabelText("Yeni parola (tekrar)"), "Yeni-Parola-2026");
  await user.click(screen.getByRole("button", { name: "Parolayı değiştir" }));
  expect(await screen.findByText("Ana sayfa")).toBeTruthy();
  expect(calls.find((c) => c.path === "/kimlik/password/")?.body).toEqual({ old_password: "Gecici-123", new_password: "Yeni-Parola-2026" });
});

it("K-5: e-postadaki baglantidaki uid ve token ile yeni parola gonderilir", async () => {
  const calls = stubBackend({
    "POST /kimlik/password-reset/confirm/": () => [200, { detail: "Parolanız değiştirildi. Yeni parolanızla giriş yapabilirsiniz." }],
  });
  renderRoutes([{ path: "/parola-sifirla/:uid/:token", element: <ResetPasswordPage /> }], "/parola-sifirla/Mw/abc-123");
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText(/^Yeni parola$/), "Yeni-Parola-2026");
  await user.type(screen.getByLabelText("Yeni parola (tekrar)"), "Yeni-Parola-2026");
  await user.click(screen.getByRole("button", { name: "Parolayı kaydet" }));
  expect(await screen.findByText(/Parolanız değiştirildi/)).toBeTruthy();
  expect(calls.at(-1)?.body).toEqual({ uid: "Mw", token: "abc-123", new_password: "Yeni-Parola-2026" });
});
