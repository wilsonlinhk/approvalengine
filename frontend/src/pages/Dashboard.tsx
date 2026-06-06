import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { listEstimates, listPurchaseRequests } from "../services/api";
import { usePendingApprovals } from "../hooks/useApproval";
import { StatusBadge } from "../components/StatusBadge";

export function Dashboard() {
  const { data: estimateDrafts } = useQuery({
    queryKey: ["estimates", "mine", "draft"],
    queryFn: () => listEstimates({ mine: true, status: "draft" }),
  });

  const { data: prDrafts } = useQuery({
    queryKey: ["purchase-requests", "mine", "draft"],
    queryFn: () => listPurchaseRequests({ mine: true, status: "draft" }),
  });

  const { data: estimates } = useQuery({
    queryKey: ["estimates", "mine"],
    queryFn: () => listEstimates({ mine: true }),
  });

  const { data: purchaseRequests } = useQuery({
    queryKey: ["purchase-requests", "mine"],
    queryFn: () => listPurchaseRequests({ mine: true }),
  });

  const { data: pending = [] } = usePendingApprovals();

  const mySubmissions = [
    ...(estimates?.items || []).map((e) => ({
      id: e.id,
      title: e.title,
      status: e.status,
      type: "estimate" as const,
      amount: e.total_amount,
    })),
    ...(purchaseRequests?.items || []).map((p) => ({
      id: p.id,
      title: p.title,
      status: p.status,
      type: "purchase_request" as const,
      amount: p.total_amount,
    })),
  ].sort((a, b) => b.id - a.id);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-600">Internal Approval Engine</p>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        <div className="rounded-lg border border-gray-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-500">
            My Drafts
          </h2>
          <ul className="space-y-2">
            {estimateDrafts?.items.map((e) => (
              <li key={`est-${e.id}`}>
                <Link to={`/estimates/${e.id}`} className="text-sm text-brand-600 hover:underline">
                  [Estimate] {e.title}
                </Link>
                <span className="ml-2 text-xs text-gray-500">${e.total_amount}</span>
              </li>
            ))}
            {prDrafts?.items.map((p) => (
              <li key={`pr-${p.id}`}>
                <Link
                  to={`/purchase-requests/${p.id}`}
                  className="text-sm text-brand-600 hover:underline"
                >
                  [PR] {p.title}
                </Link>
                <span className="ml-2 text-xs text-gray-500">${p.total_amount}</span>
              </li>
            ))}
            {!estimateDrafts?.items.length && !prDrafts?.items.length && (
              <p className="text-sm text-gray-500">No drafts</p>
            )}
          </ul>
        </div>

        <div className="rounded-lg border border-gray-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-500">
            Pending Approvals
          </h2>
          {pending.length ? (
            <ul className="space-y-2">
              {pending.map((p) => (
                <li key={p.record_id}>
                  <Link
                    to={`/approvals/${p.instance_id}`}
                    className="text-sm text-brand-600 hover:underline"
                  >
                    {p.entity_type.replace("_", " ")} #{p.entity_id}
                  </Link>
                  <span className="ml-2 text-xs text-gray-500">{p.stage_name}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-gray-500">Nothing pending</p>
          )}
        </div>

        <div className="rounded-lg border border-gray-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-500">
            My Submissions
          </h2>
          {mySubmissions.length ? (
            <ul className="space-y-2">
              {mySubmissions.slice(0, 6).map((item) => (
                <li key={`${item.type}-${item.id}`} className="flex items-center justify-between">
                  <Link
                    to={
                      item.type === "estimate"
                        ? `/estimates/${item.id}`
                        : `/purchase-requests/${item.id}`
                    }
                    className="text-sm text-brand-600 hover:underline"
                  >
                    {item.title}
                  </Link>
                  <StatusBadge status={item.status} />
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-gray-500">No submissions</p>
          )}
        </div>
      </div>
    </div>
  );
}
