import { errorTitle } from "@/lib/errors";
import type { ApiErrorBody } from "@/lib/types";

/** Error from the API or the file, with a clear title and the server's details. */
export function ErrorNotice({ error }: { error: ApiErrorBody }) {
  return (
    <div className="error" role="alert">
      <strong>{errorTitle(error.error)}</strong>
      <p>{error.message}</p>
    </div>
  );
}
