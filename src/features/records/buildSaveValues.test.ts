import { describe, expect, it } from "vitest";
import type { RecordField } from "../../types/app";
import { buildSaveValues } from "./buildSaveValues";

function field(overrides: Partial<RecordField>): RecordField {
  return {
    id: "f1",
    item_id: "i1",
    user_id: "u1",
    field_key: "k",
    label: "ラベル",
    value_type: "boolean",
    is_required: false,
    is_active: true,
    min_value: null,
    max_value: null,
    max_length: null,
    unit: null,
    history_aggregation: "none",
    sort_order: 1,
    created_at: "2026-07-11T00:00:00Z",
    updated_at: "2026-07-11T00:00:00Z",
    ...overrides,
  };
}

describe("buildSaveValues (boolean)", () => {
  it("sends required boolean as false when unchecked", () => {
    expect(buildSaveValues([field({ is_required: true })], {})).toEqual([
      { field_id: "f1", value_bool: false },
    ]);
  });

  it("sends required boolean as true when checked", () => {
    expect(
      buildSaveValues([field({ is_required: true })], { f1: true }),
    ).toEqual([{ field_id: "f1", value_bool: true }]);
  });

  it("sends optional boolean only when checked", () => {
    expect(buildSaveValues([field({})], { f1: true })).toEqual([
      { field_id: "f1", value_bool: true },
    ]);
  });

  it("omits optional boolean when unchecked", () => {
    expect(buildSaveValues([field({})], { f1: false })).toEqual([]);
    expect(buildSaveValues([field({})], {})).toEqual([]);
  });
});
