import { TodaysSchedule } from "./TodaysSchedule";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function DoctorPortal() {

  return (
    <div className="max-w-5xl mx-auto p-8 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">Doctor Portal</h1>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Today's Schedule</CardTitle>
        </CardHeader>
        <CardContent>
          <TodaysSchedule />
        </CardContent>
      </Card>
    </div>
  );
}