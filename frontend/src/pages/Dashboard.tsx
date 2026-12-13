import {
  Activity,
  AlertCircle,
  Check,
  CheckCircle2,
  FileText,
  Loader2,
  RefreshCw,
  ShieldCheck,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { apiJson } from "../api/client";

interface DocumentItem {
  id: string;
  name: string;
  status: string;
  file_size: number;
  created_at: string;
}

interface ApprovalItem {
  id: string;
  summary: string;
  tool_name: string;
  status: string;
  created_at: string;
}

interface MetricsSnapshot {
  requests: {
    total: number;
    errors_total: number;
    error_rate: number;
  };
  latency_ms: {
    api_p50: number;
    api_p95: number;
    retrieval_p50: number;
    retrieval_p95: number;
  };
  tokens_and_cost: {
    total_tokens: number;
    estimated_cost_usd: number;
  };
}

interface AuditItem {
  id: string;
  event_type: string;
  target: string;
  outcome: string;
  timestamp: string;
}

export default function Dashboard() {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [metrics, setMetrics] = useState<MetricsSnapshot | null>(null);
  const [audits, setAudits] = useState<AuditItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async (isRefresh = false) => {
    if (isRefresh) {
      setRefreshing(true);
    } else {
      setLoading(true);
    }
    setError("");

    try {
      const [docsData, approvalsData] = await Promise.all([
        apiJson<DocumentItem[]>("/documents?offset=0&limit=100"),
        apiJson<ApprovalItem[]>("/approvals?limit=20"),
      ]);
      setDocuments(Array.isArray(docsData) ? docsData : []);
      setApprovals(Array.isArray(approvalsData) ? approvalsData : []);

      // Admin-only endpoints; ignore 403 for non-admin roles.
      try {
        const metricsData = await apiJson<MetricsSnapshot>("/metrics");
        setMetrics(metricsData);
      } catch {
        setMetrics(null);
      }

      try {
        const auditData = await apiJson<AuditItem[]>("/audit-events?limit=10");
        setAudits(Array.isArray(auditData) ? auditData : []);
      } catch {
        setAudits([]);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load dashboard data.",
      );
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const handleApproval = async (id: string, action: "approve" | "reject") => {
    try {
      await apiJson(`/approvals/${id}/${action}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ comment: `Reviewed on Dashboard (${action})` }),
      });
      await loadDashboard(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval action failed.");
    }
  };

  const indexedCount = documents.filter((d) => d.status === "indexed").length;
  const pendingApprovals = approvals.filter((a) => a.status === "pending");

  return (
    <div className="min-h-full bg-[#0b0f14] px-6 py-6 text-gray-100">
      <div className="mx-auto max-w-7xl space-y-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <h1 className="text-2xl font-semibold">Operations & Observability</h1>
            <p className="mt-1 text-sm text-gray-500">
              Knowledge base health, pending human approvals, latency, and audit trail.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void loadDashboard(true)}
            disabled={loading || refreshing}
            className="inline-flex items-center gap-2 rounded-lg border border-gray-700 bg-[#111720] px-4 py-2.5 text-sm font-medium text-gray-300 hover:bg-[#151b24] disabled:opacity-50"
          >
            <RefreshCw size={17} className={refreshing ? "animate-spin" : ""} />
            Refresh
          </button>
        </div>

        {error && (
          <div className="flex items-center gap-3 rounded-xl border border-red-900 bg-red-950/30 px-4 py-3 text-sm text-red-400">
            <AlertCircle size={18} />
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm text-gray-500">Indexed Documents</p>
              <FileText size={18} className="text-indigo-400" />
            </div>
            <p className="mt-3 text-3xl font-semibold">
              {loading ? "—" : `${indexedCount}/${documents.length}`}
            </p>
          </div>

          <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm text-gray-500">Pending Approvals</p>
              <ShieldCheck size={18} className="text-amber-400" />
            </div>
            <p className="mt-3 text-3xl font-semibold text-amber-400">
              {loading ? "—" : pendingApprovals.length}
            </p>
          </div>

          <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm text-gray-500">API Latency (p95)</p>
              <Activity size={18} className="text-emerald-400" />
            </div>
            <p className="mt-3 text-3xl font-semibold text-emerald-400">
              {metrics ? `${metrics.latency_ms.api_p95} ms` : "Admin only"}
            </p>
          </div>

          <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-5">
            <div className="flex items-center justify-between">
              <p className="text-sm text-gray-500">Token Cost (Est.)</p>
              <CheckCircle2 size={18} className="text-violet-400" />
            </div>
            <p className="mt-3 text-3xl font-semibold text-violet-400">
              {metrics
                ? `$${metrics.tokens_and_cost.estimated_cost_usd.toFixed(4)}`
                : "Admin only"}
            </p>
          </div>
        </div>

        {/* Pending Approvals */}
        <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-6">
          <h2 className="font-semibold">Human Approval Queue</h2>
          <p className="mt-1 text-xs text-gray-500">
            Sensitive external actions waiting for administrator review.
          </p>

          {loading ? (
            <div className="flex items-center gap-2 py-8 text-sm text-gray-500">
              <Loader2 size={16} className="animate-spin" /> Loading approvals...
            </div>
          ) : approvals.length === 0 ? (
            <p className="py-6 text-sm text-gray-500">No approval requests recorded.</p>
          ) : (
            <div className="mt-4 divide-y divide-gray-800">
              {approvals.map((item) => (
                <div
                  key={item.id}
                  className="flex flex-col gap-3 py-3 md:flex-row md:items-center md:justify-between"
                >
                  <div>
                    <p className="text-sm font-medium text-gray-200">{item.summary}</p>
                    <p className="text-xs text-gray-500">
                      Tool: {item.tool_name} · Status: {item.status}
                    </p>
                  </div>
                  {item.status === "pending" && (
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => void handleApproval(item.id, "approve")}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500"
                      >
                        <Check size={14} /> Approve
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleApproval(item.id, "reject")}
                        className="inline-flex items-center gap-1 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-500"
                      >
                        <X size={14} /> Reject
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Audit Events */}
        {audits.length > 0 && (
          <div className="rounded-xl border border-gray-800 bg-[#0f141b] p-6">
            <h2 className="font-semibold">Recent Audit Events</h2>
            <div className="mt-4 divide-y divide-gray-800 text-xs">
              {audits.map((evt) => (
                <div key={evt.id} className="flex items-center justify-between py-2.5">
                  <div>
                    <span className="font-medium text-gray-200">{evt.event_type}</span>
                    <span className="ml-2 text-gray-500">{evt.target}</span>
                  </div>
                  <span className="rounded border border-gray-700 px-2 py-0.5 text-gray-300">
                    {evt.outcome}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
