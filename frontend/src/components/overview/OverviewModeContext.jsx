import { createContext, useContext } from 'react';

export const OverviewModeContext = createContext(null);

export function useOverviewMode() {
  const context = useContext(OverviewModeContext);
  if (!context) throw new Error('Overview mode must be used within the app layout.');
  return context;
}
