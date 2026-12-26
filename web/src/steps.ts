export type Action = { op: string; target: string; value: string };
export type Flow = { name: string; site: string; steps: Action[] };
export function reorder<T>(items: T[], from: number, to: number) {
  if (from < 0 || from >= items.length || to < 0 || to >= items.length)
    return items;
  const result = items.slice();
  result.splice(to, 0, ...result.splice(from, 1));
  return result;
}

export function submissionId() {
  // The internal Compose test hostname is an HTTP origin without randomUUID.
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  return Array.from(bytes, (v, i) =>
    ([4, 6, 8, 10].includes(i) ? "-" : "") + v.toString(16).padStart(2, "0")
  ).join("");
}
