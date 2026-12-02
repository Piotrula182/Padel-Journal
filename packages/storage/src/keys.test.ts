import { describe, expect, it } from "vitest";
import { MAX_VIDEO_BYTES, PART_SIZE_BYTES, partCount, storageKeys } from "./keys";

describe("storage keys", () => {
  it("builds user-scoped raw video keys", () => {
    expect(storageKeys.rawVideo("u1", "v1")).toBe("raw/u1/v1/source");
  });
});

describe("partCount", () => {
  it("rounds up to whole parts", () => {
    expect(partCount(PART_SIZE_BYTES)).toBe(1);
    expect(partCount(PART_SIZE_BYTES + 1)).toBe(2);
  });

  it("handles a 5 GB recording", () => {
    expect(partCount(5 * 1024 ** 3)).toBe(80);
  });

  it("rejects empty and oversized files", () => {
    expect(() => partCount(0)).toThrow();
    expect(() => partCount(MAX_VIDEO_BYTES + 1)).toThrow();
  });
});
