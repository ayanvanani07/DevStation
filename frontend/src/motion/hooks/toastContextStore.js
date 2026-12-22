import { createContext, useContext } from 'react';

export const ToastContext = createContext({
  pushToast: () => {},
  dismissToast: () => {},
});

export function useToast() {
  return useContext(ToastContext);
}
