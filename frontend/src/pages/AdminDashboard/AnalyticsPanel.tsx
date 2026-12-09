import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { getAnalyticsSummary } from "@/api/analytics";
import { Card, CardContent } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { AnalyticsSummary } from "@/types";

const axisProps = {
  stroke: "var(--rule)",
  tick: { fill: "var(--muted-foreground)", fontSize: 12, fontFamily: "var(--font-label)" },
};

const tooltipProps = {
  contentStyle: {
    background: "var(--popover)",
    border: "1px dotted var(--rule)",
    borderRadius: 0,
    fontFamily: "var(--font-label)",
    fontSize: 12,
  },
  labelStyle: { color: "var(--muted-foreground)" },
  itemStyle: { color: "var(--popover-foreground)" },
};

export function AnalyticsPanel() {
  const [days, setDays] = useState("14");
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setError("");
    getAnalyticsSummary(Number(days))
      .then(setSummary)
      .catch(() => setError("Could not load analytics."));
  }, [days]);
  
  if (error) return <p className="text-sm text-destructive">{error}</p>;
  if (!summary) return <p className="text-sm text-muted-foreground">Loading...</p>;

  const totalBooked = summary.days.reduce((sum, d) => sum + d.booked, 0);
  const avgOccupancy =
    summary.days.reduce((sum, d) => sum + d.occupancy_pct, 0) / summary.days.length;

  const chartData = summary.days.map((d) => ({
    label: d.date.slice(5),
    occupancy: d.occupancy_pct,
    wait: d.avg_wait_minutes,
  }));

  return (
    <div className="space-y-4">
      <div className="w-40">
        <Select value={days} onValueChange={setDays}>
          <SelectTrigger><SelectValue /></SelectTrigger>
          <SelectContent>
            <SelectItem value="7">Last 7 days</SelectItem>
            <SelectItem value="14">Last 14 days</SelectItem>
            <SelectItem value="30">Last 30 days</SelectItem>
          </SelectContent>
        </Select>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <Card>
          <CardContent className="pt-6">
            <p className="text-sm text-muted-foreground">Appointments</p>
            <p className="font-label text-2xl font-medium text-primary">{totalBooked}</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <p className="text-sm text-muted-foreground">Avg. occupancy</p>
            <p className="font-label text-2xl font-medium text-primary">{avgOccupancy.toFixed(1)}%</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <p className="text-sm text-muted-foreground">No-show rate</p>
            <p className="font-label text-2xl font-medium text-primary">{summary.no_show_rate_pct}%</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="pt-6">
            <p className="text-sm text-muted-foreground">Avg. wait</p>
            <p className="font-label text-2xl font-medium text-primary">
              {summary.avg_wait_minutes === null ? "No data" : `${summary.avg_wait_minutes} min`}
            </p>
          </CardContent>
        </Card>
      </div>

      <div style={{ height: 260 }}>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData}>
            <CartesianGrid strokeDasharray="1 3" stroke="var(--rule)" />
            <XAxis dataKey="label" {...axisProps} />
            <YAxis unit="%" {...axisProps} />
            <Tooltip formatter={(value) => `${value}%`} {...tooltipProps} cursor={{ fill: "var(--accent)" }} />
            <Bar dataKey="occupancy" name="Occupancy" fill="var(--chart-1)" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <p className="font-label text-xs text-muted-foreground">Average wait (minutes)</p>
      <div style={{ height: 220 }}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <CartesianGrid strokeDasharray="1 3" stroke="var(--rule)" />
            <XAxis dataKey="label" {...axisProps} />
            <YAxis unit=" min" {...axisProps} />
            <Tooltip formatter={(value) => `${value} min`} {...tooltipProps} cursor={{ stroke: "var(--rule)" }} />
            <Line type="monotone" dataKey="wait" name="Avg wait" stroke="var(--chart-2)" strokeWidth={2} dot={{ fill: "var(--background)", stroke: "var(--chart-2)", strokeWidth: 2, r: 3 }}/>
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}