import { useQuery } from "@tanstack/react-query";
import { createContext } from "react";
import { api } from "../lib/api";
import type { User } from "../types";

export const Notice = createContext<(message: string) => void>(() => {});
export const useUser = () =>
  useQuery({
    queryKey: ["me"],
    queryFn: () => api<User>("/auth/me"),
    retry: false,
  });
