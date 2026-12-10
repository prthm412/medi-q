import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { DEMO_ACCOUNTS, getDemoStatus } from "@/api/demo";
import { Button } from "@/components/ui/button";
import type { EmbedRole } from "@/config";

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

function Pane({ role }: { role: EmbedRole }) {
  return (
    <section className="flex h-[70vh] min-h-[26rem] flex-col border border-dotted border-rule">
      <p className="border-b border-dotted border-rule px-3 py-1 font-label text-xs text-muted-foreground">
        {paneTitle(role)}
      </p>
      <EmbedFrame role={role} title={paneTitle(role)} />
    </section>
  );
}

export function Demo() {
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [adminOpen, setAdminOpen] = useState(false);
  const [adminLoads, setAdminLoads] = useState(0);

  useEffect(() => {
    getDemoStatus().then(setEnabled).catch(() => setEnabled(false));
  }, []);

  useEffect(() => {
    if (!adminOpen) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setAdminOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [adminOpen]);

  function openAdmin() {
    setAdminLoads((n) => n + 1); // a fresh load each time, so the numbers are current
    setAdminOpen(true);
  }

  if (enabled === null) return null;

  if (!enabled) {
    return (
      <div className="mx-auto max-w-md space-y-3 py-16 text-center">
        <p className="text-sm text-muted-foreground">The guided demo is not enabled on this server.</p>
        <Button asChild variant="outline">
          <Link to="/login">Go to the login page</Link>
        </Button>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="font-heading text-xl font-medium">Guided demo</h1>
        <div className="flex items-center gap-4">
          <Link to="/login" className="font-label text-xs text-muted-foreground underline hover:text-foreground">
            open the full app
          </Link>
          <Button size="sm" variant="outline" onClick={openAdmin}>
            Admin view
          </Button>
        </div>
      </div>

      <div className="grid gap-3 lg:grid-cols-2">
        <Pane role="patient" />
        <Pane role="doctor" />
      </div>

      <Button className="fixed bottom-6 right-6 z-30 h-11 px-5 text-sm" onClick={openAdmin}>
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