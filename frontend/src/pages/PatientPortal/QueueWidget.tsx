import { useCallback, useEffect, useState, type ReactNode } from "react";
import { getMyPatientProfile } from "@/api/patients";
import { checkIn, getTodayVisit } from "@/api/queue";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import type { QueueMessage, TodayVisit } from "@/types";
import { buildWsUrl, TOKEN_KEY } from "@/config";

export function QueueWidget() {
  const [patientId, setPatientId] = useState("");
  const [visit, setVisit] = useState<TodayVisit | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    try {
      const latest = await getTodayVisit();
      setVisit(latest);
      setError("");
      return latest;
    } catch {
      setError("Could not load your queue status.");
      return undefined;
    } finally {
      setLoaded(true);
    }
  }, []);

  useEffect(() => {
    getMyPatientProfile()
      .then((patient) => setPatientId(patient.id))
      .catch(() => setError("Could not load your queue status."));
    void refresh();
  }, [refresh]);

  const doctorId = visit?.doctor_id;
  const live = visit?.status === "scheduled" || visit?.status === "in_progress";

  useEffect(() => {
    if (!patientId || !doctorId || !live) return;
    const token = localStorage.getItem(TOKEN_KEY);
    const ws = new WebSocket(buildWsUrl(`/ws/queue/${doctorId}`, { token: token ?? "" }));
    ws.onmessage = (event) => {
      const data: QueueMessage = JSON.parse(event.data);
      if (data.patient_id !== patientId) return;
      if (data.type === "position_update") {
        setVisit((prev) =>
          prev && prev.status === "scheduled" && prev.checked_in
            ? { ...prev, position: data.position, estimated_wait_minutes: data.estimated_wait_minutes }
            : prev
        );
      } else {
        void refresh();
      }
    };
    return () => ws.close();
  }, [patientId, doctorId, live, refresh]);

  async function handleCheckIn() {
    if (!visit) return;
    try {
      await checkIn(visit.appointment_id);
      await refresh();
    } catch {
      const latest = await refresh();
      if (!latest?.checked_in) setError("Could not check in. Please try again.");
    }
  }

  if (!loaded) return null;

  if (!visit) {
    return <p className="text-sm text-muted-foreground">{error || "No appointment scheduled for today."}</p>;
  }

  const scheduledAt = new Date(visit.scheduled_time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

  let body: ReactNode;
  if (visit.status === "in_progress") {
    body = <p className="font-label text-lg text-primary">Your visit has started</p>;
  } else if (visit.status === "completed") {
    body = <p className="font-label text-lg text-primary">Visit completed</p>;
  } else if (visit.status === "no_show") {
    body = <p className="text-sm text-muted-foreground">This visit was marked as a no show.</p>;
  } else if (!visit.checked_in) {
    body = <Button onClick={handleCheckIn}>Check in</Button>;
  } else {
    body = (
      <div className="space-y-1">
        <p>Position: <span className="font-label text-lg text-primary">{visit.position}</span></p>
        <p>Estimated wait: <span className="font-label text-lg text-primary">{visit.estimated_wait_minutes} min</span></p>
      </div>
    );
  }

  return (
    <Card>
      <CardContent className="space-y-2">
        <p className="text-sm text-muted-foreground">Visit today at {scheduledAt}</p>
        {body}
        {error && <p className="text-sm text-destructive">{error}</p>}
      </CardContent>
    </Card>
  );
}