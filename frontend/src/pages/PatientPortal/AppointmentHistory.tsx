import { useEffect, useState } from "react";
import { getMyPatientProfile, getPatientAppointments } from "@/api/patients";
import { listDoctors } from "@/api/doctors";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import type { Appointment } from "@/types";
import { Button } from "@/components/ui/button";
import { downloadPrescription } from "@/api/documents";

const statusVariant: Record<string, "default" | "secondary" | "destructive" | "outline"> = {
  scheduled: "default",
  in_progress: "secondary",
  completed: "outline",
  no_show: "destructive",
};

export function AppointmentHistory() {
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [loading, setLoading] = useState(true);
  const [doctorNames, setDoctorNames] = useState<Record<string, string>>({});

  useEffect(() => {
    async function load() {
      const patient = await getMyPatientProfile();
      const data = await getPatientAppointments(patient.id);
      const doctors = await listDoctors();
      setDoctorNames(Object.fromEntries(doctors.map((d) => [d.id, d.name])));
      setAppointments([...data].sort((a, b) => b.scheduled_time.localeCompare(a.scheduled_time)));
      setLoading(false);
    }
    load();
  }, []);

    async function handlePrescription(appointmentId: string) {
    try {
      await downloadPrescription(appointmentId);
    } catch {
      alert("No prescription available for this visit.");
    }
  }

  if (loading) return <p className="text-sm text-slate-500">Loading...</p>;

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Date</TableHead>
          <TableHead>Doctor</TableHead>
          <TableHead>Status</TableHead>
          <TableHead>Urgency</TableHead>
          <TableHead></TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {appointments.map((a) => (
          <TableRow key={a.id}>
            <TableCell>{new Date(a.scheduled_time).toLocaleString()}</TableCell>
            <TableCell>{doctorNames[a.doctor_id] ?? "..."}</TableCell>
            <TableCell>
              <Badge variant={statusVariant[a.status]}>{a.status}</Badge>
            </TableCell>
                        <TableCell>
              {a.status === "completed" && (
                <Button size="sm" variant="outline" onClick={() => handlePrescription(a.id)}>
                  Prescription
                </Button>
              )}
            </TableCell>
            <TableCell>{a.urgency_level}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}