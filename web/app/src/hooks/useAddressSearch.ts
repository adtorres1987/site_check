"use client";

import { useCallback, useRef, useState } from "react";

import { geocodeAddress } from "@/lib/api";
import type { AddressMatch, ApiErrorBody } from "@/lib/types";

export interface AddressSearch {
  searching: boolean;
  /** Result of the last search; `null` before searching. */
  matches: AddressMatch[] | null;
  error: ApiErrorBody | null;
  /** Search and return the first match (or `null`) to center the map on it. */
  search: (address: string) => Promise<AddressMatch | null>;
}

/** Address search with `GET /api/geocode`; it drops the answers of older searches. */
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
