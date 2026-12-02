import {
  AbortMultipartUploadCommand,
  CompleteMultipartUploadCommand,
  CreateMultipartUploadCommand,
  DeleteObjectCommand,
  GetObjectCommand,
  S3Client,
  UploadPartCommand,
} from "@aws-sdk/client-s3";
import { getSignedUrl } from "@aws-sdk/s3-request-presigner";
import { partCount } from "./keys";

export interface StorageConfig {
  accountId: string;
  accessKeyId: string;
  secretAccessKey: string;
  bucket: string;
}

/**
 * Klient R2. Backend tylko podpisuje URL-e; same bajty idą przeglądarka <-> R2.
 */
export function createStorage(config: StorageConfig) {
  const s3 = new S3Client({
    region: "auto",
    endpoint: `https://${config.accountId}.r2.cloudflarestorage.com`,
    credentials: { accessKeyId: config.accessKeyId, secretAccessKey: config.secretAccessKey },
  });
  const Bucket = config.bucket;

  return {
    /** Start multipart uploadu + presigned PUT dla każdej części. */
    async startMultipartUpload(input: {
      key: string;
      contentType: string;
      sizeBytes: number;
      expiresIn?: number;
    }) {
      const { UploadId } = await s3.send(
        new CreateMultipartUploadCommand({ Bucket, Key: input.key, ContentType: input.contentType }),
      );
      if (!UploadId) throw new Error("R2 did not return UploadId");
      const parts = partCount(input.sizeBytes);
      const partUrls = await Promise.all(
        Array.from({ length: parts }, (_, i) =>
          getSignedUrl(s3, new UploadPartCommand({ Bucket, Key: input.key, UploadId, PartNumber: i + 1 }), {
            expiresIn: input.expiresIn ?? 6 * 3600,
          }),
        ),
      );
      return { uploadId: UploadId, partUrls };
    },

    async completeMultipartUpload(input: {
      key: string;
      uploadId: string;
      parts: { partNumber: number; etag: string }[];
    }) {
      await s3.send(
        new CompleteMultipartUploadCommand({
          Bucket,
          Key: input.key,
          UploadId: input.uploadId,
          MultipartUpload: {
            Parts: [...input.parts]
              .sort((a, b) => a.partNumber - b.partNumber)
              .map((p) => ({ PartNumber: p.partNumber, ETag: p.etag })),
          },
        }),
      );
    },

    async abortMultipartUpload(input: { key: string; uploadId: string }) {
      await s3.send(new AbortMultipartUploadCommand({ Bucket, Key: input.key, UploadId: input.uploadId }));
    },

    /** Krótko żyjący link do odtwarzania lub dla usługi analizy. */
    presignGet(key: string, expiresIn = 3600) {
      return getSignedUrl(s3, new GetObjectCommand({ Bucket, Key: key }), { expiresIn });
    },

    async deleteObject(key: string) {
      await s3.send(new DeleteObjectCommand({ Bucket, Key: key }));
    },
  };
}

export type Storage = ReturnType<typeof createStorage>;
