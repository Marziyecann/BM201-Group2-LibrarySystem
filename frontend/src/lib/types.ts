/** Backend serializer'larinin karsiligi (kimlik, uyelik, odunc). */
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
