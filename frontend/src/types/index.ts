export interface LineItem {
  id?: number;
  line_order: number;
  description: string;
  quantity: string;
  unit_price: string;
  amount?: string;
}

export interface CostEstimate {
  id: number;
  title: string;
  description?: string;
  total_amount: string;
  department_id: string;
  cost_type: string;
  status: string;
  version: number;
  initiator_id: string;
  rejection_comment?: string;
  created_at: string;
  updated_at: string;
  submitted_at?: string;
  line_items: LineItem[];
}

export interface CostEstimateListItem {
  id: number;
  title: string;
  total_amount: string;
  department_id: string;
  cost_type: string;
  status: string;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface ApprovalRecord {
  id: number;
  stage_order: number;
  stage_name: string;
  assigned_approver_id: string;
  status: string;
  decision_comment?: string;
  decided_by?: string;
  decided_at?: string;
}

export interface ApprovalInstance {
  id: number;
  entity_type: string;
  entity_id: number;
  workflow_id: number;
  version: number;
  status: string;
  current_stage_order: number;
  submitted_by: string;
  submitted_at: string;
  completed_at?: string;
  records: ApprovalRecord[];
}

export interface PendingApproval {
  instance_id: number;
  entity_type: string;
  entity_id: number;
  stage_order: number;
  stage_name: string;
  submitted_by: string;
  submitted_at: string;
  record_id: number;
}

export interface Notification {
  id: number;
  title: string;
  message: string;
  entity_type?: string;
  entity_id?: number;
  instance_id?: number;
  is_read: boolean;
  created_at: string;
}

export interface Workflow {
  id: number;
  name: string;
  entity_type: string;
  description?: string;
  is_active: boolean;
  priority: number;
  stages: WorkflowStage[];
  rules: WorkflowRule[];
}

export interface WorkflowStage {
  id: number;
  stage_order: number;
  name: string;
  approver_role?: string;
  approver_user_id?: string;
  timeout_hours?: number;
}

export interface PurchaseRequest {
  id: number;
  title: string;
  description?: string;
  justification: string;
  vendor_name: string;
  purchase_category: string;
  urgency: string;
  needed_by_date?: string;
  total_amount: string;
  department_id: string;
  status: string;
  version: number;
  initiator_id: string;
  rejection_comment?: string;
  created_at: string;
  updated_at: string;
  submitted_at?: string;
  line_items: LineItem[];
}

export interface PurchaseRequestListItem {
  id: number;
  title: string;
  vendor_name: string;
  total_amount: string;
  department_id: string;
  purchase_category: string;
  urgency: string;
  status: string;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface WorkflowRule {
  id: number;
  entity_type: string;
  min_amount?: string;
  max_amount?: string;
  department_id?: string;
  cost_type?: string;
  priority: number;
  is_active: boolean;
}
