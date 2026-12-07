import { apiClient } from "./client";
import type { AuditLogPage } from "@/types";

export interface AuditLogFilters {
  user_id?: string;
  date?: string;
  action?: string;
  target_table?: string;
  limit: number;
  offset: number;
}

export async function getAuditLogs(filters: AuditLogFilters): Promise<AuditLogPage> {
  const response = await apiClient.get<AuditLogPage>("/audit-logs", { params: filters });
  return response.data;
}