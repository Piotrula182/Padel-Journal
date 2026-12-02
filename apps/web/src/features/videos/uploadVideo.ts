/**
 * Upload nagrania prosto z przeglądarki do R2 (multipart). API tylko podpisuje URL-e części.
 * Bucket musi mieć regułę CORS z `ETag` w ExposeHeaders, inaczej nie odczytamy ETagów części.
 */
import { api, type Schemas } from "@/lib/api";

const CONCURRENCY = 4;
const RETRIES = 3;

const EXTENSION_TYPES: Record<string, string> = {
  mp4: "video/mp4",
  m4v: "video/mp4",
  mov: "video/quicktime",
  webm: "video/webm",
  mkv: "video/x-matroska",
  avi: "video/x-msvideo",
};

/** Typ MIME pliku; część przeglądarek nie podaje go dla .mkv/.mov, wtedy zgadujemy po rozszerzeniu. */
export function videoContentType(file: File): string | null {
  if (file.type.startsWith("video/")) return file.type;
  const ext = file.name.split(".").pop()?.toLowerCase() ?? "";
  return EXTENSION_TYPES[ext] ?? null;
}

export class UploadAbortedError extends Error {
  constructor() {
    super("upload aborted");
    this.name = "UploadAbortedError";
  }
}

function putPart(url: string, blob: Blob, onProgress: (loaded: number) => void, signal: AbortSignal) {
  return new Promise<string>((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("PUT", url);
    xhr.upload.onprogress = (e) => onProgress(e.loaded);
    xhr.onload = () => {
      const etag = xhr.getResponseHeader("ETag");
      if (xhr.status >= 200 && xhr.status < 300 && etag) resolve(etag);
      else reject(new Error(`part upload failed (${xhr.status}${etag ? "" : ", no ETag: check R2 CORS"})`));
    };
    xhr.onerror = () => reject(new Error("network error"));
    xhr.onabort = () => reject(new UploadAbortedError());
    signal.addEventListener("abort", () => xhr.abort(), { once: true });
    xhr.send(blob);
  });
}

export async function uploadVideo(
  file: File,
  title: string | null,
  onProgress: (uploadedBytes: number) => void,
  signal: AbortSignal,
): Promise<Schemas["VideoOut"]> {
  const contentType = videoContentType(file);
  if (!contentType) throw new Error("unsupported_type");

  const upload = await api<Schemas["UploadOut"]>("/videos/uploads", {
    method: "POST",
    body: JSON.stringify({ filename: file.name, content_type: contentType, size_bytes: file.size, title }),
  });

  const partSize = upload.part_size_bytes;
  const loaded = new Array<number>(upload.part_urls.length).fill(0);
  const etags = new Array<string>(upload.part_urls.length);
  const report = () => onProgress(loaded.reduce((a, b) => a + b, 0));

  async function sendPart(index: number) {
    const url = upload.part_urls[index];
    if (!url) return;
    const blob = file.slice(index * partSize, (index + 1) * partSize);
    for (let attempt = 1; ; attempt++) {
      try {
        etags[index] = await putPart(
          url,
          blob,
          (n) => {
            loaded[index] = n;
            report();
          },
          signal,
        );
        loaded[index] = blob.size;
        report();
        return;
      } catch (e) {
        loaded[index] = 0;
        if (e instanceof UploadAbortedError || attempt >= RETRIES) throw e;
        await new Promise((r) => setTimeout(r, 1000 * attempt));
      }
    }
  }

  try {
    let next = 0;
    const worker = async () => {
      while (next < upload.part_urls.length) {
        const index = next++;
        await sendPart(index);
      }
    };
    await Promise.all(Array.from({ length: CONCURRENCY }, worker));

    return await api<Schemas["VideoOut"]>(`/videos/${upload.video_id}/complete`, {
      method: "POST",
      body: JSON.stringify({ parts: etags.map((etag, i) => ({ part_number: i + 1, etag })) }),
    });
  } catch (e) {
    // Sprzątamy niedokończony upload, żeby nie zajmował limitu miejsca.
    await api(`/videos/${upload.video_id}`, { method: "DELETE" }).catch(() => undefined);
    throw e;
  }
}
