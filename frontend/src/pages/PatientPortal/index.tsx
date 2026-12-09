import { BookingCalendar } from "./BookingCalendar";
import { AppointmentHistory } from "./AppointmentHistory";
import { QueueWidget } from "./QueueWidget";
import { Card, CardContent } from "@/components/ui/card";
import { SectionHeading } from "@/components/section-heading";
import { useState } from "react";

export function PatientPortal() {
  const [refreshKey, setRefreshKey] = useState(0);

  return (
    <div className="space-y-10">
      <h1 className="font-heading text-2xl font-medium">Patient Portal</h1>

      <section id="queue" className="space-y-3">
        <SectionHeading number="01" title="Live Queue" />
        <QueueWidget key={refreshKey} />
      </section>

      <section id="book" className="space-y-3">
        <SectionHeading number="02" title="Book an Appointment" />
        <Card>
          <CardContent>
            <BookingCalendar onBooked={() => setRefreshKey((k) => k + 1)} />
          </CardContent>
        </Card>
      </section>

      <section id="history" className="space-y-3">
        <SectionHeading number="03" title="Appointment History" />
        <Card>
          <CardContent>
            <AppointmentHistory key={refreshKey} />
          </CardContent>
        </Card>
      </section>
    </div>
  );
}