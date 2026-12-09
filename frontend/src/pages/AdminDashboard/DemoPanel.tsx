import { useEffect, useState } from "react";
import { getDemoStatus, resetDemoData } from "@/api/demo";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { SectionHeading } from "@/components/section-heading";

export function DemoPanel() {
  const [enabled, setEnabled] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getDemoStatus().then(setEnabled).catch(() => setEnabled(false));
  }, []);

  async function handleReset() {
    setWorking(true);
    setError("");
    try {
      await resetDemoData();
      window.location.reload();
    } catch {
      setError("Reset failed. Please try again.");
      setWorking(false);
      setConfirming(false);
    }
  }

  if (!enabled) return null;

  return (
    <section id="demo-data" className="space-y-3">
      <SectionHeading number="04" title="Demo Data" />
      <Card>
        <CardContent className="space-y-3">
          <p className="text-sm text-muted-foreground">
            Restores the demo to its starting state. Appointments, records, audit entries and signed-up
            accounts are removed, and the live queue is cleared.
          </p>
          {error && <p className="text-sm text-destructive">{error}</p>}
          <Button variant="outline" onClick={() => setConfirming(true)} disabled={working}>
            Reset demo data
          </Button>
        </CardContent>
      </Card>

      <Dialog open={confirming} onOpenChange={setConfirming}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Reset demo data?</DialogTitle>
          </DialogHeader>
          <p className="text-sm text-muted-foreground">
            This removes everything created in the demo and cannot be undone.
          </p>
          <div className="flex gap-2">
            <Button onClick={handleReset} disabled={working}>
              {working ? "Resetting..." : "Reset"}
            </Button>
            <Button variant="outline" onClick={() => setConfirming(false)} disabled={working}>
              Cancel
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </section>
  );
}