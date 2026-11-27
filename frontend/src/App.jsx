import { useEffect, useState } from "react";
import "./App.css";



import Login from "./Auth";

const API = `${import.meta.env.VITE_API_URL}/api/notifications`;
const CHANNELS = ["whatsapp", "email", "web_push"];

const CHANNEL_LABELS = {
  whatsapp: "WhatsApp",
  email: "Email",
  web_push: "Web Push",
};

const EMPTY_TEMPLATE = {
  trigger: "",
  channel: "whatsapp",
  title: "",
  subject: "",
  message: "",
  is_enabled: true,
};

function App() {

  const [loggedIn, setLoggedIn] = useState(
    !!localStorage.getItem("starclinch_token")
  );
  const [activePage, setActivePage] = useState("notifications");

  const [triggers, setTriggers] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [logs, setLogs] = useState([]);
  const [settings, setSettings] = useState({});

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [search, setSearch] = useState("");
  const [channelFilter, setChannelFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");

  const [modalType, setModalType] = useState("");
  const [selectedTemplate, setSelectedTemplate] = useState(null);
  const [formData, setFormData] = useState(EMPTY_TEMPLATE);

  const [saving, setSaving] = useState(false);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    fetchData();
  }, []);

  function showSuccess(message) {
    setSuccess(message);

    setTimeout(() => {
      setSuccess("");
    }, 4000);
  }

  async function request(url, options = {}) {
    const response = await fetch(url, {
      ...options,
      headers: {
        ...(options.body
          ? { "Content-Type": "application/json" }
          : {}),
        ...options.headers,
      },
    });

    if (!response.ok) {
      let message = `Request failed (${response.status})`;

      try {
        const data = await response.json();
        message =
          typeof data === "string"
            ? data
            : JSON.stringify(data);
      } catch {
        // Keep the default error message.
      }

      throw new Error(message);
    }

    if (response.status === 204) {
      return null;
    }

    return response.json();
  }

  async function fetchData() {
    try {
      setLoading(true);
      setError("");

      const [triggerData, templateData] = await Promise.all([
        request(`${API}/triggers/`),
        request(`${API}/templates/`),
      ]);

      setTriggers(
        Array.isArray(triggerData)
          ? triggerData
          : triggerData.results || []
      );

      setTemplates(
        Array.isArray(templateData)
          ? templateData
          : templateData.results || []
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function getTemplate(triggerId, channel) {
    return templates.find(
      (template) =>
        Number(template.trigger) === Number(triggerId) &&
        template.channel === channel
    );
  }

  function openCreateModal(triggerId, channel) {
    setSelectedTemplate(null);

    setFormData({
      ...EMPTY_TEMPLATE,
      trigger: String(triggerId),
      channel,
    });

    setModalType("create");
    setError("");
  }

  function openEditModal(template) {
    setSelectedTemplate(template);

    setFormData({
      trigger: String(template.trigger),
      channel: template.channel,
      title: template.title || "",
      subject: template.subject || "",
      message: template.message || "",
      is_enabled: Boolean(template.is_enabled),
    });

    setModalType("edit");
    setError("");
  }

  function closeModal() {
    setModalType("");
    setSelectedTemplate(null);
    setFormData(EMPTY_TEMPLATE);
  }

  function handleInputChange(event) {
    const { name, value, type, checked } = event.target;

    setFormData((previous) => ({
      ...previous,
      [name]: type === "checkbox" ? checked : value,
    }));
  }

  async function saveTemplate(event) {
    event.preventDefault();

    try {
      setSaving(true);
      setError("");

      const payload = {
        trigger: Number(formData.trigger),
        channel: formData.channel,
        title: formData.title.trim(),
        subject: formData.subject.trim(),
        message: formData.message.trim(),
        is_enabled: formData.is_enabled,
      };

      let savedTemplate;

      if (modalType === "edit" && selectedTemplate) {
        savedTemplate = await request(
          `${API}/templates/${selectedTemplate.id}/`,
          {
            method: "PATCH",
            body: JSON.stringify(payload),
          }
        );

        showSuccess("Template updated successfully.");
      } else {
        savedTemplate = await request(
          `${API}/templates/`,
          {
            method: "POST",
            body: JSON.stringify(payload),
          }
        );

        showSuccess("Template created successfully.");
      }

      setTemplates((previous) => {
        if (modalType === "edit") {
          return previous.map((template) =>
            template.id === savedTemplate.id
              ? savedTemplate
              : template
          );
        }

        return [...previous, savedTemplate];
      });

      closeModal();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function toggleTemplate(template) {
    try {
      setError("");

      const updated = await request(
        `${API}/templates/${template.id}/`,
        {
          method: "PATCH",
          body: JSON.stringify({
            is_enabled: !template.is_enabled,
          }),
        }
      );

      setTemplates((previous) =>
        previous.map((item) =>
          item.id === updated.id ? updated : item
        )
      );

      showSuccess(
        updated.is_enabled
          ? "Notification enabled."
          : "Notification disabled."
      );
    } catch (err) {
      setError(err.message);
    }
  }

  async function deleteTemplate(template) {
    const confirmed = window.confirm(
      `Delete "${template.title}" template?`
    );

    if (!confirmed) return;

    try {
      await request(
        `${API}/templates/${template.id}/`,
        {
          method: "DELETE",
        }
      );

      setTemplates((previous) =>
        previous.filter((item) => item.id !== template.id)
      );

      showSuccess("Template deleted successfully.");
    } catch (err) {
      setError(err.message);
    }
  }

  // Sends a test notification and refreshes logs.
  async function testSend(template) {
    let recipient = "";

    // Web Push sends to saved browser subscriptions, not a typed recipient.
    if (template.channel === "email") {
      recipient = window.prompt("Enter recipient email address:") || "";
    } else if (template.channel === "whatsapp") {
      recipient =
        window.prompt("Enter WhatsApp number with country code:") || "";
    }

    if (template.channel !== "web_push" && !recipient.trim()) {
      return;
    }

    try {
      setSending(true);
      setError("");

      const result = await request(
        `${API}/templates/${template.id}/test-send/`,
        {
          method: "POST",
          body: JSON.stringify({
            recipient: recipient.trim(),
          }),
        }
      );

      showSuccess(
        result?.detail || "Test notification sent successfully."
      );

      // Refresh logs without changing the current page/loading state.
      try {
        const logData = await request(`${API}/logs/`);

        setLogs(
          Array.isArray(logData)
            ? logData
            : logData.results || []
        );
      } catch {
        // The test send succeeded; log refresh can be retried later.
      }
    } catch (err) {
      setError(`Test Send failed: ${err.message}`);
    } finally {
      setSending(false);
    }
  }

  async function fetchLogs() {
    try {
      setLoading(true);
      setError("");

      const data = await request(`${API}/logs/`);

      setLogs(
        Array.isArray(data) ? data : data.results || []
      );
    } catch (err) {
      setError(
        `Notification logs could not be loaded: ${err.message}`
      );
    } finally {
      setLoading(false);
    }
  }

  async function fetchSettings() {
    try {
      setLoading(true);
      setError("");

      const data = await request(`${API}/settings/`);
      setSettings(data);
    } catch (err) {
      setError(
        `Settings API is not ready: ${err.message}`
      );
    } finally {
      setLoading(false);
    }
  }

  async function saveSettings(event) {
    event.preventDefault();

    try {
      setSaving(true);
      setError("");

      const data = await request(`${API}/settings/`, {
        method: "PATCH",
        body: JSON.stringify(settings),
      });

      setSettings(data);
      showSuccess("Settings saved successfully.");
    } catch (err) {
      setError(
        `Settings could not be saved: ${err.message}`
      );
    } finally {
      setSaving(false);
    }
  }

  function urlBase64ToUint8Array(base64String) {
    const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
    const base64 = (base64String + padding)
      .replace(/-/g, "+")
      .replace(/_/g, "/");

    const rawData = window.atob(base64);
    return Uint8Array.from(rawData, (character) =>
      character.charCodeAt(0)
    );
  }

  async function subscribeWebPush() {
    try {
      setError("");
      setSuccess("");

      if (!("serviceWorker" in navigator)) {
        throw new Error(
          "Service workers are not supported in this browser."
        );
      }

      if (!("PushManager" in window)) {
        throw new Error(
          "Browser push notifications are not supported."
        );
      }

      if (!("Notification" in window)) {
        throw new Error(
          "This browser does not support notifications."
        );
      }

      const permission = await Notification.requestPermission();

      if (permission !== "granted") {
        throw new Error(
          "Notification permission was not granted. Allow notifications for localhost:5173 in Chrome site settings."
        );
      }

      // Register the service worker served from frontend/public/sw.js.
      const registration = await navigator.serviceWorker.register("/sw.js");
      await navigator.serviceWorker.ready;

      // Get the VAPID public key from Django.
      const keyData = await request(`${API}/vapid-public-key/`);
      const publicKey = keyData?.publicKey;

      if (!publicKey) {
        throw new Error(
          "Django did not return a VAPID public key. Check the VAPID public key setting."
        );
      }

      // Reuse an existing subscription or create a new one.
      let subscription =
        await registration.pushManager.getSubscription();

      if (!subscription) {
        subscription = await registration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToUint8Array(publicKey),
        });
      }

      // Save this browser's subscription in Django.
      await request(`${API}/push-subscription/`, {
        method: "POST",
        body: JSON.stringify(subscription.toJSON()),
      });

      showSuccess(
        "Browser notifications enabled and subscription saved successfully."
      );
    } catch (err) {
      setError(`Could not enable browser notifications: ${err.message}`);
    }
  }

  const filteredTriggers = triggers.filter((trigger) =>
    `${trigger.name} ${trigger.description || ""}`
      .toLowerCase()
      .includes(search.toLowerCase())
  );

  const filteredTemplates = templates.filter((template) => {
    const matchesChannel =
      channelFilter === "all" ||
      template.channel === channelFilter;

    const matchesStatus =
      statusFilter === "all" ||
      (statusFilter === "enabled" && template.is_enabled) ||
      (statusFilter === "disabled" && !template.is_enabled);

    return matchesChannel && matchesStatus;
  });

  function renderNotificationTable() {
    return (
      <>
        <section className="stats-grid">
          <div className="stat-card">
            <span className="stat-label">Total Triggers</span>
            <h2>{triggers.length}</h2>
            <p>Configured events</p>
          </div>

          <div className="stat-card">
            <span className="stat-label">Total Templates</span>
            <h2>{templates.length}</h2>
            <p>Notification templates</p>
          </div>

          <div className="stat-card">
            <span className="stat-label">Enabled Templates</span>
            <h2>
              {
                templates.filter(
                  (template) => template.is_enabled
                ).length
              }
            </h2>
            <p>Active notifications</p>
          </div>
        </section>

        <section className="table-section">
          <div className="section-heading">
            <div>
              <h2>Notification Triggers</h2>
              <p>
                Manage templates for each notification channel.
              </p>
            </div>
          </div>

          <div className="filter-bar">
            <input
              type="search"
              placeholder="Search triggers..."
              value={search}
              onChange={(event) =>
                setSearch(event.target.value)
              }
            />

            <select
              value={channelFilter}
              onChange={(event) =>
                setChannelFilter(event.target.value)
              }
            >
              <option value="all">All Channels</option>
              <option value="whatsapp">WhatsApp</option>
              <option value="email">Email</option>
              <option value="web_push">Web Push</option>
            </select>

            <select
              value={statusFilter}
              onChange={(event) =>
                setStatusFilter(event.target.value)
              }
            >
              <option value="all">All Statuses</option>
              <option value="enabled">Enabled</option>
              <option value="disabled">Disabled</option>
            </select>
          </div>

          <div className="table-wrapper">
            <table>
              <thead>
                <tr>
                  <th>TRIGGER</th>
                  {CHANNELS.map((channel) => (
                    <th key={channel}>
                      {CHANNEL_LABELS[channel].toUpperCase()}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody>
                {filteredTriggers.map((trigger) => (
                  <tr key={trigger.id}>
                    <td>
                      <strong>{trigger.name}</strong>
                      <small>{trigger.description}</small>
                    </td>

                    {CHANNELS.map((channel) => {
                      const template = getTemplate(
                        trigger.id,
                        channel
                      );

                      const visible =
                        channelFilter === "all" ||
                        channelFilter === channel;

                      if (!visible) {
                        return <td key={channel}>—</td>;
                      }

                      if (
                        template &&
                        statusFilter !== "all" &&
                        ((statusFilter === "enabled" &&
                          !template.is_enabled) ||
                          (statusFilter === "disabled" &&
                            template.is_enabled))
                      ) {
                        return <td key={channel}>—</td>;
                      }

                      return (
                        <td key={channel}>
                          {template ? (
                            <div className="template-cell">
                              <span
                                className={
                                  template.is_enabled
                                    ? "enabled"
                                    : "disabled"
                                }
                              >
                                {template.is_enabled
                                  ? "● Enabled"
                                  : "● Disabled"}
                              </span>

                              <small>{template.title}</small>

                              <button
                                className="edit-button"
                                onClick={() =>
                                  openEditModal(template)
                                }
                              >
                                Edit
                              </button>

                              <button
                                className="edit-button"
                                onClick={() =>
                                  toggleTemplate(template)
                                }
                              >
                                {template.is_enabled
                                  ? "Disable"
                                  : "Enable"}
                              </button>

                              <button
                                className="edit-button"
                                onClick={() =>
                                  testSend(template)
                                }
                                disabled={sending}
                              >
                                {sending
                                  ? "Sending..."
                                  : "Test Send"}
                              </button>

                              <button
                                className="edit-button"
                                onClick={() =>
                                  deleteTemplate(template)
                                }
                              >
                                Delete
                              </button>
                            </div>
                          ) : (
                            <button
                              className="create-button"
                              onClick={() =>
                                openCreateModal(
                                  trigger.id,
                                  channel
                                )
                              }
                            >
                              + Create Template
                            </button>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </>
    );
  }
  if (!loggedIn) {
    return <Login onLogin={() => setLoggedIn(true)} />;
  }

  return (
    <div className="dashboard">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-icon">S</span>
          <span>Starclinch</span>
        </div>

        <p className="sidebar-label">MAIN MENU</p>

        <button
          className={`nav-item ${activePage === "notifications" ? "active" : ""
            }`}
          onClick={() => setActivePage("notifications")}
        >
          ▦ Notifications
        </button>

        <button
          className={`nav-item ${activePage === "logs" ? "active" : ""
            }`}
          onClick={() => {
            setActivePage("logs");
            fetchLogs();
          }}
        >
          ◷ Notification Logs
        </button>

        <button
          className={`nav-item ${activePage === "settings" ? "active" : ""
            }`}
          onClick={() => {
            setActivePage("settings");
            fetchSettings();
          }}
        >
          ⚙ Settings
        </button>

        <div className="sidebar-bottom">
          <div className="admin-avatar">N</div>
          <div>
            <strong>Admin</strong>
            <small>Administrator</small>
          </div>
        </div>



        <button
          className="nav-item"
          onClick={async () => {
            const token = localStorage.getItem("starclinch_token");

            try {
              await fetch("https://starclinch-notification-system.onrender.com/api/auth/logout/", {
                method: "POST",
                headers: {
                  Authorization: `Token ${token}`,
                },
              });
            } catch (error) {
              console.error("Logout API error:", error);
            }

            localStorage.removeItem("starclinch_token");
            setLoggedIn(false);
          }}
        >
          Logout
        </button>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <span className="breadcrumb">
              Dashboard /{" "}
              {activePage === "notifications"
                ? "Notifications"
                : activePage === "logs"
                  ? "Notification Logs"
                  : "Settings"}
            </span>

            <h1>
              {activePage === "notifications"
                ? "Notification Center"
                : activePage === "logs"
                  ? "Notification Logs"
                  : "Notification Settings"}
            </h1>
          </div>

          <button
            className="refresh-button"
            onClick={
              activePage === "notifications"
                ? fetchData
                : activePage === "logs"
                  ? fetchLogs
                  : fetchSettings
            }
            disabled={loading}
          >
            ↻ Refresh
          </button>
        </header>

        {success && (
          <div className="success-message">
            {success}
          </div>
        )}

        {error && (
          <div className="error-message">
            {error}
            <button onClick={() => setError("")}>×</button>
          </div>
        )}

        {loading ? (
          <p className="message">Loading data...</p>
        ) : (
          <>
            {activePage === "notifications" && (
              <>
                <section className="welcome-section">
                  <div>
                    <h2>Notification Management</h2>
                    <p>
                      Manage notification triggers and
                      communication channels from one place.
                    </p>
                  </div>

                  <div className="status-badge">
                    <span className="status-dot"></span>
                    System connected
                  </div>
                </section>

                {renderNotificationTable()}
              </>
            )}

            {activePage === "logs" && (
              <section className="table-section">
                <h2>Notification Delivery Logs</h2>
                <p>
                  Review sent, failed and pending notifications.
                </p>

                {logs.length === 0 ? (
                  <p className="message">
                    No notification logs available.
                  </p>
                ) : (
                  <div className="table-wrapper">
                    <table>
                      <thead>
                        <tr>
                          <th>EVENT</th>
                          <th>CHANNEL</th>
                          <th>STATUS</th>
                          <th>RECIPIENT</th>
                          <th>DATE</th>
                        </tr>
                      </thead>

                      <tbody>
                        {logs.map((log) => (
                          <tr key={log.id}>
                            <td>{log.trigger_name || log.event}</td>
                            <td>{log.channel}</td>
                            <td>{log.status}</td>
                            <td>{log.recipient}</td>
                            <td>
                              {log.created_at
                                ? new Date(
                                  log.created_at
                                ).toLocaleString()
                                : "—"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </section>
            )}

            {activePage === "settings" && (
              <section className="table-section">
                <h2>Notification Provider Settings</h2>
                <p>
                  Configure provider credentials securely
                  through backend environment variables.
                </p>

                <div className="settings-grid">
                  {CHANNELS.map((channel) => (
                    <div className="stat-card" key={channel}>
                      <h3>{CHANNEL_LABELS[channel]}</h3>
                      <p>
                        {settings[channel]?.is_configured
                          ? "Configured"
                          : "Provider configuration required"}
                      </p>
                    </div>
                  ))}
                </div>

                <button
                  className="create-button"
                  onClick={subscribeWebPush}
                >
                  Enable Browser Notifications
                </button>

                <p className="message">
                  API tokens must be stored in Django environment
                  variables, not in React.
                </p>
              </section>
            )}
          </>
        )}
      </main>

      {modalType && (
        <div
          className="modal-overlay"
          onClick={closeModal}
        >
          <div
            className="modal"
            onClick={(event) =>
              event.stopPropagation()
            }
          >
            <div className="modal-header">
              <div>
                <h2>
                  {modalType === "create"
                    ? "Create Notification Template"
                    : "Edit Notification Template"}
                </h2>

                <p>
                  {modalType === "edit"
                    ? `Template ID: ${selectedTemplate?.id}`
                    : "Configure a new channel template"}
                </p>
              </div>

              <button
                className="close-button"
                onClick={closeModal}
              >
                ×
              </button>
            </div>

            <form onSubmit={saveTemplate}>
              {modalType === "create" && (
                <>
                  <label>
                    Trigger

                    <select
                      name="trigger"
                      value={formData.trigger}
                      onChange={handleInputChange}
                      required
                    >
                      <option value="">
                        Select trigger
                      </option>

                      {triggers.map((trigger) => (
                        <option
                          key={trigger.id}
                          value={trigger.id}
                        >
                          {trigger.name}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label>
                    Channel

                    <select
                      name="channel"
                      value={formData.channel}
                      onChange={handleInputChange}
                      required
                    >
                      {CHANNELS.map((channel) => (
                        <option
                          key={channel}
                          value={channel}
                        >
                          {CHANNEL_LABELS[channel]}
                        </option>
                      ))}
                    </select>
                  </label>
                </>
              )}

              <label>
                Notification Title

                <input
                  type="text"
                  name="title"
                  value={formData.title}
                  onChange={handleInputChange}
                  required
                />
              </label>

              {formData.channel === "email" && (
                <label>
                  Email Subject

                  <input
                    type="text"
                    name="subject"
                    value={formData.subject}
                    onChange={handleInputChange}
                  />
                </label>
              )}

              <label>
                Message

                <textarea
                  name="message"
                  rows="6"
                  value={formData.message}
                  onChange={handleInputChange}
                  required
                />
              </label>

              <label className="checkbox-label">
                <input
                  type="checkbox"
                  name="is_enabled"
                  checked={formData.is_enabled}
                  onChange={handleInputChange}
                />

                Enable this notification
              </label>

              <div className="modal-actions">
                <button
                  type="button"
                  className="cancel-button"
                  onClick={closeModal}
                >
                  Cancel
                </button>

                <button
                  type="submit"
                  className="save-button"
                  disabled={saving}
                >
                  {saving
                    ? "Saving..."
                    : modalType === "create"
                      ? "Create Template"
                      : "Save Changes"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default App;