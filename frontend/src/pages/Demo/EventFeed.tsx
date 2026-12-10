import { useEffect, useState } from "react";
import { API_BASE_URL, buildWsUrl, embedTokenKey } from "@/config";

interface FeedEvent {
  id: string;
  at: string;
  type: string;
  summary: string;
  raw: string;
}

function summarize(data: Record<string, unknown>): string {
  if (data.type === "position_update") {
    return `position ${String(data.position)}, about ${String(data.estimated_wait_minutes)} min`;
  }
  if (data.type === "visit_update") {
    return `visit is now ${String(data.status).replace("_", " ")}`;
  }
  return "";
}

export function EventFeed() {
  const [events, setEvents] = useState<FeedEvent[]>([]);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const tokenKey = embedTokenKey("doctor");
    let socket: WebSocket | null = null;
    let retry: ReturnType<typeof setTimeout> | undefined;
    let stopped = false;
    let counter = 0;

    function close() {
      clearTimeout(retry);
      if (socket) {
        socket.onclose = null;
        socket.close();
        socket = null;
      }
      setConnected(false);
    }

    async function connect() {
      close();
      const token = localStorage.getItem(tokenKey);
      if (!token || stopped) return;
      try {
        const response = await fetch(`${API_BASE_URL}/doctors/me`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok || stopped) return;
        const doctor: { id: string } = await response.json();
        if (stopped) return;

        socket = new WebSocket(buildWsUrl(`/ws/queue/${doctor.id}`, { token }));
        socket.onopen = () => setConnected(true);
        socket.onmessage = (message) => {
          let parsed: Record<string, unknown> = {};
          try {
            parsed = JSON.parse(message.data);
          } catch {
            // show the raw text only
          }
          counter += 1;
          const event: FeedEvent = {
            id: `${Date.now()}-${counter}`,
            at: new Date().toLocaleTimeString([], { hour12: false }),
            type: String(parsed.type ?? "message"),
            summary: summarize(parsed),
            raw: String(message.data),
          };
          setEvents((previous) => [event, ...previous].slice(0, 30));
        };
        socket.onclose = (event) => {
          setConnected(false);
          if (!stopped && event.code !== 1008) retry = setTimeout(connect, 3000);
        };
      } catch {
        if (!stopped) retry = setTimeout(connect, 3000);
      }
    }

    // The doctor pane signs itself in after this page loads, and writes its token to the same storage.
    function onStorage(event: StorageEvent) {
      if (event.key === tokenKey) void connect();
    }

    window.addEventListener("storage", onStorage);
    void connect();
    return () => {
      stopped = true;
      window.removeEventListener("storage", onStorage);
      close();
    };
  }, []);

  return (
    <section className="flex min-h-44 min-w-0 flex-col overflow-hidden border border-solid border-primary/60">
      <div className="flex items-center justify-between gap-2 border-b border-dotted border-rule px-3 py-1 font-label text-xs">
        <span className="text-primary">Live events{events.length > 0 ? ` (${events.length})` : ""}</span>
        <span className={connected ? "text-primary" : "text-muted-foreground"}>
          {connected ? "● connected" : "○ connecting"} · WebSocket
        </span>
      </div>
      <ul className="max-h-40 flex-1 overflow-y-auto">
        {events.length === 0 && (
          <li className="px-3 py-2 text-xs text-muted-foreground">
            Nothing yet. Check in as the patient and the messages the server pushes will appear here.
          </li>
        )}
        {events.map((event, i) => (
          <li key={event.id} className={`px-3 py-1 text-xs ${i === 0 ? "bg-accent" : ""}`}>
            <p>
              <span className="font-label text-muted-foreground">{event.at}</span>{" "}
              <span className="font-label text-primary">{event.type}</span> {event.summary}
            </p>
            <p className="truncate font-label text-[10px] text-muted-foreground" title={event.raw}>
              {event.raw}
            </p>
          </li>
        ))}
      </ul>
      <p className="border-t border-dotted border-rule px-3 py-1 text-[11px] text-muted-foreground">
        The doctor's socket sees the whole queue. A patient's socket only receives that patient's own messages.
      </p>
    </section>
  );
}