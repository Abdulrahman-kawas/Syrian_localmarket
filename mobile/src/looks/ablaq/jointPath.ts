/**
 * The locking joint (المفصل المعشّق) between two stones of an ablaq arch: the one shape that appears in every
 * governorate and never changes. Returns the edge from (x, 0) to (x, height); the tongue reaches `depth`
 * sideways. Continue it with `M`/`H`/`Z` to close a stone.
 */
export function jointEdge(height: number, depth: number, x = 0): string {
  const h = height;
  const d = depth;
  const n = (value: number) => Math.round(value * 100) / 100;
  return (
    `L${n(x)} ${n(h * 0.26)}` +
    `C${n(x)} ${n(h * 0.37)} ${n(x + d * 0.3)} ${n(h * 0.335)} ${n(x + d * 0.62)} ${n(h * 0.335)}` +
    `C${n(x + d * 1.14)} ${n(h * 0.335)} ${n(x + d * 1.14)} ${n(h * 0.665)} ${n(x + d * 0.62)} ${n(h * 0.665)}` +
    `C${n(x + d * 0.3)} ${n(h * 0.665)} ${n(x)} ${n(h * 0.63)} ${n(x)} ${n(h * 0.74)}` +
    `L${n(x)} ${n(h)}`
  );
}
