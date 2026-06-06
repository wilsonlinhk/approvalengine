import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { listEstimates } from "../services/api";
import { usePendingApprovals } from "../hooks/useApproval";
import { StatusBadge } from "../components/StatusBadge";

export function Dashboard() {
  const { data: drafts } = useQuery({
    queryKey: ["estimates", "mine", "draft"],
    queryFn: () => listEstimates({ mine: true, status: "draft" }),
  });

  const { data: submissions } = useQuery({
    queryKey: ["estimates", "mine", "submissions"],
    queryFn: () => listEstimates({ mine: true }),
  });

  const { data: pending = [] } = usePendingApprovals();

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-600">Internal Approval Engine — Cost Estimates</p>
      </div>

      <div className="grid gap-6 md:grid-cols-3">
        <div className="rounded-lg border border-gray-200 bg-white p-4">
          <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-gray-500">
            My Drafts
          </h2>
          {drafts?.items.length ? (
            <ul className="space-y-2">
              {drafts.items.map((e) => (
                <li key={e.id}>
                  <Link to={`/estimates/${e.id}`} className="text-sm text-brand-600 hover:underline">
                    {e.title}
                  </Link>
                  <span className="ml-2 text-xs text-gray-500">${e.total_amount}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-gray-500">No drafts</p>
          )}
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
          {submissions?.items.length ? (
            <ul className="space-y-2">
              {submissions.items.slice(0, 5).map((e) => (
                <li key={e.id} className="flex items-center justify-between">
                  <Link to={`/estimates/${e.id}`} className="text-sm text-brand-600 hover:underline">
                    {e.title}
                  </Link>
                  <StatusBadge status={e.status} />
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
