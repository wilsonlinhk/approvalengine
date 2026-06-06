import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AdminWorkflows } from "./pages/AdminWorkflows";
import { ApprovalDetail } from "./pages/ApprovalDetail";
import { Dashboard } from "./pages/Dashboard";
import { EstimateForm } from "./pages/EstimateForm";
import { PurchaseRequestForm } from "./pages/PurchaseRequestForm";
import { PendingApprovals } from "./pages/PendingApprovals";

export function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="estimates/new" element={<EstimateForm />} />
          <Route path="estimates/:id" element={<EstimateForm />} />
          <Route path="purchase-requests/new" element={<PurchaseRequestForm />} />
          <Route path="purchase-requests/:id" element={<PurchaseRequestForm />} />
          <Route path="approvals" element={<PendingApprovals />} />
          <Route path="approvals/:instanceId" element={<ApprovalDetail />} />
          <Route path="admin" element={<AdminWorkflows />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
