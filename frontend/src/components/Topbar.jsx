import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import PersonMark from "./PersonMark";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { api } from "../services/api";
import { label } from "../services/format";

export default function Topbar({ onMenu }) {
  const { user, logout } = useAuth();
  const { preference, cyclePreference } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [term, setTerm] = useState("");
  const [menuOpen, setMenuOpen] = useState(false);
  const [notices, setNotices] = useState([]);
  const [unread, setUnread] = useState(0);
  const [noticesOpen, setNoticesOpen] = useState(false);
  const [portrait, setPortrait] = useState(null);
  const isAdmin = user?.role === "super_admin" || user?.role === "hr_admin";
  const themeLabel = preference === "system" ? "System theme" : preference === "dark" ? "Dark mode" : "Light mode";
  const themeIcon = preference === "dark" ? "bi-moon-stars" : preference === "light" ? "bi-sun" : "bi-circle-half";

  useEffect(() => {
    if (!user) {
      setPortrait(null);
      return;
    }
    if (user.photo_path) {
      setPortrait({ path: user.photo_path, updated: user.photo_updated_at });
    }
    if (!user.employee_id) return undefined;
    let active = true;
    api.get("/employees/me").then((result) => {
      if (!active || !result.data?.photo_path) return;
      setPortrait({ path: result.data.photo_path, updated: result.data.updated_at });
    }).catch(() => {});
    return () => {
      active = false;
    };
  }, [user?.id, user?.employee_id, user?.photo_path, user?.photo_updated_at]);

  function loadNotices() {
    api.get("/notifications").then((result) => {
      setNotices(result.data.items || []);
      setUnread(result.data.unread || 0);
    }).catch(() => {});
  }

  useEffect(() => {
    if (!user?.id) return undefined;
    loadNotices();
    // Lightweight near-real-time refresh. Database remains source of truth; this only notifies.
    const timer = window.setInterval(loadNotices, 45000);
    return () => window.clearInterval(timer);
  }, [user?.id, location.pathname]);

  async function openNotice(notice) {
    if (!notice.read_at) {
      await api.post(`/notifications/${notice.id}/read`, {}).catch(() => {});
    }
    setNoticesOpen(false);
    loadNotices();
  }

  async function signOut() {
    await logout();
    navigate("/login");
  }

  return (
    <header className="topbar">
      <button type="button" className="icon-button d-lg-none" aria-label="Open menu" onClick={onMenu}>
        <i className="bi bi-list" />
      </button>
      {isAdmin ? (
        <form
          className="top-search"
          onSubmit={(event) => {
            event.preventDefault();
            navigate(`/employees?search=${encodeURIComponent(term.trim())}`);
          }}
        >
          <i className="bi bi-search" aria-hidden="true" />
          <input
            value={term}
            onChange={(event) => setTerm(event.target.value)}
            placeholder="Search employees"
            aria-label="Search employees"
          />
        </form>
      ) : (
        <div className="top-title">My workspace</div>
      )}
      <div className="user-menu">
        <button
          type="button"
          className="icon-button"
          aria-label={themeLabel}
          title={`${themeLabel} · click to change`}
          onClick={() => {
            setMenuOpen(false);
            setNoticesOpen(false);
            cyclePreference();
          }}
        >
          <i className={`bi ${themeIcon}`} />
        </button>
        <button
          type="button"
          className="icon-button"
          aria-label="Help"
          title="Help & policies"
          onClick={() => {
            setMenuOpen(false);
            setNoticesOpen(false);
            navigate("/help");
          }}
        >
          <i className="bi bi-question-circle" />
        </button>
        <button
          type="button"
          className="icon-button"
          aria-label="Notifications"
          aria-expanded={noticesOpen}
          onClick={() => {
            setMenuOpen(false);
            setNoticesOpen((open) => !open);
          }}
        >
          <i className="bi bi-bell" />
          {unread > 0 && <span className="badge text-bg-danger ms-1">{unread}</span>}
        </button>
        {noticesOpen && (
          <div className="user-dropdown notice-menu">
            {notices.length === 0 && <p className="px-3 py-2 mb-0">No notifications.</p>}
            {notices.map((notice) => (
              <button key={notice.id} type="button" className="dropdown-item text-wrap" onClick={() => openNotice(notice)}>
                <strong>{notice.title}</strong>
                <small className="d-block text-muted">{notice.body}</small>
              </button>
            ))}
            <button
              type="button"
              className="dropdown-item"
              onClick={() => {
                setNoticesOpen(false);
                navigate("/notifications");
              }}
            >
              Open notification center
            </button>
          </div>
        )}
        <button
          type="button"
          className="user-button"
          onClick={() => {
            setNoticesOpen(false);
            setMenuOpen((open) => !open);
          }}
          aria-expanded={menuOpen}
        >
          <PersonMark name={user?.employee_name || user?.username} photo={portrait?.path} updated={portrait?.updated} size={36} showName={false} />
          <span className="user-copy">
            <strong>{user?.username}</strong>
            <small>{label(user?.role)}</small>
          </span>
          <i className="bi bi-chevron-down" aria-hidden="true" />
        </button>
        {menuOpen && (
          <div className="user-dropdown">
            <button
              type="button"
              onClick={() => {
                setMenuOpen(false);
                navigate("/profile");
              }}
            >
              My profile
            </button>
            <button
              type="button"
              onClick={() => {
                setMenuOpen(false);
                navigate("/help");
              }}
            >
              Help & policies
            </button>
            <button
              type="button"
              onClick={() => {
                cyclePreference();
              }}
            >
              {themeLabel}
            </button>
            <button type="button" onClick={signOut}>
              Sign out
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
