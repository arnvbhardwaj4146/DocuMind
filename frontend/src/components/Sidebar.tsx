export type NavSection = "home" | "documents" | "assistant" | "settings";

interface SidebarProps {
  activeSection: NavSection;
  documentCount: number;
  aiConfigured: boolean | null;
  mobileOpen: boolean;
  onToggleMobile: () => void;
  onNavigate: (section: NavSection) => void;
}

function BrandLogo() {
  return (
    <div className="brand">
      <div className="brand__logo" aria-hidden="true">
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2">
          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
          <polyline points="14 2 14 8 20 8" />
          <line x1="8" y1="13" x2="16" y2="13" />
          <line x1="8" y1="17" x2="13" y2="17" />
        </svg>
      </div>
      <div>
        <p className="brand__name">DocuMind</p>
        <p className="brand__tagline">Intelligent Document Assistant</p>
      </div>
    </div>
  );
}

export function Sidebar({
  activeSection,
  documentCount,
  aiConfigured,
  mobileOpen,
  onToggleMobile,
  onNavigate,
}: SidebarProps) {
  const navItems: Array<{ id: NavSection; label: string; count?: number }> = [
    { id: "home", label: "Home" },
    { id: "documents", label: "My Documents", count: documentCount },
    { id: "assistant", label: "AI Assistant" },
    { id: "settings", label: "Settings" },
  ];

  return (
    <>
      <div className="mobile-topbar">
        <BrandLogo />
        <button
          type="button"
          className="btn btn--secondary"
          aria-expanded={mobileOpen}
          aria-controls="primary-sidebar"
          onClick={onToggleMobile}
        >
          {mobileOpen ? "Close" : "Menu"}
        </button>
      </div>

      <aside
        id="primary-sidebar"
        className={`sidebar ${mobileOpen ? "sidebar--open" : ""}`}
        aria-label="Primary navigation"
      >
        <div>
          <BrandLogo />
          <nav className="sidebar__nav" style={{ marginTop: "1.5rem" }}>
            {navItems.map((item) => {
              const isActive = item.id === activeSection;
              return (
                <button
                  key={item.id}
                  type="button"
                  className={`nav-item ${isActive ? "nav-item--active" : ""}`}
                  aria-current={isActive ? "page" : undefined}
                  onClick={() => onNavigate(item.id)}
                >
                  <span className="nav-item__label">{item.label}</span>
                  {item.count !== undefined ? (
                    <span className="nav-item__count">{item.count}</span>
                  ) : null}
                </button>
              );
            })}
          </nav>
        </div>

        <div className="sidebar__footer">
          <div className="ai-status-pill" role="status">
            <div className="ai-status-pill__row">
              <span
                className={`status-dot ${
                  aiConfigured === true
                    ? "status-dot--ok"
                    : aiConfigured === false
                      ? "status-dot--warn"
                      : "status-dot--muted"
                }`}
              />
              <span>
                {aiConfigured === true
                  ? "AI Provider Ready"
                  : aiConfigured === false
                    ? "AI Not Configured"
                    : "Checking AI Status..."}
              </span>
            </div>
            {aiConfigured === false ? (
              <>
                <span className="doc-card__meta" style={{ marginTop: 0 }}>
                  Uploads &amp; keyword search remain active.
                </span>
                <button
                  type="button"
                  className="ai-status-pill__link"
                  onClick={() => onNavigate("settings")}
                >
                  Configure in Settings
                </button>
              </>
            ) : null}
          </div>
        </div>
      </aside>
    </>
  );
}
