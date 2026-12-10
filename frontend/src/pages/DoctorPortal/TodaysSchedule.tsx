import { useCallback, useEffect, useRef, useState } from "react";
import { getMyDoctorAppointments, getMyDoctorProfile } from "@/api/doctors";
import { getPatient } from "@/api/patients";
import { updateAppointmentStatus } from "@/api/appointments";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { MedicalRecordsPanel } from "./MedicalRecordsPanel";
import type { Appointment, Patient, AppointmentStatus } from "@/types";
import { downloadPrescription } from "@/api/documents";
import { buildWsUrl, TOKEN_KEY } from "@/config";

const statusVariant: Record<string, "default" | "secondary" | "destructive" | "outline"> = {
  scheduled: "default",
  in_progress: "secondary",
  completed: "outline",
  no_show: "destructive",
};

// 0 started, 1 waiting in the queue, 2 booked but not arrived, 3 finished.
function queueRank(a: Appointment): number {
  if (a.status === "in_progress") return 0;
  if (a.status === "scheduled" && a.checked_in_at) return 1;
  if (a.status === "scheduled") return 2;
  return 3;
}

function sortTime(a: Appointment): number {
  const source = queueRank(a) === 1 && a.checked_in_at ? a.checked_in_at : a.scheduled_time;
  return new Date(source).getTime();
}

function orderForDoctor(list: Appointment[]): Appointment[] {
  return [...list].sort((x, y) => queueRank(x) - queueRank(y) || sortTime(x) - sortTime(y));
}

function arrivalLabel(a: Appointment, position: number | undefined): string {
  if (!a.checked_in_at) return "Not arrived";
  const at = new Date(a.checked_in_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  if (position) return `Waiting #${position}, since ${at}`;
  return `Checked in ${at}`;
}

export function TodaysSchedule() {
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [patients, setPatients] = useState<Record<string, Patient>>({});
  const [selectedAppointment, setSelectedAppointment] = useState<Appointment | null>(null);
  const loadSeq = useRef(0);
  const patientCache = useRef<Record<string, Patient>>({});

  const load = useCallback(async () => {
    const seq = ++loadSeq.current;
    try {
      const todays = await getMyDoctorAppointments(true);
      await Promise.all(
        todays.map(async (a) => {
          if (!patientCache.current[a.patient_id]) {
            patientCache.current[a.patient_id] = await getPatient(a.patient_id);
          }
        })
      );
      if (seq !== loadSeq.current) return;
      setAppointments(todays);
      setPatients({ ...patientCache.current });
    } catch {
      // Keep showing the last good list; the next update retries.
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;

    async function connect() {
      try {
        const doctor = await getMyDoctorProfile();
        if (stopped) return;
        const token = localStorage.getItem(TOKEN_KEY);
        socket = new WebSocket(buildWsUrl(`/ws/queue/${doctor.id}`, { token: token ?? "" }));
        socket.onopen = () => void load();
        socket.onmessage = () => void load();
        socket.onclose = (event) => {
          if (!stopped && event.code !== 1008) retry = setTimeout(connect, 3000);
        };
      } catch {
        if (!stopped) retry = setTimeout(connect, 3000);
      }
    }

    void connect();
    return () => {
      stopped = true;
      clearTimeout(retry);
      socket?.close();
    };
  }, [load]);

  async function handlePrescription(appointmentId: string) {
    try {
      await downloadPrescription(appointmentId);
    } catch {
      alert("No prescription available for this visit.");
    }
  }

  async function handleMarkComplete(appointmentId: string) {
    await updateAppointmentStatus(appointmentId, "completed" as AppointmentStatus);
    void load();
  }

  async function handleStart(appointmentId: string) {
    await updateAppointmentStatus(appointmentId, "in_progress" as AppointmentStatus);
    void load();
  }

  const ordered = orderForDoctor(appointments);
  const waitingPosition: Record<string, number> = {};
  ordered
    .filter((a) => queueRank(a) === 1)
    .forEach((a, index) => {
      waitingPosition[a.id] = index + 1;
    });

  return (
    <>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Time</TableHead>
            <TableHead>Patient</TableHead>
            <TableHead>Urgency</TableHead>
            <TableHead>Arrival</TableHead>
            <TableHead>Status</TableHead>
            <TableHead>Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {ordered.length === 0 && (
            <TableRow>
              <TableCell colSpan={6} className="text-muted-foreground">
                No appointments today.
              </TableCell>
            </TableRow>
          )}
          {ordered.map((a) => (
            <TableRow key={a.id}>
              <TableCell>{new Date(a.scheduled_time).toLocaleTimeString()}</TableCell>
              <TableCell>{patients[a.patient_id]?.name ?? "..."}</TableCell>
              <TableCell>{a.urgency_level}</TableCell>
              <TableCell className={waitingPosition[a.id] ? "font-label text-primary" : "text-muted-foreground"}>
                {arrivalLabel(a, waitingPosition[a.id])}
              </TableCell>
              <TableCell><Badge variant={statusVariant[a.status]}>{a.status}</Badge></TableCell>
              <TableCell className="space-x-2">
                <Button size="sm" variant="outline" onClick={() => setSelectedAppointment(a)}>
                  Notes
                </Button>
                {a.status === "scheduled" && (
                  <Button size="sm" variant="secondary" onClick={() => handleStart(a.id)}>
                    Start
                  </Button>
                )}
                {a.status !== "completed" && (
                  <Button size="sm" onClick={() => handleMarkComplete(a.id)}>
                    Mark Complete
                  </Button>
                )}
                {a.status === "completed" && (
                  <Button size="sm" variant="outline" onClick={() => handlePrescription(a.id)}>
                    Prescription
                  </Button>
                )}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>

      <Dialog open={!!selectedAppointment} onOpenChange={(open) => !open && setSelectedAppointment(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Visit Notes</DialogTitle>
          </DialogHeader>
          {selectedAppointment && (
            <MedicalRecordsPanel
              patientId={selectedAppointment.patient_id}
              appointmentId={selectedAppointment.id}
            />
          )}
        </DialogContent>
      </Dialog>
    </>
  );
}