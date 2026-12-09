import { Link, useLocation } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { PORTFOLIO_URL } from "@/config";
import { Button } from "@/components/ui/button";
import { ThemeToggle } from "@/components/theme-toggle";
import type { UserRole } from "@/types";

// In-page anchors only, so no route changes. The ids are added to the
// portal sections in the portal steps.
const SECTION_LINKS: Record<UserRole, { href: string; label: string }[]> = {
  patient: [
    { href: "#queue", label: "queue" },
    { href: "#book", label: "book" },
    { href: "#history", label: "history" },
  ],
  doctor: [{ href: "#schedule", label: "schedule" }],
  admin: [
    { href: "#optimizer", label: "optimizer" },
    { href: "#analytics", label: "analytics" },
    { href: "#audit-log", label: "audit log" },
  ],
};

const linkClass = "text-muted-foreground hover:text-foreground";

export function Navbar() {
  const { user, loading, logout } = useAuth();
  const { pathname } = useLocation();
  const sections = user ? SECTION_LINKS[user.role] : [];

  return (
    <header className="mb-3 px-4 md:px-6 grid h-9 grid-cols-[1fr_auto_1fr] items-center gap-3 border-b border-dotted border-rule bg-background/60 backdrop-blur-md">
      <Link to="/" className="justify-self-start font-heading text-sm font-medium">
        Medi-Q
      </Link>

      <nav className="flex items-center gap-4 font-label text-xs">
        {sections.map((s) => (
          <a key={s.href} href={s.href} className={`hidden sm:inline ${linkClass}`}>
            {s.label}
          </a>
        ))}
        <a href={PORTFOLIO_URL} className={linkClass}>
          portfolio ↗
        </a>
      </nav>

      <div className="flex items-center gap-3 justify-self-end">
        <ThemeToggle />
        {!loading &&
          (user ? (
            <Button size="sm" variant="outline" className="h-6 px-2 text-xs" onClick={logout}>
              Log out
            </Button>
          ) : (
            <Button asChild size="sm" variant="outline" className="h-6 px-2 text-xs">
              {pathname === "/signup" ? <Link to="/login">Log in</Link> : <Link to="/signup">Sign up</Link>}
            </Button>
          ))}
      </div>
    </header>
  );
}