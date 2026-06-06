import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createWorkflow, deactivateWorkflow, listWorkflows } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

export function AdminWorkflows() {
  const qc = useQueryClient();
  const { data: workflows = [], isLoading } = useQuery({
    queryKey: ["workflows"],
    queryFn: listWorkflows,
  });

  const createDefault = useMutation({
    mutationFn: () =>
      createWorkflow({
        name: "Custom Workflow",
        entity_type: "cost_estimate",
        description: "Created from admin UI",
        priority: 5,
        stages: [
          { stage_order: 1, name: "Team Lead", approver_role: "manager" },
          { stage_order: 2, name: "Finance", approver_role: "finance" },
        ],
        rules: [{ entity_type: "cost_estimate", priority: 5 }],
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["workflows"] }),
  });

  const deactivate = useMutation({
    mutationFn: deactivateWorkflow,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["workflows"] }),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Workflow Configuration</h1>
        <button
          onClick={() => createDefault.mutate()}
          disabled={createDefault.isPending}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
        >
          + Add Workflow
        </button>
      </div>

      {isLoading ? (
        <p className="text-gray-500">Loading...</p>
      ) : (
        <div className="space-y-4">
          {workflows.map((wf) => (
            <div key={wf.id} className="rounded-lg border border-gray-200 bg-white p-4">
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="font-semibold text-gray-900">{wf.name}</h2>
                  <p className="text-sm text-gray-600">{wf.description}</p>
                  <p className="mt-1 text-xs text-gray-500">
                    Entity: {wf.entity_type} · Priority: {wf.priority}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={wf.is_active ? "approved" : "rejected"} />
                  {wf.is_active && (
                    <button
                      onClick={() => deactivate.mutate(wf.id)}
                      className="text-xs text-red-600 hover:underline"
                    >
                      Deactivate
                    </button>
                  )}
                </div>
              </div>

              <div className="mt-4 grid gap-4 md:grid-cols-2">
                <div>
                  <h3 className="text-xs font-semibold uppercase text-gray-500">Stages</h3>
                  <ol className="mt-1 list-decimal pl-4 text-sm">
                    {wf.stages.map((s) => (
                      <li key={s.id}>
                        {s.name} → {s.approver_user_id || `role:${s.approver_role}`}
                      </li>
                    ))}
                  </ol>
                </div>
                <div>
                  <h3 className="text-xs font-semibold uppercase text-gray-500">Rules</h3>
                  <ul className="mt-1 text-sm text-gray-600">
                    {wf.rules.map((r) => (
                      <li key={r.id}>
                        {r.min_amount && `≥ $${r.min_amount}`}
                        {r.min_amount && r.max_amount && " and "}
                        {r.max_amount && `≤ $${r.max_amount}`}
                        {r.department_id && ` · dept: ${r.department_id}`}
                        {r.cost_type && ` · type: ${r.cost_type}`}
                        {!r.min_amount && !r.max_amount && !r.department_id && !r.cost_type && "Default match"}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
