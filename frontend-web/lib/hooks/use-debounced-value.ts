import { useEffect, useState } from "react";

/**
 * Devuelve `value` con un retraso de `delayMs` para evitar consultas por cada
 * tecla. Si el componente se desmonta o llega un valor nuevo, se cancela el
 * temporizador anterior.
 */
export function useDebouncedValue<T>(value: T, delayMs = 300): T {
  const [debounced, setDebounced] = useState<T>(value);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebounced(value);
    }, delayMs);

    return () => {
      clearTimeout(timer);
    };
  }, [value, delayMs]);

  return debounced;
}
