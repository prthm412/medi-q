import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import {
  DEMO_ACCOUNTS,
  PATIENT_CHOICES,
  demoEmailFor,
  ensureDemoFresh,
  getDemoStatus,
  restartDemo,
} from "@/api/demo";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { embedAccountKey, embedTokenKey, type EmbedRole } from "@/config";
import { GuideBar, type Focus } from "./GuideBar";
import { EventFeed } from "./EventFeed";

function paneTitle(role: EmbedRole): string {
  const account = DEMO_ACCOUNTS.find((a) => a.role === role);
  return account ? `${account.label}: ${account.name}` : role;
}

function EmbedFrame({ role, title }: { role: EmbedRole; title: string }) {
  const [ready, setReady] = useState(false);
  // The iframe name tells the embedded copy of the app which role it is (see config.ts).
  // It stays invisible until loaded, so the themed panel shows instead of a white flash.
  return (
    <iframe
      name={`mediq-embed-${role}`}
      src="/"
      title={title}
      onLoad={() => setReady(true)}
      className={`w-full flex-1 border-0 bg-background transition-opacity duration-150 motion-reduce:transition-none ${
        ready ? "opacity-100" : "opacity-0"
      }`}
    />
  );
}
function Pane({
  role,
  label,
  frameKey = 0,
  highlighted = false,
}: {
  role: EmbedRole;
  label: ReactNode;
  frameKey?: number;
  highlighted?: boolean;
}) {
  return (
    <section
      className={`flex h-[28rem] flex-col border lg:h-[calc(100svh-26rem)] lg:min-h-[24rem] ${
        highlighted ? "border-solid border-primary" : "border-dotted border-rule"
      }`}
    >
      <div className="flex min-h-8 items-center gap-2 border-b border-dotted border-rule px-3 py-1 font-label text-xs text-muted-foreground">
        {label}
        {highlighted && <span className="ml-auto bg-primary px-2 py-0.5 text-primary-foreground">Do this here</span>}
      </div>
      <EmbedFrame key={frameKey} role={role} title={paneTitle(role)} />
    </section>
  );
}

export function Demo() {
  const [status, setStatus] = useState<"loading" | "preparing" | "on" | "off" | "error">("loading");
  const [adminOpen, setAdminOpen] = useState(false);
  const [adminLoads, setAdminLoads] = useState(0);
  const [patientEmail, setPatientEmail] = useState(() => demoEmailFor("patient"));
  const [patientLoads, setPatientLoads] = useState(0);
  const [focus, setFocus] = useState<Focus>(null);
  const [restarts, setRestarts] = useState(0);
  const [restarting, setRestarting] = useState(false);
  const [restartFailed, setRestartFailed] = useState(false);

  useEffect(() => {
    getDemoStatus()
      .then(async (on) => {
        if (!on) {
          setStatus("off");
          return;
        }
        // On the first visit of a new day this rebuilds today's visits, which takes a few seconds.
        setStatus("preparing");
        try {
          await ensureDemoFresh();
        } catch {
          // old data is better than no demo, so carry on
        }
        setStatus("on");
      })
      .catch(() => setStatus("error"));
  }, []);

  useEffect(() => {
    if (!adminOpen) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setAdminOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [adminOpen]);

    useEffect(() => {
    function onMessage(event: MessageEvent) {
      if (event.origin === window.location.origin && event.data?.type === "mediq-demo-reset") {
        setRestarts((n) => n + 1); // reloads the patient and doctor panes and clears the events panel
      }
    }
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, []);

  function openAdmin() {
    setAdminLoads((n) => n + 1); // a fresh load each time, so the numbers are current
    setAdminOpen(true);
  }

  function switchPatient(email: string) {
    try {
      localStorage.setItem(embedAccountKey("patient"), email);
      localStorage.removeItem(embedTokenKey("patient"));
    } catch {
      // storage blocked: the pane keeps its current account
    }
    setPatientEmail(email);
    setPatientLoads((n) => n + 1); // a fresh frame signs in as the chosen account
  }

  async function restart() {
    setRestarting(true);
    setRestartFailed(false);
    try {
      await restartDemo();
      setAdminLoads((n) => (n > 0 ? n + 1 : n)); // reload the admin view if it was ever opened
      setRestarts((n) => n + 1); // fresh frames and a cleared events panel
    } catch {
      setRestartFailed(true);
    } finally {
      setRestarting(false);
    }
  }

  if (status === "loading" || status === "preparing") {
    return (
      <p className="py-16 text-center text-sm text-muted-foreground">
        {status === "loading" ? "Loading the demo..." : "Preparing today's demo data. This takes a few seconds."}
      </p>
    );
  }

  if (status === "error") {
    return (
      <p className="py-16 text-center text-sm text-muted-foreground">
        Could not reach the server. Reload the page to try again.
      </p>
    );
  }

  if (status === "off") {
    return (
      <div className="mx-auto max-w-md space-y-3 py-16 text-center">
        <p className="text-sm text-muted-foreground">The guided demo is not enabled on this server.</p>
        <Button asChild variant="outline">
          <Link to="/login">Go to the login page</Link>
        </Button>
      </div>
    );
  }

  const patientLabel = (
    <>
      <span>Patient:</span>
      <Select value={patientEmail} onValueChange={switchPatient}>
        <SelectTrigger className="h-6 w-40 text-xs">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {PATIENT_CHOICES.map((choice) => (
            <SelectItem key={choice.email} value={choice.email}>
              {choice.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    </>
  );

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-heading text-xl font-medium">Guided demo</h1>
        <div className="flex items-center gap-4">
          <Link to="/login" className="font-label text-xs text-muted-foreground underline hover:text-foreground">
            open the full app
          </Link>
          {restartFailed && <span className="font-label text-xs text-destructive">Restart failed, try again.</span>}
          <Button size="sm" variant="outline" onClick={restart} disabled={restarting}>
            {restarting ? "Restarting..." : "Restart demo"}
          </Button>
          <Button size="sm" variant={focus === "admin" ? "default" : "outline"} onClick={openAdmin}>
            Admin view
          </Button>
        </div>
      </div>

      <div className="grid items-start gap-3 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <GuideBar onOpenAdmin={openAdmin} onFocusChange={setFocus} />
        <EventFeed key={restarts} />
      </div>

      <div className="grid gap-3 lg:grid-cols-2">
        <Pane role="patient" label={patientLabel} frameKey={patientLoads + restarts} highlighted={focus === "patient"} />
        <Pane role="doctor" label={paneTitle("doctor")} frameKey={restarts} highlighted={focus === "doctor"} />
      </div>


      <Button
        className={`fixed bottom-6 right-6 z-30 h-11 px-5 text-sm ${
          focus === "admin" ? "ring-2 ring-primary ring-offset-2 ring-offset-background" : ""
        }`}
        onClick={openAdmin}
      >
        Open Admin view
      </Button>

      <div
        aria-hidden={!adminOpen}
        onClick={() => setAdminOpen(false)}
        className={`fixed inset-0 z-40 bg-background/60 transition-opacity duration-200 motion-reduce:transition-none ${
          adminOpen ? "opacity-100" : "pointer-events-none opacity-0"
        }`}
      />

      <aside
        aria-hidden={!adminOpen}
        className={`fixed inset-y-0 right-0 z-50 flex w-full max-w-3xl flex-col border-l border-dotted border-rule bg-background transition-[transform,visibility] duration-200 ease-out motion-reduce:transition-none ${
          adminOpen ? "visible translate-x-0" : "invisible translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between border-b border-dotted border-rule px-3 py-1">
          <p className="font-label text-xs text-muted-foreground">{paneTitle("admin")}</p>
          <Button size="sm" variant="outline" className="h-6 px-2 text-xs" onClick={() => setAdminOpen(false)}>
            Close
          </Button>
        </div>
        {adminLoads > 0 && <EmbedFrame key={adminLoads} role="admin" title="Admin view" />}
      </aside>
    </div>
  );
}