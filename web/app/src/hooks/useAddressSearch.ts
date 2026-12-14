"use client";

import { useCallback, useRef, useState } from "react";

import { geocodeAddress } from "@/lib/api";
import type { AddressMatch, ApiErrorBody } from "@/lib/types";

export interface AddressSearch {
  searching: boolean;
  /** Resultado de la última búsqueda; `null` antes de buscar. */
  matches: AddressMatch[] | null;
  error: ApiErrorBody | null;
  /** Busca y devuelve la primera coincidencia (o `null`) para centrar el mapa en ella. */
  search: (address: string) => Promise<AddressMatch | null>;
}

/** Búsqueda de direcciones con `GET /api/geocode`; descarta respuestas de búsquedas viejas. */
export function useAddressSearch(apiUrl: string): AddressSearch {
  const [searching, setSearching] = useState(false);
  const [matches, setMatches] = useState<AddressMatch[] | null>(null);
  const [error, setError] = useState<ApiErrorBody | null>(null);
  const latest = useRef(0);

  const search = useCallback(
    async (address: string) => {
      const request = ++latest.current;
      setSearching(true);
      setError(null);
      const outcome = await geocodeAddress(address, { apiUrl });
      if (request !== latest.current) return null;
      setSearching(false);
      if (!outcome.ok) {
        setMatches(null);
        setError(outcome.error);
        return null;
      }
      setMatches(outcome.matches);
      return outcome.matches[0] ?? null;
    },
    [apiUrl],
  );

  return { searching, matches, error, search };
}
