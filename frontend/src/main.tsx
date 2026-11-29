import "./index.css";

import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { RouterProvider } from "react-router";

import { ApiError } from "@/lib/api";
import { router } from "@/router";

// Oturum 30 dakikada dolar (11). Herhangi bir istek 403 alirsa oturum yeniden sorulur;
// oturum gerçekten bittiyse RequireAuth giris sayfasina yonlendirir.
const onError = (error: unknown) => {
  if (error instanceof ApiError && error.status === 403) queryClient.invalidateQueries({ queryKey: ["me"] });
};
const queryClient: QueryClient = new QueryClient({
  queryCache: new QueryCache({ onError }),
  mutationCache: new MutationCache({ onError }),
  defaultOptions: { queries: { retry: false, refetchOnWindowFocus: false } },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
