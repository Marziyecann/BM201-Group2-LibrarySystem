import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { expect, it, vi } from "vitest";

import { LoginPage } from "./LoginPage";

/** /me -> 403 (oturum yok), /csrf -> cerez, /login -> verilen yanit */
function stubBackend(loginStatus: number, loginBody: unknown) {
  const fetchMock = vi.fn(async (url: URL, _init?: RequestInit) => {
    if (url.pathname.endsWith("/kimlik/me/")) return new Response(JSON.stringify({ detail: "Kimlik bilgileri verilmedi." }), { status: 403 });
    if (url.pathname.endsWith("/kimlik/csrf/")) {
      document.cookie = "csrftoken=tok";
      return new Response("{}", { status: 200 });
    }
    return new Response(JSON.stringify(loginBody), { status: loginStatus });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderLogin() {
  const router = createMemoryRouter(
    [
      { path: "/giris", element: <LoginPage /> },
      { path: "/", element: <p>Ana sayfa</p> },
    ],
    { initialEntries: ["/giris"] },
  );
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

async function fillAndSubmit(password = "Kutuphane-2026") {
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText(/Kullanıcı adı/), " ayse@ornek.test ");
  await user.type(screen.getByLabelText("Parola"), password);
  await user.click(screen.getByRole("button", { name: "Giriş yap" }));
}

it("basarili giriste CSRF alip ana sayfaya gecer", async () => {
  const fetchMock = stubBackend(200, { id: 1, username: "ayse@ornek.test", roles: ["Üye"], member: null });
  renderLogin();
  await fillAndSubmit();
  expect(await screen.findByText("Ana sayfa")).toBeTruthy();
  const login = fetchMock.mock.calls.find(([url]) => url.pathname.endsWith("/kimlik/login/"))!;
  const init = login[1] as RequestInit & { headers: Record<string, string> };
  expect(JSON.parse(String(init.body))).toEqual({ username: "ayse@ornek.test", password: "Kutuphane-2026" });
  expect(init.headers["X-CSRFToken"]).toBe("tok");
});

it("hatali parolada backend mesajini gosterir", async () => {
  stubBackend(400, { detail: "Kullanıcı adı veya parola hatalı." });
  renderLogin();
  await fillAndSubmit("yanlis");
  expect((await screen.findByRole("alert")).textContent).toBe("Kullanıcı adı veya parola hatalı.");
});
