import { useAuth } from "@/context/AuthContext";
import { OptimizerPanel } from "./OptimizerPanel";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { AnalyticsPanel } from "./AnalyticsPanel"
import { AuditLogPanel } from "./AuditLogPanel";

export function AdminDashboard() {
  const { logout } = useAuth();

  return (
    <div className="max-w-5xl mx-auto p-8 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">Admin Dashboard</h1>
        <Button variant="outline" onClick={logout}>Log out</Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Schedule Optimizer</CardTitle>
        </CardHeader>
        <CardContent>
          <OptimizerPanel />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Analytics</CardTitle>
        </CardHeader>
        <CardContent>
          <AnalyticsPanel />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Audit Log</CardTitle>
        </CardHeader>
        <CardContent>
          <AuditLogPanel />
        </CardContent>
      </Card>
    </div>
  );
}