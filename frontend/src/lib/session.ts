import { useQuery } from "@tanstack/react-query";
import { createContext } from "react";
import { api, ApiError, csrfToken } from "./api";
import type { User } from "../types";

export const Notice = createContext<(message: string) => void>(() => {});
export const useUser = () =>
  useQuery({
    queryKey: ["me"],
    queryFn: async () => {
      // The companion cookie is only a hint; the server still validates the HttpOnly JWT.
      if (!csrfToken()) return null;
      try {
        return await api<User>("/auth/me");
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    staleTime: 60_000,
    retry: false,
  });
