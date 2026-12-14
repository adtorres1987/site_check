"use client";

import { type FormEvent, useState } from "react";

import { ErrorNotice } from "@/components/ErrorNotice";
import { useAddressSearch } from "@/hooks/useAddressSearch";
import type { AddressMatch } from "@/lib/types";

interface AddressPanelProps {
  apiUrl: string;
  /** La dirección elegida: el mapa se centra en ella. */
  onLocate: (match: AddressMatch) => void;
}

/** Buscar una dirección para encontrar el terreno en el mapa antes de dibujarlo. */
export function AddressPanel({ apiUrl, onLocate }: AddressPanelProps) {
  const { searching, matches, error, search } = useAddressSearch(apiUrl);
  const [address, setAddress] = useState("");
  const [shown, setShown] = useState<AddressMatch | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const first = await search(address);
    setShown(first);
    if (first) onLocate(first);
  }

  function handleChoose(match: AddressMatch) {
    setShown(match);
    onLocate(match);
  }

  return (
    <section className="panel">
      <h2>Find an address</h2>
      <form className="search" onSubmit={handleSubmit}>
        <input
          aria-label="Street address"
          value={address}
          placeholder="e.g. 385 N Arrowhead Ave, San Bernardino, CA"
          onChange={(event) => setAddress(event.target.value)}
        />
        <button type="submit" disabled={searching || !address.trim()}>
          {searching ? "Searching…" : "Search"}
        </button>
      </form>
      {matches?.length === 0 && (
        <p className="hint">No address found. Include the street number, the city and the state.</p>
      )}
      {matches && matches.length > 1 && (
        <ul className="matches">
          {matches.map((match) => (
            <li key={`${match.address} ${match.lon} ${match.lat}`}>
              <button
                type="button"
                className={match === shown ? undefined : "secondary"}
                onClick={() => handleChoose(match)}
              >
                {match.address}
              </button>
            </li>
          ))}
        </ul>
      )}
      {matches?.length === 1 && shown && <p className="hint">Showing {shown.address}</p>}
      {error && <ErrorNotice error={error} />}
    </section>
  );
}
