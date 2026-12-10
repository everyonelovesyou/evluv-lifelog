import { describe, expect, it } from "vitest";
import { KEY_INPUT_PATTERN, parseKey } from "./keyRules";

const KEY_MESSAGE = "キーは半角英小文字・数字・_・- で入力してください";

describe("parseKey", () => {
  it("accepts lowercase, digits, underscore and hyphen", () => {
    expect(parseKey("a-b_1")).toBe("a-b_1");
  });

  it("rejects surrounding spaces like the input pattern", () => {
    const pattern = new RegExp(`^(?:${KEY_INPUT_PATTERN})$`, "v");
    for (const raw of [" pages ", "pages "]) {
      expect(() => parseKey(raw)).toThrow(new Error(KEY_MESSAGE));
      expect(pattern.test(raw)).toBe(false);
    }
  });

  it("rejects uppercase, blank and other characters", () => {
    for (const raw of ["Pages", "", "  ", "a b", "ページ"]) {
      expect(() => parseKey(raw)).toThrow(new Error(KEY_MESSAGE));
    }
  });
});

describe("KEY_INPUT_PATTERN", () => {
  it("input pattern accepts the same keys under the v flag", () => {
    const pattern = new RegExp(`^(?:${KEY_INPUT_PATTERN})$`, "v");
    expect(pattern.test("a-b_1")).toBe(true);
    expect(pattern.test("Pages")).toBe(false);
  });
});
