/** Presentation only: publisher identifiers and counts remain unchanged. */
export const distributionOrder = {
  altitude: ['ground', 'below_10000', '10000_19999', '20000_29999', '30000_39999', '40000_plus', 'unknown'],
  speed: ['below_100', '100_249', '250_399', '400_499', '500_plus', 'unknown'],
} as const;

export function displayCategory(value: string): string {
  if (value.toLowerCase() === 'unknown') return 'Unknown';
  if (value.toLowerCase() === 'ground') return 'Ground';
  const number = (part: string) => Number(part).toLocaleString('en-US');
  const below = value.match(/^below_(\d+)$/);
  if (below) return `Below ${number(below[1])}`;
  const range = value.match(/^(\d+)_(\d+)$/);
  if (range) return `${number(range[1])}–${number(range[2])}`;
  const plus = value.match(/^(\d+)_plus$/);
  if (plus) return `${number(plus[1])}+`;
  // Preserve aircraft codes and names; humanize machine identifiers only.
  if (!value.includes('_')) return value;
  const words = value.replace(/_+/g, ' ');
  return words.charAt(0).toUpperCase() + words.slice(1);
}

export function compareDistributionBands(left: string, right: string, kind: keyof typeof distributionOrder) {
  const order: readonly string[] = distributionOrder[kind];
  const rank = (value: string) => {
    const index = order.indexOf(value);
    return index < 0 ? order.length : index;
  };
  return rank(left) - rank(right) || left.localeCompare(right, undefined, { numeric: true });
}
