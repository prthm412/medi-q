import { useEffect, useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { authErrorMessage } from "@/api/errors";
import { DEMO_ACCOUNTS, DEMO_PASSWORD, getDemoStatus } from "@/api/demo";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function Login() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [demoEnabled, setDemoEnabled] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    getDemoStatus().then(setDemoEnabled).catch(() => setDemoEnabled(false));
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(authErrorMessage(err, "login"));
    }
  }

  async function handleDemo(demoEmail: string) {
    setError("");
    try {
      await login(demoEmail, DEMO_PASSWORD);
      navigate("/");
    } catch (err) {
      setError(authErrorMessage(err, "login"));
    }
  }

  return (
    <div className="flex min-h-[calc(100svh-7.5rem)] items-center justify-center">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Medi-Q Login</CardTitle>
        </CardHeader>
        <CardContent>
          {demoEnabled && (
            <div className="mb-6 space-y-2 pb-4" style={{ borderBottom: "1px dotted var(--rule)" }}>
              <Button asChild className="w-full">
                <Link to="/demo">Start guided demo</Link>
              </Button>
              <p className="text-center font-label text-xs text-muted-foreground">
                Patient and doctor side by side, with a short walkthrough. No sign-up.
              </p>
            </div>
          )}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="email">Email</Label>
              <Input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">Password</Label>
              <Input id="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </div>
            {error && <p className="text-sm text-destructive">{error}</p>}
            <Button type="submit" className="w-full">Log in</Button>
          </form>
          {demoEnabled && (
            <div className="mt-6 space-y-2 pt-4" style={{ borderTop: "1px dotted var(--rule)" }}>
              <p className="font-label text-xs text-muted-foreground">Or sign in as one role (synthetic data)</p>
              <div className="grid grid-cols-3 gap-2">
                {DEMO_ACCOUNTS.map((account) => (
                  <Button
                    key={account.email}
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => handleDemo(account.email)}
                  >
                    {account.label}
                  </Button>
                ))}
              </div>
            </div>
          )}
          <p className="mt-4 text-center text-sm text-muted-foreground">
            No account? <Link to="/signup" className="text-foreground underline">Sign up</Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}