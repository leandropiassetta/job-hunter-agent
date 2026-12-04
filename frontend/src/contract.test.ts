// Fidelity of the generated validators, checked independently of Ajv: the
// schema is walked here from frontend/openapi.json, and every valid sample is
// mutated at every path (missing field, wrong type, extra property, invalid
// enum, null where allowed and where forbidden).
import { describe, expect, it } from "vitest";
import document from "../openapi.json";
import { type OperationId, operations } from "./generated/operations";
import { samples } from "./testing/samples";

type Json = null | boolean | number | string | Json[] | { [key: string]: Json };
type Schema = Record<string, unknown>;

const schemas = (document as unknown as { components: { schemas: Record<string, Schema> } }).components
  .schemas;

function resolve(schema: Schema): Schema {
  const reference = schema.$ref;
  return typeof reference === "string" ? resolve(schemas[reference.split("/").pop() ?? ""] ?? {}) : schema;
}

// The non-null alternative of a schema and whether null is accepted.
function unwrap(schema: Schema): { schema: Schema; nullable: boolean } {
  const resolved = resolve(schema);
  const anyOf = resolved.anyOf as Schema[] | undefined;
  if (!anyOf) return { schema: resolved, nullable: resolved.type === "null" };
  const nonNull = anyOf.filter((option) => resolve(option).type !== "null");
  if (nonNull.length !== 1 || !nonNull[0]) throw new Error("unsupported union in a response schema");
  return { schema: resolve(nonNull[0]), nullable: nonNull.length < anyOf.length };
}

interface Location {
  path: (string | number)[];
  value: Json;
  schema: Schema;
  nullable: boolean;
}

function locations(value: Json, schema: Schema, path: (string | number)[] = [], nullable = false): Location[] {
  const here: Location = { path, value, schema, nullable };
  if (Array.isArray(value)) {
    const items = unwrap((schema.items as Schema) ?? {});
    return [here, ...value.flatMap((item, index) => locations(item, items.schema, [...path, index], items.nullable))];
  }
  if (value !== null && typeof value === "object") {
    const properties = (schema.properties ?? {}) as Record<string, Schema>;
    return [
      here,
      ...Object.entries(value).flatMap(([key, child]) => {
        const property = unwrap(properties[key] ?? {});
        return locations(child, property.schema, [...path, key], property.nullable);
      }),
    ];
  }
  return [here];
}

function clone(value: Json): Json {
  return JSON.parse(JSON.stringify(value)) as Json;
}

function update(root: Json, path: (string | number)[], change: (parent: Json, key: string | number) => void): Json {
  const copy = clone(root);
  let parent: Json = copy;
  for (const key of path.slice(0, -1)) parent = (parent as Record<string | number, Json>)[key] as Json;
  const last = path[path.length - 1];
  if (last === undefined) throw new Error("root has no parent");
  change(parent, last);
  return copy;
}

function setAt(root: Json, path: (string | number)[], value: Json): Json {
  if (path.length === 0) return value;
  return update(root, path, (parent, key) => {
    (parent as Record<string | number, Json>)[key] = value;
  });
}

function wrongType(value: Json): Json {
  if (value === null) return { __unexpected__: true };
  if (Array.isArray(value)) return {};
  if (typeof value === "object") return [];
  if (typeof value === "string") return 42;
  return "not-the-expected-type";
}

const withBody = (Object.keys(operations) as OperationId[]).filter((id) => operations[id].validate !== null);

function validatorOf(id: OperationId): (data: unknown) => boolean {
  const validate = operations[id].validate as ((data: unknown) => boolean) | null;
  if (!validate) throw new Error(`${id} has no body`);
  return validate;
}

function rootSchema(id: OperationId): Schema {
  const name = (document as unknown as { paths: Record<string, Record<string, Schema>> }).paths[
    operations[id].path
  ]?.[operations[id].method.toLowerCase()] as Schema;
  const responses = name.responses as Record<string, { content: Record<string, { schema: Schema }> }>;
  const success = responses[String(operations[id].status)];
  return resolve(success?.content["application/json"]?.schema ?? {});
}

describe("generated validators", () => {
  it("cover every SPA operation with a JSON body, and only the logout has none", () => {
    expect(withBody).toHaveLength(14);
    expect(operations.logout.validate).toBeNull();
    expect(operations.logout.status).toBe(204);
  });

  it.each(withBody)("%s accepts its complete sample", (id) => {
    expect(validatorOf(id)(samples[id])).toBe(true);
  });

  it.each(withBody)("%s rejects every mutation of its sample", (id) => {
    const validate = validatorOf(id);
    const sample = samples[id] as Json;
    const all = locations(sample, rootSchema(id));
    let checked = 0;
    for (const location of all) {
      const label = `${id} at /${location.path.join("/")}`;
      const last = location.path[location.path.length - 1];
      if (typeof last === "string") {
        const missing = update(sample, location.path, (parent, key) => {
          delete (parent as Record<string | number, Json>)[key];
        });
        expect(validate(missing), `${label}: missing field`).toBe(false);
        checked++;
      }
      expect(validate(setAt(sample, location.path, wrongType(location.value))), `${label}: wrong type`).toBe(false);
      checked++;
      if (location.value !== null && typeof location.value === "object" && !Array.isArray(location.value)) {
        const extra = setAt(sample, [...location.path, "__unexpected__"], true);
        expect(validate(extra), `${label}: extra property`).toBe(false);
        checked++;
      }
      if (Array.isArray(location.schema.enum) && typeof location.value === "string") {
        expect(validate(setAt(sample, location.path, "__invalid_enum__")), `${label}: enum`).toBe(false);
        checked++;
      }
      if (location.path.length > 0 && location.value !== null) {
        expect(validate(setAt(sample, location.path, null)), `${label}: null`).toBe(location.nullable);
        checked++;
      }
    }
    expect(checked).toBeGreaterThan(0);
  });

  it("validates string formats as plain strings, as the ADR states", () => {
    const sample = clone(samples.get_opportunity as Json);
    const changed = setAt(setAt(sample, ["opportunity", "opportunity_id"], "not-a-uuid"), ["opportunity", "first_discovered_at"], "yesterday");
    expect(validatorOf("get_opportunity")(changed)).toBe(true);
  });
});
