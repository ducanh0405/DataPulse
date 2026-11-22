'use client';
import { createContext, useContext, useState, type ReactNode } from 'react';

// The region picked in the top bar, shared with the screens. Empty means all regions.
const Region = createContext<{ region: string; setRegion: (r: string) => void }>({ region: '', setRegion: () => {} });

export function RegionProvider({ children }: { children: ReactNode }) {
  const [region, setRegion] = useState('');
  return <Region.Provider value={{ region, setRegion }}>{children}</Region.Provider>;
}

export const useRegion = () => useContext(Region);
