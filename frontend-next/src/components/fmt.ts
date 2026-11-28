/**
 * All formatting goes through Intl — locale-aware, tabular-safe, and honest
 * about null (rendered as "—" by the caller, never invented).
 */
const nf = (options: Intl.NumberFormatOptions) => new Intl.NumberFormat("en-US", options)

export const fmtInt = (n: number) => nf({ maximumFractionDigits: 0 }).format(n)
export const fmtNum1 = (n: number) => nf({ maximumFractionDigits: 1 }).format(n)
export const fmtNum2 = (n: number) => nf({ maximumFractionDigits: 2 }).format(n)
export const fmtNum4 = (n: number) => nf({ maximumFractionDigits: 4 }).format(n)
export const fmtUsd = (n: number) =>
  nf({ style: "currency", currency: "USD", maximumFractionDigits: 0 }).format(n)
export const fmtUsdCompact = (n: number) =>
  nf({
    style: "currency",
    currency: "USD",
    notation: "compact",
    maximumFractionDigits: 2
  }).format(n)

export const fmtDate = (d: Date) =>
  new Intl.DateTimeFormat("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric"
  }).format(d)

export const fmtTime = (d: Date) =>
  new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit"
  }).format(d)
