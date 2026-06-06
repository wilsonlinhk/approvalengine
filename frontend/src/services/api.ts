import axios from "axios";
import type {
  ApprovalInstance,
  CostEstimate,
  CostEstimateListItem,
  PurchaseRequest,
  PurchaseRequestListItem,
  Notification,
  PaginatedResponse,
  PendingApproval,
  Workflow,
} from "../types";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "",
  headers: { "Content-Type": "application/json" },
});

export function setAuthToken(userId: string, roles: string[]) {
  api.defaults.headers.common.Authorization = `Bearer ${userId}:${roles.join(",")}`;
}

// Cost Estimates
export async function createEstimate(data: unknown) {
  const res = await api.post<CostEstimate>("/api/cost-estimates", data);
  return res.data;
}

export async function listEstimates(params?: { mine?: boolean; status?: string }) {
  const res = await api.get<PaginatedResponse<CostEstimateListItem>>("/api/cost-estimates", { params });
  return res.data;
}

export async function getEstimate(id: number) {
  const res = await api.get<CostEstimate>(`/api/cost-estimates/${id}`);
  return res.data;
}

export async function updateEstimate(id: number, data: unknown) {
  const res = await api.put<CostEstimate>(`/api/cost-estimates/${id}`, data);
  return res.data;
}

export async function deleteEstimate(id: number) {
  await api.delete(`/api/cost-estimates/${id}`);
}

// Purchase Requests
export async function createPurchaseRequest(data: unknown) {
  const res = await api.post<PurchaseRequest>("/api/purchase-requests", data);
  return res.data;
}

export async function listPurchaseRequests(params?: { mine?: boolean; status?: string }) {
  const res = await api.get<PaginatedResponse<PurchaseRequestListItem>>("/api/purchase-requests", { params });
  return res.data;
}

export async function getPurchaseRequest(id: number) {
  const res = await api.get<PurchaseRequest>(`/api/purchase-requests/${id}`);
  return res.data;
}

export async function updatePurchaseRequest(id: number, data: unknown) {
  const res = await api.put<PurchaseRequest>(`/api/purchase-requests/${id}`, data);
  return res.data;
}

export async function deletePurchaseRequest(id: number) {
  await api.delete(`/api/purchase-requests/${id}`);
}

// Approvals
export async function submitDocument(entityType: string, entityId: number) {
  const res = await api.post<ApprovalInstance>(`/api/documents/${entityType}/${entityId}/submit`);
  return res.data;
}

export async function approveStage(instanceId: number, stageOrder: number, comment?: string) {
  const res = await api.post<ApprovalInstance>(
    `/api/approvals/${instanceId}/stages/${stageOrder}/approve`,
    { comment }
  );
  return res.data;
}

export async function rejectStage(instanceId: number, stageOrder: number, comment?: string) {
  const res = await api.post<ApprovalInstance>(
    `/api/approvals/${instanceId}/stages/${stageOrder}/reject`,
    { comment }
  );
  return res.data;
}

export async function getPendingApprovals() {
  const res = await api.get<PendingApproval[]>("/api/my-pending-approvals");
  return res.data;
}

export async function getApprovalHistory(entityType: string, entityId: number) {
  const res = await api.get<ApprovalInstance[]>(
    `/api/documents/${entityType}/${entityId}/approval-history`
  );
  return res.data;
}

export async function getApprovalInstance(instanceId: number) {
  const res = await api.get<ApprovalInstance>(`/api/approvals/${instanceId}`);
  return res.data;
}

// Notifications
export async function getNotifications(unreadOnly = false) {
  const res = await api.get<Notification[]>("/api/notifications", { params: { unread_only: unreadOnly } });
  return res.data;
}

export async function getUnreadCount() {
  const res = await api.get<{ count: number }>("/api/notifications/unread-count");
  return res.data.count;
}

export async function markNotificationRead(id: number) {
  await api.post(`/api/notifications/${id}/read`);
}

export async function markAllNotificationsRead() {
  await api.post("/api/notifications/read-all");
}

// Admin
export async function listWorkflows() {
  const res = await api.get<Workflow[]>("/api/admin/workflows");
  return res.data;
}

export async function createWorkflow(data: unknown) {
  const res = await api.post<Workflow>("/api/admin/workflows", data);
  return res.data;
}

export async function deactivateWorkflow(id: number) {
  await api.delete(`/api/admin/workflows/${id}`);
}
