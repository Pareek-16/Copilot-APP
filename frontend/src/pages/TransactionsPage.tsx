import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Check,
  Edit3,
  FileUp,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { useApp } from "../context/AppContext";
import { apiRequest } from "../lib/api";
import { CATEGORIES, formatDateShort, formatINR } from "../lib/format";
import { EmptyState } from "../components/EmptyState";

export function TransactionsPage() {
  const { dataScope, activateDemoWorkspace } = useApp();
  const [txns, setTxns] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [minAmount, setMinAmount] = useState("");
  const [maxAmount, setMaxAmount] = useState("");
  const [duplicatesOnly, setDuplicatesOnly] = useState(false);

  // Manual Add Modal
  const [showAdd, setShowAdd] = useState(false);
  const [newTxn, setNewTxn] = useState({
    txn_date: new Date().toISOString().slice(0, 10),
    description: "",
    merchant: "",
    amount: "",
    txn_type: "debit",
    category: "",
    notes: "",
  });

  // Edit / Details Modal
  const [editing, setEditing] = useState<any>(null);

  // CSV 3-step Wizard Modal
  const [showCsv, setShowCsv] = useState(false);
  const [csvStep, setCsvStep] = useState<1 | 2 | 3>(1);
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvColumns, setCsvColumns] = useState<string[]>([]);
  const [csvSample, setCsvSample] = useState<any[]>([]);
  const [mapping, setMapping] = useState<any>({});
  const [previewRows, setPreviewRows] = useState<any[]>([]);
  const [previewSummary, setPreviewSummary] = useState<any>(null);
  const [previewErrors, setPreviewErrors] = useState<string[]>([]);
  const [csvBusy, setCsvBusy] = useState(false);
  const [csvError, setCsvError] = useState("");

  const fetchTransactions = async () => {
    setLoading(true);
    try {
      const p = new URLSearchParams();
      p.set("data_scope", dataScope);
      if (search) p.set("search", search);
      if (categoryFilter) p.set("category", categoryFilter);
      if (startDate) p.set("start_date", startDate);
      if (endDate) p.set("end_date", endDate);
      if (minAmount) p.set("min_amount", minAmount);
      if (maxAmount) p.set("max_amount", maxAmount);
      if (duplicatesOnly) p.set("duplicates_only", "true");
      const res = await apiRequest(`/api/transactions?${p.toString()}`);
      setTxns(res.transactions || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTransactions();
  }, [dataScope, search, categoryFilter, startDate, endDate, minAmount, maxAmount, duplicatesOnly]);

  const handleCreateManual = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest(`/api/transactions?data_scope=${dataScope}`, {
      method: "POST",
      body: JSON.stringify({
        txn_date: newTxn.txn_date,
        description: newTxn.description,
        merchant: newTxn.merchant || undefined,
        amount: Number(newTxn.amount),
        txn_type: newTxn.txn_type,
        category: newTxn.category || undefined,
        notes: newTxn.notes,
        is_demo: dataScope === "demo",
      }),
    });
    setShowAdd(false);
    setNewTxn({
      txn_date: new Date().toISOString().slice(0, 10),
      description: "",
      merchant: "",
      amount: "",
      txn_type: "debit",
      category: "",
      notes: "",
    });
    fetchTransactions();
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    await apiRequest(`/api/transactions/${editing.id}`, {
      method: "PUT",
      body: JSON.stringify({
        txn_date: editing.txn_date,
        merchant: editing.merchant,
        description: editing.description,
        amount: Number(editing.amount),
        txn_type: editing.txn_type,
        category: editing.category,
        notes: editing.notes || "",
        learn_merchant_category: true,
      }),
    });
    setEditing(null);
    fetchTransactions();
  };

  const handleDelete = async (id: string) => {
    await apiRequest(`/api/transactions/${id}`, { method: "DELETE" });
    fetchTransactions();
  };

  // CSV Step 1 -> Inspect
  const handleCsvInspect = async (file: File) => {
    setCsvError("");
    setCsvBusy(true);
    setCsvFile(file);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiRequest("/api/transactions/csv/inspect", { method: "POST", body: fd });
      setCsvColumns(res.columns);
      setCsvSample(res.sample_rows);
      setMapping(res.suggested_mapping);
      setCsvStep(2);
    } catch (err: any) {
      setCsvError(err.message || "Could not read CSV file");
    } finally {
      setCsvBusy(false);
    }
  };

  // CSV Step 2 -> Preview with Pandas
  const handleCsvPreview = async () => {
    if (!csvFile) return;
    setCsvError("");
    setCsvBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", csvFile);
      fd.append("mapping_json", JSON.stringify(mapping));
      fd.append("data_scope", dataScope);
      const res = await apiRequest("/api/transactions/csv/preview", { method: "POST", body: fd });
      setPreviewRows(res.rows || []);
      setPreviewSummary(res.summary);
      setPreviewErrors(res.errors || []);
      setCsvStep(3);
    } catch (err: any) {
      setCsvError(err.message || "CSV preview failed");
    } finally {
      setCsvBusy(false);
    }
  };

  // CSV Step 3 -> Commit
  const handleCsvCommit = async () => {
    setCsvError("");
    setCsvBusy(true);
    try {
      await apiRequest("/api/transactions/csv/commit", {
        method: "POST",
        body: JSON.stringify({ rows: previewRows, is_demo: dataScope === "demo" }),
      });
      setShowCsv(false);
      setCsvStep(1);
      setCsvFile(null);
      setPreviewRows([]);
      fetchTransactions();
    } catch (err: any) {
      setCsvError(err.message || "Commit failed");
    } finally {
      setCsvBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#193B32]">Transactions</h1>
          <p className="text-xs text-[#5A605A]">
            Manage UPI transactions, map CSV statements, review suspected duplicates, and refine merchant categories.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setShowCsv(true);
              setCsvStep(1);
              setCsvError("");
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#193B32] bg-white px-3.5 py-2 text-xs font-semibold text-[#193B32] hover:bg-[#EAE7DE]"
          >
            <FileUp className="h-4 w-4" />
            Import CSV Statement
          </button>
          <button
            type="button"
            onClick={() => setShowAdd(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#193B32] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#132E27]"
          >
            <Plus className="h-4 w-4" />
            Add Transaction
          </button>
        </div>
      </div>

      {/* Filter Bar */}
      <div className="grid gap-3 rounded-lg border border-[#DEDCD3] bg-white p-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#5A605A]" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search merchant or description..."
            className="w-full rounded-md border border-[#DEDCD3] bg-[#F5F2EA] py-1.5 pl-8 pr-3 text-xs focus:border-[#193B32] focus:bg-white focus:outline-none"
          />
        </div>
        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          className="rounded-md border border-[#DEDCD3] bg-[#F5F2EA] px-2.5 py-1.5 text-xs focus:border-[#193B32] focus:outline-none"
        >
          <option value="">All Categories</option>
          {CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <div className="flex items-center gap-1.5">
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="w-full rounded-md border border-[#DEDCD3] bg-[#F5F2EA] px-2 py-1.5 text-xs"
            title="Start date"
          />
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="w-full rounded-md border border-[#DEDCD3] bg-[#F5F2EA] px-2 py-1.5 text-xs"
            title="End date"
          />
        </div>
        <div className="flex items-center gap-1.5">
          <input
            type="number"
            value={minAmount}
            onChange={(e) => setMinAmount(e.target.value)}
            placeholder="Min ₹"
            className="w-full rounded-md border border-[#DEDCD3] bg-[#F5F2EA] px-2 py-1.5 text-xs"
          />
          <input
            type="number"
            value={maxAmount}
            onChange={(e) => setMaxAmount(e.target.value)}
            placeholder="Max ₹"
            className="w-full rounded-md border border-[#DEDCD3] bg-[#F5F2EA] px-2 py-1.5 text-xs"
          />
        </div>
        <label className="flex items-center gap-2 text-xs font-medium text-[#292D29]">
          <input
            type="checkbox"
            checked={duplicatesOnly}
            onChange={(e) => setDuplicatesOnly(e.target.checked)}
            className="accent-[#193B32]"
          />
          Potential Duplicates
        </label>
      </div>

      {/* Table */}
      {loading ? (
        <div className="h-64 animate-pulse rounded-lg border border-[#DEDCD3] bg-white" />
      ) : txns.length === 0 ? (
        <EmptyState
          icon={<FileUp className="h-5 w-5" />}
          title="No transactions match this view"
          description="Import a bank or UPI CSV statement, add a manual entry, or load the Sample UPI Dataset."
          actionLabel="Import CSV Statement"
          onAction={() => setShowCsv(true)}
          secondaryActionLabel={dataScope === "real" ? "Load Sample UPI Dataset" : undefined}
          onSecondaryAction={dataScope === "real" ? activateDemoWorkspace : undefined}
        />
      ) : (
        <div className="overflow-x-auto rounded-lg border border-[#DEDCD3] bg-white">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#DEDCD3] bg-[#EAE7DE] text-[11px] font-semibold uppercase tracking-wider text-[#5A605A]">
              <tr>
                <th className="px-4 py-3">Date</th>
                <th className="px-4 py-3">Merchant & Narration</th>
                <th className="px-4 py-3">Category</th>
                <th className="px-4 py-3">Flags</th>
                <th className="px-4 py-3 text-right">Amount</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DEDCD3]">
              {txns.map((t) => (
                <tr key={t.id} className="hover:bg-[#F5F2EA]/70">
                  <td className="whitespace-nowrap px-4 py-3 text-[#5A605A] num-tabular">
                    {formatDateShort(t.txn_date)}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-[#292D29]">{t.merchant}</div>
                    <div className="max-w-md truncate text-[11px] text-[#5A605A]">{t.description}</div>
                  </td>
                  <td className="px-4 py-3">
                    <span className="inline-block rounded border border-[#DEDCD3] bg-[#F5F2EA] px-2 py-0.5 text-[11px] font-medium text-[#292D29]">
                      {t.category}
                    </span>
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      {t.is_potential_duplicate && (
                        <span className="rounded bg-[#C28A39]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#C28A39]">
                          Possible Duplicate
                        </span>
                      )}
                      {t.needs_review && (
                        <span className="rounded bg-[#C56B4E]/15 px-1.5 py-0.5 text-[10px] font-semibold text-[#C56B4E]">
                          Verify Category
                        </span>
                      )}
                      {t.is_recurring && (
                        <span className="rounded bg-[#193B32]/10 px-1.5 py-0.5 text-[10px] font-semibold text-[#193B32]">
                          Recurring
                        </span>
                      )}
                    </div>
                  </td>
                  <td
                    className={`whitespace-nowrap px-4 py-3 text-right font-semibold num-tabular ${
                      t.txn_type === "credit" ? "text-[#527C5A]" : "text-[#292D29]"
                    }`}
                  >
                    {t.txn_type === "credit" ? "+" : "-"}
                    {formatINR(t.amount, 2)}
                  </td>
                  <td className="whitespace-nowrap px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={() => setEditing({ ...t })}
                      className="mr-2 rounded p-1 text-[#5A605A] hover:bg-[#EAE7DE] hover:text-[#193B32]"
                      title="Edit or recategorize"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDelete(t.id)}
                      className="rounded p-1 text-[#5A605A] hover:bg-[#B94D45]/10 hover:text-[#B94D45]"
                      title="Delete transaction"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Manual Transaction Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-md rounded-lg border border-[#DEDCD3] bg-white p-6">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-base font-bold text-[#193B32]">Add Transaction</h2>
              <button type="button" onClick={() => setShowAdd(false)}>
                <X className="h-4 w-4 text-[#5A605A]" />
              </button>
            </div>
            <form onSubmit={handleCreateManual} className="mt-4 space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-medium">Date</label>
                  <input
                    type="date"
                    required
                    value={newTxn.txn_date}
                    onChange={(e) => setNewTxn({ ...newTxn, txn_date: e.target.value })}
                    className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                  />
                </div>
                <div>
                  <label className="font-medium">Type</label>
                  <select
                    value={newTxn.txn_type}
                    onChange={(e) => setNewTxn({ ...newTxn, txn_type: e.target.value })}
                    className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                  >
                    <option value="debit">Expense (Debit)</option>
                    <option value="credit">Income (Credit)</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="font-medium">Merchant (optional — auto-extracted if blank)</label>
                <input
                  type="text"
                  value={newTxn.merchant}
                  onChange={(e) => setNewTxn({ ...newTxn, merchant: e.target.value })}
                  placeholder="Swiggy, DMart, Employer..."
                  className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                />
              </div>
              <div>
                <label className="font-medium">Description / UPI Narration</label>
                <input
                  type="text"
                  required
                  value={newTxn.description}
                  onChange={(e) => setNewTxn({ ...newTxn, description: e.target.value })}
                  placeholder="UPI/DR/SWIGGY ORDER/swiggy@okicici"
                  className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-medium">Amount (₹)</label>
                  <input
                    type="number"
                    step="0.01"
                    min="1"
                    required
                    value={newTxn.amount}
                    onChange={(e) => setNewTxn({ ...newTxn, amount: e.target.value })}
                    className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                  />
                </div>
                <div>
                  <label className="font-medium">Category (auto if blank)</label>
                  <select
                    value={newTxn.category}
                    onChange={(e) => setNewTxn({ ...newTxn, category: e.target.value })}
                    className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                  >
                    <option value="">Auto-Categorise</option>
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAdd(false)}
                  className="rounded-lg border border-[#DEDCD3] px-4 py-2 font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#193B32] px-4 py-2 font-semibold text-white"
                >
                  Save Transaction
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit / Recategorize Modal */}
      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-md rounded-lg border border-[#DEDCD3] bg-white p-6">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-base font-bold text-[#193B32]">Edit Transaction</h2>
              <button type="button" onClick={() => setEditing(null)}>
                <X className="h-4 w-4 text-[#5A605A]" />
              </button>
            </div>
            <form onSubmit={handleSaveEdit} className="mt-4 space-y-3 text-xs">
              <div>
                <label className="font-medium">Merchant</label>
                <input
                  type="text"
                  required
                  value={editing.merchant}
                  onChange={(e) => setEditing({ ...editing, merchant: e.target.value })}
                  className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                />
              </div>
              <div>
                <label className="font-medium">Category (teaches Categorisation Agent memory)</label>
                <select
                  value={editing.category}
                  onChange={(e) => setEditing({ ...editing, category: e.target.value })}
                  className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                >
                  {CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-medium">Amount (₹)</label>
                  <input
                    type="number"
                    step="0.01"
                    required
                    value={editing.amount}
                    onChange={(e) => setEditing({ ...editing, amount: e.target.value })}
                    className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                  />
                </div>
                <div>
                  <label className="font-medium">Date</label>
                  <input
                    type="date"
                    required
                    value={String(editing.txn_date).slice(0, 10)}
                    onChange={(e) => setEditing({ ...editing, txn_date: e.target.value })}
                    className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                  />
                </div>
              </div>
              <div>
                <label className="font-medium">Notes</label>
                <input
                  type="text"
                  value={editing.notes || ""}
                  onChange={(e) => setEditing({ ...editing, notes: e.target.value })}
                  className="mt-1 w-full rounded border border-[#DEDCD3] px-2.5 py-2"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditing(null)}
                  className="rounded-lg border border-[#DEDCD3] px-4 py-2 font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#193B32] px-4 py-2 font-semibold text-white"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* 3-Step CSV Import Wizard */}
      {showCsv && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4">
          <div className="max-h-[90vh] w-full max-w-4xl overflow-y-auto rounded-lg border border-[#DEDCD3] bg-white p-6">
            <div className="flex items-center justify-between border-b border-[#DEDCD3] pb-3">
              <div>
                <h2 className="font-display text-lg font-bold text-[#193B32]">
                  Import UPI / Bank Statement (CSV)
                </h2>
                <p className="text-xs text-[#5A605A]">
                  Step {csvStep} of 3:{" "}
                  {csvStep === 1
                    ? "Upload CSV File"
                    : csvStep === 2
                    ? "Flexible Column Mapping"
                    : "Review Normalized Transactions & Suspected Duplicates"}
                </p>
              </div>
              <button type="button" onClick={() => setShowCsv(false)}>
                <X className="h-5 w-5 text-[#5A605A]" />
              </button>
            </div>

            {csvError && (
              <div className="mt-4 rounded border border-[#B94D45]/40 bg-[#B94D45]/10 px-3 py-2 text-xs text-[#B94D45]">
                {csvError}
              </div>
            )}

            {csvStep === 1 && (
              <div className="mt-6 rounded-lg border-2 border-dashed border-[#DEDCD3] bg-[#F5F2EA] p-8 text-center">
                <FileUp className="mx-auto h-8 w-8 text-[#193B32]" />
                <p className="mt-3 text-sm font-semibold text-[#292D29]">
                  Select a CSV bank or UPI statement (max 5 MB)
                </p>
                <p className="mt-1 text-xs text-[#5A605A]">
                  Supports HDFC, ICICI, SBI, Axis, Kotak, Paytm, GPay, and custom CSV column headers.
                </p>
                <input
                  type="file"
                  accept=".csv"
                  disabled={csvBusy}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleCsvInspect(f);
                  }}
                  className="mt-4 text-xs"
                />
              </div>
            )}

            {csvStep === 2 && (
              <div className="mt-5 space-y-4 text-xs">
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {[
                    ["date_col", "Date Column *"],
                    ["description_col", "Description / Narration *"],
                    ["amount_col", "Single Amount Column"],
                    ["debit_col", "Debit / Withdrawal Column"],
                    ["credit_col", "Credit / Deposit Column"],
                    ["type_col", "Dr/Cr Type Column"],
                    ["merchant_col", "Merchant Column (Optional)"],
                    ["upi_ref_col", "UPI Ref / UTR Column"],
                  ].map(([key, label]) => (
                    <div key={key}>
                      <label className="font-medium text-[#292D29]">{label}</label>
                      <select
                        value={mapping[key] || ""}
                        onChange={(e) => setMapping({ ...mapping, [key]: e.target.value || null })}
                        className="mt-1 w-full rounded border border-[#DEDCD3] bg-[#F5F2EA] px-2 py-1.5"
                      >
                        <option value="">-- Not Mapped --</option>
                        {csvColumns.map((col) => (
                          <option key={col} value={col}>
                            {col}
                          </option>
                        ))}
                      </select>
                    </div>
                  ))}
                </div>

                {csvSample.length > 0 && (
                  <div className="overflow-x-auto rounded border border-[#DEDCD3]">
                    <div className="bg-[#EAE7DE] px-3 py-1.5 font-semibold">Sample CSV Rows</div>
                    <table className="w-full text-left text-[11px]">
                      <thead>
                        <tr className="border-b border-[#DEDCD3]">
                          {csvColumns.map((c) => (
                            <th key={c} className="px-2.5 py-1.5 font-medium">
                              {c}
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {csvSample.slice(0, 3).map((r, i) => (
                          <tr key={i} className="border-b border-[#DEDCD3]/60">
                            {csvColumns.map((c) => (
                              <td key={c} className="max-w-[160px] truncate px-2.5 py-1.5">
                                {r[c]}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setCsvStep(1)}
                    className="rounded-lg border border-[#DEDCD3] px-4 py-2 font-medium"
                  >
                    Back
                  </button>
                  <button
                    type="button"
                    disabled={csvBusy}
                    onClick={handleCsvPreview}
                    className="rounded-lg bg-[#193B32] px-4 py-2 font-semibold text-white"
                  >
                    {csvBusy ? "Processing with Pandas..." : "Preview Normalized Records"}
                  </button>
                </div>
              </div>
            )}

            {csvStep === 3 && (
              <div className="mt-5 space-y-4 text-xs">
                {previewSummary && (
                  <div className="flex flex-wrap gap-3">
                    <span className="rounded border border-[#DEDCD3] bg-[#F5F2EA] px-3 py-1.5 font-semibold">
                      Parsed: {previewSummary.total_parsed}
                    </span>
                    <span className="rounded border border-[#C28A39]/40 bg-[#C28A39]/10 px-3 py-1.5 font-semibold text-[#C28A39]">
                      Suspected Duplicates for Review: {previewSummary.potential_duplicates}
                    </span>
                    <span className="rounded border border-[#C56B4E]/40 bg-[#C56B4E]/10 px-3 py-1.5 font-semibold text-[#C56B4E]">
                      Needs Category Review: {previewSummary.needs_review}
                    </span>
                  </div>
                )}

                {previewErrors.length > 0 && (
                  <div className="rounded border border-[#B94D45]/40 bg-[#B94D45]/5 p-2.5 text-[11px] text-[#B94D45]">
                    Skipped rows: {previewErrors.slice(0, 5).join(" | ")}
                  </div>
                )}

                <div className="max-h-80 overflow-y-auto rounded border border-[#DEDCD3]">
                  <table className="w-full text-left text-[11px]">
                    <thead className="sticky top-0 bg-[#EAE7DE] font-semibold">
                      <tr>
                        <th className="px-2.5 py-2">Import</th>
                        <th className="px-2.5 py-2">Date</th>
                        <th className="px-2.5 py-2">Merchant</th>
                        <th className="px-2.5 py-2">Category</th>
                        <th className="px-2.5 py-2">Review Flag</th>
                        <th className="px-2.5 py-2 text-right">Amount</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#DEDCD3]">
                      {previewRows.map((row, idx) => (
                        <tr key={idx} className={row.is_potential_duplicate ? "bg-[#C28A39]/5" : ""}>
                          <td className="px-2.5 py-2">
                            <input
                              type="checkbox"
                              checked={row.include}
                              onChange={(e) => {
                                const next = [...previewRows];
                                next[idx] = { ...row, include: e.target.checked };
                                setPreviewRows(next);
                              }}
                              className="accent-[#193B32]"
                            />
                          </td>
                          <td className="whitespace-nowrap px-2.5 py-2">{row.txn_date}</td>
                          <td className="px-2.5 py-2">
                            <div className="font-semibold">{row.merchant}</div>
                            <div className="max-w-xs truncate text-[#5A605A]">{row.description}</div>
                          </td>
                          <td className="px-2.5 py-2">
                            <select
                              value={row.category}
                              onChange={(e) => {
                                const next = [...previewRows];
                                next[idx] = { ...row, category: e.target.value, needs_review: false };
                                setPreviewRows(next);
                              }}
                              className="rounded border border-[#DEDCD3] bg-white px-1.5 py-1"
                            >
                              {CATEGORIES.map((c) => (
                                <option key={c} value={c}>
                                  {c}
                                </option>
                              ))}
                            </select>
                          </td>
                          <td className="px-2.5 py-2">
                            {row.is_potential_duplicate ? (
                              <span className="inline-flex items-center gap-1 text-[#C28A39]" title={row.duplicate_reason}>
                                <AlertTriangle className="h-3 w-3" />
                                Possible Duplicate
                              </span>
                            ) : row.needs_review ? (
                              <span className="text-[#C56B4E]">Low Confidence ({Math.round(row.confidence_score * 100)}%)</span>
                            ) : (
                              <span className="inline-flex items-center gap-1 text-[#527C5A]">
                                <Check className="h-3 w-3" /> Ready
                              </span>
                            )}
                          </td>
                          <td className="whitespace-nowrap px-2.5 py-2 text-right font-semibold num-tabular">
                            {row.txn_type === "credit" ? "+" : "-"}
                            {formatINR(row.amount, 2)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setCsvStep(2)}
                    className="rounded-lg border border-[#DEDCD3] px-4 py-2 font-medium"
                  >
                    Adjust Mapping
                  </button>
                  <button
                    type="button"
                    disabled={csvBusy}
                    onClick={handleCsvCommit}
                    className="rounded-lg bg-[#193B32] px-4 py-2 font-semibold text-white"
                  >
                    {csvBusy
                      ? "Importing..."
                      : `Confirm Import (${previewRows.filter((r) => r.include).length} rows)`}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
