import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  CheckCircle2,
  Edit3,
  History,
  Link2,
  LogOut,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
  Users,
  XCircle,
} from "lucide-react";
import { api } from "../services/api";

export default function AdminDashboardPage() {
  const navigate = useNavigate();
  const [tab, setTab] = useState("overview"); // overview | schemes | users | audit
  const [dashboard, setDashboard] = useState(null);
  const [schemesData, setSchemesData] = useState({ schemes: [], total: 0, page: 1, total_pages: 1 });
  const [filter, setFilter] = useState("all");
  const [searchQ, setSearchQ] = useState("");
  const [page, setPage] = useState(1);
  const [usersData, setUsersData] = useState({ users: [], support_requests: [] });
  const [auditLogs, setAuditLogs] = useState([]);

  const [schemeModalOpen, setSchemeModalOpen] = useState(false);
  const [editingScheme, setEditingScheme] = useState(null);
  const [schemeForm, setSchemeForm] = useState({
    scheme_code: "",
    name_en: "",
    name_kn: "",
    short_description_en: "",
    government_level: "Central",
    state_applicability: "All India",
    category: "Agriculture & Farmers",
    department_en: "",
    benefits_en: "",
    official_application_url: "",
    official_info_url: "",
    official_source_url: "",
  });

  const [versionsModal, setVersionsModal] = useState(null);
  const [sourcesModal, setSourcesModal] = useState(null);
  const [newSource, setNewSource] = useState({ source_name: "", source_url: "", verification_notes: "" });
  const [error, setError] = useState("");

  const adminUser = (() => {
    try {
      return JSON.parse(sessionStorage.getItem("ss_admin_user") || "null");
    } catch {
      return null;
    }
  })();

  const loadDashboard = async () => {
    try {
      const res = await api.adminDashboard();
      setDashboard(res);
    } catch (err) {
      if (err.status === 401) {
        sessionStorage.removeItem("ss_admin_token");
        navigate("/admin/login");
      }
    }
  };

  const loadSchemes = async () => {
    const res = await api.adminListSchemes({ filter, q: searchQ, page, per_page: 10 });
    setSchemesData(res);
  };

  const loadUsers = async () => {
    const res = await api.adminListUsers();
    setUsersData(res);
  };

  const loadAudit = async () => {
    const res = await api.adminAuditLogs();
    setAuditLogs(res.logs || []);
  };

  useEffect(() => {
    if (!sessionStorage.getItem("ss_admin_token")) {
      navigate("/admin/login");
      return;
    }
    loadDashboard();
  }, []);

  useEffect(() => {
    if (tab === "schemes") loadSchemes();
    if (tab === "users") loadUsers();
    if (tab === "audit") loadAudit();
  }, [tab, filter, page]);

  const handleSaveScheme = async (e) => {
    e.preventDefault();
    setError("");
    try {
      if (editingScheme) {
        await api.adminUpdateScheme(editingScheme.id, schemeForm);
      } else {
        await api.adminCreateScheme({
          ...schemeForm,
          documents: [
            {
              document_name_en: "Aadhaar Card",
              category: "Identity Proof",
              why_required_en: "Beneficiary KYC verification",
              is_mandatory: true,
            },
          ],
        });
      }
      setSchemeModalOpen(false);
      setEditingScheme(null);
      loadSchemes();
      loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleVerify = async (id, decision) => {
    setError("");
    try {
      await api.adminVerifyScheme(id, decision, `Reviewed by ${adminUser?.username || "admin"}`);
      loadSchemes();
      loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleToggleStatus = async (s) => {
    const next = s.current_status === "Active" ? "Inactive" : "Active";
    await api.adminToggleSchemeStatus(s.id, next);
    loadSchemes();
    loadDashboard();
  };

  const handleDeleteScheme = async (id) => {
    if (!window.confirm("Delete this scheme permanently?")) return;
    await api.adminDeleteScheme(id);
    loadSchemes();
    loadDashboard();
  };

  const openVersions = async (s) => {
    const res = await api.adminSchemeVersions(s.id);
    setVersionsModal({ scheme: s, versions: res.versions || [] });
  };

  const handleAddSource = async (e) => {
    e.preventDefault();
    if (!sourcesModal) return;
    await api.adminAddSource(sourcesModal.id, newSource);
    setNewSource({ source_name: "", source_url: "", verification_notes: "" });
    loadSchemes();
    setSourcesModal(null);
  };

  const adminLogout = () => {
    sessionStorage.removeItem("ss_admin_token");
    sessionStorage.removeItem("ss_admin_user");
    navigate("/admin/login");
  };

  const stats = dashboard?.stats || {};

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-primary-900 p-6 text-white shadow">
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-extrabold">
            <ShieldCheck className="h-6 w-6 text-secondary-400" />
            SchemeSaathi Administrator Dashboard
          </h1>
          <p className="text-xs text-primary-100 mt-1">
            Signed in as <strong>{adminUser?.username}</strong> ({adminUser?.role})
          </p>
        </div>
        <button
          type="button"
          onClick={adminLogout}
          className="inline-flex items-center gap-1.5 rounded-xl bg-white/10 px-4 py-2 text-xs font-bold hover:bg-white/20"
        >
          <LogOut className="h-4 w-4" /> Logout
        </button>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          ["overview", "Dashboard Home"],
          ["schemes", "Scheme Management & Verification"],
          ["users", "User Management"],
          ["audit", "Audit Logs"],
        ].map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => setTab(key)}
            className={`rounded-xl px-4 py-2.5 text-sm font-bold ${
              tab === key ? "bg-primary-700 text-white" : "bg-white border border-slate-200 text-slate-700 hover:bg-slate-50"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && <div className="rounded-xl bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      {tab === "overview" && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-5">
            {[
              ["Total Schemes", stats.total_schemes],
              ["Central Schemes", stats.central_schemes],
              ["Karnataka Schemes", stats.karnataka_schemes],
              ["Active Schemes", stats.active_schemes],
              ["Inactive Schemes", stats.inactive_schemes],
              ["Pending Verification", stats.pending_verification],
              ["Review Overdue", stats.review_overdue],
              ["Registered Users", stats.total_registered_users],
              ["Docs Processed", stats.total_documents_processed],
              ["Expired Docs", stats.expired_documents_detected],
            ].map(([label, val]) => (
              <div key={label} className="rounded-2xl border bg-white p-4 shadow-sm">
                <div className="text-2xl font-extrabold text-primary-900">{val ?? 0}</div>
                <div className="text-xs font-semibold text-slate-500">{label}</div>
              </div>
            ))}
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <div className="rounded-2xl border bg-white p-5">
              <h2 className="font-bold text-primary-900">Recently Updated Schemes</h2>
              <div className="mt-3 space-y-2 text-xs">
                {(dashboard?.recently_updated_schemes || []).map((s) => (
                  <div key={s.id} className="flex justify-between rounded-lg bg-slate-50 p-2.5 border">
                    <span className="font-bold">{s.name_en}</span>
                    <span className="text-slate-500">{s.verification_status}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-2xl border bg-white p-5">
              <h2 className="font-bold text-primary-900">Recent Administrative Activity</h2>
              <div className="mt-3 space-y-2 text-xs">
                {(dashboard?.recent_activity || []).map((log) => (
                  <div key={log.id} className="flex justify-between rounded-lg bg-slate-50 p-2.5 border">
                    <span>
                      <strong>{log.admin_username}</strong>: {log.action} ({log.record_type} #{log.record_id})
                    </span>
                    <span className="text-slate-400">{log.created_at?.slice(0, 16)}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {tab === "schemes" && (
        <div className="rounded-2xl border bg-white p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setPage(1);
                loadSchemes();
              }}
              className="flex flex-wrap gap-2"
            >
              <div className="relative">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  placeholder="Search schemes..."
                  className="rounded-xl border pl-9 pr-3 py-2 text-xs"
                />
              </div>
              <select
                value={filter}
                onChange={(e) => {
                  setFilter(e.target.value);
                  setPage(1);
                }}
                className="rounded-xl border px-3 py-2 text-xs font-semibold"
              >
                <option value="all">All Schemes</option>
                <option value="central">Central</option>
                <option value="karnataka">Karnataka</option>
                <option value="other_states">Other States</option>
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
                <option value="pending">Pending Verification</option>
                <option value="review_overdue">Review Due / Overdue</option>
              </select>
            </form>

            <button
              type="button"
              onClick={() => {
                setEditingScheme(null);
                setSchemeForm({
                  scheme_code: "",
                  name_en: "",
                  name_kn: "",
                  short_description_en: "",
                  government_level: "Central",
                  state_applicability: "All India",
                  category: "Agriculture & Farmers",
                  department_en: "",
                  benefits_en: "",
                  official_application_url: "",
                  official_info_url: "",
                  official_source_url: "",
                });
                setSchemeModalOpen(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-secondary-700 px-4 py-2 text-xs font-bold text-white"
            >
              <Plus className="h-4 w-4" /> Add New Scheme
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-slate-50 text-slate-600 uppercase">
                <tr>
                  <th className="p-3">ID</th>
                  <th className="p-3">Scheme Name</th>
                  <th className="p-3">Level</th>
                  <th className="p-3">State</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Verification</th>
                  <th className="p-3">Last Verified</th>
                  <th className="p-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {schemesData.schemes.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50">
                    <td className="p-3 font-mono font-bold">{s.scheme_code}</td>
                    <td className="p-3 font-semibold text-primary-900">{s.name_en}</td>
                    <td className="p-3">{s.government_level}</td>
                    <td className="p-3">{s.state_applicability}</td>
                    <td className="p-3">
                      <span className={`rounded-full px-2 py-0.5 font-bold ${s.current_status === "Active" ? "bg-secondary-100 text-secondary-800" : "bg-slate-200 text-slate-700"}`}>
                        {s.current_status}
                      </span>
                    </td>
                    <td className="p-3">
                      <span className={`rounded-full px-2 py-0.5 font-bold ${s.verification_status === "Verified" ? "bg-blue-100 text-blue-800" : "bg-amber-100 text-amber-800"}`}>
                        {s.verification_status}
                      </span>
                    </td>
                    <td className="p-3">{s.last_verified_date || "—"}</td>
                    <td className="p-3 flex flex-wrap gap-1">
                      <button
                        type="button"
                        title="Edit"
                        onClick={() => {
                          setEditingScheme(s);
                          setSchemeForm({
                            scheme_code: s.scheme_code,
                            name_en: s.name_en,
                            name_kn: s.name_kn,
                            short_description_en: s.short_description_en,
                            government_level: s.government_level,
                            state_applicability: s.state_applicability,
                            category: s.category,
                            department_en: s.department_en,
                            benefits_en: s.benefits_en,
                            official_application_url: s.official_application_url || "",
                            official_info_url: s.official_info_url || "",
                            official_source_url: "",
                          });
                          setSchemeModalOpen(true);
                        }}
                        className="rounded border p-1 hover:bg-slate-100"
                      >
                        <Edit3 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        title="Approve & Verify"
                        onClick={() => handleVerify(s.id, "approve")}
                        className="rounded border p-1 text-secondary-700 hover:bg-secondary-50"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        title="Mark Pending"
                        onClick={() => handleVerify(s.id, "reject")}
                        className="rounded border p-1 text-amber-700 hover:bg-amber-50"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        title="Toggle Active/Inactive"
                        onClick={() => handleToggleStatus(s)}
                        className="rounded border px-1.5 py-0.5 text-[10px] font-bold hover:bg-slate-100"
                      >
                        {s.current_status === "Active" ? "Deactivate" : "Activate"}
                      </button>
                      <button
                        type="button"
                        title="Sources"
                        onClick={() => setSourcesModal(s)}
                        className="rounded border p-1 text-primary-700 hover:bg-primary-50"
                      >
                        <Link2 className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        title="Versions"
                        onClick={() => openVersions(s)}
                        className="rounded border p-1 hover:bg-slate-100"
                      >
                        <History className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        title="Delete"
                        onClick={() => handleDeleteScheme(s.id)}
                        className="rounded border p-1 text-red-600 hover:bg-red-50"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between text-xs text-slate-600">
            <span>
              Page {schemesData.page} of {schemesData.total_pages} ({schemesData.total} schemes)
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="rounded-lg border px-3 py-1 disabled:opacity-40"
              >
                Prev
              </button>
              <button
                type="button"
                disabled={page >= schemesData.total_pages}
                onClick={() => setPage((p) => p + 1)}
                className="rounded-lg border px-3 py-1 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {tab === "users" && (
        <div className="rounded-2xl border bg-white p-5 space-y-4">
          <h2 className="flex items-center gap-2 font-bold text-primary-900">
            <Users className="h-5 w-5" />
            Registered OTP Citizen Accounts (Privacy Protected — No Raw Aadhaar or Private Files Shown)
          </h2>
          <table className="w-full text-left text-xs">
            <thead className="border-b bg-slate-50 uppercase text-slate-600">
              <tr>
                <th className="p-3">ID</th>
                <th className="p-3">Masked Mobile</th>
                <th className="p-3">Consent</th>
                <th className="p-3">Status</th>
                <th className="p-3">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {usersData.users.map((u) => (
                <tr key={u.id}>
                  <td className="p-3">#{u.id}</td>
                  <td className="p-3 font-mono">{u.mobile_masked}</td>
                  <td className="p-3">{u.consent_given ? "Yes" : "No"}</td>
                  <td className="p-3">{u.is_active ? "Active" : "Disabled"}</td>
                  <td className="p-3">
                    <button
                      type="button"
                      onClick={async () => {
                        await api.adminToggleUser(u.id);
                        loadUsers();
                      }}
                      className="rounded-lg border px-3 py-1 font-bold hover:bg-slate-50"
                    >
                      {u.is_active ? "Disable" : "Enable"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === "audit" && (
        <div className="rounded-2xl border bg-white p-5 space-y-3">
          <h2 className="font-bold text-primary-900">Security & Scheme Audit Logs</h2>
          <div className="space-y-2 text-xs">
            {auditLogs.map((log) => (
              <div key={log.id} className="rounded-xl border bg-slate-50 p-3 flex flex-wrap justify-between gap-2">
                <div>
                  <span className="font-bold text-primary-900">{log.action}</span> •{" "}
                  <span>{log.admin_username}</span> • {log.record_type} #{log.record_id}
                </div>
                <div className="text-slate-500">{log.created_at}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Add/Edit Scheme Modal */}
      {schemeModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <form onSubmit={handleSaveScheme} className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-6 space-y-3 text-sm">
            <h3 className="text-lg font-extrabold text-primary-900">
              {editingScheme ? `Edit ${editingScheme.scheme_code}` : "Add New Scheme (Starts Pending Verification)"}
            </h3>
            <div className="grid grid-cols-2 gap-3">
              <input required disabled={Boolean(editingScheme)} placeholder="Scheme Code (e.g. KAR-11)" value={schemeForm.scheme_code} onChange={(e) => setSchemeForm({ ...schemeForm, scheme_code: e.target.value })} className="rounded-xl border p-2.5" />
              <input required placeholder="Category" value={schemeForm.category} onChange={(e) => setSchemeForm({ ...schemeForm, category: e.target.value })} className="rounded-xl border p-2.5" />
              <input required placeholder="Scheme Name (English)" value={schemeForm.name_en} onChange={(e) => setSchemeForm({ ...schemeForm, name_en: e.target.value })} className="rounded-xl border p-2.5 col-span-2" />
              <input placeholder="Scheme Name (Kannada)" value={schemeForm.name_kn} onChange={(e) => setSchemeForm({ ...schemeForm, name_kn: e.target.value })} className="rounded-xl border p-2.5 col-span-2" />
              <select value={schemeForm.government_level} onChange={(e) => setSchemeForm({ ...schemeForm, government_level: e.target.value })} className="rounded-xl border p-2.5">
                <option value="Central">Central</option>
                <option value="State">State</option>
              </select>
              <input required placeholder="State Applicability (All India / Karnataka)" value={schemeForm.state_applicability} onChange={(e) => setSchemeForm({ ...schemeForm, state_applicability: e.target.value })} className="rounded-xl border p-2.5" />
              <textarea required placeholder="Short Description" value={schemeForm.short_description_en} onChange={(e) => setSchemeForm({ ...schemeForm, short_description_en: e.target.value })} className="rounded-xl border p-2.5 col-span-2" />
              <textarea required placeholder="Verified Benefits" value={schemeForm.benefits_en} onChange={(e) => setSchemeForm({ ...schemeForm, benefits_en: e.target.value })} className="rounded-xl border p-2.5 col-span-2" />
              <input placeholder="Official Source URL (.gov.in)" value={schemeForm.official_source_url} onChange={(e) => setSchemeForm({ ...schemeForm, official_source_url: e.target.value, official_info_url: e.target.value })} className="rounded-xl border p-2.5 col-span-2" />
              <input placeholder="Official Application URL" value={schemeForm.official_application_url} onChange={(e) => setSchemeForm({ ...schemeForm, official_application_url: e.target.value })} className="rounded-xl border p-2.5 col-span-2" />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setSchemeModalOpen(false)} className="rounded-xl border px-4 py-2 font-semibold">Cancel</button>
              <button type="submit" className="rounded-xl bg-primary-700 px-5 py-2 font-bold text-white">Save Scheme</button>
            </div>
          </form>
        </div>
      )}

      {/* Sources Modal */}
      {sourcesModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 space-y-4">
            <h3 className="font-extrabold text-primary-900">Official Sources: {sourcesModal.name_en}</h3>
            <div className="space-y-2 text-xs">
              {sourcesModal.sources?.map((src) => (
                <div key={src.id} className="flex items-center justify-between rounded-xl border bg-slate-50 p-3">
                  <div>
                    <div className="font-bold">{src.source_name}</div>
                    <div className="text-primary-700 break-all">{src.source_url}</div>
                    <div className="text-slate-500">Status: {src.is_available ? "Available" : "Unavailable"}</div>
                  </div>
                  <button
                    type="button"
                    onClick={async () => {
                      await api.adminUpdateSource(src.id, { is_available: !src.is_available });
                      setSourcesModal(null);
                      loadSchemes();
                    }}
                    className="rounded-lg border px-2.5 py-1 font-bold"
                  >
                    {src.is_available ? "Mark Unavailable" : "Mark Available"}
                  </button>
                </div>
              ))}
            </div>
            <form onSubmit={handleAddSource} className="space-y-2 border-t pt-3 text-xs">
              <input required placeholder="Official Source Name" value={newSource.source_name} onChange={(e) => setNewSource({ ...newSource, source_name: e.target.value })} className="w-full rounded-lg border p-2" />
              <input required placeholder="Official URL (https://...gov.in)" value={newSource.source_url} onChange={(e) => setNewSource({ ...newSource, source_url: e.target.value })} className="w-full rounded-lg border p-2" />
              <input placeholder="Verification notes" value={newSource.verification_notes} onChange={(e) => setNewSource({ ...newSource, verification_notes: e.target.value })} className="w-full rounded-lg border p-2" />
              <div className="flex justify-end gap-2">
                <button type="button" onClick={() => setSourcesModal(null)} className="rounded-lg border px-3 py-1.5">Close</button>
                <button type="submit" className="rounded-lg bg-primary-700 px-4 py-1.5 font-bold text-white">Add Source</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Versions Modal */}
      {versionsModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 space-y-3">
            <h3 className="font-extrabold text-primary-900">Version History: {versionsModal.scheme.name_en}</h3>
            <div className="max-h-72 overflow-y-auto space-y-2 text-xs">
              {versionsModal.versions.map((v) => (
                <div key={v.id} className="rounded-xl border bg-slate-50 p-3">
                  <div className="font-bold">Version {v.version_number} — {v.change_summary}</div>
                  <div className="text-slate-500">{v.created_at}</div>
                </div>
              ))}
            </div>
            <button type="button" onClick={() => setVersionsModal(null)} className="w-full rounded-xl border py-2 text-sm font-bold">Close</button>
          </div>
        </div>
      )}
    </div>
  );
}
