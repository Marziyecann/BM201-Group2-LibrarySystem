/** Backend serializer'larinin karsiligi (kimlik, uyelik, odunc, ceza, nusha, rezervasyon, yonetim, rapor). */
export type Role = "Admin" | "Kütüphaneci" | "Üye";

export type Me = {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  roles: Role[];
  member: { id: number; name: string; status: "AKTIF" | "ASKIDA" } | null;
  /** K-4: gecici parolayla acilan hesap, parolasini degistirene kadar true. */
  must_change_password: boolean;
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

/** O-2 / O-5 iade yaniti: yazilan gecikme cezasi ve nushanin ayrildigi rezervasyon. */
export type ReturnResult = Loan & {
  late_fee: string | null;
  reserved_for: { id: number; member: number; member_name: string } | null;
};

/** O-4 geciken odunc satiri. */
export type OverdueLoan = Loan & {
  days_overdue: number;
  accrued_fee: string;
  member_phone: string;
  member_email: string;
};

/** U-4 / U-5 uye ozeti. Tutarlar "26.00" biciminde metin. */
export type MemberSummary = {
  loans: { total: number; active: number; overdue: number; returned: number; lost: number; max_active: number };
  debt: { unpaid_fines: string; accrued_late_fees: string; total: string; limit: string };
  can_borrow: boolean;
  blockers: string[];
};

/** U-5 uyenin kendi profili (/api/uyelik/me/). */
export type Profile = Omit<Member, "categories" | "temporary_password"> & { category_names: string[]; summary: MemberSummary };

export type BookSummary = {
  id: number;
  title: string;
  turkish_title: string;
  isbn: string;
  author_names: string[];
  is_active: boolean;
  available_copies: number;
};

export type Author = {
  id: number;
  name: string;
  book_count?: number;
};

export type Publisher = {
  id: number;
  name: string;
  book_count?: number;
};

export type Category = {
  id: number;
  name: string;
  parent: number | null;
  parent_name: string | null;
  book_count?: number;
};

export type Book = {
  id: number;
  title: string;
  turkish_title: string;
  isbn: string;
  year: number | null;
  description: string;
  publisher: number | null;
  publisher_name: string | null;
  authors: number[];
  author_names: string[];
  categories: number[];
  category_names: string[];
  cover_image: string | null;
  is_active: boolean;
  created_at: string;
  available_copies: number;
};

export type AssistantBookSuggestion = {
  id: number;
  title: string;
  turkish_title: string;
  score: number;
  available_copies: number;
  total_copies: number;
  url: string;
};

export type AssistantOption = {
  label: string;
  url: string;
  sample_query: string;
};

export type AssistantReply = {
  model_loaded: boolean;
  understood: boolean;
  intent: string;
  confidence: number;
  reply: string;
  redirect_url: string | null;
  needs_clarification: boolean;
  book_suggestions: AssistantBookSuggestion[];
  options: AssistantOption[];
};

export type RuleItem = {
  key: string;
  label: string;
  unit: string;
  value_type: "int" | "decimal";
  default: string;
  value: string;
};

export type ModelRunItem = {
  id: number;
  model_name: "ALS" | "ITEM_KNN";
  model_display: string;
  version: number;
  trained_at: string;
  params: Record<string, unknown>;
  metrics: Record<string, unknown>;
  is_active: boolean;
};

export type RecommenderComparison = {
  date: string;
  data: { members: number; books: number; loans: number; train: number; val: number; test: number };
  final: Record<
    string,
    {
      params: Record<string, unknown>;
      validation: { "precision@10": number; "recall@10": number; "ndcg@10": number; coverage: number; fit_seconds: number };
      test: { "precision@10": number; "recall@10": number; "ndcg@10": number; coverage: number; fit_seconds: number };
    }
  >;
};

export type AssistantModelMetrics = {
  param_summary: string;
  threshold: number;
  fit_seconds: number;
  validation_raw: { accuracy: number; macro_f1: number; per_intent_f1: Record<string, number> };
  test_raw: { accuracy: number; macro_f1: number; per_intent_f1: Record<string, number> };
  test_thresholded: { accuracy: number; macro_f1: number; per_intent_f1: Record<string, number> };
};

export type AssistantComparison = {
  date: string;
  data: { train_count: number; free_total: number; val_count: number; test_count: number; authors: string[] };
  selected: { active_model: string; threshold: number };
  models: Record<string, AssistantModelMetrics>;
};

export type ModelStatusResponse = {
  recommender: {
    active_runs: Record<string, ModelRunItem>;
    history: ModelRunItem[];
    recommendation_count: number;
    similar_book_count: number;
    comparison: RecommenderComparison | null;
  };
  assistant: {
    model_loaded: boolean;
    active_model: string | null;
    threshold: number | null;
    version: number | null;
    trained_at: string | null;
    authors_included: string[];
    comparison: AssistantComparison | null;
  };
};

export type RetrainResponse = {
  als: ModelRunItem;
  item_knn: ModelRunItem;
  recommendation_count: number;
  similar_book_count: number;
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

// --------------------------------------------------------------------------- ceza, oneri, bildirim (Taha)
export type FineStatus = "ODENMEDI" | "ODENDI" | "IPTAL";
export type FineType = "GECIKME" | "KAYIP" | "HASAR";

export type Fine = {
  id: number;
  loan: number;
  member: number;
  member_name: string;
  book_title: string;
  copy_barcode: string;
  type: FineType;
  type_display: string;
  amount: string;
  status: FineStatus;
  status_display: string;
  created_at: string;
  paid_date: string | null;
  cancel_reason: string;
};

export type DebtSummary = {
  member: number;
  unpaid_fines: string;
  accrued_late_fees: string;
  total: string;
  limit: string;
  status: "AKTIF" | "ASKIDA";
  suspension_reason: "" | "BORC" | "ELLE";
};

export type RecommendationStrategy = "ALS" | "TUR" | "POPULERLIK";

export type RecommendedBook = {
  id: number;
  title: string;
  turkish_title: string;
  author_names: string[];
  year: number | null;
};

export type RecommendationResponse = {
  member: number;
  strategy: RecommendationStrategy;
  results: RecommendedBook[];
};

export type TurTercihi = {
  categories: { id: number; name: string }[];
  min: number;
};

export type YeniGelenlerResponse = {
  member: number;
  days: number;
  preferred: boolean;
  results: RecommendedBook[];
};

export type NotificationType = "ODUNC_VERILDI" | "NUSHA_AYRILDI" | "UYE_ASKIYA_ALINDI" | "UYE_AKTIFLESTI";

export type NotificationItem = {
  id: number;
  type: NotificationType;
  type_display: string;
  message: string;
  is_read: boolean;
  created_at: string;
};
