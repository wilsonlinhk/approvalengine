import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApprovalTimeline } from "../components/ApprovalTimeline";
import { StatusBadge } from "../components/StatusBadge";
import {
  useApprovalHistory,
  useApprovalInstance,
  useApproveStage,
  useRejectStage,
} from "../hooks/useApproval";
import { useQuery } from "@tanstack/react-query";
import { getEstimate, getPurchaseRequest } from "../services/api";

export function ApprovalDetail() {
  const { instanceId } = useParams();
  const id = Number(instanceId);
  const [comment, setComment] = useState("");

  const { data: instance } = useApprovalInstance(id);
  const approve = useApproveStage();
  const reject = useRejectStage();

  const { data: estimate } = useQuery({
    queryKey: ["estimate", instance?.entity_id],
    queryFn: () => getEstimate(instance!.entity_id),
    enabled: !!instance && instance.entity_type === "cost_estimate",
  });

  const { data: purchaseRequest } = useQuery({
    queryKey: ["purchase-request", instance?.entity_id],
    queryFn: () => getPurchaseRequest(instance!.entity_id),
    enabled: !!instance && instance.entity_type === "purchase_request",
  });

  const { data: history = [] } = useApprovalHistory(
    instance?.entity_type || "",
    instance?.entity_id || 0
  );

  if (!instance) return <p className="text-gray-500">Loading...</p>;

  const currentRecord = instance.records.find(
    (r) => r.stage_order === instance.current_stage_order && r.status === "pending"
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Approval Review</h1>
          <p className="text-gray-600 capitalize">
            {instance.entity_type.replace("_", " ")} #{instance.entity_id}
          </p>
        </div>
        <StatusBadge status={instance.status} />
      </div>

      {estimate && (
        <div className="rounded-lg border border-gray-200 bg-white p-4">
          <h2 className="font-semibold text-gray-900">{estimate.title}</h2>
          <p className="text-sm text-gray-600">{estimate.description}</p>
          <div className="mt-2 flex gap-4 text-sm">
            <span>Total: <strong>${estimate.total_amount}</strong></span>
            <span>Dept: {estimate.department_id}</span>
            <span>Type: {estimate.cost_type}</span>
          </div>
          <Link
            to={`/estimates/${estimate.id}`}
            className="mt-2 inline-block text-sm text-brand-600 hover:underline"
          >
            View full document →
          </Link>
        </div>
      )}

      {purchaseRequest && (
        <div className="rounded-lg border border-gray-200 bg-white p-4">
          <h2 className="font-semibold text-gray-900">{purchaseRequest.title}</h2>
          <p className="text-sm text-gray-600">{purchaseRequest.justification}</p>
          <div className="mt-2 flex flex-wrap gap-4 text-sm">
            <span>Total: <strong>${purchaseRequest.total_amount}</strong></span>
            <span>Vendor: {purchaseRequest.vendor_name}</span>
            <span>Dept: {purchaseRequest.department_id}</span>
            <span>Category: {purchaseRequest.purchase_category}</span>
            <span className="capitalize">Urgency: {purchaseRequest.urgency}</span>
          </div>
          <Link
            to={`/purchase-requests/${purchaseRequest.id}`}
            className="mt-2 inline-block text-sm text-brand-600 hover:underline"
          >
            View full document →
          </Link>
        </div>
      )}

      {currentRecord && instance.status === "pending" && (
        <div className="rounded-lg border border-amber-200 bg-amber-50 p-4">
          <h3 className="font-medium text-gray-900">
            Action required: {currentRecord.stage_name}
          </h3>
          <textarea
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Optional comment..."
            rows={2}
            className="mt-2 w-full rounded border border-gray-300 px-3 py-2 text-sm"
          />
          <div className="mt-3 flex gap-2">
            <button
              onClick={() =>
                approve.mutate({
                  instanceId: id,
                  stageOrder: currentRecord.stage_order,
                  comment,
                })
              }
              disabled={approve.isPending}
              className="rounded-lg bg-green-600 px-4 py-2 text-sm font-medium text-white hover:bg-green-700"
            >
              Approve
            </button>
            <button
              onClick={() =>
                reject.mutate({
                  instanceId: id,
                  stageOrder: currentRecord.stage_order,
                  comment,
                })
              }
              disabled={reject.isPending}
              className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
            >
              Reject
            </button>
          </div>
        </div>
      )}

      <div>
        <h2 className="mb-4 text-lg font-semibold text-gray-900">Timeline</h2>
        <ApprovalTimeline instances={history.length ? history : [instance]} />
      </div>
    </div>
  );
}
