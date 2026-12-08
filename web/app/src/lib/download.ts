/** Descarga de un archivo generado en el navegador. */

/** Guarda `blob` con el nombre `fileName` mediante un enlace temporal. */
export function saveBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  link.click();
  URL.revokeObjectURL(url);
}
