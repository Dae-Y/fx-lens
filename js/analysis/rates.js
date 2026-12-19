// Keep the numeric results in sync with scripts/analysis.py. No display rounding here.
export const MIN_OBSERVATIONS = 5;
export const TARGETS = [900, 950, 1000];

function positive(value) {
  if (!Number.isFinite(value) || value <= 0) throw new RangeError("Invalid positive value");
  return value;
}

function finite(values) {
  if (!Object.values(values).every(Number.isFinite)) throw new RangeError("Invalid calculation");
  return values;
}

export function movement(first, last) {
  const a0 = positive(first.aud_usd);
  const a1 = positive(last.aud_usd);
  const r0 = positive(first.aud_krw);
  const r1 = positive(last.aud_krw);
  const b0 = positive(r0 / a0);
  const b1 = positive(r1 / a1);
  // Shapley values average both orders of changing the two legs.
  const aud = (a1 - a0) * (b0 + b1) / 2;
  const krw = (b1 - b0) * (a0 + a1) / 2;
  const net = r1 - r0;
  const values = finite({
    start_usd_krw: b0, end_usd_krw: b1,
    aud_return: a1 / a0 - 1, krw_return: b0 / b1 - 1, pair_return: r1 / r0 - 1,
    aud_contribution: aud, krw_contribution: krw, net,
    aud_only: a1 * b0, krw_only: a0 * b1,
  });
  const visible = Math.abs(net) >= 0.01 && Math.min(Math.abs(aud), Math.abs(krw)) >= 0.005;
  const shares = visible && Math.sign(aud) === Math.sign(krw) ? [aud / net, krw / net] : null;
  return { ...values, shares };
}

export function compareAmount(amount, latest, reference) {
  positive(amount);
  positive(latest);
  positive(reference);
  if (amount > 1_000_000_000) throw new RangeError("Amount outside the supported range");
  // Subtract the unrounded amounts so a small rate delta isn't scaled up with its float error.
  const converted = amount * latest;
  const comparison = amount * reference;
  return finite({ converted, comparison, difference: converted - comparison });
}

export function simulate(audUsd, usdKrw) {
  const a = positive(audUsd);
  const b = positive(usdKrw);
  return {
    aud_krw: positive(a * b),
    targets: TARGETS.map((target) => ({
      target, aud_usd: positive(target / b), usd_krw: positive(target / a),
    })),
  };
}

export function percentile(rates) {
  const latest = rates.at(-1);
  let below = 0;
  let equal = 0;
  for (const rate of rates) {
    positive(rate);
    if (rate < latest) below++;
    if (rate === latest) equal++;
  }
  return rates.length < MIN_OBSERVATIONS ? null : 100 * (below + 0.5 * equal) / rates.length;
}

function parseNumber(value, pattern, max) {
  if (typeof value !== "string" || !pattern.test(value)) return null;
  const n = Number(value.replaceAll(",", ""));
  return n > 0 && n <= max ? n : null;
}

export function parseAmount(value) {
  return parseNumber(value, /^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?$/, 1_000_000_000);
}

export function parseRate(value) {
  return parseNumber(value, /^(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,8})?$/, 1_000_000);
}
