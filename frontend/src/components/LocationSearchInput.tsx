import { useState } from "react";
import { MapPin, Search } from "lucide-react";
import { apiClient } from "../api/client";
import type { GeocodedLocation } from "../types/api";

interface LocationSearchInputProps {
  idPrefix: string;
  label?: string;
  onSelect: (loc: GeocodedLocation) => void;
}

export function LocationSearchInput({
  idPrefix,
  label = "Search Global Location",
  onSelect,
}: LocationSearchInputProps) {
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);
  const [results, setResults] = useState<GeocodedLocation[]>([]);
  const [error, setError] = useState<string | null>(null);

  const handleSearch = async () => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setError("Enter at least 2 characters to search.");
      return;
    }
    setSearching(true);
    setError(null);
    try {
      const resp = await apiClient.searchLocations(trimmed, 5);
      setResults(resp.results);
      if (resp.error && resp.results.length === 0) {
        setError(resp.error);
      } else if (resp.results.length === 0) {
        setError(`No matches found for '${trimmed}'.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Location search failed.");
    } finally {
      setSearching(false);
    }
  };

  return (
    <div className="space-y-1.5">
      <label
        htmlFor={`${idPrefix}-geocode`}
        className="block text-[10px] font-mono uppercase text-[#94A3B8]"
      >
        {label}
      </label>
      <div className="flex gap-1.5">
        <input
          id={`${idPrefix}-geocode`}
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              void handleSearch();
            }
          }}
          placeholder="City, district, or region (e.g., Chennai, Tokyo, Kochi)"
          className="flex-1 px-2.5 py-1.5 rounded bg-[#0B0E14] border border-[#232A3B] text-xs text-[#E2E8F0]"
        />
        <button
          type="button"
          disabled={searching}
          onClick={() => void handleSearch()}
          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-[#161C2A] hover:bg-[#1E2638] disabled:opacity-50 border border-[#232A3B] text-xs font-medium text-[#E2E8F0]"
        >
          <Search className="w-3.5 h-3.5 text-[#EA580C]" aria-hidden="true" />
          <span>{searching ? "Searching..." : "Search"}</span>
        </button>
      </div>

      {error && <p className="text-[11px] font-mono text-[#FBBF24]">{error}</p>}

      {results.length > 0 && (
        <ul
          aria-label="Geocoded location results"
          className="bg-[#0B0E14] border border-[#232A3B] rounded divide-y divide-[#232A3B] max-h-36 overflow-y-auto"
        >
          {results.map((loc, idx) => (
            <li key={`${loc.display_name}-${idx}`}>
              <button
                type="button"
                onClick={() => {
                  onSelect(loc);
                  setResults([]);
                  setQuery(loc.display_name);
                }}
                className="w-full px-2.5 py-1.5 text-left hover:bg-[#161C2A] flex items-center justify-between gap-2 text-xs"
              >
                <span className="flex items-center gap-1.5 text-[#E2E8F0] truncate">
                  <MapPin className="w-3 h-3 text-[#EA580C] shrink-0" aria-hidden="true" />
                  <span className="truncate">{loc.display_name}</span>
                </span>
                <span className="font-mono text-[10px] text-[#64748B] shrink-0">
                  {loc.coordinates.lat.toFixed(3)}, {loc.coordinates.lon.toFixed(3)} ({loc.source})
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
