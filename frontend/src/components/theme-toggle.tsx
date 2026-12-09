import { useTheme } from "@/components/theme-provider";

export function ThemeToggle() {
  const { theme, toggleTheme } = useTheme();
  const isDark = theme === "dark";

  return (
    <button
      type="button"
      role="switch"
      aria-checked={isDark}
      aria-label="Dark theme"
      onClick={toggleTheme}
      className="flex h-6 cursor-pointer items-stretch border border-dotted border-rule text-xs leading-none"
    >
      <span className={`flex w-7 items-center justify-center ${isDark ? "opacity-40" : "bg-accent"}`}>☀️</span>
      <span className={`flex w-7 items-center justify-center border-l border-dotted border-rule ${isDark ? "bg-accent" : "opacity-40"}`}>🌙</span>
    </button>
  );
}