import { describe, expect, it } from "vitest";
import { toError } from "./toError";

describe("toError", () => {
  it("wraps a plain error object", () => {
    const original = {
      message:
        "項目の設定が変わりました。画面を読み込み直してから保存してください",
      code: "P0001",
    };
    const error = toError(original);
    expect(error instanceof Error).toBe(true);
    expect(error.message).toBe(original.message);
    expect(error.cause).toBe(original);
  });
});
