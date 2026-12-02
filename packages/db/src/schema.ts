import {
  bigint,
  boolean,
  index,
  integer,
  jsonb,
  pgEnum,
  pgTable,
  real,
  smallint,
  text,
  timestamp,
  uniqueIndex,
  uuid,
} from "drizzle-orm/pg-core";

const timestamps = {
  createdAt: timestamp("created_at", { withTimezone: true }).notNull().defaultNow(),
  updatedAt: timestamp("updated_at", { withTimezone: true })
    .notNull()
    .defaultNow()
    .$onUpdate(() => new Date()),
};

/**
 * Użytkownik. Tekstowe ID, bo tabelę przejmie Better Auth (dojdą do niej session/account/verification
 * wygenerowane przez `@better-auth/cli generate`).
 */
export const user = pgTable("user", {
  id: text("id").primaryKey(),
  email: text("email").notNull().unique(),
  name: text("name"),
  emailVerified: boolean("email_verified").notNull().default(false),
  image: text("image"),
  ...timestamps,
});

export const journalEntryType = pgEnum("journal_entry_type", ["match", "training"]);

export const journalEntry = pgTable(
  "journal_entry",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    userId: text("user_id")
      .notNull()
      .references(() => user.id, { onDelete: "cascade" }),
    type: journalEntryType("type").notNull(),
    playedAt: timestamp("played_at", { withTimezone: true }).notNull(),
    location: text("location"),
    partner: text("partner"),
    opponents: text("opponents").array(),
    /** Np. "6-4 3-6 7-5". Struktura setów może dojść później jako JSONB. */
    score: text("score"),
    notes: text("notes"),
    /** Samoocena 1–5. */
    rating: smallint("rating"),
    ...timestamps,
  },
  (t) => [index("journal_entry_user_played_idx").on(t.userId, t.playedAt)],
);

export const videoStatus = pgEnum("video_status", ["uploading", "uploaded", "failed", "deleted"]);

export const video = pgTable(
  "video",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    userId: text("user_id")
      .notNull()
      .references(() => user.id, { onDelete: "cascade" }),
    journalEntryId: uuid("journal_entry_id").references(() => journalEntry.id, { onDelete: "set null" }),
    storageKey: text("storage_key").notNull().unique(),
    /** ID multipart uploadu w R2, potrzebne do complete/abort. */
    uploadId: text("upload_id"),
    originalName: text("original_name"),
    contentType: text("content_type").notNull(),
    sizeBytes: bigint("size_bytes", { mode: "number" }).notNull(),
    durationMs: integer("duration_ms"),
    thumbnailKey: text("thumbnail_key"),
    status: videoStatus("status").notNull().default("uploading"),
    ...timestamps,
  },
  (t) => [index("video_user_idx").on(t.userId), index("video_journal_entry_idx").on(t.journalEntryId)],
);

export const analysisJobStatus = pgEnum("analysis_job_status", [
  "queued",
  "submitted",
  "processing",
  "completed",
  "failed",
  "canceled",
]);

export const analysisJob = pgTable(
  "analysis_job",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    videoId: uuid("video_id")
      .notNull()
      .references(() => video.id, { onDelete: "cascade" }),
    provider: text("provider").notNull(),
    providerVersion: text("provider_version").notNull(),
    externalId: text("external_id"),
    status: analysisJobStatus("status").notNull().default("queued"),
    attempts: integer("attempts").notNull().default(0),
    error: text("error"),
    submittedAt: timestamp("submitted_at", { withTimezone: true }),
    completedAt: timestamp("completed_at", { withTimezone: true }),
    ...timestamps,
  },
  (t) => [
    index("analysis_job_video_idx").on(t.videoId),
    index("analysis_job_status_idx").on(t.status),
    uniqueIndex("analysis_job_provider_external_idx").on(t.provider, t.externalId),
  ],
);

export const highlight = pgTable(
  "highlight",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    analysisJobId: uuid("analysis_job_id")
      .notNull()
      .references(() => analysisJob.id, { onDelete: "cascade" }),
    videoId: uuid("video_id")
      .notNull()
      .references(() => video.id, { onDelete: "cascade" }),
    startMs: integer("start_ms").notNull(),
    endMs: integer("end_ms").notNull(),
    type: text("type").notNull(),
    score: real("score"),
    clipKey: text("clip_key"),
    isFavorite: boolean("is_favorite").notNull().default(false),
    ...timestamps,
  },
  (t) => [
    index("highlight_video_idx").on(t.videoId),
    // Idempotentny import: ten sam fragment z tego samego joba zapisuje się tylko raz.
    uniqueIndex("highlight_job_range_idx").on(t.analysisJobId, t.startMs, t.endMs),
  ],
);

export const matchStats = pgTable("match_stats", {
  analysisJobId: uuid("analysis_job_id")
    .primaryKey()
    .references(() => analysisJob.id, { onDelete: "cascade" }),
  schemaVersion: integer("schema_version").notNull(),
  data: jsonb("data").notNull(),
  ...timestamps,
});

export const webhookEvent = pgTable(
  "webhook_event",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    provider: text("provider").notNull(),
    eventId: text("event_id").notNull(),
    payload: jsonb("payload").notNull(),
    receivedAt: timestamp("received_at", { withTimezone: true }).notNull().defaultNow(),
    processedAt: timestamp("processed_at", { withTimezone: true }),
  },
  (t) => [uniqueIndex("webhook_event_provider_event_idx").on(t.provider, t.eventId)],
);
