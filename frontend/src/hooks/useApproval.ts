import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  approveStage,
  getApprovalHistory,
  getApprovalInstance,
  getPendingApprovals,
  rejectStage,
  submitDocument,
} from "../services/api";

export function usePendingApprovals() {
  return useQuery({
    queryKey: ["pending-approvals"],
    queryFn: getPendingApprovals,
    refetchInterval: 15000,
  });
}

export function useApprovalHistory(entityType: string, entityId: number) {
  return useQuery({
    queryKey: ["approval-history", entityType, entityId],
    queryFn: () => getApprovalHistory(entityType, entityId),
    enabled: !!entityId,
  });
}

export function useApprovalInstance(instanceId: number) {
  return useQuery({
    queryKey: ["approval-instance", instanceId],
    queryFn: () => getApprovalInstance(instanceId),
    enabled: !!instanceId,
  });
}

export function useSubmitDocument() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ entityType, entityId }: { entityType: string; entityId: number }) =>
      submitDocument(entityType, entityId),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["estimates"] });
      qc.invalidateQueries({ queryKey: ["purchase-requests"] });
      qc.invalidateQueries({ queryKey: ["pending-approvals"] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
  });
}

export function useApproveStage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      instanceId,
      stageOrder,
      comment,
    }: {
      instanceId: number;
      stageOrder: number;
      comment?: string;
    }) => approveStage(instanceId, stageOrder, comment),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["pending-approvals"] });
      qc.invalidateQueries({ queryKey: ["approval-instance"] });
      qc.invalidateQueries({ queryKey: ["approval-history"] });
      qc.invalidateQueries({ queryKey: ["estimates"] });
      qc.invalidateQueries({ queryKey: ["purchase-requests"] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
  });
}

export function useRejectStage() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      instanceId,
      stageOrder,
      comment,
    }: {
      instanceId: number;
      stageOrder: number;
      comment?: string;
    }) => rejectStage(instanceId, stageOrder, comment),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["pending-approvals"] });
      qc.invalidateQueries({ queryKey: ["approval-instance"] });
      qc.invalidateQueries({ queryKey: ["approval-history"] });
      qc.invalidateQueries({ queryKey: ["estimates"] });
      qc.invalidateQueries({ queryKey: ["purchase-requests"] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
  });
}
