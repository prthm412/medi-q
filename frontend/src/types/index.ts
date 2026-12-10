export type UserRole = "patient" | "doctor" | "admin";

export interface User {
  id: string;
  email: string;
  role: UserRole;
}

export type AppointmentStatus = "scheduled" | "in_progress" | "completed" | "no_show";

export interface Doctor {
  id: string;
  user_id: string;
  name: string;
  specialization: string;
  working_hours_start: string;
  working_hours_end: string;
  max_daily_patients: number;
}

export interface Patient {
  id: string;
  user_id: string;
  name: string;
  dob: string;
  contact_info: string;
}

export interface Appointment {
  id: string;
  patient_id: string;
  doctor_id: string;
  room_id: number;
  scheduled_time: string;
  status: AppointmentStatus;
  urgency_level: number;
  created_at: string;
  checked_in_at: string | null;
}

export interface AvailabilityResponse {
  doctor_id: string;
  date: string;
  available_slots: string[];
}

export interface ScheduleAssignment {
  patient_id: string;
  doctor_id: string;
  room_id: number;
  scheduled_time: string;
}

export interface ScheduleOptimizeResponse {
  date: string;
  assignments: ScheduleAssignment[];
  unassigned_patient_ids: string[];
  objective_value: number;
}

export interface QueuePositionUpdate {
  type: "position_update";
  patient_id: string;
  position: number;
  estimated_wait_minutes: number;
}

export interface VisitUpdate {
  type: "visit_update";
  patient_id: string;
  appointment_id: string;
  status: AppointmentStatus;
}

export type QueueMessage = QueuePositionUpdate | VisitUpdate;

export interface TodayVisit {
  appointment_id: string;
  doctor_id: string;
  scheduled_time: string;
  status: AppointmentStatus;
  checked_in: boolean;
  position: number | null;
  estimated_wait_minutes: number | null;
}

export interface MedicalRecord {
  id: string;
  patient_id: string;
  doctor_id: string;
  appointment_id: string | null;
  notes: string;
  created_at: string;
}

export interface AuditLogEntry {
  id: string;
  user_id: string;
  user_email: string;
  user_role: UserRole;
  action: string;
  target_table: string;
  target_id: string;
  timestamp: string;
}

export interface AuditLogPage {
  items: AuditLogEntry[];
  total: number;
  limit: number;
  offset: number;
}

export interface DailyStats {
  date: string;
  booked: number;
  completed: number;
  no_show: number;
  capacity: number;
  occupancy_pct: number;
  avg_wait_minutes: number | null;
}

export interface AnalyticsSummary {
  days: DailyStats[];
  no_show_rate_pct: number;
  avg_wait_minutes: number | null;
}