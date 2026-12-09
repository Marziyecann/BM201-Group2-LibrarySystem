import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { createMemoryRouter, RouterProvider, type RouteObject } from "react-router";
import { vi } from "vitest";

type Handler = (body: unknown, url: URL) => [number, unknown];

/** Sahte backend: "POST /kimlik/password/" gibi anahtarlarla yanit verir; cagrilari kaydeder. */
export function stubBackend(routes: Record<string, Handler>) {
  const calls: { method: string; path: string; body: unknown }[] = [];
  const fetchMock = vi.fn(async (url: URL, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const path = url.pathname.replace(/^\/api/, "");
    const body = init?.body ? JSON.parse(String(init.body)) : undefined;
    calls.push({ method, path, body });
    const handler = routes[`${method} ${path}`];
    if (!handler) return new Response(JSON.stringify({ detail: `Beklenmeyen istek: ${method} ${path}` }), { status: 500 });
    const [status, data] = handler(body, url);
    return new Response(JSON.stringify(data), { status });
  });
  vi.stubGlobal("fetch", fetchMock);
  document.cookie = "csrftoken=tok";
  return calls;
}

export function renderRoutes(routes: RouteObject[], initial: string) {
  const router = createMemoryRouter(routes, { initialEntries: [initial] });
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return router;
}

export const ME = {
  id: 1,
  username: "ayse@ornek.test",
  email: "ayse@ornek.test",
  first_name: "Ayşe",
  last_name: "",
  roles: ["Üye"],
  member: { id: 7, name: "Ayşe", status: "AKTIF" },
  must_change_password: false,
};
