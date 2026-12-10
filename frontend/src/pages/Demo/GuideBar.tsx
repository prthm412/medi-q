import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";

export type Focus = "patient" | "doctor" | "admin" | null;

interface Hop {
  tech: string;
  does: string;
}

interface Step {
  where: string;
  text: string;
  flow: Hop[];
  focus: Focus;
  action?: "admin";
}

const STEPS: Step[] = [
  {
    where: "Left pane, Patient",
    text: "Click Check in, then watch Live events.",
    focus: "patient",
    flow: [
      { tech: "FastAPI", does: "checks it's your visit" },
      { tech: "Postgres", does: "saves check-in time" },
      { tech: "Redis", does: "ranks you in the queue" },
      { tech: "Redis Pub/Sub", does: "announces your position" },
      { tech: "WebSocket", does: "pushes it to the doctor" },
    ],
  },
  {
    where: "Right pane, Doctor",
    text: "Watch Waiting #1 appear with no reload, then click Start.",
    focus: "doctor",
    flow: [
      { tech: "FastAPI", does: "checks the doctor owns it" },
      { tech: "Postgres", does: "marks it in progress" },
      { tech: "Redis", does: "removes you from the queue" },
      { tech: "Redis Pub/Sub", does: "re-ranks everyone behind" },
      { tech: "WebSocket", does: "tells each patient" },
    ],
  },
  {
    where: "Left pane, Patient",
    text: "Watch the card change, then click Mark Complete on the doctor side.",
    focus: "patient",
    flow: [
      { tech: "WebSocket", does: "card changes, no polling" },
      { tech: "Postgres", does: "visit closed, wait kept" },
      { tech: "Analytics", does: "feeds the 30 day averages" },
    ],
  },
  {
    where: "Admin",
    text: "Open Admin: see the Audit Log and Analytics.",
    focus: "admin",
    flow: [
      { tech: "Audit log", does: "records who did what" },
      { tech: "Analytics", does: "30 days of waits, no-shows" },
      { tech: "C++ optimizer (pybind11)", does: "schedules patients into rooms" },
    ],
    action: "admin",
  },
  {
    where: "Your turn",
    text: "Switch patient, book a visit, or open the full app.",
    focus: null,
    flow: [
      { tech: "FastAPI", does: "assigns a free room" },
      { tech: "Postgres", does: "rejects double bookings" },
    ],
  },
];

const SKIP_KEY = "mediq_demo_tour_skipped";

function readSkipped(): boolean {
  try {
    return sessionStorage.getItem(SKIP_KEY) === "1";
  } catch {
    return false;
  }
}

export function GuideBar({
  onOpenAdmin,
  onFocusChange,
}: {
  onOpenAdmin: () => void;
  onFocusChange: (focus: Focus) => void;
}) {
  const [index, setIndex] = useState(0);
  const [hidden, setHidden] = useState(readSkipped);

  useEffect(() => {
    onFocusChange(hidden ? null : STEPS[index].focus);
  }, [index, hidden, onFocusChange]);

  function hide(value: boolean) {
    setHidden(value);
    try {
      if (value) sessionStorage.setItem(SKIP_KEY, "1");
      else sessionStorage.removeItem(SKIP_KEY);
    } catch {
      // the choice just won't be remembered
    }
  }

  if (hidden) {
    return (
      <button
        type="button"
        className="self-start justify-self-start font-label text-xs text-muted-foreground underline hover:text-foreground"
        onClick={() => hide(false)}
      >
        show the guide
      </button>
    );
  }

  const step = STEPS[index];
  const last = index === STEPS.length - 1;

  return (
    <div className="min-w-0 space-y-3 border border-solid border-primary p-4">
      <div className="space-y-2">
        <p className="flex flex-wrap items-center gap-2 font-label text-xs text-muted-foreground">
          <span className="bg-primary px-2 py-0.5 text-primary-foreground">
            STEP {index + 1} OF {STEPS.length}
          </span>
          {step.where}
        </p>
        <p className="text-base font-medium">{step.text}</p>
      </div>

      <div>
        <p className="mb-1 font-label text-xs text-primary">Behind the scenes</p>
        <div className="flex flex-wrap items-center gap-1">
          {step.flow.map((hop, i) => (
            <div key={`${hop.tech}-${i}`} className="flex items-center gap-1">
              {i > 0 && <span className="text-muted-foreground">→</span>}
              <div className="border border-dotted border-rule px-2 py-1 leading-tight">
                <p className="font-label text-xs text-primary">{hop.tech}</p>
                <p className="text-[11px] text-muted-foreground">{hop.does}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="outline" disabled={index === 0} onClick={() => setIndex(index - 1)}>
          Back
        </Button>
        {last ? (
          <Button size="sm" onClick={() => hide(true)}>
            Done
          </Button>
        ) : (
          <Button size="sm" onClick={() => setIndex(index + 1)}>
            Next
          </Button>
        )}
        {step.action === "admin" && (
          <Button size="sm" variant="outline" onClick={onOpenAdmin}>
            Open Admin view
          </Button>
        )}
        <Button size="sm" variant="outline" onClick={() => hide(true)}>
          Skip tour
        </Button>
      </div>
    </div>
  );
}