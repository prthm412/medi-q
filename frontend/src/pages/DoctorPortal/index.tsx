import { TodaysSchedule } from "./TodaysSchedule";
import { Card, CardContent } from "@/components/ui/card";
import { SectionHeading } from "@/components/section-heading";

export function DoctorPortal() {

  return (
    <div className="space-y-10">
      <h1 className="font-heading text-2xl font-medium">Doctor Portal</h1>

      <section id="schedule" className="space-y-3">
        <SectionHeading number="01" title="Today's Schedule" />
        <Card>
          <CardContent>
            <TodaysSchedule />
          </CardContent>
        </Card>
      </section>
    </div>
  );
}