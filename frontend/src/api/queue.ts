import { apiClient } from "./client";
import type { TodayVisit } from "@/types";

interface CheckInResponse {
  patient_id: string;
  position: number;
  estimated_wait_minutes: number;
}

export async function checkIn(appointmentId: string): Promise<CheckInResponse> {
  const response = await apiClient.post<CheckInResponse>("/queue/checkin", {
    appointment_id: appointmentId,
  });
  return response.data;
}

export async function getTodayVisit(): Promise<TodayVisit | null> {
  const response = await apiClient.get<TodayVisit | null>("/queue/today");
  return response.data;
}