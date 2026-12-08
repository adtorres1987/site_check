import { errorTitle } from "@/lib/errors";
import type { ApiErrorBody } from "@/lib/types";

/** Error de la API o del archivo, con un título claro y el detalle del servidor. */
export function ErrorNotice({ error }: { error: ApiErrorBody }) {
  return (
    <div className="error" role="alert">
      <strong>{errorTitle(error.error)}</strong>
      <p>{error.message}</p>
    </div>
  );
}
