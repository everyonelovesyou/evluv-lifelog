import { describe, expect, it } from "vitest";
import {
  buildFieldInsert,
  initialNewFieldForm,
  nextFieldSortOrder,
  normalizeFieldDisplay,
  type NewFieldForm,
} from "./buildFieldInsert";

const form = (overrides: Partial<NewFieldForm>): NewFieldForm => ({
  ...initialNewFieldForm,
  label: "表示",
  fieldKey: "key",
  ...overrides,
});

describe("buildFieldInsert", () => {
  it("builds a numeric field with bounds, unit and aggregation", () => {
    expect(
      buildFieldInsert({
        ...initialNewFieldForm,
        label: " ページ数 ",
        fieldKey: "pages",
        valueType: "number",
        minValue: "0",
        maxValue: "1000",
        unit: "p",
        historyAggregation: "sum",
      }),
    ).toEqual({
      label: "ページ数",
      field_key: "pages",
      value_type: "number",
      is_required: false,
      min_value: 0,
      max_value: 1000,
      unit: "p",
      history_aggregation: "sum",
      max_length: null,
    });
  });

  it("keeps zero as a bound", () => {
    expect(
      buildFieldInsert(form({ valueType: "score", minValue: "0" })).min_value,
    ).toBe(0);
  });

  it("treats blank bounds as null", () => {
    const v = buildFieldInsert(
      form({ valueType: "number", minValue: "  ", unit: "  " }),
    );
    expect(v.min_value).toBeNull();
    expect(v.unit).toBeNull();
  });

  it("drops numeric settings when value type is text", () => {
    const v = buildFieldInsert(
      form({
        valueType: "text",
        minValue: "1",
        unit: "p",
        historyAggregation: "sum",
        maxLength: "100",
      }),
    );
    expect(v).toMatchObject({
      min_value: null,
      max_value: null,
      unit: null,
      history_aggregation: "none",
      max_length: 100,
    });
  });

  it("drops max length when value type is boolean", () => {
    const v = buildFieldInsert(
      form({ valueType: "boolean", maxLength: "100", isRequired: true }),
    );
    expect(v.max_length).toBeNull();
    expect(v.is_required).toBe(true);
  });

  it("rejects invalid input with the expected messages", () => {
    expect(() => buildFieldInsert(form({ label: "  " }))).toThrow(
      new Error("表示名を入力してください"),
    );
    expect(() => buildFieldInsert(form({ fieldKey: "Pages" }))).toThrow(
      new Error("キーは半角英小文字・数字・_・- で入力してください"),
    );
    expect(() =>
      buildFieldInsert(form({ valueType: "number", minValue: "abc" })),
    ).toThrow(new Error("下限は数値で入力してください"));
    expect(() =>
      buildFieldInsert(form({ valueType: "number", maxValue: "x" })),
    ).toThrow(new Error("上限は数値で入力してください"));
    expect(() =>
      buildFieldInsert(
        form({ valueType: "number", minValue: "10", maxValue: "1" }),
      ),
    ).toThrow(new Error("下限は上限以下にしてください"));
    for (const maxLength of ["0", "1.5"]) {
      expect(() =>
        buildFieldInsert(form({ valueType: "text", maxLength })),
      ).toThrow(
        new Error("文字数の上限は1以上2147483647以下の整数で入力してください"),
      );
    }
  });

  it("rejects bounds that overflow to infinity", () => {
    for (const minValue of ["1e309", "Infinity"]) {
      expect(() =>
        buildFieldInsert(form({ valueType: "number", minValue })),
      ).toThrow(new Error("下限は数値で入力してください"));
    }
    expect(() =>
      buildFieldInsert(form({ valueType: "number", maxValue: "-1e309" })),
    ).toThrow(new Error("上限は数値で入力してください"));
  });

  it("accepts max length up to the integer limit", () => {
    expect(
      buildFieldInsert(form({ valueType: "text", maxLength: "2147483647" }))
        .max_length,
    ).toBe(2147483647);
    expect(() =>
      buildFieldInsert(form({ valueType: "text", maxLength: "2147483648" })),
    ).toThrow(
      new Error("文字数の上限は1以上2147483647以下の整数で入力してください"),
    );
  });

  it("uses parseKey for field key", () => {
    expect(buildFieldInsert(form({ fieldKey: "pages" })).field_key).toBe(
      "pages",
    );
    expect(() => buildFieldInsert(form({ fieldKey: " pages " }))).toThrow(
      new Error("キーは半角英小文字・数字・_・- で入力してください"),
    );
  });
});

describe("normalizeFieldDisplay", () => {
  it("trims label and nulls blank unit", () => {
    expect(normalizeFieldDisplay(" メモ ", " ")).toEqual({
      label: "メモ",
      unit: null,
    });
    expect(() => normalizeFieldDisplay("  ", "g")).toThrow(
      new Error("表示名を入力してください"),
    );
  });
});

describe("nextFieldSortOrder", () => {
  it("returns max + 1, or 1 when empty", () => {
    expect(nextFieldSortOrder([])).toBe(1);
    expect(nextFieldSortOrder([{ sort_order: 2 }, { sort_order: 5 }])).toBe(6);
  });
});
