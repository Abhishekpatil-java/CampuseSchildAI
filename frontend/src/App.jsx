import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Bell,
  Camera,
  ChartNoAxesCombined,
  CircleStop,
  Download,
  Check,
  CheckCircle2,
  ChevronDown,
  CircleDot,
  Clock3,
  FileVideo2,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  Plus,
  Radio,
  Ruler,
  Search,
  ShieldCheck,
  Siren,
  Upload,
  UsersRound,
  Video,
  Wifi,
  X,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { exportIncidentCsv } from "./reports.js";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const severityColors = {
  CRITICAL: "#d95643",
  HIGH: "#dc8c38",
  MEDIUM: "#c7a746",
  LOW: "#5e9d7f",
};
const navItems = [
  {
    id: "overview",
    label: "Overview",
    icon: LayoutDashboard,
    roles: ["ADMIN", "OFFICER", "VIEWER"],
  },
  {
    id: "my-assignments",
    label: "My assignments",
    icon: Activity,
    roles: ["RESPONDER"],
  },
  {
    id: "alerts",
    label: "Alert review",
    icon: Siren,
    roles: ["ADMIN", "OFFICER"],
  },
  {
    id: "video",
    label: "Video analysis",
    icon: Video,
    roles: ["ADMIN", "OFFICER"],
  },
  {
    id: "live-cameras",
    label: "Live cameras",
    icon: Wifi,
    roles: ["ADMIN", "OFFICER"],
  },
  { id: "cameras", label: "Camera registry", icon: Camera, roles: ["ADMIN"] },
  { id: "zones", label: "Restricted zones", icon: Ruler, roles: ["ADMIN"] },
  {
    id: "settings",
    label: "Detection settings",
    icon: Activity,
    roles: ["ADMIN"],
  },
  {
    id: "responders",
    label: "Responders",
    icon: UsersRound,
    roles: ["ADMIN", "OFFICER"],
  },
  {
    id: "reports",
    label: "Reports",
    icon: ChartNoAxesCombined,
    roles: ["ADMIN", "OFFICER", "VIEWER"],
  },
  { id: "people", label: "People", icon: ShieldCheck, roles: ["ADMIN"] },
];

async function request(path, token, options = {}) {
  const headers = {
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...options.headers,
  };
  if (options.body && !(options.body instanceof FormData))
    headers["Content-Type"] = "application/json";
  const response = await fetch(`${API}/api${path}`, { ...options, headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  if (response.status === 204) return null;
  return response.json();
}

function dateLabel(value) {
  return value
    ? new Date(value).toLocaleString([], {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "Just now";
}

function severityClass(value = "LOW") {
  return `severity severity-${value.toLowerCase()}`;
}

function Status({ value }) {
  return (
    <span
      className={`status status-${String(value || "")
        .toLowerCase()
        .replaceAll("_", "-")}`}
    >
      <i />
      {String(value || "UNKNOWN").replaceAll("_", " ")}
    </span>
  );
}

function Evidence({ incident, token }) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    let objectUrl;
    if (!incident?.has_evidence) return undefined;
    fetch(`${API}/api/incidents/${incident.id}/evidence`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((response) => (response.ok ? response.blob() : null))
      .then((blob) => {
        if (blob) {
          objectUrl = URL.createObjectURL(blob);
          setUrl(objectUrl);
        }
      })
      .catch(() => {});
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [incident, token]);
  return url ? (
    <img className="evidence-frame" src={url} alt="AI evidence frame" />
  ) : (
    <div className="evidence-empty">
      <FileVideo2 size={26} />
      <span>
        {incident?.has_evidence
          ? "Loading secured evidence…"
          : "No evidence frame attached"}
      </span>
    </div>
  );
}

function AuthScreen({ onLogin }) {
  const [registering, setRegistering] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    setError("");
    setBusy(true);
    const form = new FormData(event.currentTarget);
    try {
      if (registering) {
        await request("/auth/register", null, {
          method: "POST",
          body: JSON.stringify({
            email: form.get("email"),
            name: form.get("name"),
            password: form.get("password"),
          }),
        });
      }
      const body = new URLSearchParams({
        username: form.get("email"),
        password: form.get("password"),
      });
      const response = await fetch(`${API}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body,
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Unable to sign in");
      onLogin(data.access_token, data.user);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth-shell">
      <section className="auth-brand">
        <div className="brand-mark">
          <ShieldCheck size={23} strokeWidth={2.2} />
        </div>
        <span className="brand-name">
          Campus<span>Shield</span>
          <small>AI</small>
        </span>
        <div className="auth-bottom">
          <span className="eyebrow">CAMPUS SAFETY OPERATIONS</span>
          <h1>
            See clearly.
            <br />
            Respond together.
          </h1>
          <p>
            One calm workspace for reviewing candidate alerts and coordinating
            campus response.
          </p>
          <div className="auth-rule">
            <span />
            <span />
            <span />
          </div>
        </div>
        <div className="auth-foot">
          <span>PRIVATE BY DESIGN</span>
          <span>HUMAN-VERIFIED ALERTS</span>
        </div>
      </section>
      <section className="auth-form-wrap">
        <form className="auth-form" onSubmit={submit}>
          <span className="eyebrow">
            {registering ? "CREATE AN ACCOUNT" : "SECURE STAFF ACCESS"}
          </span>
          <h2>{registering ? "Join your campus" : "Welcome back"}</h2>
          <p className="muted">
            {registering
              ? "New accounts begin with viewer access."
              : "Sign in to your campus operations workspace."}
          </p>
          {registering && (
            <label>
              Full name
              <input
                name="name"
                autoComplete="name"
                minLength="2"
                required
                placeholder="Your name"
              />
            </label>
          )}
          <label>
            Work email
            <input
              name="email"
              type="email"
              autoComplete="username"
              required
              placeholder="name@campus.edu"
            />
          </label>
          <label>
            Password
            <input
              name="password"
              type="password"
              autoComplete={registering ? "new-password" : "current-password"}
              minLength="12"
              required
              placeholder="12 characters minimum"
            />
          </label>
          {error && (
            <div className="inline-error">
              <AlertTriangle size={15} />
              {error}
            </div>
          )}
          <button className="button button-primary auth-submit" disabled={busy}>
            {busy ? "Please wait…" : registering ? "Create account" : "Sign in"}
            <ArrowUpRight size={16} />
          </button>
          <button
            type="button"
            className="text-button auth-switch"
            onClick={() => {
              setError("");
              setRegistering(!registering);
            }}
          >
            {registering
              ? "Already registered? Sign in"
              : "Need a viewer account? Register"}
          </button>
          <div className="auth-note">
            <ShieldCheck size={16} />
            <span>
              Access is role-based. Staff accounts are provisioned by a campus
              administrator.
            </span>
          </div>
        </form>
      </section>
    </main>
  );
}

function StatCard({ label, value, note, icon: Icon, tone }) {
  return (
    <article className={`stat-card stat-${tone}`}>
      <div className="stat-top">
        <span>{label}</span>
        <Icon size={17} />
      </div>
      <strong>{value ?? "—"}</strong>
      <small>{note}</small>
    </article>
  );
}

function Empty({ title, body }) {
  return (
    <div className="empty-state">
      <CircleDot size={23} />
      <strong>{title}</strong>
      <span>{body}</span>
    </div>
  );
}

export default function App() {
  const [token, setToken] = useState(
    () => sessionStorage.getItem("campusshield-token") || "",
  );
  const [user, setUser] = useState(() => {
    try {
      return JSON.parse(sessionStorage.getItem("campusshield-user") || "null");
    } catch {
      return null;
    }
  });
  const [page, setPage] = useState(() => {
    try {
      return JSON.parse(sessionStorage.getItem("campusshield-user") || "null")
        ?.role === "RESPONDER"
        ? "my-assignments"
        : "overview";
    } catch {
      return "overview";
    }
  });
  const [menuOpen, setMenuOpen] = useState(false);
  const [dashboard, setDashboard] = useState(null);
  const [incidents, setIncidents] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [responders, setResponders] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [people, setPeople] = useState([]);
  const [notifications, setNotifications] = useState([]);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [notice, setNotice] = useState("");
  const [job, setJob] = useState(null);
  const [busy, setBusy] = useState(false);

  function signIn(nextToken, nextUser) {
    sessionStorage.setItem("campusshield-token", nextToken);
    sessionStorage.setItem("campusshield-user", JSON.stringify(nextUser));
    setToken(nextToken);
    setUser(nextUser);
    setPage(nextUser.role === "RESPONDER" ? "my-assignments" : "overview");
  }
  function signOut() {
    if (token)
      request("/auth/logout", token, { method: "POST" }).catch(() => {});
    sessionStorage.removeItem("campusshield-token");
    sessionStorage.removeItem("campusshield-user");
    setToken("");
    setUser(null);
  }
  async function refresh() {
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      let nextDashboard = null;
      let nextIncidents = [];
      let nextNotifications = [];
      let nextCameras = [];
      let nextResponders = [];
      let nextPeople = [];
      let nextAssignments = [];
      if (user?.role === "RESPONDER") {
        [nextAssignments, nextNotifications] = await Promise.all([
          request("/responders/assignments", token),
          request("/notifications", token),
        ]);
        nextIncidents = nextAssignments.map(
          (assignment) => assignment.incident,
        );
      } else {
        const requests = [
          request("/analytics/dashboard", token),
          request("/incidents", token),
          request("/notifications", token),
        ];
        if (["ADMIN", "OFFICER"].includes(user?.role))
          requests.push(request("/cameras", token).catch(() => []));
        if (["ADMIN", "OFFICER"].includes(user?.role))
          requests.push(request("/responders", token).catch(() => []));
        if (user?.role === "ADMIN")
          requests.push(request("/users", token).catch(() => []));
        const results = await Promise.all(requests);
        [nextDashboard, nextIncidents, nextNotifications] = results;
        let nextIndex = 3;
        if (["ADMIN", "OFFICER"].includes(user?.role))
          nextCameras = results[nextIndex++];
        if (["ADMIN", "OFFICER"].includes(user?.role))
          nextResponders = results[nextIndex++];
        if (user?.role === "ADMIN") nextPeople = results[nextIndex];
      }
      setDashboard(nextDashboard);
      setIncidents(nextIncidents);
      setNotifications(nextNotifications);
      setCameras(nextCameras);
      setResponders(nextResponders);
      setPeople(nextPeople);
      setAssignments(nextAssignments);
    } catch (issue) {
      if (issue.message.includes("session") || issue.message.includes("401"))
        signOut();
      else setError(issue.message);
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    refresh();
  }, [token, user?.role]);
  useEffect(() => {
    if (!token) return undefined;
    let socket;
    let timer;
    try {
      socket = new WebSocket(
        `${API.replace("http", "ws")}/api/ws/notifications?token=${encodeURIComponent(token)}`,
      );
      socket.onmessage = () => refresh();
      timer = window.setInterval(() => {
        if (socket.readyState === WebSocket.OPEN) socket.send("ping");
        else refresh();
      }, 20000);
    } catch {
      /* polling still refreshes data */
    }
    return () => {
      window.clearInterval(timer);
      socket?.close();
    };
  }, [token]);
  useEffect(() => {
    if (!job || !token || !["QUEUED", "PROCESSING"].includes(job.status))
      return undefined;
    const timer = window.setInterval(async () => {
      try {
        const next = await request(`/videos/${job.id}/status`, token);
        setJob(next);
        if (["COMPLETED", "FAILED"].includes(next.status)) {
          window.clearInterval(timer);
          await refresh();
        }
      } catch {
        window.clearInterval(timer);
      }
    }, 1800);
    return () => window.clearInterval(timer);
  }, [job?.id, job?.status, token]);
  useEffect(() => {
    if (!notice) return undefined;
    const timer = window.setTimeout(() => setNotice(""), 3500);
    return () => window.clearTimeout(timer);
  }, [notice]);

  async function perform(path, options = {}, success = "Updated") {
    setBusy(true);
    setError("");
    try {
      await request(path, token, options);
      setNotice(success);
      await refresh();
      if (selected) setSelected(null);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }
  async function review(item, action) {
    if (action === "reject") {
      const reason = window.prompt(
        "Reason for rejecting this candidate alert:",
      );
      if (!reason?.trim()) return;
      await perform(
        `/incidents/${item.id}/reject`,
        { method: "PATCH", body: JSON.stringify({ reason }) },
        "Alert rejected",
      );
      return;
    }
    await perform(
      `/incidents/${item.id}/verify`,
      {
        method: "PATCH",
        body: JSON.stringify({
          note: "Reviewed by authorized security staff.",
        }),
      },
      "Alert verified",
    );
  }
  async function uploadVideo(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const file = form.get("file");
    if (!file?.size) return;
    setBusy(true);
    setError("");
    try {
      const body = new FormData();
      body.append("file", file);
      const cameraId = form.get("camera_id");
      const uploaded = await request(
        `/videos/upload${cameraId ? `?camera_id=${cameraId}` : ""}`,
        token,
        { method: "POST", body },
      );
      const queued = await request(`/videos/${uploaded.id}/analyze`, token, {
        method: "POST",
      });
      setJob(queued);
      setNotice("Video queued for analysis");
      formElement.reset();
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }
  async function createCamera(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = Object.fromEntries(new FormData(formElement));
    await perform(
      "/cameras",
      { method: "POST", body: JSON.stringify(form) },
      "Camera added",
    );
    formElement.reset();
  }
  async function createPerson(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = Object.fromEntries(new FormData(formElement));
    await perform(
      "/users",
      { method: "POST", body: JSON.stringify(form) },
      "Account created",
    );
    formElement.reset();
  }
  async function assign(item, event) {
    const responderId = Number(
      event.currentTarget.closest(".assign-controls")?.querySelector("select")
        ?.value,
    );
    if (!responderId) {
      setError("Choose an active responder first.");
      return;
    }
    await perform(
      `/incidents/${item.id}/assign`,
      { method: "POST", body: JSON.stringify({ responder_id: responderId }) },
      "Responder assigned",
    );
  }
  async function markRead(notification) {
    if (!notification.read)
      await perform(
        `/notifications/${notification.id}/read`,
        { method: "PATCH" },
        "Notification marked read",
      );
  }

  if (!token || !user) return <AuthScreen onLogin={signIn} />;
  const nav = navItems.filter((item) => item.roles.includes(user.role));
  const pending = incidents.filter((item) => item.status === "PENDING_REVIEW");
  const unread = notifications.filter((item) => !item.read).length;
  const filtered = incidents.filter((item) =>
    `${item.category} ${item.location} ${item.status} ${item.severity}`
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  const title =
    nav.find((item) => item.id === page)?.label ||
    (page === "notifications" ? "Notifications" : "Overview");
  const cardDate = new Intl.DateTimeFormat([], {
    weekday: "long",
    month: "long",
    day: "numeric",
  }).format(new Date());

  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
        <div className="brand-lockup">
          <div className="brand-mark">
            <ShieldCheck size={21} />
          </div>
          <span className="brand-name">
            Campus<span>Shield</span>
            <small>AI</small>
          </span>
        </div>
        <div className="workspace-chip">
          <span className="workspace-dot" />
          <span>SAFETY OPERATIONS</span>
          <ChevronDown size={13} />
        </div>
        <div className="side-label">WORKSPACE</div>
        <nav className="side-nav">
          {nav.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={`nav-link ${page === id ? "nav-active" : ""}`}
              onClick={() => {
                setPage(id);
                setMenuOpen(false);
              }}
            >
              <Icon size={17} strokeWidth={1.8} />
              <span>{label}</span>
              {id === "alerts" && pending.length > 0 && <b>{pending.length}</b>}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="system-status">
            <span className="live-dot" />
            <span>LOCAL SYSTEM</span>
            <span className="system-ok">READY</span>
          </div>
          <div className="profile-row">
            <div className="avatar">
              {user.name
                ?.split(" ")
                .map((part) => part[0])
                .join("")
                .slice(0, 2)
                .toUpperCase()}
            </div>
            <div className="profile-copy">
              <strong>{user.name}</strong>
              <span>{user.role}</span>
            </div>
            <button
              className="icon-button side-logout"
              title="Sign out"
              aria-label="Sign out"
              onClick={signOut}
            >
              <LogOut size={16} />
            </button>
          </div>
        </div>
      </aside>
      <main className="main-shell">
        <header className="topbar">
          <button
            className="icon-button mobile-menu"
            onClick={() => setMenuOpen(!menuOpen)}
            aria-label="Toggle navigation"
          >
            <Menu size={19} />
          </button>
          <div className="breadcrumbs">
            <span>CampusShield</span>
            <span className="crumb-slash">/</span>
            <strong>{title}</strong>
          </div>
          <div className="topbar-right">
            <span className="today-label">{cardDate}</span>
            <button
              className="icon-button notification-button"
              onClick={() => setPage("notifications")}
              aria-label="Open notifications"
            >
              <Bell size={18} />
              {unread > 0 && <i>{unread}</i>}
            </button>
            <span className="topbar-divider" />
            <span className="topbar-role">{user.role.replace("_", " ")}</span>
          </div>
        </header>
        <div className="page-content">
          {error && (
            <div className="error-banner">
              <AlertTriangle size={16} />
              <span>{error}</span>
              <button
                className="icon-button"
                onClick={() => setError("")}
                aria-label="Dismiss"
              >
                <X size={15} />
              </button>
            </div>
          )}
          {notice && (
            <div className="toast-message">
              <CheckCircle2 size={16} />
              {notice}
            </div>
          )}
          {page === "overview" && (
            <Overview
              dashboard={dashboard}
              incidents={incidents}
              loading={loading}
              role={user.role}
              openIncident={setSelected}
            />
          )}
          {page === "my-assignments" && (
            <MyAssignments
              assignments={assignments}
              busy={busy}
              onUpdate={(assignment, status, note) =>
                perform(
                  `/assignments/${assignment.id}/status`,
                  { method: "PATCH", body: JSON.stringify({ status, note }) },
                  "Assignment updated",
                )
              }
              onNote={(incidentId, note) =>
                perform(
                  `/incidents/${incidentId}/notes`,
                  { method: "POST", body: JSON.stringify({ note }) },
                  "Response note added",
                )
              }
            />
          )}
          {page === "alerts" && (
            <section className="page-section">
              <PageHeading
                eyebrow="HUMAN REVIEW REQUIRED"
                title="Alert review"
                description="AI events remain candidates until an authorized officer reviews them."
              />
              <IncidentTable
                incidents={filtered}
                onOpen={setSelected}
                onReview={review}
                busy={busy}
                query={query}
                setQuery={setQuery}
              />
            </section>
          )}
          {page === "video" && (
            <section className="page-section">
              <PageHeading
                eyebrow="COMPUTER VISION"
                title="Video analysis"
                description="Analyze authorized video with object detectors and campus rules; results are candidate alerts, not confirmed incidents."
              />
              <div className="content-grid video-grid">
                <form className="panel upload-panel" onSubmit={uploadVideo}>
                  <div className="panel-head">
                    <div>
                      <span className="eyebrow">NEW ANALYSIS</span>
                      <h3>Review a recording</h3>
                    </div>
                    <div className="panel-icon">
                      <FileVideo2 size={18} />
                    </div>
                  </div>
                  <label className="drop-zone">
                    <input
                      name="file"
                      type="file"
                      accept="video/mp4,video/x-msvideo,.mp4,.avi"
                      required
                    />
                    <Upload size={23} />
                    <strong>Choose a video file</strong>
                    <span>MP4 or AVI · up to configured upload limit</span>
                  </label>
                  <label>
                    Camera location
                    <select name="camera_id">
                      <option value="">
                        Uploaded video, location unspecified
                      </option>
                      {cameras.map((camera) => (
                        <option value={camera.id} key={camera.id}>
                          {camera.name} · {camera.location}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button className="button button-primary" disabled={busy}>
                    <Activity size={16} />
                    {busy ? "Uploading…" : "Upload and analyze"}
                  </button>
                  <p className="fine-print">
                    YOLO detects people, knives and bats. Optional fire/smoke and
                    firearm/weapon-object models are experimental and may be
                    wrong. No model identifies intent; officer review is
                    required. Fighting detection is not configured.
                  </p>
                </form>
                <div className="panel analysis-panel">
                  <div className="panel-head">
                    <div>
                      <span className="eyebrow">JOB STATUS</span>
                      <h3>{job ? job.filename : "Analysis queue"}</h3>
                    </div>
                    <Radio size={18} className="subtle-icon" />
                  </div>
                  {job ? (
                    <>
                      <div className="job-state">
                        <Status value={job.status} />
                        <span>{job.frames_processed || 0} sampled frames</span>
                      </div>
                      <div className="progress-track">
                        <i style={{ width: `${job.progress || 0}%` }} />
                      </div>
                      <div className="job-meta">
                        <span>Progress</span>
                        <strong>{job.progress || 0}%</strong>
                      </div>
                      {job.error && (
                        <div className="inline-error">
                          <AlertTriangle size={14} />
                          {job.error}
                        </div>
                      )}
                      {job.status === "COMPLETED" && (
                        <button
                          className="button button-quiet"
                          onClick={() => setPage("alerts")}
                        >
                          Review generated candidates <ArrowUpRight size={15} />
                        </button>
                      )}
                    </>
                  ) : (
                    <Empty
                      title="No recent analysis"
                      body="Jobs appear here as soon as an authorized officer uploads footage."
                    />
                  )}
                  <div className="model-note">
                    <ShieldCheck size={16} />
                    <span>
                      Analysis creates candidate alerts only. A security officer
                      must verify every event.
                    </span>
                  </div>
                </div>
              </div>
            </section>
          )}
          {page === "live-cameras" && (
            <LiveCamerasPage cameras={cameras} token={token} />
          )}
          {page === "cameras" && (
            <section className="page-section">
              <PageHeading
                eyebrow="SOURCE REGISTRY"
                title="Camera registry"
                description="Register recorded uploads or live RTSP/RTSPS network cameras."
              />
              <div className="content-grid">
                <form className="panel form-panel" onSubmit={createCamera}>
                  <div className="panel-head">
                    <div>
                      <span className="eyebrow">ADMINISTRATION</span>
                      <h3>Add a source</h3>
                    </div>
                    <Plus size={18} />
                  </div>
                  <label>
                    Camera name
                    <input
                      name="name"
                      required
                      minLength="2"
                      placeholder="North entrance"
                    />
                  </label>
                  <label>
                    Campus location
                    <input
                      name="location"
                      required
                      minLength="2"
                      placeholder="North Hall · Level 1"
                    />
                  </label>
                  <label>
                    Source type
                    <select name="source_type">
                      <option value="UPLOAD">Recorded upload</option>
                      <option value="RTSP">Live RTSP/RTSPS stream</option>
                    </select>
                  </label>
                  <label>
                    RTSP URL
                    <input name="source_uri" type="url" placeholder="rtsp://192.168.1.50:554/stream" />
                  </label>
                  <p className="fine-print">Required only for RTSP. For this local-only app, the URL is stored as supplied but is not returned in camera lists. Use only a trusted local network; the camera must be reachable from this server.</p>
                  <button className="button button-primary" disabled={busy}>
                    <Plus size={16} />
                    Add camera
                  </button>
                </form>
                <div className="panel table-panel">
                  <div className="panel-head">
                    <div>
                      <span className="eyebrow">REGISTERED SOURCES</span>
                      <h3>{cameras.length} cameras</h3>
                    </div>
                    <Camera size={18} />
                  </div>
                  {cameras.length ? (
                    <div className="camera-list">
                      {cameras.map((camera) => (
                        <div className="camera-row" key={camera.id}>
                          <div className="camera-glyph">
                            <Camera size={17} />
                          </div>
                          <div className="camera-copy">
                            <strong>{camera.name}</strong>
                            <span>
                              <MapPin size={12} />
                              {camera.location}
                            </span>
                          </div>
                          <span className="camera-type">
                            {camera.source_type}
                          </span>
                          <Status value={camera.status} />
                        </div>
                      ))}
                    </div>
                  ) : (
                    <Empty
                      title="No cameras registered"
                      body="Add an authorized campus source to begin."
                    />
                  )}
                </div>
              </div>
            </section>
          )}
          {page === "zones" && (
            <RestrictedZones
              cameras={cameras}
              token={token}
              busy={busy}
              onCreate={async (cameraId, zone) =>
                perform(
                  `/cameras/${cameraId}/zones`,
                  { method: "POST", body: JSON.stringify(zone) },
                  "Restricted zone added",
                )
              }
            />
          )}
          {page === "settings" && <DetectionSettingsPage token={token} />}
          {page === "responders" && (
            <section className="page-section">
              <PageHeading
                eyebrow="RESPONSE COORDINATION"
                title="Responder roster"
                description="Assign verified incidents to active responders. Availability reflects open assignments."
              />
              <div className="panel table-panel">
                <div className="panel-head">
                  <div>
                    <span className="eyebrow">ACTIVE STAFF</span>
                    <h3>{responders.length} responders</h3>
                  </div>
                  <UsersRound size={18} />
                </div>
                {responders.length ? (
                  <div className="camera-list">
                    {responders.map((person) => (
                      <div className="camera-row" key={person.id}>
                        <div className="avatar avatar-green">
                          {person.name
                            .split(" ")
                            .map((part) => part[0])
                            .join("")
                            .slice(0, 2)}
                        </div>
                        <div className="camera-copy">
                          <strong>{person.name}</strong>
                          <span>{person.email}</span>
                        </div>
                        <span className="assign-count">
                          {person.active_assignments} open assignments
                        </span>
                        <Status value={person.availability} />
                      </div>
                    ))}
                  </div>
                ) : (
                  <Empty
                    title="No responder accounts"
                    body="An administrator can provision responder accounts in People."
                  />
                )}
              </div>
              <div className="panel assignment-panel">
                <div className="panel-head">
                  <div>
                    <span className="eyebrow">VERIFIED INCIDENTS</span>
                    <h3>Ready for assignment</h3>
                  </div>
                  <Clock3 size={18} />
                </div>
                {incidents.filter((item) => item.status === "VERIFIED")
                  .length ? (
                  incidents
                    .filter((item) => item.status === "VERIFIED")
                    .map((item) => (
                      <div className="assign-row" key={item.id}>
                        <div>
                          <strong>
                            #{item.id} · {item.category.replaceAll("_", " ")}
                          </strong>
                          <span>{item.location}</span>
                        </div>
                        <div className="assign-controls">
                          <select aria-label="Select responder" defaultValue="">
                            <option value="" disabled>
                              Choose responder
                            </option>
                            {responders.map((person) => (
                              <option key={person.id} value={person.id}>
                                {person.name}
                              </option>
                            ))}
                          </select>
                          <button
                            className="button button-small"
                            disabled={busy}
                            onClick={(event) => assign(item, event)}
                          >
                            Assign
                          </button>
                        </div>
                      </div>
                    ))
                ) : (
                  <Empty
                    title="No verified incidents awaiting assignment"
                    body="Verify a candidate alert before sending a response assignment."
                  />
                )}
              </div>
            </section>
          )}
          {page === "reports" && (
            <section className="page-section">
              <PageHeading
                eyebrow="CAMPUS TRENDS"
                title="Reports"
                description="Operational summaries derived from incident records. Response-time averages require completed timestamps."
                action={
                  <button
                    className="button button-quiet"
                    onClick={() => exportIncidentCsv(incidents)}
                  >
                    <Download size={15} />
                    Export CSV
                  </button>
                }
              />
              <Reports dashboard={dashboard} incidents={incidents} />
            </section>
          )}
          {page === "people" && (
            <section className="page-section">
              <PageHeading
                eyebrow="ACCESS CONTROL"
                title="People"
                description="Create staff accounts and review role assignments. Public registrations are viewer-only."
              />
              <div className="content-grid">
                <form className="panel form-panel" onSubmit={createPerson}>
                  <div className="panel-head">
                    <div>
                      <span className="eyebrow">PROVISION STAFF</span>
                      <h3>New account</h3>
                    </div>
                    <UsersRound size={18} />
                  </div>
                  <label>
                    Full name
                    <input name="name" required minLength="2" />
                  </label>
                  <label>
                    Work email
                    <input name="email" type="email" required />
                  </label>
                  <label>
                    Temporary password
                    <input
                      name="password"
                      type="password"
                      minLength="12"
                      required
                    />
                  </label>
                  <label>
                    Role
                    <select name="role">
                      <option value="OFFICER">Security officer</option>
                      <option value="RESPONDER">Responder</option>
                      <option value="VIEWER">Viewer</option>
                      <option value="ADMIN">Administrator</option>
                    </select>
                  </label>
                  <button className="button button-primary" disabled={busy}>
                    <Plus size={16} />
                    Create account
                  </button>
                </form>
                <div className="panel table-panel">
                  <div className="panel-head">
                    <div>
                      <span className="eyebrow">DIRECTORY</span>
                      <h3>{people.length} accounts</h3>
                    </div>
                    <ShieldCheck size={18} />
                  </div>
                  {people.length ? (
                    <div className="camera-list">
                      {people.map((person) => (
                        <div className="camera-row" key={person.id}>
                          <div className="avatar">
                            {person.name
                              .split(" ")
                              .map((part) => part[0])
                              .join("")
                              .slice(0, 2)}
                          </div>
                          <div className="camera-copy">
                            <strong>{person.name}</strong>
                            <span>{person.email}</span>
                          </div>
                          <span
                            className={`role-tag role-${person.role.toLowerCase()}`}
                          >
                            {person.role}
                          </span>
                          <Status
                            value={person.active ? "ACTIVE" : "OFFLINE"}
                          />
                        </div>
                      ))}
                    </div>
                  ) : (
                    <Empty
                      title="No accounts loaded"
                      body="Administrator access is required."
                    />
                  )}
                </div>
              </div>
            </section>
          )}
          {page === "notifications" && (
            <section className="page-section">
              <PageHeading
                eyebrow="PERSONAL INBOX"
                title="Notifications"
                description="Updates are scoped to your account."
              />
              <div className="panel notification-list">
                {notifications.length ? (
                  notifications.map((item) => (
                    <button
                      className={`notification-row ${item.read ? "" : "notification-unread"}`}
                      key={item.id}
                      onClick={() => markRead(item)}
                    >
                      <span className="notification-bullet">
                        <Bell size={16} />
                      </span>
                      <span className="notification-copy">
                        <strong>{item.title}</strong>
                        <span>{item.message}</span>
                        <small>{dateLabel(item.created_at)}</small>
                      </span>
                      {!item.read && <i className="unread-dot" />}
                    </button>
                  ))
                ) : (
                  <Empty
                    title="You are all caught up"
                    body="New assignments and review updates will appear here."
                  />
                )}
              </div>
            </section>
          )}
          <footer className="page-footer">
            <span>
              <ShieldCheck size={14} />
              Candidate alerts require human verification
            </span>
            <span>
              CampusShield AI <b>·</b> Local operations
            </span>
          </footer>
        </div>
      </main>
      {selected && (
        <IncidentDrawer
          incident={selected}
          token={token}
          responders={responders}
          busy={busy}
          onClose={() => setSelected(null)}
          onReview={review}
          onChangeSeverity={(severity) =>
            perform(
              `/incidents/${selected.id}/severity`,
              {
                method: "PATCH",
                body: JSON.stringify({
                  severity,
                  reason: "Severity adjusted by authorized reviewer.",
                }),
              },
              "Severity updated",
            )
          }
          onNote={(note) =>
            perform(
              `/incidents/${selected.id}/notes`,
              { method: "POST", body: JSON.stringify({ note }) },
              "Note added",
            )
          }
        />
      )}
    </div>
  );
}

function PageHeading({ eyebrow, title, description, action }) {
  return (
    <div className="page-heading">
      <div>
        <span className="eyebrow">{eyebrow}</span>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {action || (
        <span className="heading-mark">
          <Activity size={18} /> LIVE OPERATIONS
        </span>
      )}
    </div>
  );
}

function Overview({ dashboard, incidents, loading, role, openIncident }) {
  const recent = incidents.slice(0, 5);
  const canReview = ["ADMIN", "OFFICER"].includes(role);
  return (
    <section className="page-section">
      <PageHeading
        eyebrow="CAMPUS SAFETY · TODAY"
        title="Operations overview"
        description="A considered view of active alerts, response activity and campus sources."
      />
      <div className="metric-grid">
        <StatCard
          label="Open alerts"
          value={dashboard?.pending_alerts ?? "—"}
          note="Awaiting officer review"
          icon={Siren}
          tone="coral"
        />
        <StatCard
          label="Critical now"
          value={dashboard?.critical_incidents ?? "—"}
          note="Not rejected or closed"
          icon={AlertTriangle}
          tone="amber"
        />
        <StatCard
          label="Verified"
          value={dashboard?.verified_incidents ?? "—"}
          note="Accepted by security"
          icon={CheckCircle2}
          tone="green"
        />
        <StatCard
          label="Active cameras"
          value={
            dashboard
              ? `${dashboard.active_cameras} / ${dashboard.total_cameras}`
              : "—"
          }
          note="Registered sources"
          icon={Camera}
          tone="dark"
        />
      </div>
      <div className="dashboard-grid">
        <article className="panel trend-panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">LAST 7 DAYS</span>
              <h3>Incident activity</h3>
            </div>
            <span className="chart-caption">
              <span className="chart-dot" />
              Candidates
            </span>
          </div>
          <div className="chart-wrap">
            {dashboard?.daily?.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart
                  data={dashboard.daily}
                  margin={{ top: 8, right: 4, bottom: 0, left: -18 }}
                >
                  <defs>
                    <linearGradient
                      id="activityFill"
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop
                        offset="0%"
                        stopColor="#6b9b7d"
                        stopOpacity={0.28}
                      />
                      <stop
                        offset="100%"
                        stopColor="#6b9b7d"
                        stopOpacity={0.015}
                      />
                    </linearGradient>
                  </defs>
                  <CartesianGrid
                    vertical={false}
                    stroke="#e9ece5"
                    strokeDasharray="3 5"
                  />
                  <XAxis
                    dataKey="date"
                    tickFormatter={(value) =>
                      new Date(value).toLocaleDateString([], {
                        weekday: "short",
                      })
                    }
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: "#929a91", fontSize: 11 }}
                  />
                  <YAxis
                    allowDecimals={false}
                    tickLine={false}
                    axisLine={false}
                    tick={{ fill: "#929a91", fontSize: 11 }}
                  />
                  <Tooltip
                    contentStyle={{
                      border: "1px solid #e8ebe4",
                      borderRadius: 7,
                      boxShadow: "0 8px 24px #172b2412",
                    }}
                  />
                  <Area
                    type="monotone"
                    dataKey="value"
                    name="Candidate alerts"
                    stroke="#507e65"
                    strokeWidth={2.2}
                    fill="url(#activityFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <Empty
                title={
                  loading ? "Loading activity…" : "No activity in this period"
                }
                body="New candidate alerts will build the campus trend."
              />
            )}
          </div>
          <div className="chart-foot">
            <span>Events grouped by day</span>
            <span>Rolling 7 days</span>
          </div>
        </article>
        <article className="panel distribution-panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">INCIDENT MIX</span>
              <h3>By category</h3>
            </div>
            <ChartNoAxesCombined size={17} />
          </div>
          {dashboard?.categories?.length ? (
            <>
              <div className="donut-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={dashboard.categories}
                      dataKey="value"
                      nameKey="name"
                      innerRadius="66%"
                      outerRadius="91%"
                      paddingAngle={3}
                      stroke="none"
                    >
                      {dashboard.categories.map((entry, index) => (
                        <Cell
                          key={entry.name}
                          fill={
                            [
                              "#47795f",
                              "#dc8c38",
                              "#d95643",
                              "#6f8d9b",
                              "#c4ae68",
                              "#8d7f9b",
                            ][index % 6]
                          }
                        />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
                <div className="donut-center">
                  <strong>{dashboard?.total_incidents || 0}</strong>
                  <span>all records</span>
                </div>
              </div>
              <div className="legend-list">
                {dashboard.categories.slice(0, 4).map((entry, index) => (
                  <div key={entry.name}>
                    <span>
                      <i
                        style={{
                          background: [
                            "#47795f",
                            "#dc8c38",
                            "#d95643",
                            "#6f8d9b",
                          ][index % 4],
                        }}
                      />
                      {entry.name.replaceAll("_", " ")}
                    </span>
                    <strong>{entry.value}</strong>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <Empty
              title="No categorized incidents"
              body="Categories appear when an alert is recorded."
            />
          )}
        </article>
      </div>
      <article className="panel recent-panel">
        <div className="panel-head">
          <div>
            <span className="eyebrow">LATEST RECORDS</span>
            <h3>Recent alerts</h3>
          </div>
          <span className="table-count">{incidents.length} total</span>
        </div>
        {recent.length ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>INCIDENT</th>
                  <th>LOCATION</th>
                  <th>SEVERITY</th>
                  <th>STATUS</th>
                  <th>DETECTED</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {recent.map((item) => (
                  <tr key={item.id} onClick={() => openIncident(item)}>
                    <td>
                      <strong className="incident-name">
                        {item.category.replaceAll("_", " ")}
                      </strong>
                      <small>CS-{String(item.id).padStart(4, "0")}</small>
                    </td>
                    <td>
                      <span className="location-cell">
                        <MapPin size={13} />
                        {item.location}
                      </span>
                    </td>
                    <td>
                      <span className={severityClass(item.severity)}>
                        <i />
                        {item.severity}
                      </span>
                    </td>
                    <td>
                      <Status value={item.status} />
                    </td>
                    <td>{dateLabel(item.created_at)}</td>
                    <td>
                      <ArrowUpRight size={15} className="row-arrow" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <Empty
            title="No incident records yet"
            body="Reviewed candidates and camera detections will show here."
          />
        )}
        {canReview &&
          incidents.some((item) => item.status === "PENDING_REVIEW") && (
            <div className="review-callout">
              <span>
                <Siren size={15} />
                {
                  incidents.filter((item) => item.status === "PENDING_REVIEW")
                    .length
                }{" "}
                alerts require human review
              </span>
              <span>
                Open Alert review in the sidebar <ArrowUpRight size={14} />
              </span>
            </div>
          )}
      </article>
    </section>
  );
}

function IncidentTable({ incidents, onOpen, onReview, busy, query, setQuery }) {
  return (
    <div className="panel table-panel">
      <div className="table-toolbar">
        <div className="search-box">
          <Search size={16} />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search incident, location or status"
          />
        </div>
        <span className="table-count">{incidents.length} records</span>
      </div>
      {incidents.length ? (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>INCIDENT</th>
                <th>LOCATION</th>
                <th>SEVERITY</th>
                <th>CONFIDENCE</th>
                <th>STATUS</th>
                <th>DETECTED</th>
                <th>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {incidents.map((item) => (
                <tr key={item.id}>
                  <td onClick={() => onOpen(item)}>
                    <strong className="incident-name">
                      {item.category.replaceAll("_", " ")}
                    </strong>
                    <small>CS-{String(item.id).padStart(4, "0")}</small>
                  </td>
                  <td>{item.location}</td>
                  <td>
                    <span className={severityClass(item.severity)}>
                      <i />
                      {item.severity}
                    </span>
                  </td>
                  <td className="confidence">
                    {Math.round(item.confidence * 100)}%
                  </td>
                  <td>
                    <Status value={item.status} />
                  </td>
                  <td>{dateLabel(item.created_at)}</td>
                  <td>
                    {item.status === "PENDING_REVIEW" ? (
                      <div className="row-actions">
                        <button
                          title="Verify alert"
                          aria-label="Verify alert"
                          className="action-check"
                          disabled={busy}
                          onClick={() => onReview(item, "verify")}
                        >
                          <Check size={15} />
                        </button>
                        <button
                          title="Reject alert"
                          aria-label="Reject alert"
                          className="action-reject"
                          disabled={busy}
                          onClick={() => onReview(item, "reject")}
                        >
                          <X size={15} />
                        </button>
                      </div>
                    ) : (
                      <button
                        className="text-button"
                        onClick={() => onOpen(item)}
                      >
                        Details
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <Empty
          title="No matching alerts"
          body="Try another search or wait for a new candidate event."
        />
      )}
    </div>
  );
}

function LiveCamerasPage({ cameras, token }) {
  const rtspCameras = cameras.filter((camera) => camera.source_type === "RTSP");
  const [cameraId, setCameraId] = useState("");
  const [liveStatus, setLiveStatus] = useState(null);
  const [frameUrl, setFrameUrl] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!cameraId && rtspCameras.length) setCameraId(String(rtspCameras[0].id));
  }, [cameraId, rtspCameras]);

  useEffect(() => {
    if (!cameraId) {
      setLiveStatus(null);
      setFrameUrl("");
      return undefined;
    }
    let cancelled = false;
    let timer;
    let currentUrl = "";
    const poll = async () => {
      try {
        const nextStatus = await request(`/cameras/${cameraId}/live/status`, token);
        if (cancelled) return;
        setLiveStatus(nextStatus);
        if (nextStatus.status === "CONNECTED") {
          const response = await fetch(`${API}/api/cameras/${cameraId}/live/frame`, {
            headers: { Authorization: `Bearer ${token}` },
          });
          if (response.ok) {
            const nextUrl = URL.createObjectURL(await response.blob());
            if (cancelled) URL.revokeObjectURL(nextUrl);
            else {
              if (currentUrl) URL.revokeObjectURL(currentUrl);
              currentUrl = nextUrl;
              setFrameUrl(nextUrl);
            }
          }
        } else if (currentUrl) {
          URL.revokeObjectURL(currentUrl);
          currentUrl = "";
          setFrameUrl("");
        }
      } catch (issue) {
        if (!cancelled) setError(issue.message);
      }
      if (!cancelled) timer = window.setTimeout(poll, 1200);
    };
    poll();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      if (currentUrl) URL.revokeObjectURL(currentUrl);
    };
  }, [cameraId, token]);

  async function setStream(action) {
    if (!cameraId) return;
    setBusy(true);
    setError("");
    try {
      const next = await request(`/cameras/${cameraId}/live/${action}`, token, {
        method: "POST",
      });
      setLiveStatus(next);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }

  const connected = liveStatus?.status === "CONNECTED";
  const starting = ["CONNECTING", "STOPPING"].includes(liveStatus?.status);
  return (
    <section className="page-section">
      <PageHeading
        eyebrow="LIVE OPERATIONS"
        title="Live cameras"
        description="Connect an RTSP/RTSPS network camera or phone IP-camera stream for live preview and candidate detection."
      />
      {error && (
        <div className="error-banner">
          <AlertTriangle size={16} />
          <span>{error}</span>
          <button
            className="icon-button"
            onClick={() => setError("")}
            aria-label="Dismiss"
          >
            <X size={15} />
          </button>
        </div>
      )}
      {rtspCameras.length ? (
        <div className="panel live-panel">
          <div className="live-toolbar">
            <label>
              Camera source
              <select
                value={cameraId}
                onChange={(event) => {
                  setCameraId(event.target.value);
                  setLiveStatus(null);
                  setError("");
                }}
              >
                {rtspCameras.map((camera) => (
                  <option value={camera.id} key={camera.id}>
                    {camera.name} · {camera.location}
                  </option>
                ))}
              </select>
            </label>
            <div className="live-controls">
              <Status value={liveStatus?.status || "STOPPED"} />
              {connected || starting ? (
                <button
                  className="button button-danger"
                  onClick={() => setStream("stop")}
                  disabled={busy}
                >
                  <CircleStop size={16} /> Stop stream
                </button>
              ) : (
                <button
                  className="button button-primary"
                  onClick={() => setStream("start")}
                  disabled={busy || !cameraId}
                >
                  <Wifi size={16} /> {busy ? "Connecting…" : "Connect live"}
                </button>
              )}
            </div>
          </div>
          <div className="live-frame-wrap">
            {frameUrl ? (
              <img className="live-frame" src={frameUrl} alt="Live camera frame with candidate annotations" />
            ) : (
              <div className="live-frame-empty">
                <Camera size={28} />
                <strong>{starting ? "Connecting to camera…" : "No live frame"}</strong>
                <span>{liveStatus?.error || "Connect a configured RTSP source to view frames."}</span>
              </div>
            )}
            {connected && <span className="live-badge"><i /> LIVE · {liveStatus.name}</span>}
          </div>
          <div className="live-details">
            <span>{liveStatus?.sampled_frames || 0} analyzed frames</span>
            <div className="live-detections">
              {(liveStatus?.last_objects || []).length ? liveStatus.last_objects.map((item, index) => (
                <span key={`${item.category}-${index}`} className={severityClass(item.confidence >= 0.75 ? "HIGH" : "MEDIUM")}>
                  <i />{item.label} · {Math.round(item.confidence * 100)}%
                </span>
              )) : <span>No candidate objects in latest sample</span>}
            </div>
          </div>
          <div className="model-note">
            <ShieldCheck size={16} />
            <span>Detections are candidate alerts only. Verify each one; model labels do not establish intent or confirm an incident.</span>
          </div>
        </div>
      ) : (
        <div className="panel live-setup-empty">
          <div className="panel-icon"><Radio size={20} /></div>
          <h3>No RTSP camera is configured</h3>
          <p>Register an RTSP/RTSPS source in Camera registry. For a phone, use an IP-camera app that exposes RTSP and keep the phone and CampusShield server on the same network.</p>
          <p>Register an RTSP/RTSPS URL in Camera registry. For this local-only app, the URL is stored as supplied but is not returned by camera lists. Use a trusted network and a camera feed reachable from this server.</p>
        </div>
      )}
    </section>
  );
}

function DetectionSettingsPage({ token }) {
  const [values, setValues] = useState({
    detection_confidence: 0.35,
    crowd_threshold: 8,
    frame_interval: 12,
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    request("/settings/detection", token)
      .then(setValues)
      .catch((issue) => setError(issue.message));
  }, [token]);
  async function submit(event) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    const payload = {
      detection_confidence: Number(form.detection_confidence),
      crowd_threshold: Number(form.crowd_threshold),
      frame_interval: Number(form.frame_interval),
    };
    setBusy(true);
    setError("");
    setSaved(false);
    try {
      setValues(
        await request("/settings/detection", token, {
          method: "PUT",
          body: JSON.stringify(payload),
        }),
      );
      setSaved(true);
    } catch (issue) {
      setError(issue.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="page-section">
      <PageHeading
        eyebrow="MODEL CONFIGURATION"
        title="Detection settings"
        description="Settings are persisted and apply to newly queued video analyses."
      />
      <div className="content-grid">
        <form className="panel form-panel" onSubmit={submit}>
          <div className="panel-head">
            <div>
              <span className="eyebrow">INFERENCE POLICY</span>
              <h3>Analysis thresholds</h3>
            </div>
            <Activity size={18} />
          </div>
          <label>
            YOLO confidence
            <input
              name="detection_confidence"
              type="number"
              min="0.05"
              max="0.99"
              step="0.01"
              value={values.detection_confidence}
              onChange={(event) =>
                setValues({
                  ...values,
                  detection_confidence: event.target.value,
                })
              }
              required
            />
            <small className="field-help">
              Lower values accept more detections and may increase false
              positives.
            </small>
          </label>
          <label>
            Crowd candidate threshold
            <input
              name="crowd_threshold"
              type="number"
              min="2"
              max="500"
              step="1"
              value={values.crowd_threshold}
              onChange={(event) =>
                setValues({ ...values, crowd_threshold: event.target.value })
              }
              required
            />
            <small className="field-help">
              Minimum detected people within one sampled frame.
            </small>
          </label>
          <label>
            Frame interval
            <input
              name="frame_interval"
              type="number"
              min="1"
              max="300"
              step="1"
              value={values.frame_interval}
              onChange={(event) =>
                setValues({ ...values, frame_interval: event.target.value })
              }
              required
            />
            <small className="field-help">
              Analyze every Nth frame; higher values reduce processing load.
            </small>
          </label>
          {error && (
            <div className="inline-error">
              <AlertTriangle size={14} />
              {error}
            </div>
          )}
          {saved && (
            <div className="settings-saved">
              <CheckCircle2 size={15} />
              Saved for future video jobs
            </div>
          )}
          <button className="button button-primary" disabled={busy}>
            {busy ? "Saving…" : "Save detection settings"}
          </button>
        </form>
        <div className="panel settings-note">
          <div className="panel-icon">
            <ShieldCheck size={18} />
          </div>
          <span className="eyebrow">HUMAN OVERSIGHT</span>
          <h3>Thresholds do not confirm incidents</h3>
          <p>
            These controls tune candidate generation only. Reviewers must verify
            alerts and may adjust severity with a recorded reason. Fire, smoke,
            and fighting models are not configured.
          </p>
        </div>
      </div>
    </section>
  );
}

function RestrictedZones({ cameras, token, busy, onCreate }) {
  const [cameraId, setCameraId] = useState("");
  const [zones, setZones] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => {
    if (!cameraId && cameras.length) setCameraId(String(cameras[0].id));
  }, [cameraId, cameras]);
  useEffect(() => {
    if (!cameraId) {
      setZones([]);
      return;
    }
    request(`/cameras/${cameraId}/zones`, token)
      .then(setZones)
      .catch((issue) => setError(issue.message));
  }, [cameraId, token]);
  async function submit(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const values = Object.fromEntries(new FormData(formElement));
    for (const key of ["x1", "y1", "x2", "y2"])
      values[key] = Number(values[key]);
    await onCreate(cameraId, values);
    try {
      setZones(await request(`/cameras/${cameraId}/zones`, token));
      formElement.reset();
    } catch (issue) {
      setError(issue.message);
    }
  }
  return (
    <section className="page-section">
      <PageHeading
        eyebrow="CAMERA GEOMETRY"
        title="Restricted zones"
        description="Define a normalized rectangular region. A person-box center within it can create a candidate alert."
      />
      <div className="content-grid">
        <form className="panel form-panel" onSubmit={submit}>
          <div className="panel-head">
            <div>
              <span className="eyebrow">ZONE BOUNDARY</span>
              <h3>Configure a region</h3>
            </div>
            <Ruler size={18} />
          </div>
          <label>
            Camera
            <select
              value={cameraId}
              onChange={(event) => setCameraId(event.target.value)}
              required
            >
              <option value="" disabled>
                Select a camera
              </option>
              {cameras.map((camera) => (
                <option value={camera.id} key={camera.id}>
                  {camera.name} · {camera.location}
                </option>
              ))}
            </select>
          </label>
          <label>
            Zone name
            <input
              name="name"
              required
              minLength="2"
              placeholder="After-hours lab"
            />
          </label>
          <div className="coordinate-grid">
            <label>
              Left (x1)
              <input
                name="x1"
                type="number"
                min="0"
                max="1"
                step="0.01"
                defaultValue="0.1"
                required
              />
            </label>
            <label>
              Top (y1)
              <input
                name="y1"
                type="number"
                min="0"
                max="1"
                step="0.01"
                defaultValue="0.1"
                required
              />
            </label>
            <label>
              Right (x2)
              <input
                name="x2"
                type="number"
                min="0"
                max="1"
                step="0.01"
                defaultValue="0.8"
                required
              />
            </label>
            <label>
              Bottom (y2)
              <input
                name="y2"
                type="number"
                min="0"
                max="1"
                step="0.01"
                defaultValue="0.8"
                required
              />
            </label>
          </div>
          {error && (
            <div className="inline-error">
              <AlertTriangle size={14} />
              {error}
            </div>
          )}
          <button
            className="button button-primary"
            disabled={busy || !cameraId}
          >
            <Plus size={15} />
            Add restricted zone
          </button>
          <p className="fine-print">
            Coordinates use a 0–1 scale relative to frame width and height.
            Validate placement against an authorized camera still before relying
            on alerts.
          </p>
        </form>
        <div className="panel table-panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">SAVED REGIONS</span>
              <h3>{zones.length} zones</h3>
            </div>
            <Ruler size={17} />
          </div>
          {zones.length ? (
            <div className="zone-list">
              {zones.map((zone) => (
                <div className="zone-row" key={zone.id}>
                  <div>
                    <strong>{zone.name}</strong>
                    <span>Camera #{zone.camera_id}</span>
                  </div>
                  <code>
                    {zone.x1}, {zone.y1} → {zone.x2}, {zone.y2}
                  </code>
                </div>
              ))}
            </div>
          ) : (
            <Empty
              title={cameraId ? "No zones configured" : "Add a camera first"}
              body="Saved camera regions appear here."
            />
          )}
        </div>
      </div>
    </section>
  );
}

function MyAssignments({ assignments, busy, onUpdate, onNote }) {
  const [notes, setNotes] = useState({});
  const nextAction = {
    ASSIGNED: ["ACKNOWLEDGED", "Accept assignment"],
    ACKNOWLEDGED: ["RESPONDING", "Start response"],
    RESPONDING: ["RESOLVED", "Mark resolved"],
  };
  return (
    <section className="page-section">
      <PageHeading
        eyebrow="FIELD RESPONSE"
        title="My assignments"
        description="Acknowledge, update and resolve incidents assigned to you."
      />
      {assignments.length ? (
        <div className="responder-worklist">
          {assignments.map((assignment) => {
            const incident = assignment.incident;
            const action = nextAction[assignment.status];
            return (
              <article className="panel responder-card" key={assignment.id}>
                <div className="responder-card-top">
                  <div>
                    <span className="eyebrow">
                      INCIDENT CS-{String(incident.id).padStart(4, "0")}
                    </span>
                    <h3>{incident.category.replaceAll("_", " ")}</h3>
                  </div>
                  <Status value={assignment.status} />
                </div>
                <div className="responder-facts">
                  <span className={severityClass(incident.severity)}>
                    <i />
                    {incident.severity}
                  </span>
                  <span>
                    <MapPin size={14} />
                    {incident.location}
                  </span>
                  <span>
                    <Clock3 size={14} />
                    Assigned {dateLabel(assignment.created_at)}
                  </span>
                </div>
                <p>{incident.description}</p>
                {assignment.note && (
                  <div className="responder-note">
                    <strong>Latest response note</strong>
                    <span>{assignment.note}</span>
                  </div>
                )}
                <form
                  className="response-note-form"
                  onSubmit={async (event) => {
                    event.preventDefault();
                    const value = notes[assignment.id]?.trim();
                    if (!value) return;
                    await onNote(incident.id, value);
                    setNotes((current) => ({
                      ...current,
                      [assignment.id]: "",
                    }));
                  }}
                >
                  <input
                    value={notes[assignment.id] || ""}
                    onChange={(event) =>
                      setNotes((current) => ({
                        ...current,
                        [assignment.id]: event.target.value,
                      }))
                    }
                    maxLength={2000}
                    placeholder="Add a response note"
                  />
                  <button
                    className="button button-quiet"
                    disabled={busy || !notes[assignment.id]?.trim()}
                  >
                    Add note
                  </button>
                </form>
                {action && (
                  <div className="response-actions">
                    <button
                      className="button button-primary"
                      disabled={busy}
                      onClick={() => onUpdate(assignment, action[0])}
                    >
                      <Check size={15} />
                      {action[1]}
                    </button>
                    {assignment.status === "ASSIGNED" && (
                      <button
                        className="button button-danger"
                        disabled={busy}
                        onClick={() =>
                          onUpdate(
                            assignment,
                            "DECLINED",
                            "Assignment declined by responder.",
                          )
                        }
                      >
                        <X size={15} />
                        Decline
                      </button>
                    )}
                  </div>
                )}
              </article>
            );
          })}
        </div>
      ) : (
        <div className="panel">
          <Empty
            title="No response assignments"
            body="New assignments from campus security will appear here."
          />
        </div>
      )}
    </section>
  );
}

function Reports({ dashboard, incidents }) {
  const severityData = dashboard?.severities || [];
  return (
    <>
      <div className="metric-grid report-metrics">
        <StatCard
          label="All incidents"
          value={dashboard?.total_incidents ?? "—"}
          note="All recorded candidates"
          icon={Activity}
          tone="dark"
        />
        <StatCard
          label="Resolved"
          value={dashboard?.resolved_incidents ?? "—"}
          note="Resolved or closed"
          icon={CheckCircle2}
          tone="green"
        />
        <StatCard
          label="Average response"
          value="—"
          note="Not enough response timestamps"
          icon={Clock3}
          tone="amber"
        />
        <StatCard
          label="Top location"
          value={dashboard?.locations?.[0]?.name || "—"}
          note={`${dashboard?.locations?.[0]?.value || 0} recorded alerts`}
          icon={MapPin}
          tone="coral"
        />
      </div>
      <div className="content-grid">
        <div className="panel table-panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">SEVERITY DISTRIBUTION</span>
              <h3>Review by urgency</h3>
            </div>
            <AlertTriangle size={17} />
          </div>
          {severityData.length ? (
            <div className="severity-bars">
              {severityData.map((item) => (
                <div className="severity-bar-row" key={item.name}>
                  <span>{item.name}</span>
                  <div>
                    <i
                      style={{
                        width: `${Math.max(4, (item.value / Math.max(...severityData.map((part) => part.value))) * 100)}%`,
                        background: severityColors[item.name] || "#507e65",
                      }}
                    />
                  </div>
                  <strong>{item.value}</strong>
                </div>
              ))}
            </div>
          ) : (
            <Empty
              title="No severity data"
              body="Severity counts appear as records are created."
            />
          )}
        </div>
        <div className="panel table-panel">
          <div className="panel-head">
            <div>
              <span className="eyebrow">CAMPUS LOCATIONS</span>
              <h3>Reported activity</h3>
            </div>
            <MapPin size={17} />
          </div>
          {dashboard?.locations?.length ? (
            <div className="location-bars">
              {dashboard.locations.map((item, index) => (
                <div className="location-bar" key={item.name}>
                  <span className="location-rank">0{index + 1}</span>
                  <div>
                    <strong>{item.name}</strong>
                    <span>
                      <i
                        style={{
                          width: `${Math.max(10, (item.value / dashboard.locations[0].value) * 100)}%`,
                        }}
                      />
                    </span>
                  </div>
                  <b>{item.value}</b>
                </div>
              ))}
            </div>
          ) : (
            <Empty
              title="No locations to compare"
              body="Campus location analysis builds from incident records."
            />
          )}
        </div>
      </div>
      <div className="report-footnote">
        <ShieldCheck size={16} />
        <span>
          Metrics summarize recorded candidates and verified incidents; they do
          not represent predictions of individual behavior.
        </span>
        <span>{incidents.length} recent records loaded</span>
      </div>
    </>
  );
}

function IncidentDrawer({
  incident,
  token,
  responders,
  busy,
  onClose,
  onReview,
  onChangeSeverity,
  onNote,
}) {
  const [note, setNote] = useState("");
  const canReview = ["ADMIN", "OFFICER"].includes(
    JSON.parse(sessionStorage.getItem("campusshield-user") || "{}").role,
  );
  const [history, setHistory] = useState([]);
  useEffect(() => {
    request(`/incidents/${incident.id}/history`, token)
      .then(setHistory)
      .catch(() => {});
  }, [incident.id, token]);
  async function submitNote(event) {
    event.preventDefault();
    if (!note.trim()) return;
    await onNote(note);
    setNote("");
  }
  return (
    <div
      className="drawer-scrim"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <aside className="incident-drawer">
        <div className="drawer-head">
          <div>
            <span className="eyebrow">
              INCIDENT CS-{String(incident.id).padStart(4, "0")}
            </span>
            <h2>{incident.category.replaceAll("_", " ")}</h2>
          </div>
          <button
            className="icon-button"
            onClick={onClose}
            aria-label="Close incident details"
          >
            <X size={18} />
          </button>
        </div>
        <div className="drawer-scroll">
          <div className="drawer-badges">
            <span className={severityClass(incident.severity)}>
              <i />
              {incident.severity}
            </span>
            <Status value={incident.status} />
          </div>
          <Evidence incident={incident} token={token} />
          <div className="detail-grid">
            <div>
              <span>LOCATION</span>
              <strong>
                <MapPin size={13} />
                {incident.location}
              </strong>
            </div>
            <div>
              <span>DETECTED</span>
              <strong>{dateLabel(incident.created_at)}</strong>
            </div>
            <div>
              <span>MODEL CONFIDENCE</span>
              <strong>{Math.round(incident.confidence * 100)}%</strong>
            </div>
            <div>
              <span>MODEL</span>
              <strong>{incident.model_name}</strong>
            </div>
            {incident.video_timestamp != null && (
              <div>
                <span>VIDEO POSITION</span>
                <strong>{incident.video_timestamp.toFixed(1)} sec</strong>
              </div>
            )}
          </div>
          <div className="detail-description">
            <span className="eyebrow">DETECTION NOTE</span>
            <p>{incident.description}</p>
          </div>
          {canReview && incident.status === "PENDING_REVIEW" && (
            <div className="drawer-actions">
              <button
                className="button button-primary"
                disabled={busy}
                onClick={() => onReview(incident, "verify")}
              >
                <Check size={15} />
                Verify candidate
              </button>
              <button
                className="button button-danger"
                disabled={busy}
                onClick={() => onReview(incident, "reject")}
              >
                <X size={15} />
                Reject
              </button>
            </div>
          )}
          {canReview && (
            <label className="severity-select">
              Reviewer-adjusted severity
              <select
                value={incident.severity}
                onChange={(event) => onChangeSeverity(event.target.value)}
              >
                {["LOW", "MEDIUM", "HIGH", "CRITICAL"].map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
          )}
          <div className="history-block">
            <div className="section-title">
              <span className="eyebrow">REVIEW HISTORY</span>
              <span>{history.length} events</span>
            </div>
            {history.length ? (
              history.map((entry) => (
                <div className="history-entry" key={entry.id}>
                  <i />
                  <div>
                    <strong>{entry.event.replaceAll("_", " ")}</strong>
                    <p>{entry.detail || "Status updated"}</p>
                    <small>{dateLabel(entry.created_at)}</small>
                  </div>
                </div>
              ))
            ) : (
              <span className="muted">No recorded changes.</span>
            )}
          </div>
          <form className="note-form" onSubmit={submitNote}>
            <label>
              Add an incident note
              <textarea
                value={note}
                onChange={(event) => setNote(event.target.value)}
                maxLength={2000}
                rows={3}
                placeholder="Record a relevant observation…"
              />
            </label>
            <button
              className="button button-quiet"
              disabled={busy || !note.trim()}
            >
              Add note
            </button>
          </form>
          {incident.assignments?.length > 0 && (
            <div className="assigned-list">
              <span className="eyebrow">RESPONSE ASSIGNMENTS</span>
              {incident.assignments.map((item) => (
                <div key={item.id}>
                  <strong>{item.responder_name}</strong>
                  <Status value={item.status} />
                </div>
              ))}
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
