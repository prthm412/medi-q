import { OptimizerPanel } from "./OptimizerPanel";
import { Card, CardContent } from "@/components/ui/card";
import { SectionHeading } from "@/components/section-heading";
import { AnalyticsPanel } from "./AnalyticsPanel"
import { AuditLogPanel } from "./AuditLogPanel";
import { DemoPanel } from "./DemoPanel";

export function AdminDashboard() {

  return (
    <div className="space-y-10">
      <h1 className="font-heading text-2xl font-medium">Admin Dashboard</h1>

      <section id="optimizer" className="space-y-3">
        <SectionHeading number="01" title="Schedule Optimizer" />
        <Card>
          <CardContent>
            <OptimizerPanel />
          </CardContent>
        </Card>
      </section>

      <section id="analytics" className="space-y-3">
        <SectionHeading number="02" title="Analytics" />
        <Card>
          <CardContent>
            <AnalyticsPanel />
          </CardContent>
        </Card>
      </section>

      <section id="audit-log" className="space-y-3">
        <SectionHeading number="03" title="Audit Log" />
        <Card>
          <CardContent>
            <AuditLogPanel />
          </CardContent>
        </Card>
      </section>
      <DemoPanel />
    </div>
  );
}