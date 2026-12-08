/** The largest PDF the form sends: the API refuses bigger ones too. */
export const MAX_PDF_BYTES = 10 * 1024 * 1024

export function isPdf(file: File): boolean {
  return file.type === 'application/pdf' || /\.pdf$/i.test(file.name)
}

/** The file's bytes in base64, without the 'data:…;base64,' prefix of a data URL. */
export function toBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result).slice(String(reader.result).indexOf(',') + 1))
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(file)
  })
}
