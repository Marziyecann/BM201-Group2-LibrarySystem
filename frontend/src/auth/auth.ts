import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api, ApiError, ensureCsrf } from "@/lib/api";
import type { Me, Role } from "@/lib/types";

/** Oturumdaki kullanici; oturum yoksa null (backend 403 dondurur). */
export function useMe() {
  return useQuery({
    queryKey: ["me"],
    queryFn: () =>
      api<Me>("/kimlik/me/").catch((e) => {
        if (e instanceof ApiError && (e.status === 401 || e.status === 403)) return null;
        throw e;
      }),
    staleTime: 5 * 60_000,
  });
}

export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: { username: string; password: string }) => {
      await ensureCsrf();
      return api<Me>("/kimlik/login/", { method: "POST", body });
    },
    onSuccess: (me) => qc.setQueryData(["me"], me),
  });
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => api("/kimlik/logout/", { method: "POST" }),
    onSettled: () => {
      qc.clear();
      qc.setQueryData(["me"], null);
    },
  });
}

export const hasRole = (me: Me | null | undefined, ...roles: Role[]) => !!me && roles.some((r) => me.roles.includes(r));
export const isStaff = (me: Me | null | undefined) => hasRole(me, "Admin", "Kütüphaneci");
