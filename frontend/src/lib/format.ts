export const CATEGORIES = [
  "Food and Dining",
  "Groceries",
  "Shopping",
  "Transportation",
  "Fuel",
  "Entertainment",
  "Healthcare",
  "Education",
  "Utilities",
  "Rent",
  "Travel",
  "Subscriptions",
  "Transfers",
  "Income",
  "Other",
] as const;

export const EXPENSE_CATEGORIES = CATEGORIES.filter((c) => c !== "Income");

export const CATEGORY_COLORS: Record<string, string> = {
  "Food and Dining": "#C56B4E",
  Groceries: "#527C5A",
  Shopping: "#8F5B4A",
  Transportation: "#4A6B61",
  Fuel: "#7D6E52",
  Entertainment: "#A66E5E",
  Healthcare: "#3E6E66",
  Education: "#495D70",
  Utilities: "#6C7A6B",
  Rent: "#193B32",
  Travel: "#5C7682",
  Subscriptions: "#8C6D46",
  Transfers: "#7F847D",
  Income: "#527C5A",
  Other: "#9B9A93",
};

export function formatINR(value: number | null | undefined, maximumFractionDigits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits,
  }).format(value);
}

export function formatDateShort(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}
