/** Układ kluczy w buckecie. Zmiana tutaj = migracja istniejących obiektów, więc ostrożnie. */
export const storageKeys = {
  rawVideo: (userId: string, videoId: string) => `raw/${userId}/${videoId}/source`,
  clip: (userId: string, videoId: string, highlightId: string) =>
    `clips/${userId}/${videoId}/${highlightId}.mp4`,
  thumbnail: (videoId: string, name = "cover.jpg") => `thumbs/${videoId}/${name}`,
};

export const MAX_VIDEO_BYTES = 10 * 1024 ** 3; // 10 GB
export const PART_SIZE_BYTES = 64 * 1024 ** 2; // 64 MB
export const MAX_PARTS = 10_000; // limit S3/R2

export function partCount(sizeBytes: number, partSize = PART_SIZE_BYTES): number {
  if (!Number.isFinite(sizeBytes) || sizeBytes <= 0) throw new Error("sizeBytes must be > 0");
  if (sizeBytes > MAX_VIDEO_BYTES) throw new Error("File exceeds MAX_VIDEO_BYTES");
  const parts = Math.ceil(sizeBytes / partSize);
  if (parts > MAX_PARTS) throw new Error("Too many parts; increase part size");
  return parts;
}
