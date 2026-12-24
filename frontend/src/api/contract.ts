import contract from '../../../src/publishing/snapshot_contract.json';

type Rule = {
  $ref?: string; anyOf?: Rule[]; const?: unknown; enum?: unknown[];
  type?: string | string[]; pattern?: string; format?: string;
  minimum?: number; maximum?: number; items?: Rule;
  required?: string[]; properties?: Record<string, Rule>;
  additionalProperties?: boolean | Rule;
};
const definitions = contract.$defs as Record<string, Rule>;
export function matchesSnapshotContract(value: unknown, rule: Rule = contract): boolean {
  if (rule.$ref) return matchesSnapshotContract(value, definitions[rule.$ref.split('/').at(-1)!]);
  if (rule.anyOf) return rule.anyOf.some((option) => matchesSnapshotContract(value, option));
  if ('const' in rule) return value === rule.const;
  if (rule.enum && !rule.enum.includes(value)) return false;
  if (Array.isArray(rule.type)) return rule.type.some((type) => matchesSnapshotContract(value, { ...rule, type }));
  switch (rule.type) {
    case 'null': return value === null;
    case 'boolean': return typeof value === 'boolean';
    case 'integer':
    case 'number': return typeof value === 'number' && Number.isFinite(value) &&
      (rule.type !== 'integer' || Number.isInteger(value)) &&
      value >= (rule.minimum ?? -Infinity) && value <= (rule.maximum ?? Infinity);
    case 'string': return typeof value === 'string' &&
      (!rule.pattern || new RegExp(rule.pattern).test(value)) &&
      (rule.format !== 'date-time' || /(?:Z|[+-]\d{2}:\d{2})$/.test(value) && Number.isFinite(Date.parse(value)));
    case 'array': return Array.isArray(value) && value.every((item) => matchesSnapshotContract(item, rule.items!));
    case 'object': {
      if (typeof value !== 'object' || value === null || Array.isArray(value)) return false;
      const record = value as Record<string, unknown>;
      if (rule.required?.some((key) => !(key in record))) return false;
      return Object.entries(record).every(([key, item]) => {
        if (rule.properties?.[key]) return matchesSnapshotContract(item, rule.properties[key]);
        return rule.additionalProperties === undefined || rule.additionalProperties === true ||
          typeof rule.additionalProperties === 'object' && matchesSnapshotContract(item, rule.additionalProperties);
      });
    }
    default: return true;
  }
}
