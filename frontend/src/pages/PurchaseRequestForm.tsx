import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { ApprovalTimeline } from "../components/ApprovalTimeline";
import { StatusBadge } from "../components/StatusBadge";
import { useApprovalHistory, useSubmitDocument } from "../hooks/useApproval";
import {
  createPurchaseRequest,
  getPurchaseRequest,
  updatePurchaseRequest,
} from "../services/api";
import type { LineItem } from "../types";

const emptyLine = (): LineItem => ({
  line_order: 1,
  description: "",
  quantity: "1",
  unit_price: "0",
});

export function PurchaseRequestForm() {
  const { id } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const isEdit = !!id;

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [justification, setJustification] = useState("");
  const [vendorName, setVendorName] = useState("");
  const [purchaseCategory, setPurchaseCategory] = useState("supplies");
  const [urgency, setUrgency] = useState("normal");
  const [neededByDate, setNeededByDate] = useState("");
  const [departmentId, setDepartmentId] = useState("OPS");
  const [lineItems, setLineItems] = useState<LineItem[]>([emptyLine()]);

  const { data: pr } = useQuery({
    queryKey: ["purchase-request", id],
    queryFn: () => getPurchaseRequest(Number(id)),
    enabled: isEdit,
  });

  const { data: history = [] } = useApprovalHistory("purchase_request", Number(id) || 0);

  useEffect(() => {
    if (pr) {
      setTitle(pr.title);
      setDescription(pr.description || "");
      setJustification(pr.justification);
      setVendorName(pr.vendor_name);
      setPurchaseCategory(pr.purchase_category);
      setUrgency(pr.urgency);
      setNeededByDate(pr.needed_by_date || "");
      setDepartmentId(pr.department_id);
      setLineItems(
        pr.line_items.length
          ? pr.line_items.map((li) => ({
              line_order: li.line_order,
              description: li.description,
              quantity: li.quantity,
              unit_price: li.unit_price,
            }))
          : [emptyLine()]
      );
    }
  }, [pr]);

  const saveMutation = useMutation({
    mutationFn: async () => {
      const payload = {
        title,
        description,
        justification,
        vendor_name: vendorName,
        purchase_category: purchaseCategory,
        urgency,
        needed_by_date: neededByDate || null,
        department_id: departmentId,
        line_items: lineItems.map((li, i) => ({ ...li, line_order: i + 1 })),
      };
      if (isEdit) return updatePurchaseRequest(Number(id), payload);
      return createPurchaseRequest(payload);
    },
    onSuccess: (data) => {
      qc.invalidateQueries({ queryKey: ["purchase-requests"] });
      navigate(`/purchase-requests/${data.id}`);
    },
  });

  const submitMutation = useSubmitDocument();

  const total = lineItems.reduce(
    (sum, li) => sum + Number(li.quantity) * Number(li.unit_price),
    0
  );

  const canEdit = !pr || pr.status === "draft" || pr.status === "rejected";

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">
            {isEdit ? "Edit Purchase Request" : "New Purchase Request"}
          </h1>
          {pr && (
            <div className="mt-1 flex items-center gap-2">
              <StatusBadge status={pr.status} />
              <span className="text-sm text-gray-500">v{pr.version}</span>
              {pr.urgency === "urgent" && (
                <span className="rounded bg-red-100 px-2 py-0.5 text-xs font-medium text-red-700">
                  Urgent
                </span>
              )}
            </div>
          )}
        </div>
        {pr && canEdit && (
          <button
            onClick={() =>
              submitMutation.mutate(
                { entityType: "purchase_request", entityId: pr.id },
                { onSuccess: () => qc.invalidateQueries({ queryKey: ["purchase-request", id] }) }
              )
            }
            disabled={submitMutation.isPending}
            className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
          >
            Submit for Approval
          </button>
        )}
      </div>

      {pr?.rejection_comment && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <strong>Rejection comment:</strong> {pr.rejection_comment}
        </div>
      )}

      <div className="space-y-4 rounded-lg border border-gray-200 bg-white p-6">
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="block text-sm font-medium text-gray-700">Title</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              disabled={!canEdit}
              className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700">Vendor</label>
            <input
              value={vendorName}
              onChange={(e) => setVendorName(e.target.value)}
              disabled={!canEdit}
              className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700">Department</label>
            <select
              value={departmentId}
              onChange={(e) => setDepartmentId(e.target.value)}
              disabled={!canEdit}
              className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50"
            >
              <option value="ENG">Engineering</option>
              <option value="FIN">Finance</option>
              <option value="HR">Human Resources</option>
              <option value="OPS">Operations</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700">Category</label>
            <select
              value={purchaseCategory}
              onChange={(e) => setPurchaseCategory(e.target.value)}
              disabled={!canEdit}
              className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50"
            >
              <option value="supplies">Supplies</option>
              <option value="equipment">Equipment</option>
              <option value="services">Services</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700">Urgency</label>
            <select
              value={urgency}
              onChange={(e) => setUrgency(e.target.value)}
              disabled={!canEdit}
              className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50"
            >
              <option value="normal">Normal</option>
              <option value="urgent">Urgent</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700">Needed By</label>
            <input
              type="date"
              value={neededByDate}
              onChange={(e) => setNeededByDate(e.target.value)}
              disabled={!canEdit}
              className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50"
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700">Total Amount</label>
            <p className="mt-1 text-lg font-semibold text-gray-900">${total.toFixed(2)}</p>
          </div>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">Business Justification</label>
          <textarea
            value={justification}
            onChange={(e) => setJustification(e.target.value)}
            disabled={!canEdit}
            rows={3}
            className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700">Description</label>
          <textarea
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            disabled={!canEdit}
            rows={2}
            className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm disabled:bg-gray-50"
          />
        </div>

        <div>
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-gray-900">Line Items</h3>
            {canEdit && (
              <button
                onClick={() =>
                  setLineItems([...lineItems, { ...emptyLine(), line_order: lineItems.length + 1 }])
                }
                className="text-sm text-brand-600 hover:underline"
              >
                + Add line
              </button>
            )}
          </div>
          <div className="space-y-2">
            {lineItems.map((li, idx) => (
              <div key={idx} className="grid grid-cols-12 gap-2">
                <input
                  value={li.description}
                  onChange={(e) => {
                    const next = [...lineItems];
                    next[idx] = { ...li, description: e.target.value };
                    setLineItems(next);
                  }}
                  disabled={!canEdit}
                  placeholder="Description"
                  className="col-span-5 rounded border border-gray-300 px-2 py-1.5 text-sm disabled:bg-gray-50"
                />
                <input
                  type="number"
                  value={li.quantity}
                  onChange={(e) => {
                    const next = [...lineItems];
                    next[idx] = { ...li, quantity: e.target.value };
                    setLineItems(next);
                  }}
                  disabled={!canEdit}
                  className="col-span-2 rounded border border-gray-300 px-2 py-1.5 text-sm disabled:bg-gray-50"
                />
                <input
                  type="number"
                  value={li.unit_price}
                  onChange={(e) => {
                    const next = [...lineItems];
                    next[idx] = { ...li, unit_price: e.target.value };
                    setLineItems(next);
                  }}
                  disabled={!canEdit}
                  className="col-span-2 rounded border border-gray-300 px-2 py-1.5 text-sm disabled:bg-gray-50"
                />
                <span className="col-span-2 flex items-center text-sm text-gray-600">
                  ${(Number(li.quantity) * Number(li.unit_price)).toFixed(2)}
                </span>
                {canEdit && lineItems.length > 1 && (
                  <button
                    onClick={() => setLineItems(lineItems.filter((_, i) => i !== idx))}
                    className="col-span-1 text-sm text-red-500"
                  >
                    ×
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>

        {canEdit && (
          <button
            onClick={() => saveMutation.mutate()}
            disabled={saveMutation.isPending || !title || !justification || !vendorName}
            className="rounded-lg bg-gray-900 px-4 py-2 text-sm font-medium text-white hover:bg-gray-800 disabled:opacity-50"
          >
            Save Draft
          </button>
        )}
      </div>

      {isEdit && history.length > 0 && (
        <div>
          <h2 className="mb-4 text-lg font-semibold text-gray-900">Approval History</h2>
          <ApprovalTimeline instances={history} />
        </div>
      )}
    </div>
  );
}
