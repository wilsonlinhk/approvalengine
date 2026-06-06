import { Link } from "react-router-dom";
import { usePendingApprovals } from "../hooks/useApproval";

export function PendingApprovals() {
  const { data: pending = [], isLoading } = usePendingApprovals();

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Pending Approvals</h1>

      {isLoading ? (
        <p className="text-gray-500">Loading...</p>
      ) : pending.length === 0 ? (
        <p className="text-gray-500">No pending approvals assigned to you.</p>
      ) : (
        <div className="overflow-hidden rounded-lg border border-gray-200 bg-white">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase text-gray-500">Document</th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase text-gray-500">Stage</th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase text-gray-500">Submitted By</th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase text-gray-500">Submitted At</th>
                <th className="px-4 py-3 text-left text-xs font-medium uppercase text-gray-500">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {pending.map((p) => (
                <tr key={p.record_id} className="hover:bg-gray-50">
                  <td className="px-4 py-3 text-sm capitalize">
                    {p.entity_type.replace("_", " ")} #{p.entity_id}
                  </td>
                  <td className="px-4 py-3 text-sm">{p.stage_name}</td>
                  <td className="px-4 py-3 text-sm">{p.submitted_by}</td>
                  <td className="px-4 py-3 text-sm text-gray-500">
                    {new Date(p.submitted_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-sm">
                    <Link
                      to={`/approvals/${p.instance_id}`}
                      className="text-brand-600 hover:underline"
                    >
                      Review
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
