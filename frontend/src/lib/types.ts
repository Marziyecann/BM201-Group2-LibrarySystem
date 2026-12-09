/** Backend serializer'larinin karsiligi (kimlik, uyelik, odunc, nusha, rezervasyon, yonetim, rapor). */
export type Role = "Admin" | "Kütüphaneci" | "Üye";

export type Me = {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  roles: Role[];
  member: { id: number; name: string; status: "AKTIF" | "ASKIDA" } | null;
};

export type Staff = {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  role: "Admin" | "Kütüphaneci" | null;
  is_active: boolean;
  last_login: string | null;
  date_joined: string;
  temporary_password?: string;
};

export type Member = {
  id: number;
  name: string;
  email: string;
  phone: string;
  categories: number[];
  status: "AKTIF" | "ASKIDA";
  status_display: string;
  suspension_reason: "" | "BORC" | "ELLE";
  suspension_reason_display: string;
  join_date: string;
  username: string | null;
  temporary_password?: string;
};

export type Loan = {
  id: number;
  copy: number;
  copy_barcode: string;
  book: number;
  book_title: string;
  member: number;
  member_name: string;
  loan_date: string;
  due_date: string;
  return_date: string | null;
  renew_count: number;
  status: "AKTIF" | "IADE_EDILDI" | "KAYIP";
  status_display: string;
  is_overdue: boolean;
};

export type BookSummary = {
  id: number;
  title: string;
  turkish_title: string;
  isbn: string;
  author_names: string[];
  is_active: boolean;
  available_copies: number;
};

export type CopyStatus = "MUSAIT" | "ODUNCTE" | "AYRILDI" | "KAYIP" | "HASARLI" | "HIZMET_DISI";

export type CopyItem = {
  id: number;
  book: number;
  book_title: string;
  barcode: string;
  status: CopyStatus;
  status_display: string;
  acquired_date: string;
  created_fines?: { id: number; type: string; amount: string }[];
  assigned_reservation_id?: number | null;
};

export type ReservationStatus = "BEKLIYOR" | "HAZIR" | "TAMAMLANDI" | "IPTAL" | "SURESI_DOLDU";

export type Reservation = {
  id: number;
  book: number;
  book_title: string;
  member: number;
  member_name: string;
  copy: number | null;
  copy_barcode: string | null;
  status: ReservationStatus;
  status_display: string;
  created_at: string;
  pickup_deadline: string | null;
  queue_position: number | null;
};

export type SettingItem = {
  key: string;
  label: string;
  unit: string;
  value_type: "int" | "decimal";
  default: string;
  value: string;
};

export type AuditLogItem = {
  id: number;
  user: number | null;
  username: string | null;
  action: string;
  entity: string;
  entity_id: string;
  detail: string;
  timestamp: string;
};

export type AuditLogFilterOptions = {
  actions: string[];
  entities: string[];
  users: { id: number; username: string }[];
};

export type DashboardReport = {
  total_books: number;
  active_books: number;
  total_copies: number;
  available_copies: number;
  borrowed_copies: number;
  reserved_copies: number;
  lost_copies: number;
  damaged_copies: number;
  inactive_copies: number;
  total_members: number;
  active_members: number;
  suspended_members: number;
  total_loans: number;
  active_loans: number;
  overdue_loans: number;
  active_reservations: number;
  waiting_reservations: number;
  ready_reservations: number;
  unpaid_fines_count: number;
  unpaid_fines_total: string;
  paid_fines_total: string;
  copy_status_distribution: { status: CopyStatus; label: string; count: number }[];
  monthly_loans: { month: string; count: number }[];
};

export type PopularReport = {
  filters: { date_from: string | null; date_to: string | null; limit: number };
  top_books: {
    book_id: number;
    title: string;
    turkish_title: string;
    authors: string;
    loan_count: number;
    available_copies: number;
  }[];
  top_categories: { category_id: number; name: string; loan_count: number }[];
};

export type OverdueFinesReport = {
  summary: {
    overdue_count: number;
    accrued_late_fee_total: string;
    unpaid_fines_count: number;
    unpaid_fines_total: string;
    paid_fines_count: number;
    paid_fines_total: string;
    cancelled_fines_count: number;
    cancelled_fines_total: string;
  };
  fines_by_type: { type: string; label: string; count: number; total: string }[];
  fines_by_status: { status: string; label: string; count: number; total: string }[];
  overdue_loans: {
    loan_id: number;
    member_id: number;
    member_name: string;
    member_email: string;
    book_title: string;
    copy_barcode: string;
    loan_date: string;
    due_date: string;
    overdue_days: number;
    accrued_fee: string;
  }[];
  recent_fines: {
    fine_id: number;
    loan_id: number;
    member_id: number;
    member_name: string;
    book_title: string;
    type: string;
    type_display: string;
    amount: string;
    status: string;
    status_display: string;
    created_at: string;
    paid_date: string | null;
    cancel_reason: string;
  }[];
};
