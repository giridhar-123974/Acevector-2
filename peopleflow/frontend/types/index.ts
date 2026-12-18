export interface Role {
  id: number;
  code: string;
  name: string;
  description?: string | null;
}

export interface Department {
  id: number;
  code: string;
  name: string;
  description?: string | null;
  head_employee_id?: number | null;
  sla_hours: number;
  is_active: boolean;
}

export interface EmployeeDetail {
  id: number;
  user_id: number;
  employee_code: string;
  full_name: string;
  email: string;
  department_id: number;
  department_name?: string | null;
  team_id?: number | null;
  team_name?: string | null;
  designation: string;
  manager_id?: number | null;
  manager_name?: string | null;
  joining_date: string;
  employment_status: string;
  location: string;
  skills?: string[];
  role_code?: string | null;
  role_name?: string | null;
  phone?: string | null;
  bank_account_last4?: string | null;
  tax_identifier_masked?: string | null;
}

export interface UserProfile {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  permissions: string[];
  employee?: EmployeeDetail | null;
  last_login_at?: string | null;
}

export interface TicketComment {
  id: number;
  ticket_id: number;
  author_user_id: number;
  author_name?: string | null;
  body: string;
  is_internal: boolean;
  created_at: string;
}

export interface TicketAttachment {
  id: number;
  ticket_id: number;
  file_name: string;
  content_type: string;
  file_size_bytes: number;
  created_at: string;
}

export interface Ticket {
  id: number;
  ticket_number: string;
  request_id: number;
  employee_id: number;
  employee_name?: string | null;
  employee_code?: string | null;
  department_id: number;
  department_name?: string | null;
  assigned_to_employee_id?: number | null;
  assigned_to_name?: string | null;
  title: string;
  description: string;
  category: string;
  priority: string;
  status: string;
  due_at?: string | null;
  resolved_at?: string | null;
  closed_at?: string | null;
  resolution_notes?: string | null;
  created_at: string;
  updated_at: string;
  comments: TicketComment[];
  attachments: TicketAttachment[];
}

export interface EmployeeRequest {
  id: number;
  request_number: string;
  employee_id: number;
  employee_name?: string | null;
  raw_message: string;
  title: string;
  department_id: number;
  department_name?: string | null;
  category: string;
  priority: string;
  requires_approval: boolean;
  status: string;
  ai_classified_department?: string | null;
  ai_classified_category?: string | null;
  ai_confidence?: number | null;
  ai_reason?: string | null;
  ai_provider_used?: string | null;
  was_manually_corrected: boolean;
  manual_correction_reason?: string | null;
  created_at: string;
  updated_at: string;
  ticket?: Ticket | null;
}

export interface ClassificationPreview {
  department: string;
  category: string;
  priority: string;
  requires_approval: boolean;
  reason: string;
  confidence: number;
  provider_used: string;
}

export interface PolicyVersion {
  id: number;
  policy_id: number;
  version_number: number;
  file_name?: string | null;
  file_type: string;
  approval_status: string;
  is_published: boolean;
  published_at?: string | null;
  created_at: string;
  extracted_text?: string | null;
}

export interface Policy {
  id: number;
  code: string;
  title: string;
  category: string;
  description?: string | null;
  department_owner: string;
  is_active: boolean;
  current_version_id?: number | null;
  versions: PolicyVersion[];
  created_at: string;
}

export interface PolicyCitation {
  policy_id: number;
  policy_code: string;
  policy_title: string;
  category: string;
  version_number: number;
  section_title: string;
  excerpt: string;
  score: number;
}

export interface PolicyAskResponse {
  answered: boolean;
  answer: string;
  citations: PolicyCitation[];
  suggest_create_request: boolean;
  suggested_action?: {
    label: string;
    route: string;
    request_template: string;
  } | null;
}

export interface ApprovalRecord {
  id: number;
  entity_type: string;
  entity_id: number;
  ticket_id?: number | null;
  ticket_number?: string | null;
  ticket_title?: string | null;
  requester_employee_id: number;
  requester_name?: string | null;
  approver_employee_id: number;
  approver_name?: string | null;
  step_order: number;
  status: string;
  comments?: string | null;
  rejection_reason?: string | null;
  due_at?: string | null;
  escalated_at?: string | null;
  decided_at?: string | null;
  created_at: string;
}

export interface OnboardingTask {
  id: number;
  onboarding_record_id: number;
  phase: string;
  title: string;
  description?: string | null;
  owner_department: string;
  assigned_to_employee_id?: number | null;
  assigned_to_name?: string | null;
  due_date: string;
  status: string;
  provisioning_requires_approval: boolean;
  completed_at?: string | null;
  completion_notes?: string | null;
}

export interface OnboardingRecord {
  id: number;
  employee_id: number;
  employee_name: string;
  employee_code: string;
  department_name?: string | null;
  designation: string;
  joining_date: string;
  status: string;
  offer_reference?: string | null;
  progress_percent: number;
  total_tasks: number;
  completed_tasks: number;
  tasks: OnboardingTask[];
}

export interface LeaveBalance {
  id: number;
  employee_id: number;
  leave_type: string;
  year: number;
  allocated_days: number;
  used_days: number;
  pending_days: number;
  available_days: number;
}

export interface LeaveRequestItem {
  id: number;
  employee_id: number;
  employee_name?: string | null;
  leave_type: string;
  start_date: string;
  end_date: string;
  total_days: number;
  reason: string;
  status: string;
  approver_employee_id?: number | null;
  approver_name?: string | null;
  approval_comment?: string | null;
  decided_at?: string | null;
  created_at: string;
}

export interface HolidayItem {
  id: number;
  name: string;
  holiday_date: string;
  location: string;
  is_optional: boolean;
}

export interface PayrollRecord {
  id: number;
  employee_id: number;
  pay_period: string;
  pay_date: string;
  currency: string;
  basic_pay: number;
  hra: number;
  allowances: number;
  gross_pay: number;
  tax_deduction: number;
  provident_fund: number;
  other_deductions: number;
  net_pay: number;
  is_synthetic: boolean;
  source_system: string;
}

export interface PayrollCalendarEvent {
  id: number;
  pay_period: string;
  cutoff_date: string;
  salary_credit_date: string;
  status: string;
  notes?: string | null;
}

export interface PayrollQuery {
  id: number;
  query_number: string;
  employee_id: number;
  employee_name?: string | null;
  query_type: string;
  pay_period?: string | null;
  subject: string;
  description: string;
  amount?: number | null;
  status: string;
  resolution_notes?: string | null;
  created_at: string;
}

export interface DocumentRequest {
  id: number;
  request_number: string;
  employee_id: number;
  employee_name?: string | null;
  document_type: string;
  purpose?: string | null;
  status: string;
  issued_document_ref?: string | null;
  issued_at?: string | null;
  created_at: string;
}

export interface DsarRecord {
  id: number;
  reference_number: string;
  subject_employee_id?: number | null;
  subject_name: string;
  subject_email: string;
  request_category: string;
  jurisdiction: string;
  legal_deadline_days: number;
  due_at: string;
  identity_verification_status: string;
  identity_verified_at?: string | null;
  status: string;
  data_owner_ids: number[];
  data_source_codes: string[];
  collected_summary?: string | null;
  redaction_notes?: string | null;
  human_reviewed_at?: string | null;
  delivery_status: string;
  delivery_channel?: string | null;
  delivered_at?: string | null;
  scope_details: string;
  created_at: string;
}

export interface NotificationItem {
  id: number;
  event_type: string;
  title: string;
  message: string;
  channel: string;
  entity_type?: string | null;
  entity_id?: number | null;
  is_read: boolean;
  email_delivery_status: string;
  created_at: string;
}

export interface AnalyticsSummary {
  total_employees: number;
  active_employees: number;
  new_joiners: number;
  department_employees: { department: string; count: number }[];
  total_tasks: number;
  completed_tasks: number;
  pending_tasks: number;
  in_progress_tasks: number;
  blocked_tasks: number;
  overdue_tasks: number;
  awaiting_review_tasks: number;
  avg_task_completion_hours: number;
  task_completion_rate_pct: number;
  overdue_task_pct: number;
  blocked_task_pct: number;
  task_department_distribution: { department: string; count: number }[];
  task_status_distribution: { status: string; count: number }[];
  employee_workload: { employee: string; assigned: number; completed: number; blocked: number; in_review: number }[];
  upcoming_deadlines: { task_number: string; title: string; assignee: string; due_date: string; status: string; priority: string }[];
  recent_task_updates: { id: number; task_number?: string | null; task_title?: string | null; user: string; new_status: string; progress_percent: number; notes?: string | null; created_at: string }[];
  total_requests: number;
  open_requests: number;
  resolved_requests: number;
  pending_approvals: number;
  overdue_requests: number;
  avg_resolution_time_hours: number;
  avg_approval_wait_hours: number;
  ai_classification_accuracy_pct: number;
  eligible_requests_automated_pct: number;
  human_intervention_rate_pct: number;
  onboarding_records_count: number;
  onboarding_completion_rate_pct: number;
  department_workload: { department: string; count: number }[];
  category_distribution: { category: string; count: number }[];
  status_distribution: { status: string; count: number }[];
}

export interface SubtaskItem {
  id: string;
  title: string;
  done: boolean;
}

export interface TaskUpdateItem {
  id: number;
  task_id: number;
  updated_by_user_id: number;
  updated_by_name?: string | null;
  previous_status: string;
  new_status: string;
  progress_percent: number;
  notes?: string | null;
  blocker_reason?: string | null;
  created_at: string;
}

export interface TaskCommentItem {
  id: number;
  task_id: number;
  author_user_id: number;
  author_name?: string | null;
  body: string;
  created_at: string;
}

export interface TaskAttachmentItem {
  id: number;
  task_id: number;
  file_name: string;
  content_type: string;
  file_size_bytes: number;
  created_at: string;
}

export interface TaskApprovalItem {
  id: number;
  task_id: number;
  requester_employee_id: number;
  requester_name?: string | null;
  reviewer_employee_id: number;
  reviewer_name?: string | null;
  decision: string;
  comments?: string | null;
  decided_at: string;
}

export interface TaskItem {
  id: number;
  task_number: string;
  title: string;
  description: string;
  instructions?: string | null;
  department_id: number;
  department_name?: string | null;
  team_id?: number | null;
  team_name?: string | null;
  assigned_to_employee_id: number;
  assigned_to_name?: string | null;
  assigned_by_manager_id: number;
  assigned_by_name?: string | null;
  priority: string;
  status: string;
  progress_percent: number;
  start_date?: string | null;
  due_date?: string | null;
  estimated_hours?: number | null;
  approval_required: boolean;
  related_project?: string | null;
  blocker_reason?: string | null;
  subtasks: SubtaskItem[];
  submitted_at?: string | null;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
  updates: TaskUpdateItem[];
  comments: TaskCommentItem[];
  attachments: TaskAttachmentItem[];
  approvals: TaskApprovalItem[];
}

export interface ProblemRadarSignal {
  id: string;
  signal_type: string;
  severity: string;
  title: string;
  department: string;
  report_count: number;
  affected_employees: number;
  summary: string;
  recommended_action: string;
  requires_human_review: boolean;
  evidence_refs: string[];
}

export interface EmployeeGoalItem {
  id: number;
  employee_id: number;
  employee_name?: string | null;
  manager_name?: string | null;
  title: string;
  description: string;
  category: string;
  target_metric?: string | null;
  progress_percent: number;
  due_date?: string | null;
  status: string;
  self_assessment?: string | null;
  training_module?: string | null;
  training_progress_percent: number;
}
