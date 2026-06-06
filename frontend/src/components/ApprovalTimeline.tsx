import type { ApprovalInstance } from "../types";
import { StatusBadge } from "./StatusBadge";

export function ApprovalTimeline({ instances }: { instances: ApprovalInstance[] }) {
  if (!instances.length) {
    return <p className="text-sm text-gray-500">No approval history yet.</p>;
  }

  return (
    <div className="space-y-6">
      {instances.map((instance) => (
        <div key={instance.id} className="rounded-lg border border-gray-200 bg-white p-4">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <p className="font-medium text-gray-900">Version {instance.version}</p>
              <p className="text-xs text-gray-500">
                Submitted {new Date(instance.submitted_at).toLocaleString()}
              </p>
            </div>
            <StatusBadge status={instance.status} />
          </div>
          <ol className="relative border-l border-gray-200 pl-4">
            {instance.records.map((record) => (
              <li key={record.id} className="mb-4 ml-2">
                <span
                  className={`absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border border-white ${
                    record.status === "approved"
                      ? "bg-green-500"
                      : record.status === "rejected"
                        ? "bg-red-500"
                        : record.status === "pending"
                          ? "bg-amber-400"
                          : "bg-gray-300"
                  }`}
                />
                <p className="text-sm font-medium text-gray-900">
                  Stage {record.stage_order}: {record.stage_name}
                </p>
                <p className="text-xs text-gray-500">
                  Assigned to {record.assigned_approver_id} · <StatusBadge status={record.status} />
                </p>
                {record.decision_comment && (
                  <p className="mt-1 text-sm text-gray-600">"{record.decision_comment}"</p>
                )}
                {record.decided_at && (
                  <p className="text-xs text-gray-400">
                    {record.decided_by} · {new Date(record.decided_at).toLocaleString()}
                  </p>
                )}
              </li>
            ))}
          </ol>
        </div>
      ))}
    </div>
  );
}
