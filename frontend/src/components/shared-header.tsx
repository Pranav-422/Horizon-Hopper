"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { clearSession, readSession } from "@/lib/session";

export function SharedHeader({ active }: { active: "explore" | "profile" }) {
  const router = useRouter();
  const session = readSession();
  const [theme, setTheme] = useState<"light" | "dark">("light");
  useEffect(() => {
    const saved = localStorage.getItem("horizon_theme") as "light" | "dark" | null;
    if (saved) { setTheme(saved); document.documentElement.setAttribute("data-theme", saved); }
  }, []);

  const toggleTheme = useCallback(() => {
    setTheme(prev => {
      const next = prev === "light" ? "dark" : "light";
      localStorage.setItem("horizon_theme", next);
      document.documentElement.setAttribute("data-theme", next);
      return next;
    });
  }, []);

  return (
    <header style={H.header}>
      <div style={H.inner} className="topbar">
        <span style={H.logo} onClick={() => router.push("/planner")}>Horizon Hopper</span>
        <nav style={H.nav} className="topnav">
          <a style={active === "explore" ? H.navActive : H.navLink} onClick={() => router.push("/planner")}>Explore</a>
          <a style={H.navLink} onClick={() => window.scrollTo({ top: 9999, behavior: "smooth" })}>Itinerary</a>
          <a style={active === "profile" ? H.navActive : H.navLink} onClick={() => router.push("/profile")}>Profile</a>
        </nav>
        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <button aria-label="Toggle theme" onClick={toggleTheme} style={{ cursor: "pointer", color: "var(--on-surface-variant)" }}>
            <span className="material-symbols-outlined">{theme === "light" ? "dark_mode" : "light_mode"}</span>
          </button>

          <button aria-label="Profile" style={H.avatar} onClick={() => router.push("/profile")}>
            {session?.user.name[0]}
          </button>
          <button aria-label="Sign out" style={{ color: "var(--on-surface-variant)", cursor: "pointer" }} onClick={() => { clearSession(); router.replace("/"); }}>
            <span className="material-symbols-outlined" style={{ fontSize: 20 }}>logout</span>
          </button>
        </div>
      </div>
    </header>
  );
}

const H: Record<string, React.CSSProperties> = {
  header: {
    position: "fixed", top: 0, width: "100%", zIndex: 50, height: 72,
    background: "var(--header-bg)", backdropFilter: "blur(20px)",
    borderBottom: "1px solid rgba(0,0,0,0.05)",
  },
  inner: {
    display: "flex", justifyContent: "space-between", alignItems: "center",
    padding: "0 48px", height: "100%", maxWidth: 1440, margin: "0 auto",
  },
  logo: { fontSize: "1.5rem", fontWeight: 700, color: "var(--primary)", letterSpacing: "-0.03em", cursor: "pointer" },
  nav: { display: "flex", gap: 32 },
  navLink: { color: "var(--on-surface-variant)", fontWeight: 500, cursor: "pointer", transition: "color 0.2s", fontSize: "0.9375rem" },
  navActive: { color: "var(--primary)", fontWeight: 600, cursor: "pointer", fontSize: "0.9375rem", borderBottom: "2px solid var(--primary)", paddingBottom: 4 },
  avatar: { width: 36, height: 36, borderRadius: "50%", objectFit: "cover" as const, cursor: "pointer", border: "2px solid var(--primary-fixed-dim)" },

  /* notification badge */
  badge: {
    position: "absolute" as const, top: -4, right: -6,
    width: 18, height: 18, borderRadius: "50%", background: "#ef4444",
    color: "#fff", fontSize: "0.65rem", fontWeight: 700,
    display: "flex", alignItems: "center", justifyContent: "center",
    border: "2px solid var(--background)",
  },

};
