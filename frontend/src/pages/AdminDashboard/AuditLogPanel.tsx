import { useCallback, useEffect, useState } from "react";
import { getAuditLogs } from "@/api/auditLogs";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { AuditLogPage } from "@/types";

const PAGE_SIZE = 15;
const ALL = "all";

export function AuditLogPanel() {
  const [page, setPage] = useState<AuditLogPage | null>(null);
  const [offset, setOffset] = useState(0);
  const [date, setDate] = useState("");
  const [action, setAction] = useState(ALL);
  const [table, setTable] = useState(ALL);
  const [user, setUser] = useState<{ id: string; email: string } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    setLoading(true);
    setError("");
    getAuditLogs({
      user_id: user?.id,
      date: date || undefined,
      action: action === ALL ? undefined : action,
      target_table: table === ALL ? undefined : table,
      limit: PAGE_SIZE,
      offset,
    })
      .then(setPage)
      .catch(() => setError("Could not load the audit log."))
      .finally(() => setLoading(false));
  }, [user, date, action, table, offset]);

  useEffect(() => {
    load();
  }, [load]);

  function clearFilters() {
    setDate("");
    setAction(ALL);
    setTable(ALL);
    setUser(null);
    setOffset(0);
  }

  const total = page?.total ?? 0;
  const from = total === 0 ? 0 : offset + 1;
  const to = Math.min(offset + PAGE_SIZE, total);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-4">
        <div className="space-y-2">
          <Label htmlFor="audit-date">Date</Label>
          <Input
            id="audit-date"
            type="date"
            value={date}
            onChange={(e) => {
              setDate(e.target.value);
              setOffset(0);
            }}
          />
        </div>
        <div className="space-y-2 w-44">
          <Label>Action</Label>
          <Select
            value={action}
            onValueChange={(value) => {
              setAction(value);
              setOffset(0);
            }}
          >
            <SelectTrigger><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>All actions</SelectItem>
              <SelectItem value="read">Read</SelectItem>
              <SelectItem value="create">Create</SelectItem>
              <SelectItem value="update">Update</SelectItem>
              <SelectItem value="check_in">Check in</SelectItem>
              <SelectItem value="reschedule">Reschedule</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="space-y-2 w-44">
          <Label>Record type</Label>
          <Select
            value={table}
            onValueChange={(value) => {
              setTable(value);
              setOffset(0);
            }}
          >
            <SelectTrigger><SelectValue /></SelectTrigger>
            <SelectContent>
              <SelectItem value={ALL}>All records</SelectItem>
              <SelectItem value="medical_records">Medical records</SelectItem>
              <SelectItem value="appointments">Appointments</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <Button variant="outline" onClick={clearFilters}>Clear filters</Button>
        <Button onClick={load} disabled={loading}>{loading ? "Loading..." : "Refresh"}</Button>
      </div>

      {user && (
        <p className="text-sm text-muted-foreground">
          Showing activity for <Badge variant="secondary">{user.email}</Badge>
        </p>
      )}

      {error && <p className="text-sm text-destructive">{error}</p>}

      {!page && !error && <p className="text-sm text-muted-foreground">Loading...</p>}

      {page && page.items.length === 0 && (
        <p className="text-sm text-muted-foreground">No audit entries match these filters.</p>
      )}

      {page && page.items.length > 0 && (
        <>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Time</TableHead>
                <TableHead>User</TableHead>
                <TableHead>Role</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>Record</TableHead>
                <TableHead>ID</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {page.items.map((entry) => (
                <TableRow key={entry.id}>
                  <TableCell>{new Date(entry.timestamp).toLocaleString()}</TableCell>
                  <TableCell>
                    <button
                      type="button"
                      className="underline text-left"
                      title="Show only this user"
                      onClick={() => {
                        setUser({ id: entry.user_id, email: entry.user_email });
                        setOffset(0);
                      }}
                    >
                      {entry.user_email}
                    </button>
                  </TableCell>
                  <TableCell><Badge variant="outline">{entry.user_role}</Badge></TableCell>
                  <TableCell><Badge variant="secondary">{entry.action}</Badge></TableCell>
                  <TableCell>{entry.target_table.replace("_", " ")}</TableCell>
                  <TableCell title={entry.target_id}>{entry.target_id.slice(0, 8)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>

          <div className="flex items-center justify-between">
            <p className="text-sm text-muted-foreground">
              {from} to {to} of {total}
            </p>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={offset === 0 || loading}
                onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
              >
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={offset + PAGE_SIZE >= total || loading}
                onClick={() => setOffset(offset + PAGE_SIZE)}
              >
                Next
              </Button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}