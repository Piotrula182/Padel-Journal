import "server-only";
import { getAnalysisProvider } from "@padel/analysis";
import { createDb, type Db } from "@padel/db";
import { createStorage, type Storage } from "@padel/storage";
import { env } from "./env";

let db: Db | undefined;
let storage: Storage | undefined;

export function getDb(): Db {
  db ??= createDb(env().DATABASE_URL);
  return db;
}

export function getStorage(): Storage {
  const e = env();
  storage ??= createStorage({
    accountId: e.R2_ACCOUNT_ID,
    accessKeyId: e.R2_ACCESS_KEY_ID,
    secretAccessKey: e.R2_SECRET_ACCESS_KEY,
    bucket: e.R2_BUCKET,
  });
  return storage;
}

export function getProvider(name = env().ANALYSIS_PROVIDER) {
  return getAnalysisProvider(name, { webhookSecret: env().ANALYSIS_WEBHOOK_SECRET });
}
